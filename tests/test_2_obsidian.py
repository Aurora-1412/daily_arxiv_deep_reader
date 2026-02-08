#!/usr/bin/env python3
"""
测试 2: Obsidian 文件读写
=========================
验证能否在 Obsidian Vault 中创建目录、写入笔记、读取索引
"""

import sys
sys.path.insert(0, ".")

from pathlib import Path
from obsidian.manager import ObsidianManager
import config


def test_obsidian_rw():
    print("=" * 60)
    print("测试 2: Obsidian 文件读写")
    print("=" * 60)

    print(f"\n  Vault 路径: {config.OBSIDIAN_VAULT_PATH}")
    print(f"  笔记文件夹: {config.OBSIDIAN_NOTES_FOLDER}")

    manager = ObsidianManager()

    # [2.1] 检查 vault 路径是否存在
    print(f"\n[2.1] 检查 Obsidian Vault 路径 ...")
    assert manager.vault_path.exists(), (
        f"❌ Vault 路径不存在: {manager.vault_path}\n"
        f"   请确认 .env 中 OBSIDIAN_VAULT_PATH 设置正确"
    )
    print(f"  ✅ Vault 路径存在: {manager.vault_path}")

    # [2.2] 创建目录结构
    print(f"\n[2.2] 创建目录结构 ...")
    manager.ensure_directories()
    assert manager.notes_dir.exists(), f"❌ 笔记目录未创建: {manager.notes_dir}"
    assert manager.index_file.exists(), f"❌ 索引文件未创建: {manager.index_file}"
    print(f"  ✅ 笔记目录: {manager.notes_dir}")
    print(f"  ✅ 索引文件: {manager.index_file}")

    # [2.3] 写入一条测试笔记
    print(f"\n[2.3] 写入测试笔记 ...")
    test_content = """\
---
title: "Test Paper: Daily Arxiv System Check"
arxiv_id: "0000.00000"
authors: "Test Author"
categories: "cs.AI"
date_read: "2026-02-08"
skill_category: "general"
---

# Test Paper: Daily Arxiv System Check

这是一条测试笔记，用于验证 Obsidian 写入功能。

## 测试内容

- 写入 ✅
- Markdown 格式 ✅
- 中文支持 ✅
"""

    saved_path = manager.save_note(
        title="Test Paper: Daily Arxiv System Check",
        arxiv_id="0000.00000",
        category="general",
        content=test_content,
        date_str="2026-02-08",
    )

    assert saved_path.exists(), f"❌ 笔记文件未创建: {saved_path}"
    saved_text = saved_path.read_text(encoding="utf-8")
    assert "测试笔记" in saved_text, "❌ 笔记内容不正确"
    print(f"  ✅ 笔记已保存: {saved_path}")

    # [2.4] 验证索引文件被更新
    print(f"\n[2.4] 验证索引文件更新 ...")
    index_content = manager.index_file.read_text(encoding="utf-8")
    assert "Test Paper: Daily Arxiv System Check" in index_content, "❌ 索引未更新"
    print(f"  ✅ 索引已包含测试论文条目")

    # [2.5] 验证 get_existing_papers 能读取到刚写入的论文
    print(f"\n[2.5] 验证已有论文集合读取 ...")
    existing = manager.get_existing_papers()
    assert "test paper: daily arxiv system check" in existing, (
        f"❌ get_existing_papers 未返回测试论文\n  已有: {existing}"
    )
    print(f"  ✅ 已有论文集合包含测试论文 (共 {len(existing)} 篇)")

    # [2.6] 清理测试文件
    print(f"\n[2.6] 清理测试笔记文件 ...")
    saved_path.unlink()
    print(f"  ✅ 已删除: {saved_path}")
    # 注意：不删除索引中的条目，以便测试4（去重）可以用到

    print("\n" + "=" * 60)
    print("测试 2 通过 ✅")
    print("=" * 60)


if __name__ == "__main__":
    test_obsidian_rw()
