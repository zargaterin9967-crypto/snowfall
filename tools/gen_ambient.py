"""Процедурный новогодний эмбиент: зимний ветер, колокольчики и шкатулка.

Никаких сторонних сэмплов: чистая математика (stdlib) → ``ambient.wav``.
Композиция — оригинальная музыкальная шкатулка в 3/4 (C–Am–F–G),
зациклена бесшовно: все ноты и шум добавляются по модулю длительности,
поэтому хвост последнего такта плавно перетекает в начало.

Запуск:
    .venv\\Scripts\\python.exe tools/gen_ambient.py
"""

from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "content" / "audio" / "ambient.wav"

SAMPLE_RATE = 22050
BEAT = 0.68
BARS = 16
DURATION = BARS * 3 * BEAT
FRAMES = int(round(DURATION * SAMPLE_RATE))

# Такты: (аккорд, [(нота MIDI, доля начала, длительность в долях), ...]).
# Мелодия шкатулки — оригинальная, в духе уютного зимнего вальса.
_SCORE: tuple[tuple[str, tuple[tuple[int, float, float], ...]], ...] = (
    ("C", ((76, 0.0, 1), (79, 1.0, 1), (84, 2.0, 1))),
    ("G", ((83, 0.0, 1), (79, 1.0, 1), (74, 2.0, 1))),
    ("Am", ((72, 0.0, 1), (76, 1.0, 1), (81, 2.0, 1))),
    ("F", ((81, 0.0, 1), (79, 1.0, 2))),
    ("C", ((76, 0.0, 1), (79, 1.0, 1), (84, 2.0, 1))),
    ("G", ((86, 0.0, 1), (83, 1.0, 1), (79, 2.0, 1))),
    ("F", ((81, 0.0, 1), (83, 1.0, 1), (86, 2.0, 1))),
    ("C", ((84, 0.0, 3),)),
    ("Am", ((81, 0.0, 1), (76, 1.0, 1), (72, 2.0, 1))),
    ("F", ((77, 0.0, 1), (81, 1.0, 1), (84, 2.0, 1))),
    ("C", ((79, 0.0, 1), (76, 1.0, 1), (72, 2.0, 1))),
    ("G", ((74, 0.0, 1), (79, 1.0, 1), (83, 2.0, 1))),
    ("Am", ((84, 0.0, 1), (81, 1.0, 1), (76, 2.0, 1))),
    ("F", ((77, 0.0, 1), (79, 1.0, 1), (81, 2.0, 1))),
    ("G", ((83, 0.0, 1), (86, 1.0, 1), (79, 2.0, 1))),
    ("C", ((84, 0.0, 3),)),
)

_CHORDS: dict[str, tuple[int, ...]] = {
    "C": (48, 60, 64, 67),
    "G": (43, 59, 62, 67),
    "Am": (45, 57, 60, 64),
    "F": (41, 53, 57, 60),
}


def _midi(note: int) -> float:
    return 440.0 * (2.0 ** ((note - 69) / 12.0))


def _add_tone(
    buffer: list[float],
    start: float,
    freq: float,
    *,
    amplitude: float,
    decay: float,
    partials: tuple[tuple[float, float], ...],
    attack: float = 0.006,
    detune: float = 0.0,
) -> None:
    """Добавить затухающий колокольчик с переносом хвоста в начало цикла."""
    begin = int(start * SAMPLE_RATE) % FRAMES
    length = min(FRAMES, int((attack + decay * 4.5) * SAMPLE_RATE))
    for index in range(length):
        t = index / SAMPLE_RATE
        env = (min(1.0, t / attack)) * math.exp(-t / decay)
        if env < 1e-4:
            continue
        phase = 2.0 * math.pi * freq * (1.0 + detune) * t
        sample = 0.0
        for ratio, level in partials:
            sample += level * math.sin(phase * ratio + level * 1.7)
        buffer[(begin + index) % FRAMES] += sample * env * amplitude


def _add_sleigh(buffer: list[float], start: float, rng: random.Random, amp: float) -> None:
    """Мягкий звон бубенцов: короткий высокочастотный всплеск."""
    begin = int(start * SAMPLE_RATE) % FRAMES
    length = int(0.075 * SAMPLE_RATE)
    previous = 0.0
    for index in range(length):
        t = index / SAMPLE_RATE
        env = math.sin(min(1.0, t / 0.004) * math.pi * 0.5) * math.exp(-t / 0.022)
        noise = rng.uniform(-1.0, 1.0)
        high = noise - previous  # простой high-pass: подчёркивает «стекло»
        previous = noise
        buffer[(begin + index) % FRAMES] += high * env * amp


def _build() -> list[float]:
    rng = random.Random(20261231)
    buffer = [0.0] * FRAMES

    # --- ветер: периодический шум из гармоник длительности цикла ---
    wind_harmonics: list[tuple[int, float, float]] = []
    for k in range(2, 90):
        weight = 1.0 / (k ** 1.15)
        if 14 <= k <= 42:  # «дыхание» вьюги в средних частотах
            weight *= 2.2
        wind_harmonics.append((k, weight, rng.uniform(0.0, math.tau)))
    total_wind = sum(w for _, w, _ in wind_harmonics)
    base = math.tau / DURATION
    for index in range(FRAMES):
        t = index / SAMPLE_RATE
        sample = 0.0
        for k, weight, phase in wind_harmonics:
            sample += weight * math.sin(base * k * t + phase)
        sample /= total_wind
        swell = 0.65 + 0.35 * math.sin(math.tau * (3.0 * t / DURATION) + 0.7)
        buffer[index] += sample * swell * 0.11

    # --- шкатулка + подкладка ---
    bell_partials = ((1.0, 0.72), (2.01, 0.24), (3.02, 0.12), (4.16, 0.055))
    soft_partials = ((1.0, 0.8), (2.0, 0.16), (3.0, 0.05))
    for bar, (chord, notes) in enumerate(_SCORE):
        bar_start = bar * 3 * BEAT
        bass, *chord_tones = _CHORDS[chord]
        # Бас на первую долю и тихие аккорды на вторую/третью.
        _add_tone(
            buffer,
            bar_start,
            _midi(bass),
            amplitude=0.11,
            decay=1.5,
            partials=soft_partials,
            attack=0.04,
        )
        for beat in (1, 2):
            for tone in chord_tones:
                _add_tone(
                    buffer,
                    bar_start + beat * BEAT,
                    _midi(tone),
                    amplitude=0.032,
                    decay=0.75,
                    partials=soft_partials,
                    attack=0.012,
                )
        # Мелодия шкатулки.
        for note, beat, span in notes:
            start = bar_start + beat * BEAT
            freq = _midi(note)
            _add_tone(
                buffer,
                start,
                freq,
                amplitude=0.22,
                decay=0.95 + 0.25 * span,
                partials=bell_partials,
                attack=0.004,
            )
            # Тихий «эховый» отклик через полтакта — глубина сцены.
            _add_tone(
                buffer,
                start + span * BEAT + 0.12,
                freq,
                amplitude=0.045,
                decay=1.15,
                partials=soft_partials,
                attack=0.02,
                detune=0.0015,
            )
        # Бубенцы: на сильные доли и лёгкий перезвон.
        _add_sleigh(buffer, bar_start, rng, 0.020)
        _add_sleigh(buffer, bar_start + 2 * BEAT, rng, 0.014)
        if bar % 4 == 3:
            _add_sleigh(buffer, bar_start + 2.5 * BEAT, rng, 0.012)

    # Мягкое ограничение и нормализация по пику.
    peak = max(max(buffer), -min(buffer), 1e-6)
    gain = 0.72 / peak
    return [
        math.tanh(sample * gain * 1.08) / math.tanh(1.08) * 0.72
        for sample in buffer
    ]


def main() -> int:
    samples = _build()
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(TARGET), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(SAMPLE_RATE)
        output.writeframes(
            b"".join(
                struct.pack("<h", max(-32767, min(32767, int(sample * 32767))))
                for sample in samples
            )
        )
    print(f"{TARGET} ({TARGET.stat().st_size // 1024} КБ, {DURATION:.1f} с)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
