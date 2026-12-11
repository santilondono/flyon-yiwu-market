import sqlite3

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app import config
from app.security import create_token, decode_token


# ── health / auth ─────────────────────────────────────────
def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_login_ok_normalizes_email(client):
    r = client.post("/api/auth/login", json={"email": "  ALICE@x.com ", "password": "secret123"})
    assert r.status_code == 200
    body = r.json()
    assert body["user"] == {"id": 2, "name": "Alice", "email": "alice@x.com", "is_admin": False}
    assert decode_token(body["token"]) == 2


@pytest.mark.parametrize("email,pw", [("alice@x.com", "wrong"), ("nobody@x.com", "secret123"), ("", "")])
def test_login_bad(client, email, pw):
    r = client.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 401
    assert r.json()["detail"] == "Incorrect email or password."


def test_me_bearer_and_cookie(client, alice_h):
    assert client.get("/api/auth/me", headers=alice_h).json()["id"] == 2
    token = alice_h["Authorization"].split()[1]
    client.cookies.set("yiwu_token", token)
    try:
        assert client.get("/api/auth/me").json()["id"] == 2
    finally:
        client.cookies.clear()


@pytest.mark.parametrize("path", ["/api/auth/me", "/api/lists", "/api/lists/2", "/api/lists/2/products",
                                  "/api/products/100", "/api/refs/search"])
def test_requires_auth(client, path):
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_token_for_missing_user_is_401(client):
    h = {"Authorization": f"Bearer {create_token(999)}"}
    assert client.get("/api/auth/me", headers=h).status_code == 401


def test_token_wrong_secret_is_401(client, monkeypatch):
    monkeypatch.setattr(config, "SECRET_KEY", "other-secret")
    forged = create_token(2)
    monkeypatch.undo()
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


# ── listas ────────────────────────────────────────────────
def _ids(r):
    assert r.status_code == 200, r.text
    return [x["id"] for x in r.json()]


def test_lists_mine(client, alice_h):
    r = client.get("/api/lists?scope=mine", headers=alice_h)
    assert _ids(r) == [2]
    item = r.json()[0]
    assert item["product_count"] == 7
    assert item["owner_name"] == "Alice"
    assert item["updated_at"].startswith("2026-01-01T10:20:00")


def test_lists_all_admin_sees_everything(client, admin_h):
    r = client.get("/api/lists?scope=all", headers=admin_h)
    assert _ids(r) == [1, 2, 3]  # updated_at desc
    counts = {x["id"]: x["product_count"] for x in r.json()}
    assert counts == {1: 1, 2: 7, 3: 1}


def test_lists_all_non_admin_hides_own_and_admin(client, alice_h):
    assert _ids(client.get("/api/lists?scope=all", headers=alice_h)) == [3]


def test_lists_bad_scope(client, alice_h):
    assert client.get("/api/lists?scope=x", headers=alice_h).status_code == 422


def test_list_detail_access(client, alice_h, admin_h):
    r = client.get("/api/lists/2", headers=alice_h)
    assert r.status_code == 200 and r.json()["is_own"] is True and r.json()["owner_name"] == "Alice"
    r = client.get("/api/lists/3", headers=alice_h)
    assert r.status_code == 200 and r.json()["is_own"] is False
    assert client.get("/api/lists/1", headers=alice_h).status_code == 404  # dueño admin
    assert client.get("/api/lists/999", headers=alice_h).status_code == 404
    assert client.get("/api/lists/2", headers=admin_h).json()["is_own"] is False


# ── productos ─────────────────────────────────────────────
def test_products_pagination_and_num(client, alice_h):
    r = client.get("/api/lists/2/products?page=2&page_size=3", headers=alice_h).json()
    assert r["total"] == 7 and r["total_pages"] == 3 and r["page"] == 2 and r["page_size"] == 3
    assert [p["num"] for p in r["items"]] == [4, 5, 6]
    assert [p["reference"] for p in r["items"]] == ["ref3", "ref4", "ref5"]  # created_at asc
    last = client.get("/api/lists/2/products?page=3&page_size=3", headers=alice_h).json()
    assert [p["num"] for p in last["items"]] == [7]
    empty = client.get("/api/lists/2/products?page=9&page_size=3", headers=alice_h).json()
    assert empty["items"] == [] and empty["total"] == 7


def test_products_fields(client, alice_h):
    p = client.get("/api/lists/2/products", headers=alice_h).json()["items"][0]
    assert p["num"] == 1 and p["reference"] == "ref0"
    assert p["price"] == 1.5 and p["qty"] == 10 and p["cbm"] is None
    base = config.IMAGE_SERVER_URL
    assert p["image_urls"] == [f"{base}/images/ALICE_LIST/ref0.jpg", f"{base}/images/ALICE_LIST/ref0_1.jpg"]
    assert p["thumb_url"] == p["image_urls"][0] and p["image_count"] == 2
    p1 = client.get("/api/lists/2/products", headers=alice_h).json()["items"][1]
    assert p1["image_urls"] == [] and p1["thumb_url"] == "" and p1["price"] is None


def test_products_page_size_limits(client, alice_h):
    assert client.get("/api/lists/2/products?page_size=101", headers=alice_h).status_code == 422
    assert client.get("/api/lists/2/products?page=0", headers=alice_h).status_code == 422


def test_products_filter_q(client, alice_h):
    # Coincide por store (case-insensitive): TIENDA-A en i par → ref0, ref2, ref4, ref6
    r = client.get("/api/lists/2/products?q=tienda", headers=alice_h).json()
    assert r["total"] == 4
    assert [p["reference"] for p in r["items"]] == ["ref0", "ref2", "ref4", "ref6"]
    assert [p["num"] for p in r["items"]] == [1, 2, 3, 4]
    # Coincide por reference
    r = client.get("/api/lists/2/products?q=REF3", headers=alice_h).json()
    assert [p["reference"] for p in r["items"]] == ["ref3"]
    # Coincide por reference o store ("OTRA" en i impar)
    assert client.get("/api/lists/2/products?q=  Otr ", headers=alice_h).json()["total"] == 3
    # Paginación sobre el resultado filtrado
    r = client.get("/api/lists/2/products?q=tienda&page=2&page_size=3", headers=alice_h).json()
    assert [p["num"] for p in r["items"]] == [4] and r["total_pages"] == 2
    # Los comodines LIKE se tratan como literales
    assert client.get("/api/lists/2/products?q=%25", headers=alice_h).json()["total"] == 0


def test_products_access_denied(client, alice_h, admin_h):
    assert client.get("/api/lists/1/products", headers=alice_h).status_code == 404
    assert client.get("/api/lists/1/products", headers=admin_h).json()["total"] == 1


def test_product_detail(client, alice_h, admin_h):
    r = client.get("/api/products/100", headers=alice_h)
    assert r.status_code == 200 and r.json()["reference"] == "ref0" and r.json()["list_id"] == 2
    assert client.get("/api/products/300", headers=alice_h).status_code == 200
    assert client.get("/api/products/200", headers=alice_h).status_code == 404
    assert client.get("/api/products/200", headers=admin_h).status_code == 200
    assert client.get("/api/products/9999", headers=alice_h).status_code == 404


# ── solo lectura ──────────────────────────────────────────
@pytest.mark.parametrize("sql", [
    "INSERT INTO users (id, email, name, hashed_password, is_admin) VALUES (50, 'z', 'z', 'z', 0)",
    "UPDATE product_lists SET name = 'hack'",
    "DELETE FROM products",
    "CREATE TABLE evil (id INTEGER)",
])
def test_writes_fail_query_only(engine, sql):
    with engine.connect() as conn:
        assert conn.execute(text("PRAGMA query_only")).scalar() == 1
        assert conn.execute(text("PRAGMA busy_timeout")).scalar() == 5000
        with pytest.raises(OperationalError, match="readonly"):
            conn.execute(text(sql))
            conn.commit()


def test_data_unchanged_after_write_attempts(db_path, client, admin_h):
    conn = sqlite3.connect(db_path)
    try:
        assert conn.execute("SELECT count(*) FROM products").fetchone()[0] == 9
        assert conn.execute("SELECT name FROM product_lists WHERE id=1").fetchone()[0] == "ADMIN_LIST"
    finally:
        conn.close()


# ── refs ──────────────────────────────────────────────────
def test_refs_unavailable(client, alice_h, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "REFS_DB_PATH", str(tmp_path / "missing.db"))
    r = client.get("/api/refs/search?q=abc", headers=alice_h)
    assert r.json() == {"available": False, "results": []}


def test_refs_search(client, alice_h, monkeypatch, tmp_path):
    path = tmp_path / "refs.db"
    c = sqlite3.connect(path)
    c.executescript("""
        CREATE TABLE refs (ref, ref_norm, name, composition, unit, image, image_v, last_store, last_date);
        CREATE TABLE ref_stores (ref_norm, store_number, store_norm, store_contact, last_price_rmb,
                                 currency, unit, times, first_date, last_date);
        CREATE TABLE meta (key, value);
        INSERT INTO refs VALUES ('AB-12', 'AB12', 'Vaso', 'PP', 'PCS', 'ab12.jpg', 3, 'S1', '2026-01-02');
        INSERT INTO refs VALUES ('XAB12', 'XAB12', 'Plato', '', 'PCS', '', NULL, 'S2', '2026-01-05');
        INSERT INTO ref_stores VALUES ('AB12', '101', 'S101', '', 2.5, 'RMB', 'PCS', 1, '2026-01-01', '2026-01-02');
        INSERT INTO meta VALUES ('exported_at', '2026-01-10T20:00:00Z');
    """)
    c.commit()
    c.close()
    monkeypatch.setattr(config, "REFS_DB_PATH", str(path))

    r = client.get("/api/refs/search?q=ab 12", headers=alice_h).json()
    assert r["available"] is True and r["exported_at"] == "11/01/2026"  # UTC+8
    assert [x["ref"] for x in r["results"]] == ["AB-12", "XAB12"]  # exacto primero
    assert r["results"][0]["image_url"] == f"{config.IMAGE_SERVER_URL}/images/market_refs/ab12.jpg?v=3"
    assert r["results"][0]["stores"][0]["matches"] is False

    r = client.get("/api/refs/search?store=s10", headers=alice_h).json()
    assert [x["ref"] for x in r["results"]] == ["AB-12"]
    assert r["results"][0]["stores"][0]["matches"] is True

    assert client.get("/api/refs/search?q=a", headers=alice_h).json()["results"] == []
