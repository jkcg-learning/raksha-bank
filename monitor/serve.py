"""Start one private collector with a mounted or runtime-provided TLS pair."""

import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

from .cloud import create_collector


@contextmanager
def tls_files():
    cert, key = os.getenv("MONITOR_CERT_FILE"), os.getenv("MONITOR_KEY_FILE")
    if "MONITOR_CERT_PEM" not in os.environ and "MONITOR_KEY_PEM" not in os.environ:
        if not (cert and key):
            raise ValueError("Both TLS files are required")
        yield cert, key
        return
    if cert or key:
        raise ValueError("Use one TLS configuration source")
    with TemporaryDirectory() as directory:
        paths = []
        for field in ("CERT", "KEY"):
            value = os.getenv(f"MONITOR_{field}_PEM")
            if not value:
                raise ValueError("Both TLS values are required")
            path = Path(directory, field.lower())
            path.touch(mode=0o600, exist_ok=False)
            path.write_text(value, encoding="ascii")
            paths.append(str(path))
        yield tuple(paths)


def main():
    with tls_files() as (cert, key):
        uvicorn.run(
            create_collector(),
            host=os.getenv("MONITOR_HOST", "0.0.0.0"),
            port=int(os.getenv("MONITOR_PORT", "8443")),
            ssl_certfile=cert,
            ssl_keyfile=key,
            workers=1,
            access_log=False,
            proxy_headers=False,
        )


if __name__ == "__main__":
    main()
