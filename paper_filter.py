"""
Paper Filter — filter papers by author, institution, and quality.

Three independent filter stages:
  1. Author name filter   (pre-LaTeX, from metadata — cheap)
  2. Institution filter    (post-LaTeX, requires raw source — runs during deep read)
  3. Quality filter        (post-LaTeX, requires parsed paper — runs during deep read)

Supports two modes:
  - whitelist: only KEEP papers matching the configured authors / institutions
  - blacklist: EXCLUDE papers matching the configured authors / institutions

When the filter is in **whitelist** mode and BOTH author and institution lists
are configured, a paper passes as long as it matches EITHER list (OR logic).
This means the author pre-filter will *tentatively keep* papers whose authors
don't match, so they can later be checked against institutions in LaTeX.
"""

from __future__ import annotations

import re
from typing import Optional

import config
from paper_reader.latex_parser import ParsedPaper
from utils.logger import get_logger

logger = get_logger(__name__)


class PaperFilter:
    """Configurable paper filter with author, institution, and quality checks."""

    def __init__(self):
        self.enabled = config.FILTER_ENABLED
        self.mode = config.FILTER_MODE  # "whitelist" or "blacklist"
        self.authors = config.FILTER_AUTHORS
        self.institutions = config.FILTER_INSTITUTIONS
        self.quality_enabled = config.QUALITY_FILTER_ENABLED

        if self.enabled:
            logger.info(
                f"PaperFilter ON  mode={self.mode}  "
                f"authors={self.authors or '(none)'}  "
                f"institutions={self.institutions or '(none)'}  "
                f"quality={self.quality_enabled}"
            )

    # ──────────────────────────────────────────────────────────
    #  1. Author name filter  (metadata level, pre-LaTeX)
    # ──────────────────────────────────────────────────────────

    def check_authors(self, paper: dict) -> tuple[bool, str]:
        """
        Check if paper's author list matches the configured names.

        Returns
        -------
        (passed, reason)
            passed = True  → paper should be kept
            passed = False → paper should be rejected
        """
        if not self.enabled or not self.authors:
            return True, ""

        paper_authors = [a.lower().strip() for a in paper.get("authors", [])]

        matched = []
        for target in self.authors:
            target_lower = target.lower().strip()
            for pa in paper_authors:
                # Fuzzy substring match — handles "Yann LeCun" vs "Y. LeCun"
                if target_lower in pa or pa in target_lower:
                    matched.append(target)
                    break

        if self.mode == "whitelist":
            if matched:
                return True, f"Author match: {', '.join(matched)}"
            else:
                return False, "No matching authors (whitelist)"
        else:  # blacklist
            if matched:
                return False, f"Blacklisted author: {', '.join(matched)}"
            else:
                return True, ""

    # ──────────────────────────────────────────────────────────
    #  2. Institution / affiliation filter  (LaTeX level)
    # ──────────────────────────────────────────────────────────

    def check_institutions(self, latex_source: str) -> tuple[bool, str]:
        """
        Check if paper's affiliation text matches configured institutions.
        Requires raw LaTeX source.

        Returns
        -------
        (passed, reason)
        """
        if not self.enabled or not self.institutions:
            return True, ""

        affiliations = self._extract_affiliations(latex_source)

        if not affiliations:
            # Cannot determine affiliation — be lenient
            logger.debug("  No affiliation info found in LaTeX source.")
            if self.mode == "whitelist":
                return False, "No affiliation info found (whitelist, cannot verify)"
            else:
                return True, "No affiliation info found"

        aff_text = " ".join(affiliations).lower()

        matched = []
        for inst in self.institutions:
            if inst.lower() in aff_text:
                matched.append(inst)

        if self.mode == "whitelist":
            if matched:
                return True, f"Institution match: {', '.join(matched)}"
            else:
                return False, "No matching institution (whitelist)"
        else:  # blacklist
            if matched:
                return False, f"Blacklisted institution: {', '.join(matched)}"
            else:
                return True, ""

    @staticmethod
    def _extract_affiliations(latex_source: str) -> list[str]:
        """Extract affiliation / institution text from LaTeX source."""
        affiliations: list[str] = []

        # ── Common affiliation commands ──
        for pattern in [
            r"\\affiliation\s*\{([^}]+)\}",
            r"\\institution\s*\{([^}]+)\}",
            r"\\affil\s*\{([^}]+)\}",
            r"\\institute\s*\{([^}]+)\}",
            r"\\address\s*\{([^}]+)\}",
        ]:
            affiliations.extend(re.findall(pattern, latex_source, re.DOTALL))

        # ── \thanks{...} — often contains affiliation info ──
        thanks = re.findall(r"\\thanks\s*\{([^}]+)\}", latex_source)
        affiliations.extend(thanks)

        # ── Text between \author and \begin{abstract} / \maketitle ──
        # Captures inline affiliations like
        #   "Department of CS, MIT \\ ..."
        author_block = re.search(
            r"\\author\b.*?\n(.*?)(?=\\begin\{abstract\}|\\maketitle|\\date\b|\\begin\{document\})",
            latex_source,
            re.DOTALL,
        )
        if author_block:
            affiliations.append(author_block.group(1))

        return affiliations

    # ──────────────────────────────────────────────────────────
    #  3. Quality filter  (LaTeX level — structural heuristic)
    # ──────────────────────────────────────────────────────────

    def check_quality(
        self, parsed: ParsedPaper, latex_source: str
    ) -> tuple[bool, str]:
        """
        Heuristic quality assessment based on LaTeX structure.

        Scoring (6 points total, need ≥ 4 to pass):
          1. Has non-trivial abstract (> 50 chars)
          2. Has ≥ 3 sections
          3. Has an Introduction section
          4. Has method / experiment / evaluation section
          5. Has bibliography / references
          6. Main body content length > 10000 chars (~2+ pages)

        Returns
        -------
        (passed, reason)
        """
        if not self.quality_enabled:
            return True, ""

        issues: list[str] = []
        score = 0
        max_score = 6

        # 1. Abstract
        if parsed.abstract and len(parsed.abstract) > 50:
            score += 1
        else:
            issues.append("No abstract or too short")

        # 2. Section count
        if len(parsed.sections) >= 3:
            score += 1
        else:
            issues.append(f"Only {len(parsed.sections)} sections (need ≥ 3)")

        # 3. Introduction
        has_intro = any(
            "introduction" in s.title.lower() or "intro" in s.title.lower()
            for s in parsed.sections
        )
        if has_intro:
            score += 1
        else:
            issues.append("No Introduction section")

        # 4. Method / Experiment / Evaluation
        method_keywords = [
            "method", "approach", "experiment", "evaluation",
            "result", "model", "framework", "system", "architecture",
            "implementation", "training", "analysis",
        ]
        has_method = any(
            any(kw in s.title.lower() for kw in method_keywords)
            for s in parsed.sections
        )
        if has_method:
            score += 1
        else:
            issues.append("No method/experiment section")

        # 5. References / bibliography
        has_refs = bool(
            re.search(
                r"\\bibliography\{|\\begin\{thebibliography\}|\\printbibliography|\\bibitem",
                latex_source,
            )
        )
        if has_refs:
            score += 1
        else:
            issues.append("No bibliography/references")

        # 6. Content length
        total_content = " ".join(s.content for s in parsed.sections)
        if len(total_content) > 5000:
            score += 1
        else:
            issues.append(f"Content too short ({len(total_content)} chars)")

        # ── Verdict ──
        threshold = 4
        if score >= threshold:
            return True, f"Quality {score}/{max_score}"
        else:
            return (
                False,
                f"Quality {score}/{max_score} (need {threshold}): "
                + "; ".join(issues),
            )

    # ──────────────────────────────────────────────────────────
    #  Composite helpers for the pipeline
    # ──────────────────────────────────────────────────────────

    def pre_filter(self, papers: list[dict]) -> tuple[list[dict], list[tuple[dict, str]]]:
        """
        Metadata-level pre-filter (author names).

        In **whitelist** mode with institutions also configured, papers that
        fail the author check are kept *tentatively* (they still have a chance
        to pass the institution check later when LaTeX is available).

        Returns
        -------
        (kept, filtered)
            kept     — papers to continue processing
            filtered — list of (paper, reason) pairs for papers definitively rejected
        """
        if not self.enabled:
            return papers, []

        kept: list[dict] = []
        filtered: list[tuple[dict, str]] = []

        for p in papers:
            passed, reason = self.check_authors(p)

            if passed:
                p["_author_matched"] = True
                kept.append(p)
            elif self.mode == "whitelist" and self.institutions:
                # Tentatively keep — may pass institution check later
                p["_author_matched"] = False
                kept.append(p)
                logger.debug(f"  Tentative keep (pending institution): {p['title'][:60]}")
            else:
                # Definitively rejected
                filtered.append((p, reason))
                logger.info(f"  ✗ Filtered: {p['title'][:60]} — {reason}")

        return kept, filtered

    def post_filter(
        self,
        paper: dict,
        latex_source: str,
        parsed: ParsedPaper,
    ) -> tuple[bool, str]:
        """
        LaTeX-level post-filter (institution + quality).

        For whitelist mode, if the paper already passed the author check
        (``paper['_author_matched'] == True``), institution check is skipped
        (OR logic: author match alone is sufficient).

        Returns
        -------
        (passed, reason)
        """
        if not self.enabled:
            return True, ""

        reasons: list[str] = []

        # ── Institution check ──
        author_matched = paper.get("_author_matched", True)

        if self.institutions:
            inst_passed, inst_reason = self.check_institutions(latex_source)

            if self.mode == "whitelist":
                if author_matched:
                    # Author already matched → institution check is optional info
                    if inst_reason:
                        reasons.append(inst_reason)
                else:
                    # Author didn't match → institution MUST match
                    if not inst_passed:
                        return False, inst_reason
                    reasons.append(inst_reason)
            else:  # blacklist
                if not inst_passed:
                    return False, inst_reason
                if inst_reason:
                    reasons.append(inst_reason)

        # ── Quality check ──
        qual_passed, qual_reason = self.check_quality(parsed, latex_source)
        if not qual_passed:
            return False, qual_reason
        if qual_reason:
            reasons.append(qual_reason)

        return True, "; ".join(reasons)
