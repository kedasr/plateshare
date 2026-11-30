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
