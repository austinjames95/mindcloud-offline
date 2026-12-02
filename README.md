# offline-mindcloud

Offline text-to-speech on an Arduino UNO Q using [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M)
through [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx). No PyTorch, no internet needed after setup.

## Hardware
- Arduino UNO Q (runs on the Linux side, the Qualcomm QRB2210)
- A USB audio adapter or USB speaker, through a powered USB-C hub (the board has no built-in audio output)

## Setup (once, while online)
Copy this folder to the board (`git clone`, `scp`, or a USB stick), then in a terminal on the board:
```bash
bash setup_uno_q.sh
source .venv/bin/activate
```
This installs espeak-ng and PortAudio with apt, creates `.venv`, and downloads the int8 model (~92 MB)
and voices (~28 MB) into `models/`. Use `FULL=1 bash setup_uno_q.sh` to also get the full-precision model (~325 MB).

## Use
```bash
python tts.py "Hello from the UNO Q."          # speak
python tts.py "Hello." --out hello.wav         # save a WAV file
python tts.py "Hello." --voice am_michael      # change voice
python tts.py --list-voices
python benchmark.py                            # how fast is it on this board?
```
From your own Python code:
```python
from tts import Speaker
speaker = Speaker()          # load once at startup, it takes a few seconds
speaker.speak("Ready.")
```
`speak()` splits text into sentences and generates the next sentence while the current one plays.

## Confirm it works offline
Disconnect the board from the network and run `python tts.py "Offline test."`.

## Troubleshooting
- **No sound:** check `aplay -l` lists your USB device and `speaker-test -c 2` makes noise. If the USB device
  is not the default, set it in `~/.asoundrc` or pick it with `sounddevice`.
- **espeak-ng errors:** point kokoro-onnx at the system espeak-ng installed by apt:
  ```bash
  export KOKORO_ESPEAK_LIB=/usr/lib/aarch64-linux-gnu/libespeak-ng.so.1
  export KOKORO_ESPEAK_DATA=/usr/lib/aarch64-linux-gnu/espeak-ng-data
  ```
  (Confirm the paths with `dpkg -L libespeak-ng1 | grep -E "\.so|espeak-ng-data$"`.)
- **Too slow:** check `python benchmark.py`. Keep sentences short, keep the int8 model, and load `Speaker` once
  rather than per request. If it's still too slow, Piper TTS is a faster (but less natural) offline alternative.
