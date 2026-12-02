"""Measure how fast Kokoro runs on this board.

    python benchmark.py           # int8 model
    python benchmark.py --full    # full-precision model, for comparison

Real-time factor (RTF) = generation time / audio length.
RTF below 1.0 means speech is generated faster than it plays.
"""

from __future__ import annotations

import argparse
import os
import platform
import time

from tts import DEFAULT_VOICE, Speaker

SENTENCES = [
    "Hello.",
    "The quick brown fox jumps over the lazy dog.",
    "This board is generating speech without any internet connection at all.",
    "Longer sentences take more time to generate, but they also produce more audio, "
    "so the real time factor tells you whether playback will keep up.",
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true", help="benchmark the full-precision model")
    parser.add_argument("--voice", default=DEFAULT_VOICE)
    args = parser.parse_args()

    print(f"Machine: {platform.machine()}, {os.cpu_count()} CPU cores, Python {platform.python_version()}")
    print(f"Model:   {'full precision' if args.full else 'int8'}\n")

    start = time.perf_counter()
    speaker = Speaker(voice=args.voice, full_precision=args.full)
    print(f"Load time: {time.perf_counter() - start:.1f} s")

    start = time.perf_counter()
    speaker.synthesize("Warm up.")
    print(f"Warm-up:   {time.perf_counter() - start:.1f} s\n")

    print(f"{'gen (s)':>8} {'audio (s)':>10} {'RTF':>6}  sentence")
    total_gen = total_audio = 0.0
    for sentence in SENTENCES:
        start = time.perf_counter()
        samples, sample_rate = speaker.synthesize(sentence)
        gen = time.perf_counter() - start
        audio = len(samples) / sample_rate
        total_gen += gen
        total_audio += audio
        label = sentence if len(sentence) <= 50 else sentence[:47] + "..."
        print(f"{gen:8.2f} {audio:10.2f} {gen / audio:6.2f}  {label}")

    rtf = total_gen / total_audio
    print(f"\nOverall RTF: {rtf:.2f}")
    if rtf <= 1.0:
        print("Faster than real time: speak() should play without gaps between sentences.")
    else:
        print(f"About {rtf:.1f}x slower than real time: expect pauses between sentences.")


if __name__ == "__main__":
    main()
