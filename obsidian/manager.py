"""
Obsidian Manager — handles reading/writing notes to an Obsidian vault.

Responsibilities:
- Ensure vault directories exist
- Maintain a paper index (for deduplication)
- Write categorized reading notes as Markdown files
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import config
from utils.helpers import sanitize_filename
from utils.logger import get_logger

logger = get_logger(__name__)


class ObsidianManager:
    """Interface to the Obsidian vault for daily arxiv notes."""

    def __init__(self):
        self.vault_path: Path = config.OBSIDIAN_VAULT_PATH
        self.notes_dir: Path = self.vault_path / config.OBSIDIAN_NOTES_FOLDER
        self.index_file: Path = self.notes_dir / config.OBSIDIAN_PAPER_INDEX

    # ── Setup ─────────────────────────────────────────────────

    def ensure_directories(self) -> None:
        """Create all necessary directories and files in the vault."""
        self.notes_dir.mkdir(parents=True, exist_ok=True)
        if not self.index_file.exists():
            self.index_file.write_text(
                "# Paper Index\n\n"
                "自动维护的论文索引，用于去重。每行格式：\n"
                "`- [Title](url) | date | category`\n\n",
                encoding="utf-8",
            )
            logger.info(f"Created paper index: {self.index_file}")

    # ── Deduplication ─────────────────────────────────────────

    def get_existing_papers(self) -> set[str]:
        """
        Return a set of paper titles (lowercased) already in the index.
        """
        if not self.index_file.exists():
            return set()

        content = self.index_file.read_text(encoding="utf-8")
        titles: set[str] = set()
        for line in content.splitlines():
            if line.startswith("- ["):
                match = re.match(r"- \[(.+?)\]\(", line)
                if match:
                    titles.add(match.group(1).strip().lower())
        return titles

    # ── Write notes ───────────────────────────────────────────

    def save_note(
        self,
        title: str,
        arxiv_id: str,
        category: str,
        content: str,
        date_str: str,
    ) -> Path:
        """
        Save a reading note to the Obsidian vault.

        File goes to:  <vault>/DailyArxiv/<category>/<date>-<title-slug>.md
        """
        category_dir = self.notes_dir / category
        category_dir.mkdir(parents=True, exist_ok=True)

        slug = sanitize_filename(title)
        filename = f"{date_str}-{slug}.md"
        filepath = category_dir / filename

        filepath.write_text(content, encoding="utf-8")
        logger.info(f"  Saved note: {filepath.relative_to(self.vault_path)}")

        # Update the central index
        self._append_to_index(title, arxiv_id, category, date_str)

        return filepath

    # ── Private helpers ───────────────────────────────────────

    def _append_to_index(
        self, title: str, arxiv_id: str, category: str, date_str: str
    ) -> None:
        entry = (
            f"- [{title}](https://arxiv.org/abs/{arxiv_id})"
            f" | {date_str} | {category}\n"
        )
        with open(self.index_file, "a", encoding="utf-8") as f:
            f.write(entry)
