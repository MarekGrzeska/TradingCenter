"""Synthesises assets/sounds/marimba.caf, the sound of an alert's alarm: a rising C-E-G-C marimba arpeggio, repeated and
growing louder, then held at full strength. Under 30 s, the longest sound a push may carry; AlarmKit loops it. Pure standard
library plus macOS `afconvert` for the IMA4 .caf: `python3 scripts/make-alarm-sound.py`."""
import math
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

RATE = 44100
NOTES = (523.25, 659.25, 783.99, 1046.5)
STEP, REST, NOTE_LENGTH = 0.16, 0.9, 0.6
REPEATS, CRESCENDO = 18, 6
OUT = Path(__file__).resolve().parent.parent / "assets" / "sounds" / "marimba.caf"


def note(frequency: float, gain: float) -> list[float]:
    # The 4th and 10th partials are what makes a sine sound struck rather than whistled.
    samples = []
    for i in range(int(RATE * NOTE_LENGTH)):
        t = i / RATE
        envelope = min(1.0, t / 0.002) * math.exp(-t / 0.15)
        tone = sum(amp * math.sin(2 * math.pi * frequency * k * t) for k, amp in ((1, 1.0), (4, 0.25), (10, 0.05)))
        samples.append(gain * envelope * tone)
    return samples


def render() -> list[float]:
    cycle = STEP * len(NOTES) + REST
    track = [0.0] * int(RATE * (cycle * REPEATS + NOTE_LENGTH))
    for repeat in range(REPEATS):
        gain = 0.4 + 0.6 * min(1.0, repeat / (CRESCENDO - 1))
        for index, frequency in enumerate(NOTES):
            start = int(RATE * (repeat * cycle + index * STEP))
            for offset, value in enumerate(note(frequency, gain)):
                track[start + offset] += value
    peak = max(abs(value) for value in track)
    return [0.9 * value / peak for value in track]


def main() -> None:
    samples = render()
    assert len(samples) / RATE < 30, "a push sound longer than 30 s is replaced by the default one"
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "marimba.wav"
        with wave.open(str(raw), "w") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(RATE)
            out.writeframes(b"".join(struct.pack("<h", int(32767 * value)) for value in samples))
        OUT.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["afconvert", "-f", "caff", "-d", "ima4", str(raw), str(OUT)], check=True)
    print(f"{OUT} ({len(samples) / RATE:.1f} s)")


if __name__ == "__main__":
    main()
