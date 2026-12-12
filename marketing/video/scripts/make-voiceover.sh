#!/usr/bin/env bash
# Regenerate the voice-over clips in public/vo/ from the narration script below.
# Uses macOS `say` (a synthetic system voice; no cloning) + ffmpeg. macOS only.
# Run: bash scripts/make-voiceover.sh
set -euo pipefail

VOICE="${VOICE:-Samantha}"
RATE="${RATE:-178}"
cd "$(dirname "$0")/.."
mkdir -p public/vo

gen() {
  say -v "$VOICE" -r "$RATE" -o "public/vo/$1.aiff" "$2"
  ffmpeg -v error -i "public/vo/$1.aiff" -ar 44100 -ac 2 -b:a 192k "public/vo/$1.mp3" -y
  rm -f "public/vo/$1.aiff"
  d=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "public/vo/$1.mp3")
  printf "  %-11s %ss\n" "$1" "$d"
}

echo "Generating voice-over (voice=$VOICE rate=$RATE):"
gen hook      "Meet Raksha Bank. A virtual banking experience built for the Paris A I Hackathon, designed around one idea: a little more peace of mind."
gen promise   "It brings your everyday banking into one calm, clear space, paired with an A I assistant that helps you decide before you act."
gen dashboard "Your dashboard shows your balance, quick actions, and recent activity at a glance. Clean, readable, and always up to date."
gen askraksha "But the heart of Raksha is its assistant. Ask it to pay an invoice, and it works like an agent. It reads the document, matches the supplier, validates the account number, and checks your balance, showing every step as it goes. Then it drafts the payment for you to review."
gen confirm   "Nothing moves on its own. You check the recipient and the amount, and the transfer only happens when you confirm."
gen outro     "Raksha Bank. Less friction, more living. Safe, simple, and always your decision."

echo "Done. If you change a clip's length, update voFrames in src/timeline.json and regenerate captions (npm run captions)."
