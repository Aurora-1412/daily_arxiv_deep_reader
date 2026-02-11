#!/usr/bin/env python3
"""
测试 1: ArXiv 论文抓取
======================
验证能否从 arXiv 获取最新论文（只取 1 篇）
"""

import sys
sys.path.insert(0, ".")

from arxiv_fetcher.fetcher import ArxivFetcher


def test_fetch_one_paper():
    print("=" * 60)
    print("测试 1: ArXiv 论文抓取")
    print("=" * 60)

    fetcher = ArxivFetcher()

    # 临时把 max_results 设为 10，只取少量论文
    fetcher.max_results = 10

    print("\n[1.1] 获取最新论文列表（RSS + API fallback）...")
    papers = fetcher.fetch_papers()

    if len(papers) == 0:
        # 可能是周末/节假日 arXiv 没更新，RSS 为空
        # 强制用 API fallback 再试一次
        print("  ⚠️  RSS 无结果（可能是周末），尝试 API fallback ...")
        papers = fetcher._fetch_via_api()

    assert len(papers) > 0, "❌ RSS 和 API 都未获取到论文！"

    paper = papers[0]
    print(f"\n✅ 成功获取 {len(papers)} 篇论文，展示第 1 篇：")
    print(f"  标题:     {paper['title']}")
    print(f"  ArXiv ID: {paper['arxiv_id']}")
    print(f"  作者:     {', '.join(paper['authors'][:3])} ...")
    print(f"  分类:     {', '.join(paper['categories'])}")
    print(f"  发布日期: {paper['published']}")
    print(f"  PDF URL:  {paper['pdf_url']}")
    print(f"  摘要前100字: {paper['abstract'][:100]}...")

    # 检查字段完整性
    required_keys = ["arxiv_id", "title", "abstract", "authors", "categories", "published", "pdf_url"]
    for key in required_keys:
        assert key in paper, f"❌ 论文字典缺少字段: {key}"
    print(f"\n✅ 论文数据字段完整: {required_keys}")

    # [1.2] 测试 LaTeX 源码获取
    print(f"\n[1.2] 尝试获取 LaTeX 源码: {paper['arxiv_id']} ...")
    latex_source = fetcher.fetch_latex_source(paper["arxiv_id"])

    if latex_source:
        has_doc = "\\begin{document}" in latex_source or "\\section" in latex_source
        print(f"  ✅ 获取到 LaTeX 源码: {len(latex_source)} 字符")
        print(f"  包含 LaTeX 文档结构: {has_doc}")
        with open("sample.tex", "w", encoding="utf-8") as f:
            f.write(latex_source)
        print("  已将 LaTeX 源码保存到 sample.tex")
    else:
        print("  ⚠️  未获取到 LaTeX 源码（部分论文没有提供源码，这是正常的）")

    print("\n" + "=" * 60)
    print("测试 1 通过 ✅")
    print("=" * 60)

    return paper  # 返回供后续测试使用


if __name__ == "__main__":
    test_fetch_one_paper()
