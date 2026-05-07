#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Transaction Analysis Agent - Anti-Money Laundering System

This agent analyzes user transaction behavior and detects anomalies:
- Transaction statistics (count, average, max amount)
- Suspicious transaction details
- Night trading ratio

Author: Maureen
Version: 1.0.0
Port: 4052
"""
from python_a2a import A2AServer, run_server, AgentCard, AgentSkill, TaskStatus, TaskState
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.graph import StateGraph, MessagesState, END
from langchain.chat_models import init_chat_model
from langgraph.prebuilt import ToolNode
import asyncio
from config import AML_logger,AMLConfig


class TradeAgentServer(A2AServer):
    def __init__(self):
        agent_card = AgentCard(
            name="TradeAgent",
            description="交易分析专家 - 分析用户交易行为，检测异常交易",
            url="http://127.0.0.1:4052",
            skills=[
                AgentSkill(name="query_user_transactions", description="查询用户交易统计（总笔数、平均金额、最大金额、可疑数、深夜占比）"),
                AgentSkill(name="get_transaction_details", description="获取用户可疑交易明细（金额、对手方、时间、状态）")
            ]
        )
        super().__init__(agent_card=agent_card)

        # 加载 MCP 工具
        client = MultiServerMCPClient({
            "trade_mcp": {"url": "http://127.0.0.1:4002/mcp", "transport": "http"}
        })
        self.tools = asyncio.run(client.get_tools())
        AML_logger.info(f"交易Agent 加载 {len(self.tools)} 个工具")

        # 构建 Graph
        self.graph = self._build_graph()

    def _build_graph(self):
        """构建 LangGraph ReAct 循环"""
        llm = init_chat_model(**AMLConfig.GPT41_MINI).bind_tools(self.tools)

        tool_node = ToolNode(self.tools)

        async def agent_node(state: MessagesState):
            AML_logger.info(f"[交易Agent] 收到 {len(state['messages'])} 条消息")
            response = await llm.ainvoke(state["messages"])
            has_tools = hasattr(response, "tool_calls") and bool(response.tool_calls)
            AML_logger.info(f"[交易Agent] 有无工具调用: {has_tools}")
            return {"messages": [response]}

        def should_continue(state: MessagesState):
            last_msg = state["messages"][-1]
            if hasattr(last_msg, "tool_calls") and last_msg.tool_calls:
                AML_logger.info("[交易Agent] 检测到工具调用，去执行")
                return "tools"
            else:
                AML_logger.info("[交易Agent] 无工具调用，结束")
                return "end"

        workflow = StateGraph(MessagesState)
        workflow.add_node("agent", agent_node)
        workflow.add_node("tools", tool_node)

        workflow.set_entry_point("agent")
        workflow.add_conditional_edges("agent", should_continue, {
            "tools": "tools",
            "end": END
        })
        workflow.add_edge("tools", "agent")

        return workflow.compile()

    def handle_task(self, task):
        query = task.message.get("content", {}).get("text", "")
        AML_logger.info(f"[交易Agent] 收到: {query}")

        # 运行 Graph
        result = asyncio.run(self.graph.ainvoke({"messages": [("user", query)]}))
        answer = result["messages"][-1].content

        task.artifacts = [{"parts": [{"type": "text", "text": answer}]}]
        task.status = TaskStatus(state=TaskState.COMPLETED)
        return task


if __name__ == "__main__":
    server = TradeAgentServer()
    AML_logger.info("交易分析 Agent 启动: http://127.0.0.1:4052")
    run_server(server, host="127.0.0.1", port=4052)