
import sys
from pathlib import Path
from typing import Dict, Optional

# Ensure project root is on sys.path
sys.path.insert(0, str(Path(__file__).parent))

import config
from arxiv_fetcher.fetcher import ArxivFetcher
from paper_filter import PaperFilter
from skills.loader import load_all_skills
from agents.classifier_agent import ClassifierAgent
from agents.reader_agent import ReaderAgent
from agents.summary_agent import SummaryAgent
from paper_reader.latex_parser import parse_latex
from utils.logger import get_logger

logger = get_logger("daily-arxiv-tool")

def _deep_read(
        fetcher: ArxivFetcher,
        reader: ReaderAgent,
        paper: dict,
        fallback_agent: SummaryAgent,
        paper_filter: Optional[PaperFilter] = None,
) -> tuple[str, bool, str]:
    """
    Attempt deep two-pass reading with optional filtering.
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


def run_arxiv_tool() -> Dict[str, str]:
    """
    Encapsulated tool function for daily-arxiv.
    Parameters are now controlled via config.py (and .env file).
    
    Returns:
        Dictionary mapping paper titles to their summaries/notes.
    """
    results = {}

    try:
        # --- Initialize Components ---
        fetcher = ArxivFetcher()
        paper_filter = PaperFilter()
        
        # Load all skills
        skills = load_all_skills()
        
        logger.info(f"Active skills: {list(skills.keys())}")

        # --- Step 1: Fetch Papers ---
        # Fetch for today (or default lookback)
        papers = fetcher.fetch_papers(target_date=None, is_known_fn=lambda x: False)
        
        if not papers:
            logger.warning("No papers found.")
            return {}

        # Limit papers based on Config is handled in fetcher? 
        # Check config.py snippet: ARXIV_MAX_RESULTS is used in config.py
        # ArxivFetcher usually uses config.ARXIV_MAX_RESULTS. 
        # But if it returned more, we can slice it again to be safe.
        if config.ARXIV_MAX_RESULTS and len(papers) > config.ARXIV_MAX_RESULTS:
             papers = papers[:config.ARXIV_MAX_RESULTS]

        # --- Step 2: Pre-filtering (Author) ---
        if paper_filter.enabled and paper_filter.authors:
            papers, f_by_auth = paper_filter.pre_filter(papers)
            if f_by_auth:
                logger.info(f"Filtered {len(f_by_auth)} papers by author.")
        
        if not papers:
            return {}

        # --- Step 3: Classify ---
        classifier = ClassifierAgent(skills)
        classifications = classifier.classify_batch(papers)

        # --- Step 4: Process ---
        reader_agents = {}
        for skill_name, skill_config in skills.items():
            if skill_name != "general":
                reader_agents[skill_name] = ReaderAgent(skill_name, skill_config)
        
        # Ensure we have a summary agent
        summary_skill_config = skills.get("general", {"reading_prompt": ""})
        summary_agent = SummaryAgent(summary_skill_config)

        for paper in papers:
            arxiv_id = paper["arxiv_id"]
            title = paper["title"]
            category = classifications.get(arxiv_id, "general")
            
            # If category agent not enabled/loaded, fallback to general
            if category not in skills:
                category = "general"

            logger.info(f"Processing: {title} [{category}]")

            try:
                notes = ""
                was_filtered = False
                
                if category != "general" and category in reader_agents:
                    notes, was_filtered, filter_reason = _deep_read(
                        fetcher, reader_agents[category], paper, summary_agent,
                        paper_filter=paper_filter
                    )
                else:
                    # Quick summary
                    notes = summary_agent.summarize(paper)

                if not was_filtered:
                    results[title] = notes
                else:
                    logger.info(f"Paper filtered during processing: {title}")

            except Exception as e:
                logger.error(f"Error processing {title}: {e}")
                import traceback
                traceback.print_exc()

        return results

    except Exception as e:
        logger.error(f"Critical error in run_arxiv_tool: {e}")
        return {}

if __name__ == "__main__":
    print("Tool API module loaded.")
