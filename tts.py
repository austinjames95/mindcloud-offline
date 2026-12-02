"""Offline text-to-speech with Kokoro-82M (ONNX), built for the Arduino UNO Q.

Use from Python:
    from tts import Speaker
    speaker = Speaker()                  # load once (takes a few seconds)
    speaker.speak("Hello there.")        # play through the default audio device
    speaker.save("Hello.", "hello.wav")  # or write a WAV file

Or from the shell:
    python tts.py "Hello there."
    python tts.py "Hello there." --out hello.wav
    python tts.py --list-voices

Environment overrides (all optional):
    KOKORO_MODEL_DIR    folder holding the model files (default: ./models)
    KOKORO_ESPEAK_LIB   path to libespeak-ng.so, if the bundled espeak-ng fails
    KOKORO_ESPEAK_DATA  path to espeak-ng-data, used together with the above
"""

from __future__ import annotations

import argparse
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Iterator

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

HERE = Path(__file__).resolve().parent
MODEL_DIR = Path(os.environ.get("KOKORO_MODEL_DIR", HERE / "models"))
INT8_MODEL = "kokoro-v1.0.int8.onnx"
FULL_MODEL = "kokoro-v1.0.onnx"
VOICES_FILE = "voices-v1.0.bin"
DEFAULT_VOICE = "af_heart"
SENTENCE_GAP_SECONDS = 0.15

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?;:])\s+|\n+")


def split_sentences(text: str) -> list[str]:
    """Split text into sentences so audio can start before the whole text is done."""
    return [s.strip() for s in _SENTENCE_SPLIT.split(text.strip()) if s.strip()]


def _espeak_config():
    """Use the system espeak-ng only if explicitly asked to via environment variables."""
    lib = os.environ.get("KOKORO_ESPEAK_LIB")
    data = os.environ.get("KOKORO_ESPEAK_DATA")
    if not lib and not data:
        return None
    try:
        from kokoro_onnx import EspeakConfig
    except ImportError:
        from kokoro_onnx.config import EspeakConfig
    return EspeakConfig(lib_path=lib, data_path=data)


def _load_sounddevice():
    try:
        import sounddevice
        return sounddevice
    except (ImportError, OSError):  # OSError: PortAudio library not installed
        return None


_sd = _load_sounddevice()


def play(samples: np.ndarray, sample_rate: int) -> None:
    """Play audio and block until it finishes. Falls back to `aplay` without PortAudio."""
    if _sd is not None:
        _sd.play(samples, sample_rate)
        _sd.wait()
        return
    fd, path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        sf.write(path, samples, sample_rate)
        subprocess.run(["aplay", "-q", path], check=True)
    finally:
        os.remove(path)


class Speaker:
    """Loads Kokoro once and turns text into speech."""

    def __init__(
        self,
        voice: str = DEFAULT_VOICE,
        speed: float = 1.0,
        lang: str = "en-us",
        full_precision: bool = False,
        model_dir: Path | str = MODEL_DIR,
    ):
        model_dir = Path(model_dir)
        model_path = model_dir / (FULL_MODEL if full_precision else INT8_MODEL)
        voices_path = model_dir / VOICES_FILE
        for path in (model_path, voices_path):
            if not path.exists():
                raise FileNotFoundError(
                    f"Missing {path}. Run setup_uno_q.sh (while online) to download the model files."
                )

        kwargs = {}
        espeak = _espeak_config()
        if espeak is not None:
            kwargs["espeak_config"] = espeak
        self.kokoro = Kokoro(str(model_path), str(voices_path), **kwargs)

        self.voice = voice
        self.speed = speed
        self.lang = lang
        if voice not in self.voices():
            raise ValueError(f"Unknown voice {voice!r}. Run `python tts.py --list-voices`.")

    def voices(self) -> list[str]:
        return sorted(self.kokoro.get_voices())

    def synthesize(self, text: str) -> tuple[np.ndarray, int]:
        """Generate audio for one piece of text. Returns (samples, sample_rate)."""
        return self.kokoro.create(text, voice=self.voice, speed=self.speed, lang=self.lang)

    def synthesize_sentences(self, text: str) -> Iterator[tuple[str, np.ndarray, int]]:
        """Yield (sentence, samples, sample_rate) one sentence at a time."""
        for sentence in split_sentences(text):
            samples, sample_rate = self.synthesize(sentence)
            yield sentence, samples, sample_rate

    def save(self, text: str, path: str | Path) -> None:
        """Write the whole text to a WAV file."""
        chunks, sample_rate = [], 24000
        for _, samples, sample_rate in self.synthesize_sentences(text):
            chunks.append(samples)
            chunks.append(np.zeros(int(sample_rate * SENTENCE_GAP_SECONDS), dtype=samples.dtype))
        if not chunks:
            raise ValueError("No text to speak.")
        sf.write(str(path), np.concatenate(chunks[:-1]), sample_rate)

    def speak(self, text: str) -> None:
        """Speak text aloud. The next sentence is generated while the current one plays."""
        pending: queue.Queue = queue.Queue(maxsize=2)
        errors: list[BaseException] = []

        def player() -> None:
            while True:
                item = pending.get()
                if item is None:
                    return
                if errors:
                    continue  # keep draining so the producer never blocks
                try:
                    play(*item)
                except BaseException as exc:  # noqa: BLE001 - re-raised in the caller
                    errors.append(exc)

        thread = threading.Thread(target=player, daemon=True)
        thread.start()
        try:
            for _, samples, sample_rate in self.synthesize_sentences(text):
                if errors:
                    break
                pending.put((samples, sample_rate))
        finally:
            pending.put(None)
            thread.join()
        if errors:
            raise errors[0]


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline text-to-speech with Kokoro-82M.")
    parser.add_argument("text", nargs="?", help="text to speak; use '-' to read from stdin")
    parser.add_argument("--voice", default=DEFAULT_VOICE)
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--lang", default="en-us", help="e.g. en-us, en-gb")
    parser.add_argument("--full", action="store_true", help="use the full-precision model (slower)")
    parser.add_argument("--out", help="write a WAV file instead of playing")
    parser.add_argument("--list-voices", action="store_true")
    args = parser.parse_args()

    speaker = Speaker(voice=args.voice, speed=args.speed, lang=args.lang, full_precision=args.full)

    if args.list_voices:
        print("\n".join(speaker.voices()))
        return 0
    if not args.text:
        parser.error("give some text to speak, or --list-voices")

    text = sys.stdin.read() if args.text == "-" else args.text
    if args.out:
        speaker.save(text, args.out)
        print(f"Wrote {args.out}")
    else:
        speaker.speak(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
