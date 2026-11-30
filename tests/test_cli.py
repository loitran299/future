from backend.cli import main
from backend.core import config


def test_cli_end_to_end(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AFF_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AFF_OUTPUT_DIR", str(tmp_path / "out"))
    config.get_settings.cache_clear()
    csv = tmp_path / "sp.csv"
    csv.write_text("name,link,price,commission,sold,category\nDao,https://shopee.vn/product/1/2,150000,10%,900,Bếp\n", encoding="utf-8")
    main(["import-products", str(csv)])
    main(["channel-add", "bep01", "tiktok", "--quota", "2"])
    main(["plan-day", "--date", "2026-12-01"])
    out = capsys.readouterr().out
    assert "thêm 1" in out and "tạo 1 video" in out
    conv = tmp_path / "out" / "2026-12-01" / "links_to_convert_2026-12-01.csv"
    assert "bep01_20261201_v1" in conv.read_text(encoding="utf-8-sig")
    links = tmp_path / "short.csv"
    links.write_text("subid,short_link\nbep01_20261201_v1,https://s.shopee.vn/z\n", encoding="utf-8")
    main(["import-links", str(links), "--date", "2026-12-01"])
    assert "Cập nhật 1" in capsys.readouterr().out
    config.get_settings.cache_clear()


def test_api_health(tmp_path, monkeypatch):
    monkeypatch.setenv("AFF_DATA_DIR", str(tmp_path / "data"))
    config.get_settings.cache_clear()
    import importlib

    from fastapi.testclient import TestClient

    import backend.app.main as m

    importlib.reload(m)
    with TestClient(m.app) as c:
        assert c.get("/health").json() == {"ok": True}
        assert c.get("/products").json() == []
        assert c.get("/days/2026-12-01/videos").json() == []
    config.get_settings.cache_clear()
