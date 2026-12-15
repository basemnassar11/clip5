"""Controller-seam fixtures.

The ClipController is Clip5's only automated application seam. Tests drive it
through a fake clipboard monitor and a fake clipboard writer, with a fake clock
injected into the real Capture gate, Loop Guard, and history engine.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import pytest

from clip5.capture import CaptureGate, LoopGuard
from clip5.controller import ClipController
from clip5.engine import HistoryEngine
from clip5.models import HUDState


class FakeClock:
    """Deterministic monotonic clock used by the Loop Guard and the engine."""

    def __init__(self, now: float = 1_000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FakeMonitor:
    """Stands in for GtkClipboardMonitor."""

    def __init__(self) -> None:
        self.listener: Callable[[object], None] | None = None
        self.start_count = 0
        self.stop_count = 0

    def start(self, on_text: Callable[[object], None]) -> None:
        self.listener = on_text
        self.start_count += 1

    def stop(self) -> None:
        self.listener = None
        self.stop_count += 1

    def emit(self, payload: object) -> None:
        if self.listener is None:
            raise AssertionError("the clipboard monitor is not started")
        self.listener(payload)


class FakeClipboard:
    """Stands in for GtkClipboardWriter and records Copy-back writes."""

    def __init__(self) -> None:
        self.writes: list[str] = []

    def write_text(self, text: str) -> None:
        self.writes.append(text)


@dataclass
class ControllerHarness:
    controller: ClipController
    monitor: FakeMonitor
    clipboard: FakeClipboard
    clock: FakeClock
    states: list[HUDState] = field(default_factory=list)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def monitor() -> FakeMonitor:
    return FakeMonitor()


@pytest.fixture
def clipboard() -> FakeClipboard:
    return FakeClipboard()


@pytest.fixture
def make_controller(
    clock: FakeClock,
    monitor: FakeMonitor,
    clipboard: FakeClipboard,
) -> Callable[..., ControllerHarness]:
    def factory(
        *,
        capacity: int = 5,
        loop_window_seconds: float = 2.0,
    ) -> ControllerHarness:
        controller = ClipController(
            monitor=monitor,
            clipboard=clipboard,
            engine=HistoryEngine(capacity=capacity, clock=clock),
            gate=CaptureGate(),
            loop_guard=LoopGuard(window_seconds=loop_window_seconds, clock=clock),
        )
        harness = ControllerHarness(
            controller=controller,
            monitor=monitor,
            clipboard=clipboard,
            clock=clock,
        )
        controller.subscribe(harness.states.append)
        controller.start()
        return harness

    return factory
