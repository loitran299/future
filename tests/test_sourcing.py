from sqlmodel import select

from backend.core.models import Product
from backend.sourcing.csv_source import CsvProductSource, canonical_url, parse_int, parse_rate
from backend.sourcing.scoring import score_product, upsert_products

CSV_VI = """Tên sản phẩm;Link sản phẩm;Giá;Tỷ lệ hoa hồng;Đã bán;Đánh giá;Ngành hàng;Ảnh
Nồi chiên không dầu 5L;https://shopee.vn/Noi-chien-i.123.456?sp_atk=x;899.000₫;8%;12,3k;4.8;Nhà cửa & Đời sống;https://cf.shopee.vn/a.jpg https://cf.shopee.vn/b.jpg
Ốp lưng;https://shopee.vn/product/11/22;25.000;10%;5k+;4,6;Điện thoại;
Dao bếp;https://shopee.vn/product/11/33;150000;0.12;800;;Nhà cửa & Đời sống;
"""


def test_parsers():
    assert parse_int("899.000₫") == 899000
    assert parse_int("12,3k") == 12300
    assert parse_int("5k+") == 5000
    assert parse_int("1.234.567") == 1234567
    assert parse_int("2tr") == 2_000_000
    assert parse_int("") == 0
    assert parse_rate("8%") == 0.08
    assert parse_rate("0.12") == 0.12
    assert parse_rate("10") == 0.10
    assert canonical_url("https://shopee.vn/Noi-chien-i.123.456?sp_atk=x") == "https://shopee.vn/product/123/456"


def test_csv_vietnamese_headers():
    rows = CsvProductSource(text=CSV_VI).fetch()
    assert len(rows) == 3
    r = rows[0]
    assert (r.shop_id, r.item_id, r.price_vnd, r.commission_rate, r.sold, r.rating) == ("123", "456", 899000, 0.08, 12300, 4.8)
    assert r.url == "https://shopee.vn/product/123/456"
    assert r.image_urls == ["https://cf.shopee.vn/a.jpg", "https://cf.shopee.vn/b.jpg"]
    assert rows[1].rating == 4.6


def test_csv_missing_columns():
    import pytest

    with pytest.raises(ValueError):
        CsvProductSource(text="a,b\n1,2\n").fetch()


def test_score_and_upsert(ses, settings):
    assert score_product(899000, 0.08, 100, 5, settings) == 0  # ngoài khoảng giá mặc định
    assert score_product(150000, 0.12, 800, 0, settings) > 0
    rows = CsvProductSource(text=CSV_VI).fetch()
    assert upsert_products(ses, rows, settings) == (3, 0)
    assert upsert_products(ses, rows, settings) == (0, 3)
    assert len(ses.exec(select(Product)).all()) == 3


def test_local_image_paths(tmp_path):
    img = tmp_path / "anh.jpg"
    img.write_bytes(b"jpg")
    text = f"link,ten,anh\nhttps://shopee.vn/product/1/2,SP,{img}|{tmp_path / 'khong_co.jpg'}|https://cf.shopee.vn/a.jpg\n"
    (r,) = CsvProductSource(text=text).fetch()
    assert r.image_urls == [str(img), "https://cf.shopee.vn/a.jpg"]

    from backend.media.generate import download_images

    wd = tmp_path / "wd"
    wd.mkdir()
    assert download_images([str(img)], wd) == ["img_1.jpg"]
    assert (wd / "img_1.jpg").read_bytes() == b"jpg"
