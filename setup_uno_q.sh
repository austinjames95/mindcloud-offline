#!/usr/bin/env bash
# One-time setup for the Arduino UNO Q (Debian, aarch64). Run while ONLINE:
#   bash setup_uno_q.sh          # int8 model only (recommended)
#   FULL=1 bash setup_uno_q.sh   # also download the full-precision model
# After this finishes, everything runs offline.
set -euo pipefail

cd "$(dirname "$0")"
RELEASE="https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"

arch="$(uname -m)"
if [ "$arch" != "aarch64" ]; then
  echo "Warning: expected aarch64, got '$arch'. Continuing anyway." >&2
fi

echo "==> Installing system packages"
sudo apt-get update
sudo apt-get install -y espeak-ng libportaudio2 alsa-utils python3-venv python3-pip wget

echo "==> Creating Python virtual environment in .venv"
python3 -m venv .venv
./.venv/bin/pip install --upgrade pip
./.venv/bin/pip install -r requirements.txt

echo "==> Downloading model files into models/"
mkdir -p models
download() {
  local name="$1"
  if [ -s "models/$name" ]; then
    echo "    models/$name already present, skipping"
  else
    wget -c -O "models/$name.part" "$RELEASE/$name"
    mv "models/$name.part" "models/$name"
  fi
}
download kokoro-v1.0.int8.onnx   # ~92 MB
download voices-v1.0.bin         # ~28 MB
if [ "${FULL:-0}" = "1" ]; then
  download kokoro-v1.0.onnx      # ~325 MB
fi

echo "==> Audio devices seen by ALSA:"
aplay -l || echo "    (none found - plug in a USB audio adapter or speaker)"

cat <<'EOF'

Setup complete. Next steps:
  source .venv/bin/activate
  python tts.py "Hello from the UNO Q."   # speak through the default audio device
  python tts.py "Hello" --out hello.wav   # or save to a file
  python benchmark.py                     # measure speed on this board

Then disconnect from the network and run tts.py once more to confirm it works offline.
EOF
