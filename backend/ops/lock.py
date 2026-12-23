"""Khóa file: mỗi lúc chỉ một tiến trình/luồng sản xuất video. Tắt máy giữa chừng thì hệ điều hành tự nhả."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class BusyError(RuntimeError):
    pass


def _acquire(fd: int) -> None:
    if os.name == "nt":  # pragma: no cover - chỉ chạy trên Windows
        import msvcrt

        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


@contextmanager
def run_lock(data_dir: Path) -> Iterator[None]:
    data_dir.mkdir(parents=True, exist_ok=True)
    fd = os.open(data_dir / "run.lock", os.O_RDWR | os.O_CREAT)
    try:
        try:
            _acquire(fd)
        except OSError as e:
            raise BusyError("Đang có một lần làm video khác chạy (chạy đêm hoặc trang Vận hành). Chờ xong rồi thử lại.") from e
        yield
    finally:
        os.close(fd)
