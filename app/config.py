import os


def _database_url():
    url = os.environ.get("DATABASE_URL", "sqlite:///plateshare.db")
    # Render hands out postgres:// or postgresql:// URLs. Newer SQLAlchemy picks the
    # psycopg (version 3) driver for those, but this project installs psycopg2, so
    # name the driver explicitly.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix):]
    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Fill the lookup tables (dietary restrictions, flagged ingredients) at startup
    AUTO_SEED = True

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # Render sets RENDER=true, and the live site is served over HTTPS
    SESSION_COOKIE_SECURE = bool(os.environ.get("RENDER"))
    # Let a form stay open for 8 hours before its CSRF token expires
    WTF_CSRF_TIME_LIMIT = 60 * 60 * 8
