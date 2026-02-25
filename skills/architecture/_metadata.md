# Model Architecture

本分类涵盖与 **模型结构（Architecture）创新** 相关的论文，关注模型内部计算图与模块设计的改进，而非仅训练策略或数据工程。

包括但不限于：

- Transformer 主干改造（Pre-Norm/Post-Norm、残差路径、深宽比、层次结构）
- 注意力机制创新（MHA/GQA/MQA、稀疏/线性注意力、长上下文机制）
- 位置编码与序列建模改进（RoPE 变体、ALiBi、状态空间模型等）
- FFN/MoE/门控结构改造（激活函数、专家路由、容量因子、负载均衡）
- 记忆与状态模块（外部记忆、递归状态、缓存机制）
- 推理效率导向结构（KV Cache 友好设计、并行解码、低延迟结构）
- 多模态/跨模态架构耦合（视觉编码器-LLM 连接器、融合层设计）
- 面向可扩展性的系统级架构（流水并行友好、通信优化友好拓扑）

边界说明：
- 若论文核心是训练范式（如 RLHF/DPO/SFT）或数据配方，优先归入 `llm_training`。
- 若论文核心是检索流程或知识库交互，优先归入 `rag_and_retrieval`。
- 若论文核心是 Agent 工作流而非模型本体结构，优先归入 `agent_systems`。

**典型关键词**: architecture, transformer variant, attention mechanism, GQA, MQA,
RoPE, ALiBi, state space model, MoE, routing, residual design, normalization,
long-context architecture, efficient inference, decoder redesign
