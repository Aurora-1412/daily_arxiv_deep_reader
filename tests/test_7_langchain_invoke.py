#!/usr/bin/env python3
"""
测试：Agent invoke 调用格式（LangChain 1.x）
=============================================
验证新的 API 格式：
- 输入: {"messages": [{"role": "user", "content": "..."}]}
- 输出: {"messages": [...], ...} 
- 提取: result["messages"][-1].content
"""

import sys
sys.path.insert(0, ".")

import config


def test_invoke_format():
    """测试 invoke 调用的消息格式"""
    print("=" * 60)
    print("测试：Agent invoke 格式")
    print("=" * 60)
    
    from agents.base_agent import get_llm
    from langchain_core.messages import HumanMessage, AIMessage
    
    if not config.LLM_API_KEY or config.LLM_API_KEY == "sk-your-deepseek-api-key-here":
        print("⚠️  跳过此测试（未配置 LLM_API_KEY）\n")
        return
    
    try:
        llm = get_llm(temperature=0.1, max_tokens=50)
        print(f"✅ LLM 初始化成功")
        
        # 测试直接 invoke（不通过 agent）
        print("\n[直接 LLM invoke]")
        msg = HumanMessage(content="Say 'hello' in Chinese.")
        result = llm.invoke([msg])
        print(f"  输入: HumanMessage")
        print(f"  输出类型: {type(result).__name__}")
        print(f"  输出内容: {result.content[:50]}...")
        assert hasattr(result, "content"), "❌ 返回值格式错误"
        print(f"  ✅ 直接 invoke 格式正确")
        
        # 测试通过 agent 的 invoke（会使用 state dict 格式）
        from agents.base_agent import create_agent
        print("\n[通过 agent invoke（state dict 格式）]")
        
        agent = create_agent(
            system_prompt="你是一个简洁的助手，用中文回答。",
            max_tokens=50,
            temperature=0.1
        )
        print(f"  Agent 类型: {type(agent).__name__}")
        
        # 新的格式：messages 是 dict list
        input_state = {
            "messages": [{"role": "user", "content": "Say 'hello' in Chinese."}]
        }
        print(f"  输入格式: {input_state}")
        
        result = agent.invoke(input_state)
        print(f"  返回类型: {type(result).__name__}")
        print(f"  返回 keys: {list(result.keys())}")
        
        if "messages" in result:
            print(f"  messages 数量: {len(result['messages'])}")
            last_msg = result["messages"][-1]
            print(f"  最后消息类型: {type(last_msg).__name__}")
            if hasattr(last_msg, "content"):
                print(f"  最后消息内容: {last_msg.content[:50]}...")
                print(f"  ✅ agent invoke 格式正确")
            else:
                print(f"  ❌ 最后消息没有 content 属性")
                raise ValueError("消息格式错误")
        else:
            print(f"❌ 返回值中没有 'messages' key")
            raise ValueError("返回格式错误")
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        raise
    
    print()


def test_agent_system_prompt_format():
    """测试 agent 系统提示包含变量替换"""
    print("=" * 60)
    print("测试：Agent 系统提示变量替换")
    print("=" * 60)
    
    from skills.loader import load_all_skills
    from agents.reader_agent import ReaderAgent
    
    skills = load_all_skills()
    
    for skill_name, skill_config in skills.items():
        if skill_name != "general":
            try:
                # ReaderAgent 的系统提示应该包含 {reading_prompt}
                agent = ReaderAgent(skill_name, skill_config)
                
                # 检查 chain 是否创建成功
                assert agent.chain is not None, f"❌ {skill_name} agent.chain 为 None"
                print(f"✅ ReaderAgent('{skill_name}') 系统提示替换成功")
                break
            except Exception as e:
                print(f"❌ ReaderAgent('{skill_name}') 初始化失败: {e}")
                raise
    
    print()


if __name__ == "__main__":
    try:
        test_invoke_format()
        test_agent_system_prompt_format()
        
        print("=" * 60)
        print("✅ 所有 invoke 格式测试通过！")
        print("=" * 60)
    except Exception as e:
        print("\n" + "=" * 60)
        print(f"❌ 测试失败")
        print("=" * 60)
        sys.exit(1)
