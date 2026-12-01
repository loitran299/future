"""Gửi báo cáo qua Telegram (bot của chính mình, gửi vào chat của mình)."""

import httpx


def send_telegram(token: str, chat_id: str, text: str, client: httpx.Client | None = None) -> None:
    c = client or httpx.Client(timeout=20)
    r = c.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat_id, "text": text[:4000]})
    if r.status_code != 200:
        raise RuntimeError(f"Telegram trả lỗi {r.status_code}: {r.text[:200]}")
