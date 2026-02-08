#!/usr/bin/env python3
"""
测试总入口 — 按顺序运行所有测试
================================

Usage:
    python tests/run_all.py           # 运行全部（含 API 调用的测试3）
    python tests/run_all.py --no-api  # 跳过需要 API 的测试
"""

import sys
import argparse

sys.path.insert(0, ".")


def main():
    parser = argparse.ArgumentParser(description="运行所有测试")
    parser.add_argument(
        "--no-api",
        action="store_true",
        help="跳过需要调用 LLM API 的测试（测试3）",
    )
    args = parser.parse_args()

    passed = 0
    failed = 0

    # ── 测试 1: ArXiv 抓取 ──
    try:
        from tests.test_1_arxiv_fetch import test_fetch_one_paper
        test_fetch_one_paper()
        passed += 1
    except Exception as e:
        print(f"\n❌ 测试 1 失败: {e}")
        failed += 1

    # ── 测试 2: Obsidian 读写 ──
    try:
        from tests.test_2_obsidian import test_obsidian_rw
        test_obsidian_rw()
        passed += 1
    except Exception as e:
        print(f"\n❌ 测试 2 失败: {e}")
        failed += 1

    # ── 测试 3: Agent E2E（需要 API）──
    if args.no_api:
        print("\n⏭️  跳过测试 3 (Agent E2E) — 使用了 --no-api")
    else:
        try:
            from tests.test_3_agent_e2e import test_e2e_one_paper
            test_e2e_one_paper()
            passed += 1
        except Exception as e:
            print(f"\n❌ 测试 3 失败: {e}")
            failed += 1

    # ── 测试 4: 去重机制 ──
    try:
        from tests.test_4_dedup import test_deduplication
        test_deduplication()
        passed += 1
    except Exception as e:
        print(f"\n❌ 测试 4 失败: {e}")
        failed += 1

    # ── 总结 ──
    total = passed + failed
    print("\n")
    print("=" * 60)
    print(f"测试结果: {passed}/{total} 通过", end="")
    if failed:
        print(f", {failed} 失败 ❌")
    else:
        print(" ✅ 全部通过!")
    print("=" * 60)

    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
