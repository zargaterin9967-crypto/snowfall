"""Фиксированный шаг симуляции с аккумулятором.

Зачем: при интегрировании на переменном dt высота прыжка зависит от FPS.
Аккумулятор гарантирует одинаковое поведение на 30 и 144 Гц.
"""

from __future__ import annotations

__all__ = ["FixedStep"]


class FixedStep:
    def __init__(
        self,
        step: float = 1.0 / 60.0,
        max_frame_time: float = 0.25,
        max_steps: int = 5,
    ) -> None:
        if step <= 0.0:
            raise ValueError("step должен быть > 0")
        if max_steps < 1:
            raise ValueError("max_steps должен быть >= 1")
        self.step = step
        self.max_frame_time = max_frame_time
        self.max_steps = max_steps
        self._accumulator = 0.0
        self.alpha = 0.0
        self.dropped_time = 0.0

    @property
    def accumulator(self) -> float:
        return self._accumulator

    def advance(self, frame_dt: float) -> int:
        """Возвращает число тиков, которые нужно выполнить в этом кадре.

        Заодно обновляет ``alpha`` — долю незавершённого тика для интерполяции.
        """
        if frame_dt < 0.0:
            frame_dt = 0.0
        if frame_dt > self.max_frame_time:
            self.dropped_time += frame_dt - self.max_frame_time
            frame_dt = self.max_frame_time

        self._accumulator += frame_dt

        steps = 0
        while self._accumulator >= self.step and steps < self.max_steps:
            self._accumulator -= self.step
            steps += 1

        if self._accumulator >= self.step:
            # Не успеваем догнать — сбрасываем долг, иначе «спираль смерти».
            self.dropped_time += self._accumulator
            self._accumulator = 0.0

        self.alpha = self._accumulator / self.step
        return steps

    def reset(self) -> None:
        self._accumulator = 0.0
        self.alpha = 0.0
