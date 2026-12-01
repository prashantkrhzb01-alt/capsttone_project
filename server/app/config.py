
import os
from pathlib import Path
from dotenv import load_dotenv

# Find the server directory
SERVER_DIR = Path(__file__).resolve().parents[1]

# Load environment variables from server/.env
load_dotenv(SERVER_DIR / ".env")

# Read application settings
JWT_SECRET = os.getenv("JWT_SECRET")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./desk.db"
)

TOKEN_MINUTES = int(
    os.getenv("TOKEN_MINUTES", "30")
)

LLM_MODE = os.getenv("LLM_MODE", "mock")

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploads")

NOTIFY_LOG = os.getenv(
    "NOTIFY_LOG",
    "notifications.log"
)

# Validate JWT secret
if not JWT_SECRET or len(JWT_SECRET) < 32:
    raise RuntimeError(
        "JWT_SECRET is missing or too short. "
        "Set a secret of at least 32 characters in server/.env."
    )

# Create upload directory if it does not exist
Path(UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
