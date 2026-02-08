#!/usr/bin/env python3
"""
Test 5 — Paper Filter (author / institution / quality)
========================================================

Tests run locally with mock data, no API calls needed.

Usage:
    python tests/test_5_filter.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import config
from paper_filter import PaperFilter
from paper_reader.latex_parser import ParsedPaper, Section, parse_latex

# ── Fixtures ──────────────────────────────────────────────────

PAPER_OPENAI = {
    "arxiv_id": "2401.00001",
    "title": "GPT-5: Scaling Language Models",
    "abstract": "We present GPT-5 ...",
    "authors": ["Sam Altman", "Ilya Sutskever", "Greg Brockman"],
    "categories": ["cs.CL"],
    "published": "2026-02-07",
    "pdf_url": "https://arxiv.org/pdf/2401.00001",
}

PAPER_DEEPMIND = {
    "arxiv_id": "2401.00002",
    "title": "Gemini Ultra 2.0",
    "abstract": "We introduce ...",
    "authors": ["Jeff Dean", "Demis Hassabis"],
    "categories": ["cs.AI"],
    "published": "2026-02-07",
    "pdf_url": "https://arxiv.org/pdf/2401.00002",
}

PAPER_UNKNOWN = {
    "arxiv_id": "2401.00003",
    "title": "A Note on Something",
    "abstract": "Short note.",
    "authors": ["John Doe", "Jane Smith"],
    "categories": ["cs.LG"],
    "published": "2026-02-07",
    "pdf_url": "https://arxiv.org/pdf/2401.00003",
}

# A good-quality LaTeX source (mimics a real paper)
GOOD_LATEX = r"""
\documentclass{article}
\title{GPT-5: Scaling Language Models}
\author{Sam Altman \and Ilya Sutskever}
\affiliation{OpenAI, San Francisco, CA}

\begin{document}
\maketitle

\begin{abstract}
We present GPT-5, a large language model that achieves state-of-the-art
performance across a wide range of benchmarks. Our model uses a novel
architecture that significantly improves efficiency and capability.
\end{abstract}

\section{Introduction}
Large language models have transformed the field of natural language processing.
In this paper, we introduce GPT-5, which builds upon the success of GPT-4
with several key innovations. We demonstrate that scaling model size continues
to yield significant improvements in downstream task performance.
This section provides a comprehensive overview of our contributions.

\section{Related Work}
Previous work on large language models includes GPT-4, PaLM, and Gemini.
These models have shown remarkable capabilities across diverse tasks.
Our work extends these approaches with novel training techniques.

\section{Method}
We propose a new architecture that combines sparse attention mechanisms
with mixture-of-experts routing. The model is trained on a diverse dataset
of 15 trillion tokens. We use a novel curriculum learning strategy that
gradually increases task difficulty during training. The training process
took approximately 6 months on a cluster of 10,000 TPUs.

\section{Experiments}
We evaluate GPT-5 on a comprehensive suite of benchmarks including MMLU,
HumanEval, MATH, and BigBench. Our model achieves state-of-the-art results
on all benchmarks, with particularly strong performance on reasoning tasks.
We also conduct extensive ablation studies to understand the contribution
of each architectural component.

\section{Results}
The results demonstrate that GPT-5 significantly outperforms all previous
models. On MMLU, we achieve 95.2\% accuracy, a 5-point improvement over
the previous state-of-the-art. On HumanEval, we achieve 92\% pass@1,
representing a major advance in code generation capabilities.

\section{Conclusion}
We have presented GPT-5, a large language model that pushes the boundaries
of what is possible with neural language understanding and generation.

\bibliography{refs}

\end{document}
"""

# A low-quality "paper" (just a short note)
BAD_LATEX = r"""
\documentclass{article}
\title{A Quick Note}
\author{John Doe}

\begin{document}
\maketitle

\begin{abstract}
Short note.
\end{abstract}

\section{Note}
This is just a brief comment on something.

\end{document}
"""

# LaTeX with DeepMind affiliation
DEEPMIND_LATEX = r"""
\documentclass{article}
\title{Gemini Ultra 2.0}
\author{Jeff Dean \and Demis Hassabis}
\institute{Google DeepMind, London, UK}

\begin{document}
\maketitle

\begin{abstract}
We introduce Gemini Ultra 2.0, a multimodal model that excels at reasoning
across text, images, and code. The model achieves remarkable performance
on both standard benchmarks and novel evaluation protocols we design.
\end{abstract}

\section{Introduction}
Multimodal AI systems that can process and reason across different types
of data represent a key frontier in artificial intelligence research.
In this work, we present Gemini Ultra 2.0, building on our earlier work.

\section{Architecture}
Our model uses a unified transformer backbone with modality-specific encoders.
The architecture supports efficient cross-modal attention mechanisms
that enable the model to seamlessly integrate information from different
sources. We introduce novel routing mechanisms for efficient computation.

\section{Experiments}
We evaluate on MMLU, VQA, HumanEval, and our custom benchmark suite.
Results show consistent improvements across all evaluation dimensions.
Extensive ablation studies confirm the contribution of each component.

\section{Results}
Gemini Ultra 2.0 achieves new state-of-the-art results on 15 out of 20
benchmarks we evaluate on. The improvements are particularly notable on
tasks requiring cross-modal reasoning and long-context understanding.

\section{Conclusion}
We have presented a powerful multimodal model.

\bibliography{refs}

\end{document}
"""


# ── Test helpers ──────────────────────────────────────────────

def _override_config(**kwargs):
    """Temporarily override config values."""
    originals = {}
    for k, v in kwargs.items():
        originals[k] = getattr(config, k)
        setattr(config, k, v)
    return originals


def _restore_config(originals):
    for k, v in originals.items():
        setattr(config, k, v)


# ── Tests ─────────────────────────────────────────────────────

def test_5_1_author_whitelist():
    """5.1 — Author whitelist keeps matching, rejects non-matching."""
    print("\n--- Test 5.1: Author Whitelist ---")
    orig = _override_config(
        FILTER_ENABLED=True,
        FILTER_MODE="whitelist",
        FILTER_AUTHORS=["Ilya Sutskever", "Jeff Dean"],
        FILTER_INSTITUTIONS=[],
        QUALITY_FILTER_ENABLED=False,
    )
    try:
        f = PaperFilter()

        # Ilya Sutskever is an author → should pass
        passed, reason = f.check_authors(PAPER_OPENAI)
        assert passed, f"Should pass: {reason}"
        print(f"  ✓ OpenAI paper PASSED: {reason}")

        # Jeff Dean is an author → should pass
        passed, reason = f.check_authors(PAPER_DEEPMIND)
        assert passed, f"Should pass: {reason}"
        print(f"  ✓ DeepMind paper PASSED: {reason}")

        # No matching author → should fail
        passed, reason = f.check_authors(PAPER_UNKNOWN)
        assert not passed, f"Should fail: {reason}"
        print(f"  ✓ Unknown paper REJECTED: {reason}")

        print("  ✅ Test 5.1 passed")
    finally:
        _restore_config(orig)


def test_5_2_author_blacklist():
    """5.2 — Author blacklist rejects matching, keeps non-matching."""
    print("\n--- Test 5.2: Author Blacklist ---")
    orig = _override_config(
        FILTER_ENABLED=True,
        FILTER_MODE="blacklist",
        FILTER_AUTHORS=["Sam Altman"],
        FILTER_INSTITUTIONS=[],
        QUALITY_FILTER_ENABLED=False,
    )
    try:
        f = PaperFilter()

        # Sam Altman is blacklisted → should fail
        passed, reason = f.check_authors(PAPER_OPENAI)
        assert not passed, f"Should fail: {reason}"
        print(f"  ✓ OpenAI paper REJECTED: {reason}")

        # Not blacklisted → should pass
        passed, reason = f.check_authors(PAPER_DEEPMIND)
        assert passed, "Should pass"
        print(f"  ✓ DeepMind paper PASSED")

        print("  ✅ Test 5.2 passed")
    finally:
        _restore_config(orig)


def test_5_3_institution_whitelist():
    """5.3 — Institution whitelist from LaTeX."""
    print("\n--- Test 5.3: Institution Whitelist ---")
    orig = _override_config(
        FILTER_ENABLED=True,
        FILTER_MODE="whitelist",
        FILTER_AUTHORS=[],
        FILTER_INSTITUTIONS=["OpenAI", "Google DeepMind"],
        QUALITY_FILTER_ENABLED=False,
    )
    try:
        f = PaperFilter()

        # OpenAI affiliation → should pass
        passed, reason = f.check_institutions(GOOD_LATEX)
        assert passed, f"Should pass: {reason}"
        print(f"  ✓ OpenAI LaTeX PASSED: {reason}")

        # Google DeepMind → should pass
        passed, reason = f.check_institutions(DEEPMIND_LATEX)
        assert passed, f"Should pass: {reason}"
        print(f"  ✓ DeepMind LaTeX PASSED: {reason}")

        # No matching institution
        passed, reason = f.check_institutions(BAD_LATEX)
        assert not passed, f"Should fail: {reason}"
        print(f"  ✓ Unknown LaTeX REJECTED: {reason}")

        print("  ✅ Test 5.3 passed")
    finally:
        _restore_config(orig)


def test_5_4_quality_filter():
    """5.4 — Quality filter: good vs low-quality paper."""
    print("\n--- Test 5.4: Quality Filter ---")
    orig = _override_config(
        FILTER_ENABLED=True,
        FILTER_MODE="whitelist",
        FILTER_AUTHORS=[],
        FILTER_INSTITUTIONS=[],
        QUALITY_FILTER_ENABLED=True,
    )
    try:
        f = PaperFilter()

        # Good paper
        parsed_good = parse_latex(GOOD_LATEX)
        passed, reason = f.check_quality(parsed_good, GOOD_LATEX)
        assert passed, f"Good paper should pass quality: {reason}"
        print(f"  ✓ Good paper PASSED: {reason}")
        print(f"    sections: {len(parsed_good.sections)}, "
              f"abstract: {len(parsed_good.abstract)} chars")

        # Bad paper (short note)
        parsed_bad = parse_latex(BAD_LATEX)
        passed, reason = f.check_quality(parsed_bad, BAD_LATEX)
        assert not passed, f"Bad paper should fail quality: {reason}"
        print(f"  ✓ Bad paper REJECTED: {reason}")
        print(f"    sections: {len(parsed_bad.sections)}, "
              f"abstract: {len(parsed_bad.abstract)} chars")

        print("  ✅ Test 5.4 passed")
    finally:
        _restore_config(orig)


def test_5_5_pre_filter_with_institution_fallback():
    """5.5 — Whitelist with both authors and institutions: OR logic."""
    print("\n--- Test 5.5: Pre-filter OR Logic (author + institution) ---")
    orig = _override_config(
        FILTER_ENABLED=True,
        FILTER_MODE="whitelist",
        FILTER_AUTHORS=["Ilya Sutskever"],  # Only matches PAPER_OPENAI
        FILTER_INSTITUTIONS=["Google DeepMind"],  # Would match PAPER_DEEPMIND
        QUALITY_FILTER_ENABLED=False,
    )
    try:
        f = PaperFilter()

        papers = [PAPER_OPENAI.copy(), PAPER_DEEPMIND.copy(), PAPER_UNKNOWN.copy()]
        kept, filtered = f.pre_filter(papers)

        # PAPER_OPENAI → author match → kept
        # PAPER_DEEPMIND → no author match but institutions configured → tentatively kept
        # PAPER_UNKNOWN → no author match but institutions configured → tentatively kept
        assert len(kept) == 3, (
            f"All 3 should be kept tentatively, got {len(kept)} "
            f"(institutions are checked later at LaTeX level)"
        )
        assert len(filtered) == 0
        print(f"  ✓ Pre-filter: {len(kept)} kept, {len(filtered)} filtered")

        # Check _author_matched flags
        assert kept[0].get("_author_matched") is True, "OpenAI should be author-matched"
        assert kept[1].get("_author_matched") is False, "DeepMind should NOT be author-matched"
        assert kept[2].get("_author_matched") is False, "Unknown should NOT be author-matched"
        print("  ✓ _author_matched flags correct")

        # Now simulate post-filter for the tentatively-kept DeepMind paper
        parsed_dm = parse_latex(DEEPMIND_LATEX)
        passed, reason = f.post_filter(kept[1], DEEPMIND_LATEX, parsed_dm)
        assert passed, f"DeepMind should pass post-filter (institution): {reason}"
        print(f"  ✓ DeepMind post-filter PASSED: {reason}")

        # Post-filter for unknown paper (no institution match in LaTeX)
        parsed_bad = parse_latex(BAD_LATEX)
        passed, reason = f.post_filter(kept[2], BAD_LATEX, parsed_bad)
        assert not passed, f"Unknown should fail post-filter: {reason}"
        print(f"  ✓ Unknown post-filter REJECTED: {reason}")

        print("  ✅ Test 5.5 passed")
    finally:
        _restore_config(orig)


def test_5_6_filter_disabled():
    """5.6 — Filter disabled: everything passes."""
    print("\n--- Test 5.6: Filter Disabled ---")
    orig = _override_config(
        FILTER_ENABLED=False,
        FILTER_AUTHORS=["Ilya Sutskever"],
        FILTER_INSTITUTIONS=["OpenAI"],
        QUALITY_FILTER_ENABLED=True,
    )
    try:
        f = PaperFilter()

        # Even though authors/institutions are configured, filter is OFF
        passed, _ = f.check_authors(PAPER_UNKNOWN)
        assert passed, "Should pass when filter disabled"

        passed, _ = f.check_institutions(BAD_LATEX)
        assert passed, "Should pass when filter disabled"

        parsed = parse_latex(BAD_LATEX)
        passed, _ = f.check_quality(parsed, BAD_LATEX)
        assert passed, "Should pass when quality filter disabled (via FILTER_ENABLED=False)"

        papers = [PAPER_OPENAI.copy(), PAPER_UNKNOWN.copy()]
        kept, filtered = f.pre_filter(papers)
        assert len(kept) == 2 and len(filtered) == 0

        print("  ✓ All checks pass when filter is disabled")
        print("  ✅ Test 5.6 passed")
    finally:
        _restore_config(orig)


# ── Main ──────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 50)
    print("Test 5: Paper Filter")
    print("=" * 50)

    tests = [
        test_5_1_author_whitelist,
        test_5_2_author_blacklist,
        test_5_3_institution_whitelist,
        test_5_4_quality_filter,
        test_5_5_pre_filter_with_institution_fallback,
        test_5_6_filter_disabled,
    ]

    passed = 0
    failed = 0
    for t in tests:
        try:
            t()
            passed += 1
        except Exception as e:
            print(f"  ❌ FAILED: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print("\n" + "=" * 50)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 50)
    sys.exit(0 if failed == 0 else 1)
