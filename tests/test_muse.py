import json

import httpx
import pytest

from backend.providers.base import I2VRequest
from backend.providers.muse import MuseClient, MuseError
from backend.quota.probe import ProbeResult, compute_deltas, used_percent


def _client(handler, records):
    return MuseClient("http://bridge", "k", recorder=lambda *a: records.append(a), transport=httpx.MockTransport(handler), poll_s=0)


def test_chat_json_and_record():
    records = []

    def h(req):
        body = json.loads(req.content)
        assert req.headers["authorization"] == "Bearer k"
        assert body["response_format"] == {"type": "json_object"}
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"hook":"x"}'}}]})

    c = _client(h, records)
    assert c.complete_json([{"role": "user", "content": "hi"}]) == {"hook": "x"}
    assert records[0][:3] == ("chat", True, 200)


def test_error_is_recorded():
    records = []
    c = _client(lambda r: httpx.Response(503, json={"error": {"message": "hết", "code": "no_account"}}), records)
    with pytest.raises(MuseError) as e:
        c.complete([{"role": "user", "content": "hi"}])
    assert e.value.status == 503 and e.value.code == "no_account"
    assert records[0][:4] == ("chat", False, 503, "no_account")


def test_video_job(tmp_path):
    img = tmp_path / "sp.jpg"
    img.write_bytes(b"\xff\xd8fake")
    polls = iter(["queued", "in_progress", "completed"])

    def h(req):
        if req.method == "POST" and req.url.path == "/v1/videos":
            body = json.loads(req.content)
            assert body["first_frame"].startswith("data:image/jpeg;base64,")
            return httpx.Response(200, json={"id": "vid_1", "status": "queued"})
        if req.url.path == "/v1/videos/vid_1":
            return httpx.Response(200, json={"id": "vid_1", "status": next(polls)})
        if req.url.path == "/v1/videos/vid_1/content":
            return httpx.Response(200, content=b"mp4data")
        return httpx.Response(404)

    out = tmp_path / "o" / "v.mp4"
    res = _client(h, []).generate_video(I2VRequest(image=img, prompt="p"), out)
    assert res.path.read_bytes() == b"mp4data" and res.cost_usd == 0


def test_probe_math():
    assert used_percent({"percents": [12, 30], "limitPercents": [10, 20]}) == 20
    assert used_percent(None) is None
    before = {"a": ("acc1", 10.0), "b": ("acc2", 5.0)}
    after = {"a": ("acc1", 16.0), "b": ("acc2", 5.0)}
    deltas = compute_deltas(before, after)
    assert deltas == {"acc1": 6.0}
    r = ProbeResult(kind="video", ok_calls=3, failed_calls=0, deltas=deltas)
    assert r.percent_per_call == 2.0 and r.calls_per_account == 50


def test_run_probe_with_fake_bridge():
    from backend.quota.probe import run_probe

    used = {"v": 10.0}

    def h(req):
        if req.url.path == "/admin/api/state":
            return httpx.Response(200, json={"accounts": [{"id": "a1", "name": "acc1", "enabled": True, "usable": True, "usage": {"percents": [0]}}]})
        if req.url.path == "/admin/api/accounts/a1/refresh":
            assert req.headers["x-muse-admin"] == "1"
            return httpx.Response(200, json={"percents": [used["v"]]})
        if req.url.path == "/v1/chat/completions":
            used["v"] += 0.5
            return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})
        return httpx.Response(404)

    c = _client(h, [])
    res = run_probe(c, "chat", 4, lambda i: c.complete([{"role": "user", "content": "x"}]), log=lambda m: None)
    assert res.ok_calls == 4 and res.deltas == {"acc1": 2.0} and res.calls_per_account == 200
