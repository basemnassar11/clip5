"""Controller-seam fixtures.

The ClipController is Clip5's only automated application seam. Tests drive it
through a fake clipboard monitor and a fake clipboard writer, with a fake clock
injected into the real Capture gate, Loop Guard, history engine, and the real
HistoryStore rooted in a temporary data directory.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from clip5.capture import CaptureGate, LoopGuard
from clip5.config import Config
from clip5.controller import ClipController
from clip5.engine import HistoryEngine
from clip5.models import HUDState
from clip5.sensitive import SensitiveFilter
from clip5.storage import HistoryStore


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
        self.fail = False

    def write_text(self, text: str) -> None:
        if self.fail:
            raise OSError("clipboard unavailable")
        self.writes.append(text)


class FakeScheduler:
    """Deterministic stand-in for GLib.timeout_add without sleeping."""

    def __init__(self, clock: FakeClock) -> None:
        self._clock = clock
        self.delays: list[float] = []
        self._tasks: list[tuple[float, Callable[[], None]]] = []

    def __call__(self, delay: float, callback: Callable[[], None]) -> object:
        self.delays.append(delay)
        task = (self._clock.now + delay, callback)
        self._tasks.append(task)
        return task

    @property
    def pending(self) -> int:
        return len(self._tasks)

    def advance(self, seconds: float) -> None:
        target = self._clock.now + seconds
        while True:
            due = [task for task in self._tasks if task[0] <= target]
            if not due:
                break
            task = min(due, key=lambda item: item[0])
            self._tasks.remove(task)
            self._clock.now = max(self._clock.now, task[0])
            task[1]()
        if self._clock.now < target:
            self._clock.now = target


@dataclass
class ControllerHarness:
    controller: ClipController
    monitor: FakeMonitor
    clipboard: FakeClipboard
    clock: FakeClock
    scheduler: FakeScheduler
    store: HistoryStore
    filter: SensitiveFilter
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
def history_path(tmp_path: Path) -> Path:
    return tmp_path / "clip5" / "history.json"


@pytest.fixture
def store(history_path: Path) -> HistoryStore:
    return HistoryStore(history_path)


@pytest.fixture
def scheduler(clock: FakeClock) -> FakeScheduler:
    return FakeScheduler(clock)


@pytest.fixture
def make_controller(
    clock: FakeClock,
    monitor: FakeMonitor,
    clipboard: FakeClipboard,
    store: HistoryStore,
    scheduler: FakeScheduler,
) -> Callable[..., ControllerHarness]:
    def factory(
        *,
        capacity: int = 5,
        pin_capacity: int = 5,
        loop_window_seconds: float = 2.0,
        history_store: HistoryStore | None = None,
        scheduler_override: FakeScheduler | None = None,
        config: Config | None = None,
        event_log: Callable[[str], None] | None = None,
    ) -> ControllerHarness:
        active_store = history_store if history_store is not None else store
        active_scheduler = scheduler_override if scheduler_override is not None else scheduler
        active_config = config if config is not None else Config()
        active_filter = SensitiveFilter(
            enabled=active_config.sensitive_filter_enabled,
            patterns=active_config.filter_patterns,
        )
        controller = ClipController(
            monitor=monitor,
            clipboard=clipboard,
            engine=HistoryEngine(capacity=capacity, clock=clock, pin_capacity=pin_capacity),
            gate=CaptureGate(),
            loop_guard=LoopGuard(window_seconds=loop_window_seconds, clock=clock),
            filter=active_filter,
            schedule=active_scheduler,
            store=active_store,
            event_log=event_log,
        )
        harness = ControllerHarness(
            controller=controller,
            monitor=monitor,
            clipboard=clipboard,
            clock=clock,
            scheduler=active_scheduler,
            store=active_store,
            filter=active_filter,
        )
        controller.subscribe(harness.states.append)
        controller.start()
        return harness

    return factory
