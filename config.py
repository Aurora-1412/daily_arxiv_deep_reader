"""
Global configuration module.
Loads all settings from .env file at project root.
"""

import os
from pathlib import Path
from dotenv import load_dotenv
# Import institution list from institutions.py
from institutions import FILTER_INSTITUTIONS

# ── Project Root ──────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent.resolve()
load_dotenv(PROJECT_ROOT / ".env")

# ── LLM ──────────────────────────────────────────────────────
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.3"))
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "16000"))

# ── Obsidian ─────────────────────────────────────────────────
OBSIDIAN_VAULT_PATH = Path(
    os.getenv("OBSIDIAN_VAULT_PATH", "~/obsidian-vault")
).expanduser()
OBSIDIAN_NOTES_FOLDER = os.getenv("OBSIDIAN_NOTES_FOLDER", "DailyArxiv")
OBSIDIAN_PAPER_INDEX = os.getenv("OBSIDIAN_PAPER_INDEX", "paper_index.md")

# ── ArXiv ────────────────────────────────────────────────────
ARXIV_CATEGORIES = [
    c.strip()
    for c in os.getenv("ARXIV_CATEGORIES", "cs.AI,cs.LG,cs.CL,cs.CV").split(",")
]
ARXIV_MAX_RESULTS = int(os.getenv("ARXIV_MAX_RESULTS", "500"))

# ── Fetch Stop Condition ─────────────────────────────────────
FETCH_LOOKBACK_DAYS = int(os.getenv("FETCH_LOOKBACK_DAYS", "1"))

# ── Paper Filter ─────────────────────────────────────────────
FILTER_ENABLED = os.getenv("FILTER_ENABLED", "false").lower() in ("true", "1", "yes")
FILTER_MODE = os.getenv("FILTER_MODE", "whitelist")  # "whitelist" or "blacklist"
FILTER_AUTHORS = [
    a.strip()
    for a in os.getenv("FILTER_AUTHORS", "").split(",")
    if a.strip()
]
FILTER_INSTITUTIONS = FILTER_INSTITUTIONS
QUALITY_FILTER_ENABLED = os.getenv("QUALITY_FILTER_ENABLED", "false").lower() in (
    "true", "1", "yes"
)

# ── Skills ───────────────────────────────────────────────────
SKILLS_DIR = PROJECT_ROOT / "skills"

# ── Local Database ───────────────────────────────────────────
DB_PATH = PROJECT_ROOT / "data" / "papers.db"
