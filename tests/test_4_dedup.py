#!/usr/bin/env python3
"""
测试 4: 去重机制（DB + Obsidian 双重去重）
===========================================
验证：
  A. SQLite PaperDB 能正确标记/查询论文状态
  B. Obsidian 索引去重仍然生效
  C. 两层去重协同工作：DB 过滤已处理 + Obsidian 兜底
"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")

from paper_db import PaperDB
from obsidian.manager import ObsidianManager


# ── 构造假论文数据 ──

PAPER_A = {
    "arxiv_id": "9999.00001",
    "title": "Dedup Test Paper Alpha",
    "abstract": "This tests DB dedup.",
    "authors": ["Author A"],
    "categories": ["cs.AI"],
    "published": "2026-02-08",
    "pdf_url": "https://arxiv.org/pdf/9999.00001",
}

PAPER_B = {
    "arxiv_id": "9999.00002",
    "title": "Dedup Test Paper Beta",
    "abstract": "This tests Obsidian dedup.",
    "authors": ["Author B"],
    "categories": ["cs.LG"],
    "published": "2026-02-08",
    "pdf_url": "https://arxiv.org/pdf/9999.00002",
}

PAPER_C = {
    "arxiv_id": "9999.00003",
    "title": "A Brand New Paper Gamma",
    "abstract": "This should survive all dedup.",
    "authors": ["Author C"],
    "categories": ["cs.CL"],
    "published": "2026-02-08",
    "pdf_url": "https://arxiv.org/pdf/9999.00003",
}


def test_deduplication():
    print("=" * 60)
    print("测试 4: 去重机制（DB + Obsidian 双重去重）")
    print("=" * 60)

    # 使用临时目录下的 DB，不污染正式数据
    tmp_dir = Path(tempfile.mkdtemp(prefix="arxiv_test_"))
    db_path = tmp_dir / "test_papers.db"

    # ── 4.1 DB 基础功能 ──
    print("\n[4.1] PaperDB 基础操作 ...")
    db = PaperDB(db_path=db_path)

    # Insert
    assert db.upsert_paper(PAPER_A) is True, "❌ 首次插入应返回 True"
    assert db.upsert_paper(PAPER_A) is False, "❌ 重复插入应返回 False"
    print("  ✅ upsert: 新增返回 True，重复返回 False")

    # is_known
    assert db.is_known("9999.00001") is True, "❌ 已插入论文应 is_known=True"
    assert db.is_known("0000.00000") is False, "❌ 未插入论文应 is_known=False"
    print("  ✅ is_known 工作正常")

    # status
    assert db.is_processed("9999.00001") is False, "❌ 新插入论文应 is_processed=False"
    db.update_status("9999.00001", status="noted", category="agent_systems")
    assert db.is_processed("9999.00001") is True, "❌ 更新 noted 后应 is_processed=True"
    print("  ✅ status 更新和查询正常")

    # Stats
    stats = db.get_stats()
    assert stats["total"] == 1
    print(f"  ✅ stats: {stats}")

    # ── 4.2 DB 批量去重 ──
    print("\n[4.2] DB 批量去重 ...")
    db2 = PaperDB(db_path=db_path)  # re-open to verify persistence

    # Paper A 已在 DB 中，Paper B 和 C 不在
    batch = [PAPER_A, PAPER_B, PAPER_C]
    new_papers = db2.filter_new(batch)
    new_ids = {p["arxiv_id"] for p in new_papers}

    assert "9999.00001" not in new_ids, "❌ Paper A 应被过滤 (已在 DB)"
    assert "9999.00002" in new_ids, "❌ Paper B 应保留 (不在 DB)"
    assert "9999.00003" in new_ids, "❌ Paper C 应保留 (不在 DB)"
    print(f"  ✅ filter_new: 输入 {len(batch)} 篇 → 过滤后 {len(new_papers)} 篇")

    # Insert B and C, mark B as "noted"
    db2.upsert_batch([PAPER_B, PAPER_C])
    db2.update_status("9999.00002", status="noted", category="general")

    # Now is_processed should catch B
    batch2 = [PAPER_B, PAPER_C]
    remaining = [p for p in batch2 if not db2.is_processed(p["arxiv_id"])]
    assert len(remaining) == 1, f"❌ 应只剩 C，但剩了 {[p['arxiv_id'] for p in remaining]}"
    assert remaining[0]["arxiv_id"] == "9999.00003"
    print("  ✅ is_processed 过滤: noted 的论文被正确跳过")

    # ── 4.3 Obsidian 索引去重 ──
    print("\n[4.3] Obsidian 索引去重 ...")
    manager = ObsidianManager()
    manager.ensure_directories()

    # 向 Obsidian 索引手写一条
    test_title = "Dedup Test Paper Gamma Manual Entry"
    manager._append_to_index(test_title, "9999.99999", "general", "2026-02-08")

    existing = manager.get_existing_papers()
    assert test_title.lower() in existing, "❌ 手写条目应出现在索引中"

    # 模拟 pipeline 去重
    fake_papers = [
        {"arxiv_id": "9999.99999", "title": "Dedup Test Paper Gamma Manual Entry", "abstract": "dup"},
        {"arxiv_id": "8888.88888", "title": "Something Totally New", "abstract": "new"},
    ]
    filtered = [
        p for p in fake_papers
        if p["title"].strip().lower() not in existing
    ]
    assert len(filtered) == 1, f"❌ Obsidian 去重应只留 1 篇，实际 {len(filtered)}"
    assert filtered[0]["arxiv_id"] == "8888.88888"
    print("  ✅ Obsidian 索引去重正常")

    # ── 4.4 模拟完整双重去重流程 ──
    print("\n[4.4] 模拟完整双重去重流程 (DB → Obsidian) ...")

    all_papers = [
        PAPER_A,   # DB 中已 noted → 被 DB 过滤
        PAPER_B,   # DB 中已 noted → 被 DB 过滤
        PAPER_C,   # DB 中 fetched → 不被 DB 过滤
        {"arxiv_id": "9999.99999", "title": "Dedup Test Paper Gamma Manual Entry",
         "abstract": "In Obsidian but not DB", "authors": [], "categories": []},  # 只在 Obsidian 中
        {"arxiv_id": "7777.77777", "title": "Completely New Paper",
         "abstract": "Nowhere", "authors": [], "categories": []},  # 全新
    ]

    # Step 1: DB dedup (filter processed)
    after_db = [p for p in all_papers if not db2.is_processed(p["arxiv_id"])]
    print(f"  DB 过滤: {len(all_papers)} → {len(after_db)}")

    # Step 2: Obsidian dedup
    obs_existing = manager.get_existing_papers()
    after_obs = [p for p in after_db if p["title"].strip().lower() not in obs_existing]
    print(f"  Obsidian 过滤: {len(after_db)} → {len(after_obs)}")

    surviving_ids = {p["arxiv_id"] for p in after_obs}
    assert "9999.00001" not in surviving_ids, "❌ A (DB noted) 应被过滤"
    assert "9999.00002" not in surviving_ids, "❌ B (DB noted) 应被过滤"
    assert "9999.00003" in surviving_ids, "❌ C (DB fetched only) 应保留"
    assert "9999.99999" not in surviving_ids, "❌ Manual (Obsidian) 应被过滤"
    assert "7777.77777" in surviving_ids, "❌ New paper 应保留"
    print(f"  ✅ 双重去重正确: {len(after_obs)} 篇论文存活 → {surviving_ids}")

    # ── 4.5 清理 ──
    print("\n[4.5] 清理测试数据 ...")
    db.close()
    db2.close()
    import shutil
    shutil.rmtree(tmp_dir)
    _cleanup_index(manager, "Dedup Test Paper Gamma Manual Entry")
    _cleanup_index(manager, "Test Paper: Daily Arxiv System Check")
    print("  ✅ 清理完成")

    print("\n" + "=" * 60)
    print("测试 4 通过 ✅")
    print("=" * 60)


def _cleanup_index(manager: ObsidianManager, title_to_remove: str):
    """从索引文件中移除指定标题的条目。"""
    if not manager.index_file.exists():
        return
    lines = manager.index_file.read_text(encoding="utf-8").splitlines()
    cleaned = [line for line in lines if title_to_remove not in line]
    manager.index_file.write_text("\n".join(cleaned) + "\n", encoding="utf-8")


if __name__ == "__main__":
    test_deduplication()
