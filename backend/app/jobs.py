"""Việc chạy nền của trang Vận hành: mỗi lúc một việc, có nhật ký và nút Dừng."""

import threading
from collections import deque
from collections.abc import Callable
from datetime import datetime

Say = Callable[[str], None]


class JobBusy(RuntimeError):
    pass


class JobRunner:
    def __init__(self, keep_lines: int = 400):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._log: deque[str] = deque(maxlen=keep_lines)
        self.name = self.state = ""  # state: '' | running | done | stopped | failed
        self.started: datetime | None = None
        self.finished: datetime | None = None
        self.thread: threading.Thread | None = None

    def say(self, msg: str) -> None:
        self._log.append(f"{datetime.now():%H:%M:%S} {msg}")

    def start(self, name: str, fn: Callable[[Say, Callable[[], bool]], None]) -> None:
        with self._lock:
            if self.state == "running":
                raise JobBusy(f"Đang chạy '{self.name}', chờ xong hoặc bấm Dừng.")
            self.name, self.state = name, "running"
            self.started, self.finished = datetime.now(), None
            self._stop.clear()
            self._log.clear()
        self.thread = threading.Thread(target=self._run, args=(fn,), daemon=True)
        self.thread.start()

    def _run(self, fn) -> None:
        try:
            fn(self.say, self._stop.is_set)
            state = "stopped" if self._stop.is_set() else "done"
        except Exception as e:  # noqa: BLE001 - lỗi nào cũng hiện cho người vận hành
            self.say(f"LỖI: {e}")
            state = "failed"
        self.finished = datetime.now()
        self.state = state

    def stop(self) -> None:
        if self.state == "running":
            self._stop.set()
            self.say("Đang dừng: chờ các bước đang làm dở xong.")

    def snapshot(self) -> dict:
        return {
            "name": self.name, "state": self.state, "stopping": self.state == "running" and self._stop.is_set(), "log": list(self._log),
            "started": self.started.isoformat(timespec="seconds") if self.started else None,
            "finished": self.finished.isoformat(timespec="seconds") if self.finished else None,
        }
