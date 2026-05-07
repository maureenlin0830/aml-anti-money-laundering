#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Network Analysis Agent - Anti-Money Laundering System

This agent analyzes user transaction networks to detect:
- Fast-in-fast-out patterns
- Fund concentration (smurfing)
- Fan-out splitting

Author: Maureen
Version: 1.0.0
Port: 4051
"""

from python_a2a import A2AServer, run_server, AgentCard, AgentSkill, TaskStatus, TaskState
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.graph import StateGraph, MessagesState, END
from langchain.chat_models import init_chat_model
from langgraph.prebuilt import ToolNode
import asyncio
from config import AML_logger,AMLConfig


class NetworkAgentServer(A2AServer):
    def __init__(self):
        agent_card = AgentCard(
            name="NetworkAgent",
            description="网络分析专家 - 检测用户交易网络异常（快进快出、资金归集、扇形拆分）",
            url="http://127.0.0.1:4051",
            skills=[
                AgentSkill(name="get_user_network_stats", description="检测用户网络异常：快进快出、资金归集、扇形拆分")
            ]
        )
        super().__init__(agent_card=agent_card)

        # 加载 MCP 工具
        client = MultiServerMCPClient({
            "network_mcp": {"url": "http://127.0.0.1:4001/mcp", "transport": "http"}
        })
        self.tools = asyncio.run(client.get_tools())
        AML_logger.info(f"网络Agent 加载 {len(self.tools)} 个工具")

        self.graph = self._build_graph()

    def _build_graph(self):
        llm = init_chat_model(**AMLConfig.GPT41_MINI).bind_tools(self.tools)

        tool_node = ToolNode(self.tools)

        async def agent_node(state: MessagesState):
            AML_logger.info(f"[网络Agent] 收到 {len(state['messages'])} 条消息")
            response = await llm.ainvoke(state["messages"])
            return {"messages": [response]}

        def should_continue(state: MessagesState):
            last_msg = state["messages"][-1]
            if hasattr(last_msg, "tool_calls") and last_msg.tool_calls:
                return "tools"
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
        AML_logger.info(f"[网络Agent] 收到: {query}")

        # 同步方式运行异步代码
        result = asyncio.run(self.graph.ainvoke({"messages": [("user", query)]}))
        answer = result["messages"][-1].content

        task.artifacts = [{"parts": [{"type": "text", "text": answer}]}]
        task.status = TaskStatus(state=TaskState.COMPLETED)
        return task


if __name__ == "__main__":
    server = NetworkAgentServer()
    AML_logger.info("网络分析 Agent 启动: http://127.0.0.1:4051")
    run_server(server, host="127.0.0.1", port=4051)
