"""Extract a bounded invoice preview locally, without model or ledger access."""

import base64
import re
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore

from .security import BankError

_SLOT = BoundedSemaphore(1)
_MAX_BYTES = 2 * 1024 * 1024


def _read(directory: Path, deadline: float) -> str:
    def run(*command: str) -> str:
        # Fixed commands and names only. Do not pass server credentials or PDF bytes as argv.
        output = directory / "output"
        with output.open("wb") as stream:
            subprocess.run(
                [
                    "prlimit",
                    "--as=402653184",
                    "--cpu=6",
                    "--fsize=6291456",
                    "--core=0",
                    "--",
                    *command,
                ],
                cwd=directory,
                env={
                    "PATH": "/usr/bin:/bin",
                    "LC_ALL": "C",
                    "OMP_THREAD_LIMIT": "1",
                    "HOME": str(directory),
                },
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.DEVNULL,
                timeout=deadline - time.monotonic(),
                check=True,
            )
        if output.stat().st_size > 131072:
            raise ValueError
        return output.read_text(encoding="utf-8").strip()

    info = run("pdfinfo", "invoice.pdf")
    count = re.search(r"^Pages:\s+(\d+)\s*$", info, re.M)
    if (
        not count
        or not 1 <= int(count[1]) <= 3
        or not re.search(r"^Encrypted:\s+no\s*$", info, re.M)
    ):
        raise ValueError
    pages = []
    for number in range(1, int(count[1]) + 1):
        bounds = ("-f", str(number), "-l", str(number))
        text = run("pdftotext", *bounds, "-layout", "-enc", "UTF-8", "invoice.pdf", "-")
        if not text:
            run(
                "pdftoppm",
                *bounds,
                "-scale-to",
                "2000",
                "-singlefile",
                "-gray",
                "invoice.pdf",
                "page",
            )
            text = run("tesseract", "page.pgm", "stdout", "-l", "eng+fra", "--psm", "6")
        if not text or "\x00" in text:
            raise ValueError
        pages.append(text)
    return "\n\n".join(pages)


def preview(encoded: str) -> str:
    """Bound CPU, wall time, file sizes and parallelism per API process."""
    if not _SLOT.acquire(blocking=False):
        raise BankError(429, "pdf_busy", "Another PDF is being read. Try again shortly.")
    try:
        data = base64.b64decode(encoded, validate=True)
        if len(data) > _MAX_BYTES or not data.startswith(b"%PDF-"):
            raise ValueError
        with TemporaryDirectory() as work:
            path = Path(work)
            (path / "invoice.pdf").write_bytes(data)
            return _read(path, time.monotonic() + 12)
    except FileNotFoundError as error:
        raise BankError(
            503, "pdf_unavailable", "PDF tools unavailable. Upload plain text instead."
        ) from error
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise BankError(
            422,
            "pdf_invalid",
            "Use a clear, unlocked PDF with 1–3 pages up to 2 MiB, or upload plain text.",
        ) from error
    finally:
        _SLOT.release()
