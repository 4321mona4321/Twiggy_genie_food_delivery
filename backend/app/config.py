import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./twiggy.db")
SECRET_KEY = os.environ["SECRET_KEY"]
DATA_DIR = ROOT / "data" / "raw"
