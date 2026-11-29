import os


def _database_url():
    url = os.environ.get("DATABASE_URL", "sqlite:///plateshare.db")
    # Some hosts hand out postgres:// URLs, but SQLAlchemy expects postgresql://
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Fill the lookup tables (dietary restrictions, flagged ingredients) at startup
    AUTO_SEED = True
