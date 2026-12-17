"""Central settings: file locations and environment loading."""
from pathlib import Path

from dotenv import load_dotenv

# The project root is the folder that contains `kadoon_ai/` (two levels up from this file).
BASE_DIR = Path(__file__).resolve().parent.parent

# Load API keys and settings from .env in the project root.
load_dotenv(BASE_DIR / ".env")

KNOWLEDGE_DIR = BASE_DIR / "data" / "knowledge"   # source documents for RAG
DB_PATH = BASE_DIR / "data" / "store.db"          # SQLite live data
CHROMA_DIR = BASE_DIR / "chroma_db"               # vector index (built in Step 2)