#!/usr/bin/env python3
"""
测试：单篇论文处理
==================
验证 --arxiv-id 参数能否正确处理单篇论文
"""

import sys
sys.path.insert(0, ".")

from arxiv_fetcher.fetcher import ArxivFetcher


def test_fetch_single_paper():
    """测试获取单篇论文信息"""
    print("=" * 60)
    print("测试：获取单篇论文")
    print("=" * 60)
    
    fetcher = ArxivFetcher()
    
    # 测试用例
    test_cases = [
        "2401.12345",  # arxiv_id
        "https://arxiv.org/abs/2401.12345",  # abs URL
        "https://arxiv.org/pdf/2401.12345.pdf",  # pdf URL
    ]
    
    for test_input in test_cases:
        print(f"\n测试输入: {test_input}")
        paper = fetcher.fetch_single_paper(test_input)
        
        if paper:
            print(f"✅ 成功获取论文")
            print(f"  ID: {paper['arxiv_id']}")
            print(f"  标题: {paper['title'][:60]}...")
            print(f"  作者: {', '.join(paper.get('authors', [])[:3])}...")
            print(f"  分类: {', '.join(paper.get('categories', []))}")
        else:
            print(f"❌ 获取失败")
        
        # 只测试第一个，避免重复请求
        break
    
    print("\n" + "=" * 60)
    print("提示：要完整测试单篇论文处理流程，请运行：")
    print("  python main.py --arxiv-id 2401.12345")
    print("=" * 60)


if __name__ == "__main__":
    test_fetch_single_paper()
