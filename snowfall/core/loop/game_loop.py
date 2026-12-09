"""Главный цикл: тик симуляции → кадр рендера."""

from __future__ import annotations

from direct.task import Task

from snowfall.core.app.services import Services
from snowfall.core.app.states import StateMachine
from snowfall.core.events.bus import TuningReloaded
from snowfall.core.loop.fixed_step import FixedStep

__all__ = ["GameLoop"]

# Не тратим больше 0.25 с на догон после alt-tab.
_MAX_FRAME_DT = 0.25
_TUNING_POLL_INTERVAL = 0.5


class GameLoop:
    def __init__(
        self,
        services: Services,
        machine: StateMachine,
        clock: FixedStep | None = None,
        *,
        max_frames: int = 0,
    ) -> None:
        self.services = services
        self.machine = machine
        self.clock = clock or FixedStep()
        self.max_frames = max_frames
        self.frames = 0
        self._tuning_timer = 0.0

    def start(self) -> None:
        self.services.base.task_mgr.add(self.frame, "snowfall-frame")

    def frame(self, task: Task) -> Task:
        if self.services.config.window.headless:
            # В headless нет vsync: кадры летят мгновенно. Фиксированный dt
            # делает смоук-тест детерминированным и реально крутит физику.
            dt = self.clock.step
        else:
            dt = min(self.services.base.clock.get_dt(), _MAX_FRAME_DT)

        self._poll_tuning(dt)

        steps = self.clock.advance(dt)
        for _ in range(steps):
            self.machine.fixed_update(self.clock.step)
        self.machine.frame_update(dt, self.clock.alpha)

        self.frames += 1
        if self.max_frames and self.frames >= self.max_frames:
            self.services.base.user_exit()
            return Task.done
        return Task.cont

    def _poll_tuning(self, dt: float) -> None:
        self._tuning_timer += dt
        if self._tuning_timer < _TUNING_POLL_INTERVAL:
            return
        self._tuning_timer = 0.0
        if self.services.tuning.poll():
            self.services.events.publish(TuningReloaded())
