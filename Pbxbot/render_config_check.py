import os


class Config:
    API_HASH = os.getenv("API_HASH")
    API_ID = int(os.getenv("API_ID", "0") or "0")
    BOT_TOKEN = os.getenv("BOT_TOKEN")
    DATABASE_URL = os.getenv("DATABASE_URL")
    LOGGER_ID = int(os.getenv("LOGGER_ID", "0") or "0")
    OWNER_ID = int(os.getenv("OWNER_ID", "0") or "0")
