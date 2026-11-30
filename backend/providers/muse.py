"""Adapter gọi muse-bridge (API kiểu OpenAI, docs/wiki/architecture/muse-bridge.md).

Mỗi lần gọi ghi một dòng `MuseUsage` qua `recorder` để theo dõi quota và lỗi.
Không hard-code tên model: muse-bridge bỏ qua trường model nên không gửi.
"""

import base64
import json
import mimetypes
import time
from collections.abc import Callable
from pathlib import Path

import httpx

from backend.providers.base import GenResult, I2VRequest

Recorder = Callable[[str, bool, int, str, float, str], None]  # kind, ok, status, error_code, seconds, note


class MuseError(RuntimeError):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(f"muse-bridge {status} {code}: {message}")
        self.status, self.code = status, code


def _data_uri(image: Path | str) -> str:
    if isinstance(image, str) and image.startswith(("http://", "https://", "data:")):
        return image
    p = Path(image)
    mime = mimetypes.guess_type(p.name)[0] or "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"


class MuseClient:
    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        timeout_s: float = 900.0,
        recorder: Recorder | None = None,
        transport: httpx.BaseTransport | None = None,
        poll_s: float = 5.0,
    ):
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.http = httpx.Client(base_url=base_url.rstrip("/"), headers=headers, timeout=timeout_s, transport=transport)
        self.timeout_s, self.poll_s = timeout_s, poll_s
        self.recorder = recorder

    # ---- tầng thấp ----
    def _call(self, kind: str, method: str, path: str, note: str = "", **kw) -> httpx.Response:
        start = time.monotonic()
        try:
            r = self.http.request(method, path, **kw)
        except httpx.HTTPError as e:
            self._record(kind, False, 0, type(e).__name__, time.monotonic() - start, note)
            raise MuseError(0, type(e).__name__, str(e)) from e
        if r.status_code >= 400:
            try:
                err = r.json().get("error", {})
            except (ValueError, AttributeError):
                err = {}
            code = err.get("code") or err.get("type") or "http_error"
            self._record(kind, False, r.status_code, code, time.monotonic() - start, note)
            raise MuseError(r.status_code, code, err.get("message") or r.text[:200])
        self._record(kind, True, r.status_code, "", time.monotonic() - start, note)
        return r

    def _record(self, *args) -> None:
        if self.recorder:
            self.recorder(*args)

    def download(self, url: str, out: Path) -> Path:
        out.parent.mkdir(parents=True, exist_ok=True)
        r = self.http.get(url)
        r.raise_for_status()
        out.write_bytes(r.content)
        return out

    # ---- LLMProvider ----
    def complete(self, messages: list[dict], json_mode: bool = False) -> str:
        body: dict = {"messages": messages}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        r = self._call("chat", "POST", "/v1/chat/completions", json=body)
        return r.json()["choices"][0]["message"]["content"]

    def complete_json(self, messages: list[dict]) -> dict:
        return json.loads(self.complete(messages, json_mode=True))

    # ---- VLMProvider ----
    def ask(self, images: Path | str | list[Path | str], question: str, json_mode: bool = True) -> str:
        imgs = images if isinstance(images, list) else [images]
        content = [{"type": "text", "text": question}] + [{"type": "image_url", "image_url": {"url": _data_uri(i)}} for i in imgs]
        body: dict = {"messages": [{"role": "user", "content": content}]}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        r = self._call("vision", "POST", "/v1/chat/completions", json=body)
        return r.json()["choices"][0]["message"]["content"]

    # ---- ImageProvider ----
    def generate_image(self, prompt: str, out: Path, size: str = "1024x1792") -> GenResult:
        r = self._call("image", "POST", "/v1/images/generations", json={"prompt": prompt, "size": size, "n": 1, "response_format": "url"})
        url = r.json()["data"][0]["url"]
        return GenResult(path=self.download(url, out), meta={"url": url})

    # ---- VideoGenProvider ----
    def generate_video(self, req: I2VRequest, out: Path) -> GenResult:
        body = {"prompt": req.prompt, "seconds": req.seconds, "size": req.size, "first_frame": _data_uri(req.image)}
        job = self._call("video", "POST", "/v1/videos", json=body).json()
        deadline = time.monotonic() + self.timeout_s
        while True:
            st = self.http.get(f"/v1/videos/{job['id']}").json()
            if st.get("status") == "completed":
                break
            if st.get("status") == "failed":
                err = st.get("error") or {}
                self._record("video", False, 502, err.get("code", "failed"), 0.0, f"job {job['id']}")
                raise MuseError(502, err.get("code", "failed"), err.get("message", "job video thất bại"))
            if time.monotonic() > deadline:
                raise MuseError(504, "timeout", f"job {job['id']} quá {self.timeout_s:.0f} giây")
            time.sleep(self.poll_s)
        r = self.http.get(f"/v1/videos/{job['id']}/content")
        r.raise_for_status()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(r.content)
        return GenResult(path=out, meta={"job_id": job["id"]})

    # ---- TTSProvider ----
    def synthesize(self, text: str, out: Path, instructions: str = "") -> GenResult:
        body = {"input": text, "response_format": out.suffix.lstrip(".") or "mp3"}
        if instructions:
            body["instructions"] = instructions
        r = self._call("speech", "POST", "/v1/audio/speech", json=body)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(r.content)
        return GenResult(path=out)

    # ---- quản trị (chỉ gọi được từ chính máy chạy bridge) ----
    def admin_state(self) -> dict:
        r = self.http.get("/admin/api/state")
        r.raise_for_status()
        return r.json()

    def refresh_usage(self, account_id: str) -> dict:
        r = self.http.post(f"/admin/api/accounts/{account_id}/refresh", headers={"x-muse-admin": "1"}, json={})
        r.raise_for_status()
        return r.json()
