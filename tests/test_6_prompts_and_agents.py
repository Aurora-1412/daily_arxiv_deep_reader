#!/usr/bin/env python3
"""
测试：Prompts 加载 + Agent 初始化
===================================
验证：
1. 所有 prompt 文件能正确加载
2. 各 agent 能正确初始化
3. LangChain 1.x API 调用格式是否正确
"""

import sys
sys.path.insert(0, ".")

from pathlib import Path
import config


def test_prompts_loading():
    """测试 prompts 文件加载"""
    print("=" * 60)
    print("测试 1: Prompts 文件加载")
    print("=" * 60)
    
    prompts_dir = config.PROJECT_ROOT / "prompts"
    required_prompts = [
        "reader_system.md",
        "reader_first_pass_user.md",
        "reader_second_pass_user.md",
        "reader_appendix_pass_user.md",
        "classifier_system.md",
        "summary_system.md",
    ]
    
    assert prompts_dir.exists(), f"❌ prompts 目录不存在: {prompts_dir}"
    print(f"✅ prompts 目录存在: {prompts_dir}")
    
    for prompt_file in required_prompts:
        path = prompts_dir / prompt_file
        assert path.exists(), f"❌ 缺少 prompt 文件: {prompt_file}"
        content = path.read_text(encoding="utf-8")
        assert len(content) > 0, f"❌ prompt 文件为空: {prompt_file}"
        print(f"✅ {prompt_file:40s} ({len(content)} chars)")
    
    print("\n✅ 所有 prompt 文件加载成功\n")


def test_reader_agent_init():
    """测试 ReaderAgent 初始化"""
    print("=" * 60)
    print("测试 2: ReaderAgent 初始化")
    print("=" * 60)
    
    from skills.loader import load_all_skills
    from agents.reader_agent import ReaderAgent
    
    skills = load_all_skills()
    assert len(skills) > 0, "❌ 未加载到任何 skill"
    print(f"✅ 加载 {len(skills)} 个 skill")
    
    # 找一个非 general 的 skill 来初始化 ReaderAgent
    for skill_name, skill_config in skills.items():
        if skill_name != "general":
            try:
                agent = ReaderAgent(skill_name, skill_config)
                assert agent.chain is not None, "❌ agent.chain 为 None"
                print(f"✅ ReaderAgent('{skill_name}') 初始化成功")
                break
            except Exception as e:
                print(f"❌ ReaderAgent('{skill_name}') 初始化失败: {e}")
                raise
    
    print()


def test_classifier_agent_init():
    """测试 ClassifierAgent 初始化"""
    print("=" * 60)
    print("测试 3: ClassifierAgent 初始化")
    print("=" * 60)
    
    from skills.loader import load_all_skills
    from agents.classifier_agent import ClassifierAgent
    
    skills = load_all_skills()
    assert len(skills) > 0, "❌ 未加载到任何 skill"
    
    try:
        classifier = ClassifierAgent(skills)
        assert classifier.chain is not None, "❌ classifier.chain 为 None"
        print(f"✅ ClassifierAgent 初始化成功")
    except Exception as e:
        print(f"❌ ClassifierAgent 初始化失败: {e}")
        raise
    
    print()


def test_summary_agent_init():
    """测试 SummaryAgent 初始化"""
    print("=" * 60)
    print("测试 4: SummaryAgent 初始化")
    print("=" * 60)
    
    from skills.loader import load_all_skills
    from agents.summary_agent import SummaryAgent
    
    skills = load_all_skills()
    general_config = skills.get("general", {"reading_prompt": ""})
    
    try:
        agent = SummaryAgent(general_config)
        assert agent.chain is not None, "❌ agent.chain 为 None"
        print(f"✅ SummaryAgent 初始化成功")
    except Exception as e:
        print(f"❌ SummaryAgent 初始化失败: {e}")
        raise
    
    print()


def test_langchain_api():
    """测试 LangChain 1.x API 格式"""
    print("=" * 60)
    print("测试 5: LangChain API 格式验证")
    print("=" * 60)
    
    from agents.base_agent import get_llm
    from langchain_core.messages import HumanMessage
    
    try:
        llm = get_llm(temperature=0.1, max_tokens=100)
        print(f"✅ LLM 初始化成功: {type(llm).__name__}")
        
        # 验证消息格式（标准 BaseMessage）
        msg = HumanMessage(content="test")
        print(f"✅ HumanMessage 创建成功: {type(msg).__name__}")
        
        # 测试简单的 invoke 调用
        result = llm.invoke([msg])
        assert hasattr(result, "content"), "❌ 返回值没有 content 属性"
        print(f"✅ LLM.invoke() 返回正确格式: {type(result).__name__}")
        
    except Exception as e:
        print(f"❌ LangChain API 测试失败: {e}")
        raise
    
    print()


if __name__ == "__main__":
    try:
        test_prompts_loading()
        test_reader_agent_init()
        test_classifier_agent_init()
        test_summary_agent_init()
        test_langchain_api()
        
        print("=" * 60)
        print("✅ 所有测试通过！")
        print("=" * 60)
    except Exception as e:
        print("\n" + "=" * 60)
        print(f"❌ 测试失败: {e}")
        print("=" * 60)
        sys.exit(1)
