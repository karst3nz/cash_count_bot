from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    bot_token: str
    database_path: str = "./data/cash_bot.db"
    log_level: str = "INFO"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
