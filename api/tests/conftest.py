import sqlite3
from datetime import datetime, timedelta

import bcrypt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app import db as app_db
from app.main import app

SCHEMA = """
CREATE TABLE users (
    id INTEGER NOT NULL, email VARCHAR NOT NULL, name VARCHAR NOT NULL,
    hashed_password VARCHAR NOT NULL, is_admin BOOLEAN NOT NULL, created_at DATETIME,
    PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE TABLE product_lists (
    id INTEGER NOT NULL, name VARCHAR NOT NULL, description VARCHAR,
    owner_id INTEGER NOT NULL, folder_name VARCHAR NOT NULL,
    created_at DATETIME, updated_at DATETIME,
    PRIMARY KEY (id), FOREIGN KEY(owner_id) REFERENCES users (id)
);
CREATE TABLE products (
    id INTEGER NOT NULL, list_id INTEGER NOT NULL, store VARCHAR, store_contact VARCHAR,
    reference VARCHAR, image_paths VARCHAR, description VARCHAR, measurement VARCHAR,
    price FLOAT, qty INTEGER, cbm FLOAT, material VARCHAR, notes VARCHAR,
    created_at DATETIME, updated_at DATETIME,
    PRIMARY KEY (id), FOREIGN KEY(list_id) REFERENCES product_lists (id)
);
"""

PASSWORD = "secret123"
T0 = datetime(2026, 1, 1, 10, 0, 0)


def _ts(minutes: int) -> str:
    # Mismo formato en que SQLAlchemy guarda DATETIME en SQLite
    return (T0 + timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S.%f")


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "test.db"
    h = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt(rounds=4)).decode()
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    conn.executemany(
        "INSERT INTO users VALUES (?,?,?,?,?,?)",
        [
            (1, "admin@x.com", "Admin", h, 1, _ts(0)),
            (2, "alice@x.com", "Alice", h, 0, _ts(0)),
            (3, "bob@x.com", "Bob", h, 0, _ts(0)),
        ],
    )
    conn.executemany(
        "INSERT INTO product_lists VALUES (?,?,?,?,?,?,?)",
        [
            (1, "ADMIN_LIST", "", 1, "ADMIN_LIST", _ts(0), _ts(30)),
            (2, "ALICE_LIST", "desc", 2, "ALICE_LIST", _ts(0), _ts(20)),
            (3, "BOB_LIST", None, 3, "BOB_LIST", _ts(0), _ts(10)),
        ],
    )
    products = []
    # Lista 2: 7 productos, insertados en orden inverso de created_at para probar el orden
    for i in reversed(range(7)):
        products.append((
            100 + i, 2, "TIENDA-A" if i % 2 == 0 else "otra", "", f"ref{i}",
            f"ALICE_LIST/ref{i}.jpg, ALICE_LIST/ref{i}_1.jpg" if i == 0 else "",
            "", "", 1.5 if i == 0 else None, 10 if i == 0 else None, None,
            "", "", _ts(i), _ts(i),
        ))
    products.append((200, 1, "S", "", "ADM1", "", "", "", None, None, None, "", "", _ts(0), _ts(0)))
    products.append((300, 3, "S", "", "BOB1", "", "", "", None, None, None, "", "", _ts(0), _ts(0)))
    conn.executemany("INSERT INTO products VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", products)
    conn.commit()
    conn.close()
    return path


@pytest.fixture(scope="session")
def engine(db_path):
    eng = app_db.make_engine(f"sqlite:///{db_path}")
    yield eng
    eng.dispose()


@pytest.fixture(scope="session")
def client(engine):
    Session = sessionmaker(bind=engine, autoflush=False)

    def override():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[app_db.get_db] = override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _login(client, email):
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="session")
def admin_h(client):
    return _login(client, "admin@x.com")


@pytest.fixture(scope="session")
def alice_h(client):
    return _login(client, "alice@x.com")
