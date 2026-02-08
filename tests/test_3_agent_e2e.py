#!/usr/bin/env python3
"""
测试 3: Agent 端到端 — 抓取、分类、深度阅读、归档
==================================================
使用 DeepSeek API 对一篇真实论文执行完整流程：
  分类 → (深度阅读 或 摘要总结) → 写入 Obsidian

⚠️ 此测试会调用 LLM API，产生少量费用。
"""

import sys

sys.path.insert(0, ".")

from datetime import date

from arxiv_fetcher.fetcher import ArxivFetcher
from skills.loader import load_all_skills
from agents.classifier_agent import ClassifierAgent
from agents.reader_agent import ReaderAgent
from agents.summary_agent import SummaryAgent
from paper_reader.latex_parser import parse_latex
from obsidian.manager import ObsidianManager
from utils.helpers import truncate_text
import config


def test_e2e_one_paper():
    print("=" * 60)
    print("测试 3: Agent 端到端 (分类 + 阅读 + 归档)")
    print("=" * 60)
    print(f"  LLM Model:  {config.LLM_MODEL}")
    print(f"  LLM Base:   {config.LLM_BASE_URL}")
    print(f"  API Key:    {config.LLM_API_KEY[:8]}...{config.LLM_API_KEY[-4:]}")
    assert config.LLM_API_KEY and config.LLM_API_KEY != "sk-your-deepseek-api-key-here", (
        "❌ 请先在 .env 中填写有效的 LLM_API_KEY"
    )

    today_str = date.today().isoformat()

    # ── 3.1 加载 Skills ──
    print("\n[3.1] 加载 Skills ...")
    skills = load_all_skills()
    assert len(skills) > 0, "❌ 未加载到任何 skill"
    print(f"  ✅ 加载 {len(skills)} 个 skill: {list(skills.keys())}")

    # ── 3.2 获取一篇论文 ──
    print("\n[3.2] 获取一篇 arXiv 论文 ...")
    fetcher = ArxivFetcher()
    fetcher.max_results = 5
    papers = fetcher.fetch_papers()
    assert len(papers) > 0, "❌ 未获取到论文"
    paper = papers[0]
    paper["date_read"] = today_str
    print(f"  ✅ 选取: {paper['title'][:70]}...")

    # ── 3.3 分类 ──
    print("\n[3.3] 使用 ClassifierAgent 分类 ...")
    classifier = ClassifierAgent(skills)
    category = classifier.classify(paper["title"], paper["abstract"])
    paper["skill_category"] = category
    print(f"  ✅ 分类结果: {category}")

    # ── 3.4 生成阅读笔记 ──
    notes = ""
    if category != "general":
        print(f"\n[3.4a] 深度阅读模式 (category={category}) ...")
        # 尝试获取 LaTeX 源码
        latex_source = fetcher.fetch_latex_source(paper["arxiv_id"])

        if latex_source:
            parsed = parse_latex(latex_source)
            print(f"  LaTeX 解析: {len(parsed.sections)} 节, 附录 {len(parsed.appendix_sections)} 节")
            reader = ReaderAgent(category, skills[category])
            notes = reader.read_paper(paper, parsed)
            print(f"  ✅ 深度阅读完成: {len(notes)} 字符")
        else:
            print("  ⚠️  无法获取 LaTeX 源码，降级为摘要总结")
            category = "general"
            paper["skill_category"] = "general"

    if category == "general" or not notes:
        print(f"\n[3.4b] 摘要总结模式 ...")
        summary_agent = SummaryAgent(
            skills.get("general", {"reading_prompt": ""})
        )
        notes = summary_agent.summarize(paper)
        print(f"  ✅ 摘要总结完成: {len(notes)} 字符")

    # 打印笔记预览
    print(f"\n[3.5] 笔记预览 (前500字):")
    print("-" * 40)
    print(notes[:500])
    print("-" * 40)

    # 验证笔记结构
    assert "---" in notes, "❌ 笔记缺少 YAML front-matter"
    assert paper["title"] in notes, "❌ 笔记缺少论文标题"
    assert paper["arxiv_id"] in notes, "❌ 笔记缺少 arxiv_id"

    # ── 3.6 归档到 Obsidian ──
    print(f"\n[3.6] 归档到 Obsidian (category={category}) ...")
    manager = ObsidianManager()
    manager.ensure_directories()
    saved_path = manager.save_note(
        title=paper["title"],
        arxiv_id=paper["arxiv_id"],
        category=category,
        content=notes,
        date_str=today_str,
    )
    assert saved_path.exists(), f"❌ 笔记文件未创建: {saved_path}"
    print(f"  ✅ 笔记已归档: {saved_path}")

    # 验证索引更新
    existing = manager.get_existing_papers()
    assert paper["title"].strip().lower() in existing, "❌ 论文未写入索引"
    print(f"  ✅ 论文索引已更新 (索引中共 {len(existing)} 篇)")

    print("\n" + "=" * 60)
    print("测试 3 通过 ✅")
    print("=" * 60)

    return paper  # 返回供测试4使用


if __name__ == "__main__":
    test_e2e_one_paper()
