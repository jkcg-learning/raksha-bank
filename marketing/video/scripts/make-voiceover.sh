#!/usr/bin/env bash
# Regenerate the voice-over clips in public/vo/ using Gradium Phonon TTS with a
# custom voice embedding.
#
#   Model : gradium/phonon-31m-en  (public, Apache-2.0, English, on-device)
#   Engine: ptts  (pip install ptts)  -- https://github.com/gradium-ai/xn-ptts
#   Voice : a Phonon .safetensors speaker-embedding file (a single
#           speaker_wavs[1,512,125] tensor), created in Gradium Studio.
#
# The voice embedding is NOT committed to this repo (it is a reusable voice
# identity). Supply its path via VOICE_SAFETENSORS. Example:
#
#   VOICE_SAFETENSORS=~/Downloads/your-voice.safetensors bash scripts/make-voiceover.sh
#
# After regenerating, if a clip's length changed, update that scene's voFrames
# (and frames) in src/timeline.json, then: npm run captions && npm run render.
set -euo pipefail
cd "$(dirname "$0")/.."

: "${VOICE_SAFETENSORS:?set VOICE_SAFETENSORS to your Phonon voice .safetensors path}"
VENV="${VENV:-.venv-phonon}"

if [ ! -d "$VENV" ]; then
  echo "Creating venv $VENV and installing ptts…"
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install -q --upgrade pip
  "$VENV/bin/pip" install -q ptts
fi

mkdir -p public/vo
RAW="$(mktemp -d)"

VOICE_SAFETENSORS="$VOICE_SAFETENSORS" RAW="$RAW" "$VENV/bin/python" - <<'PY'
import os, ptts
voice = os.environ["VOICE_SAFETENSORS"]
raw = os.environ["RAW"]
try: ptts.set_num_threads(4)
except Exception: pass
tts = ptts.TTS("hf://gradium/phonon-31m-en", lang="en", quant="q8")  # public, no token
tts.add_voice("Mine", voice)
lines = {
 "hook": "Meet Raksha Bank. A virtual banking experience built for the Paris A.I. Hackathon, designed around one idea: a little more peace of mind.",
 "promise": "It brings your everyday banking into one calm, clear space, paired with an A.I. assistant that helps you decide before you act.",
 "dashboard": "Your dashboard shows your balance, quick actions, and recent activity at a glance. Clean, readable, and always up to date.",
 "askraksha": "But the heart of Raksha is its assistant. Ask it to pay an invoice, and it works like an agent. It reads the document, matches the supplier, validates the account number, and checks your balance, showing every step as it goes. Then it drafts the payment for you to review.",
 "confirm": "Nothing moves on its own. You check the recipient and the amount, and the transfer only happens when you confirm.",
 "outro": "Raksha Bank. Less friction, more living. Safe, simple, and always your decision.",
}
for name, text in lines.items():
    d = tts.save(f"{raw}/{name}.wav", text, voice="Mine")
    print(f"  synth {name}: {d:.2f}s")
PY

echo "Encoding to public/vo/*.mp3 (loudnorm) and measuring:"
for n in hook promise dashboard askraksha confirm outro; do
  ffmpeg -v error -i "$RAW/$n.wav" -af "loudnorm=I=-18:TP=-2:LRA=11" -ar 44100 -ac 2 -b:a 192k "public/vo/$n.mp3" -y
  d=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "public/vo/$n.mp3")
  printf "  %-11s %6.2fs  (voFrames @30 = %s)\n" "$n" "$d" "$(python3 -c "import math;print(math.ceil($d*30))")"
done
rm -rf "$RAW"
echo "Done. Update src/timeline.json voFrames/frames if lengths changed, then: npm run captions && npm run render"
