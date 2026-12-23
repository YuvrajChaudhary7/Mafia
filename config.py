import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-mafia-secret-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///mafia.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
