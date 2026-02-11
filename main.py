#!/usr/bin/env python3
"""
Daily Arxiv Paper Reader — Main Entry Point
=============================================

Workflow:
1. Fetch today's (or yesterday's) papers from arXiv
2. Deduplicate against the Obsidian paper index
3. Classify each paper into a skill category
4. For matched categories → deep two-pass reading with full LaTeX source
5. For unmatched ("general") → quick abstract-only summary
6. Save all notes to the Obsidian vault

Usage:
    python main.py                     # run for today
    python main.py --date 2026-02-07   # run for a specific date
    python main.py --dry-run           # list papers without processing
    python main.py --max-papers 10     # limit number of papers to process
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import date, timedelta

# Ensure project root is on sys.path
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import config
from arxiv_fetcher.fetcher import ArxivFetcher
from paper_db import PaperDB
from paper_filter import PaperFilter
from skills.loader import load_all_skills
from agents.classifier_agent import ClassifierAgent
from agents.reader_agent import ReaderAgent
from agents.summary_agent import SummaryAgent
from paper_reader.latex_parser import parse_latex
from obsidian.manager import ObsidianManager
from utils.logger import get_logger

logger = get_logger("daily-arxiv")


# ── Pipeline ──────────────────────────────────────────────────


def process_single_paper(arxiv_id_or_url: str) -> None:
    """
    Process a single paper by arxiv_id or URL.
    Automatically classify, read, and archive to Obsidian.
    """
    start_time = time.time()
    
    logger.info("=" * 60)
    logger.info("Daily Arxiv Paper Reader - Single Paper Mode")
    logger.info("=" * 60)
    
    # Initialize components
    obsidian = ObsidianManager()
    obsidian.ensure_directories()
    
    db = PaperDB()
    paper_filter = PaperFilter()
    
    skills = load_all_skills()
    if not skills:
        logger.error("No skills loaded. Please check the skills/ directory.")
        return
    
    fetcher = ArxivFetcher()
    
    # Fetch single paper
    logger.info(f"Fetching paper: {arxiv_id_or_url}")
    paper = fetcher.fetch_single_paper(arxiv_id_or_url)
    
    if not paper:
        logger.error("Failed to fetch paper. Exiting.")
        return
    
    arxiv_id = paper["arxiv_id"]
    title = paper["title"]
    
    # Check if already processed
    if db.is_processed(arxiv_id):
        logger.warning(f"Paper {arxiv_id} already processed. Status: {db.conn.execute('SELECT status FROM papers WHERE arxiv_id = ?', (arxiv_id,)).fetchone()['status']}")
        logger.info("Use --force to reprocess (not implemented yet).")
        return
    
    # Upsert to DB
    is_new = db.upsert_paper(paper)
    logger.info(f"  DB: {'New' if is_new else 'Existing'} paper")
    
    # Check Obsidian index
    existing_titles = obsidian.get_existing_papers()
    if title.strip().lower() in existing_titles:
        logger.warning(f"Paper '{title[:50]}...' already in Obsidian index.")
        logger.info("Skipping to avoid duplicate.")
        db.update_status(arxiv_id, status="skipped")
        return
    
    # Classify
    logger.info("-" * 40)
    logger.info("Classifying paper...")
    classifier = ClassifierAgent(skills)
    category = classifier.classify(title, paper.get("abstract", ""))
    
    paper["date_read"] = date.today().isoformat()
    paper["skill_category"] = category
    
    # Read or summarize
    logger.info("-" * 40)
    logger.info(f"Processing as category: {category}")
    
    try:
        if category != "general":
            # Deep reading
            reader_agents = {}
            for skill_name, skill_config in skills.items():
                if skill_name != "general":
                    reader_agents[skill_name] = ReaderAgent(skill_name, skill_config)
            
            summary_agent = SummaryAgent(skills.get("general", {"reading_prompt": ""}))
            
            if category in reader_agents:
                notes, was_filtered, filter_reason = _deep_read(
                    fetcher, reader_agents[category], paper, summary_agent,
                    paper_filter=paper_filter,
                )
                if was_filtered:
                    db.update_status(
                        arxiv_id, status="filtered",
                        filter_reason=filter_reason,
                        category=category,
                    )
                    logger.info(f"  ✗ Filtered: {filter_reason}")
                    return
            else:
                logger.warning(f"No reader agent for category '{category}', falling back to summary.")
                notes = SummaryAgent(skills.get("general", {"reading_prompt": ""})).summarize(paper)
        else:
            # Quick summary
            notes = SummaryAgent(skills.get("general", {"reading_prompt": ""})).summarize(paper)
        
        # Save to Obsidian
        saved_path = obsidian.save_note(
            title=title,
            arxiv_id=arxiv_id,
            category=category,
            content=notes,
            date_str=paper["date_read"],
        )
        
        # Update DB
        db.update_status(
            arxiv_id,
            status="noted",
            category=category,
            note_path=str(saved_path),
        )
        
        elapsed = time.time() - start_time
        logger.info("=" * 60)
        logger.info(f"Success! Note saved to: {saved_path.relative_to(obsidian.vault_path)}")
        logger.info(f"Time elapsed: {elapsed:.1f}s")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"Failed to process paper: {e}")
        import traceback
        traceback.print_exc()
        db.update_status(arxiv_id, status="skipped")


def run_pipeline(
    target_date: date | None = None,
    dry_run: bool = False,
    max_papers: int | None = None,
) -> None:
    """Execute the full daily paper reading pipeline."""

    start_time = time.time()

    # ── 1. Initialize components ──
    logger.info("=" * 60)
    logger.info("Daily Arxiv Paper Reader")
    logger.info("=" * 60)

    obsidian = ObsidianManager()
    obsidian.ensure_directories()

    db = PaperDB()
    db_stats = db.get_stats()
    logger.info(f"Paper DB: {db_stats['total']} papers tracked, status: {db_stats['by_status']}")

    paper_filter = PaperFilter()

    skills = load_all_skills()
    if not skills:
        logger.error("No skills loaded. Please check the skills/ directory.")
        return
    logger.info(f"Loaded {len(skills)} skill categories: {list(skills.keys())}")

    fetcher = ArxivFetcher()

    # ── 2. Fetch papers ──
    logger.info("-" * 40)
    logger.info("Step 1: Fetching papers from arXiv ...")
    papers = fetcher.fetch_papers(target_date, is_known_fn=db.is_known)

    if not papers:
        logger.warning("No papers found. Exiting.")
        return
    logger.info(f"Fetched {len(papers)} papers total.")

    # ── 3. Deduplicate (DB + Obsidian double check) ──
    logger.info("-" * 40)
    logger.info("Step 2: Deduplicating ...")

    # 3a. Store all fetched papers into DB (upsert)
    new_count, existing_count = db.upsert_batch(papers)
    logger.info(f"  DB upsert: {new_count} new, {existing_count} already known")

    # 3b. Filter out papers already processed (status = noted/skipped in DB)
    papers = [p for p in papers if not db.is_processed(p["arxiv_id"])]
    logger.info(f"  After DB dedup: {len(papers)} papers to process")

    # 3c. Also check Obsidian index (safety net for manually added notes)
    existing_titles = obsidian.get_existing_papers()
    papers = [
        p for p in papers if p["title"].strip().lower() not in existing_titles
    ]
    logger.info(f"  After Obsidian dedup: {len(papers)} papers remaining")

    # 3d. Author name pre-filter (if enabled)
    if paper_filter.enabled and paper_filter.authors:
        papers, filtered_by_author = paper_filter.pre_filter(papers)
        for fp, reason in filtered_by_author:
            db.update_status(
                fp["arxiv_id"], status="filtered", filter_reason=reason
            )
        if filtered_by_author:
            logger.info(
                f"  Author filter: {len(filtered_by_author)} filtered, "
                f"{len(papers)} remaining"
            )

    if not papers:
        logger.info("All papers already processed. Nothing to do.")
        return

    # Apply max limit
    if max_papers and len(papers) > max_papers:
        logger.info(f"Limiting to {max_papers} papers (out of {len(papers)}).")
        papers = papers[:max_papers]

    # ── Dry run: just list ──
    if dry_run:
        logger.info("-" * 40)
        logger.info("DRY RUN — papers that would be processed:")
        for i, p in enumerate(papers, 1):
            cats = ", ".join(p.get("categories", []))
            print(f"  {i:3d}. [{cats}] {p['title']}")
        return

    # ── 4. Classify ──
    logger.info("-" * 40)
    logger.info("Step 3: Classifying papers ...")
    classifier = ClassifierAgent(skills)
    classifications = classifier.classify_batch(papers)

    # Count categories
    cat_counts: dict[str, int] = {}
    for cat in classifications.values():
        cat_counts[cat] = cat_counts.get(cat, 0) + 1
    logger.info(f"Classification results: {cat_counts}")

    # ── 5. Read / Summarize ──
    logger.info("-" * 40)
    logger.info("Step 4: Reading and summarizing ...")

    today_str = (target_date or date.today()).isoformat()

    # Pre-build reader agents for each category
    reader_agents: dict[str, ReaderAgent] = {}
    for skill_name, skill_config in skills.items():
        if skill_name != "general":
            reader_agents[skill_name] = ReaderAgent(skill_name, skill_config)
    summary_agent = SummaryAgent(skills.get("general", {"reading_prompt": ""}))

    success_count = 0
    fail_count = 0
    filter_count = 0

    for i, paper in enumerate(papers, 1):
        arxiv_id = paper["arxiv_id"]
        title = paper["title"]
        category = classifications.get(arxiv_id, "general")

        # Attach metadata for note formatting
        paper["date_read"] = today_str
        paper["skill_category"] = category

        logger.info(f"\n[{i}/{len(papers)}] ({category}) {title[:70]}...")

        try:
            if category != "general" and category in reader_agents:
                # ── Deep reading (with optional post-LaTeX filter) ──
                notes, was_filtered, filter_reason = _deep_read(
                    fetcher, reader_agents[category], paper, summary_agent,
                    paper_filter=paper_filter,
                )
                if was_filtered:
                    db.update_status(
                        arxiv_id, status="filtered",
                        filter_reason=filter_reason,
                        category=category,
                    )
                    filter_count += 1
                    logger.info(f"  ✗ Filtered: {filter_reason}")
                    continue
            else:
                # ── Quick summary ──
                category = "general"
                paper["skill_category"] = "general"
                notes = summary_agent.summarize(paper)

            # ── Save to Obsidian ──
            saved_path = obsidian.save_note(
                title=title,
                arxiv_id=arxiv_id,
                category=category,
                content=notes,
                date_str=today_str,
            )

            # ── Update DB status ──
            db.update_status(
                arxiv_id,
                status="noted",
                category=category,
                note_path=str(saved_path),
            )
            success_count += 1

        except Exception as e:
            logger.error(f"  ✗ Failed to process '{title[:50]}': {e}")
            db.update_status(arxiv_id, status="skipped")
            fail_count += 1

    # ── Done ──
    elapsed = time.time() - start_time
    logger.info("=" * 60)
    logger.info(
        f"Pipeline complete: {success_count} noted, {filter_count} filtered, "
        f"{fail_count} failed ({elapsed:.1f}s elapsed)"
    )
    logger.info("=" * 60)


def _deep_read(
    fetcher: ArxivFetcher,
    reader: ReaderAgent,
    paper: dict,
    fallback_agent: SummaryAgent,
    paper_filter: PaperFilter | None = None,
) -> tuple[str, bool, str]:
    """
    Attempt deep two-pass reading with optional filtering.

    Returns
    -------
    (notes, filtered, filter_reason)
        notes         — the generated reading notes (or summary)
        filtered      — True if paper was rejected by a filter
        filter_reason — human-readable rejection reason (empty if not filtered)
    """
    arxiv_id = paper["arxiv_id"]

    # Fetch LaTeX source
    latex_source = fetcher.fetch_latex_source(arxiv_id)
    if not latex_source:
        logger.warning(f"  No LaTeX source for {arxiv_id}, falling back to summary.")
        return fallback_agent.summarize(paper), False, ""

    # Parse LaTeX
    parsed = parse_latex(latex_source)

    if not parsed.abstract and not parsed.sections:
        logger.warning(f"  LaTeX parsing yielded nothing for {arxiv_id}, falling back.")
        return fallback_agent.summarize(paper), False, ""

    # ── Post-LaTeX filters (institution + quality) ──
    if paper_filter and paper_filter.enabled:
        passed, reason = paper_filter.post_filter(paper, latex_source, parsed)
        if not passed:
            logger.info(f"  ✗ Filtered (post-LaTeX): {reason}")
            return "", True, reason

    # Two-pass reading
    return reader.read_paper(paper, parsed), False, ""


# ── CLI ───────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(
        description="Daily Arxiv Paper Reader — fetch, classify, read, and archive papers."
    )
    parser.add_argument(
        "--arxiv-id",
        type=str,
        default=None,
        help="Process a single paper by arxiv_id or URL (e.g., 2401.12345 or https://arxiv.org/abs/2401.12345)",
    )
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help="Target date in YYYY-MM-DD format (default: today)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List papers without processing",
    )
    parser.add_argument(
        "--max-papers",
        type=int,
        default=None,
        help="Maximum number of papers to process",
    )
    args = parser.parse_args()

    # Single paper mode
    if args.arxiv_id:
        process_single_paper(args.arxiv_id)
        return

    # Batch mode
    target_date = date.fromisoformat(args.date) if args.date else None

    run_pipeline(
        target_date=target_date,
        dry_run=args.dry_run,
        max_papers=args.max_papers,
    )


if __name__ == "__main__":
    main()
