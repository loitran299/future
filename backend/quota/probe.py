"""Đo quota Muse (điều kiện qua tuần 1, docs/wiki/roadmap.md).

Cách đo: đọc % quota của các tài khoản (bắt muse-bridge đọc lại trang Usage), gọi N lần
cùng một loại việc, đọc lại %. Phần trăm tăng thêm chia cho số lần gọi thành công cho ra
"% quota mỗi lần gọi", từ đó suy ra một tài khoản làm được bao nhiêu lần mỗi tuần.

Nên đặt muse-bridge ở chế độ "Dùng lần lượt" (fill-first) khi đo, để mọi lần gọi rơi vào
cùng một tài khoản.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from backend.providers.muse import MuseClient, MuseError


def used_percent(usage: dict | None) -> float | None:
    """% đã dùng của hạn mức thường (bỏ token bonus). None nếu chưa đọc được."""
    if not usage:
        return None
    vals = usage.get("limitPercents") or usage.get("percents") or []
    return max(vals) if vals else None


def snapshot(client: MuseClient, refresh: bool = True) -> dict[str, tuple[str, float | None]]:
    """{account_id: (tên, % đã dùng)} của các tài khoản đang bật và dùng được."""
    accounts = [a for a in client.admin_state().get("accounts", []) if a.get("enabled", True) and a.get("usable", True)]
    out = {}
    for a in accounts:
        usage = a.get("usage")
        if refresh:
            try:
                usage = client.refresh_usage(a["id"])
            except Exception:  # noqa: BLE001 - đọc lại lỗi thì dùng số cũ
                pass
        out[a["id"]] = (a.get("name", a["id"]), used_percent(usage))
    return out


@dataclass
class ProbeResult:
    kind: str
    ok_calls: int
    failed_calls: int
    seconds: list[float] = field(default_factory=list)
    deltas: dict[str, float] = field(default_factory=dict)  # tên tài khoản -> % tăng thêm

    @property
    def percent_per_call(self) -> float | None:
        total = sum(d for d in self.deltas.values() if d > 0)
        return total / self.ok_calls if self.ok_calls and total > 0 else None

    @property
    def calls_per_account(self) -> int | None:
        """Số lần gọi loại này một tài khoản làm được từ 0% tới 100%."""
        ppc = self.percent_per_call
        return int(100 / ppc) if ppc else None


def compute_deltas(before: dict, after: dict) -> dict[str, float]:
    deltas = {}
    for acc_id, (name, b) in before.items():
        a = after.get(acc_id, (name, None))[1]
        if b is not None and a is not None and a != b:
            deltas[name] = round(a - b, 2)
    return deltas


def run_probe(client: MuseClient, kind: str, count: int, call: Callable[[int], None], log: Callable[[str], None] = print) -> ProbeResult:
    """`call(i)` thực hiện lần gọi thứ i (ném MuseError nếu lỗi)."""
    import time

    before = snapshot(client)
    log(f"Trước khi đo: {', '.join(f'{n} {p}%' for n, p in before.values()) or 'không có tài khoản dùng được'}")
    res = ProbeResult(kind=kind, ok_calls=0, failed_calls=0)
    for i in range(count):
        t = time.monotonic()
        try:
            call(i)
            res.ok_calls += 1
            res.seconds.append(round(time.monotonic() - t, 1))
            log(f"  lần {i + 1}/{count}: xong sau {res.seconds[-1]} giây")
        except MuseError as e:
            res.failed_calls += 1
            log(f"  lần {i + 1}/{count}: lỗi {e}")
    after = snapshot(client)
    res.deltas = compute_deltas(before, after)
    return res
