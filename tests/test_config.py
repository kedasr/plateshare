from app.config import _database_url


def test_postgres_scheme_uses_the_psycopg2_driver(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pw@host/dbname")
    assert _database_url() == "postgresql+psycopg2://user:pw@host/dbname"


def test_postgresql_scheme_uses_the_psycopg2_driver(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pw@host/dbname")
    assert _database_url() == "postgresql+psycopg2://user:pw@host/dbname"


def test_explicit_driver_is_left_alone(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg2://user:pw@host/dbname")
    assert _database_url() == "postgresql+psycopg2://user:pw@host/dbname"


def test_sqlite_url_is_left_alone(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///other.db")
    assert _database_url() == "sqlite:///other.db"


def test_defaults_to_a_local_sqlite_file(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert _database_url() == "sqlite:///plateshare.db"
