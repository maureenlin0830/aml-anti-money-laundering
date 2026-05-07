#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Supervisor Agent - AML Multi-Agent System

Orchestrates multiple agents for anti-money laundering analysis:
- Task decomposition
- Parallel execution (Trade/Network/Risk agents)
- Result aggregation

Author:Maureen
Version: 1.0.0
"""
import uuid
import argparse
import asyncio
from datetime import datetime
import json
from pathlib import Path
from config import AML_logger,AMLConfig
from prompts import decompose_prompt
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import StateGraph, END
from typing import TypedDict, List
from python_a2a import A2AClient

from langchain.chat_models import init_chat_model
from langchain_core.output_parsers import JsonOutputParser




# ========== 1. 定义状态 ==========
class RiskState(TypedDict):
    # 基础字段
    user_input: str
    messages: List[dict]
    final_response: str

    # 解析结果
    user_id: str
    time_range: int  # 查询天数，默认30
    analysis_type: str  # trade / network / risk / all
    is_valid: bool
    error_message: str

    # 执行结果
    sub_tasks: List[str]
    trade_result: str
    network_result: str
    risk_result: str

    # # ========== Human-in-the-loop 追问相关 ==========
    # need_clarification: bool  # 是否需要追问
    # clarification_type: str  # 追问类型: missing_user_id, missing_time, missing_type, ambiguous_selection, confirm_action
    # pending_question: str  # 追问的问题
    # pending_options: List[str]  # 多选项（如多个匹配用户）


# ========== 2. A2A 客户端（调用专业 Agent）==========
trade_client = A2AClient("http://127.0.0.1:4052")  # 交易分析 Agent
network_client = A2AClient("http://127.0.0.1:4051")  # 网络分析 Agent
risk_client = A2AClient("http://127.0.0.1:4053")  # 风险评估 Agent


# ========== 3. 任务拆解节点==========
async def decompose_tasks(state: RiskState):
    """用 LLM 拆解复杂任务，支持多种追问场景"""
    llm = init_chat_model(**AMLConfig.GPT41_MINI)
    parser = JsonOutputParser()

    messages = state.get("messages", [])
    history_text = ""
    if messages:
        history_text = "\n对话历史：\n"
        for msg in messages[-5:]:
            role = "用户" if msg.get("role") == "user" else "助手"
            history_text += f"{role}: {msg.get('content', '')}\n"

    prompt=decompose_prompt

    format_instructions = parser.get_format_instructions()
    chain = prompt | llm | parser

    try:
        result = await chain.ainvoke({
            "format_instructions": format_instructions,
            "history": history_text,
            "user_input": state['user_input']
        })

        AML_logger.info(f"拆解结果: {result}")

        # ========== 处理追问场景 ==========
        if result.get("clarification_needed"):
            return {
                "is_valid": True,
                "need_clarification": True,
                "clarification_type": result.get("clarification_type", "default"),
                "pending_question": result.get("question", "请提供更多信息"),
                "pending_options": result.get("options", []),
                "user_id": "",
                "time_range": 30,
                "analysis_type": "all",
                "sub_tasks": [],
                "error_message": ""
            }

        # ========== 正常解析 ==========
        user_id = result.get("user_id", "")
        time_range = result.get("time_range", 30)
        analysis_type = result.get("analysis_type", "all")

        # 根据 analysis_type 确定 sub_tasks
        if analysis_type == "trade":
            sub_tasks = ["trade"]
        elif analysis_type == "network":
            sub_tasks = ["network"]
        elif analysis_type == "risk":
            sub_tasks = ["risk"]
        else:
            sub_tasks = ["trade", "network", "risk"]

        AML_logger.info(f"[Supervisor] 用户: {user_id}, 时间范围: {time_range}天, 任务: {sub_tasks}")

        return {
            "user_id": user_id,
            "time_range": time_range,
            "analysis_type": analysis_type,
            "is_valid": True,
            "need_clarification": False,
            "clarification_type": "",
            "pending_question": "",
            "pending_options": [],
            "sub_tasks": sub_tasks,
            "error_message": ""
        }

    except Exception as e:
        AML_logger.warning(f"LLM 解析失败: {e}")
        return {
            "is_valid": False,
            "need_clarification": False,
            "sub_tasks": [],
            "error_message": "抱歉，我没能理解您的需求。请提供用户ID（如 USER_001）和想查询的内容。"
        }


# ========== 4. 智能追问节点==========
# async def clarification_node(state: RiskState):
#     """根据追问类型生成不同的问题"""
#     q_type = state.get("clarification_type", "default")
#     options = state.get("pending_options", [])
#
#     # 根据不同场景生成追问文案
#     if q_type == "missing_user_id":
#         question = "🔍 请问要分析哪个用户？请提供 USER_ID（如 USER_001、USER_002）"
#
#     elif q_type == "missing_time":
#         question = "📅 请问要查询最近几天的交易？\n- 输入数字（如 7、30、90）\n- 默认 30 天"
#
#     elif q_type == "missing_type":
#         question = "📊 请问想了解哪方面？\n1️⃣ 交易分析（金额、笔数、深夜交易）\n2️⃣ 网络分析（快进快出、资金归集）\n3️⃣ 综合评估（完整风险报告）\n\n请输入数字 1、2 或 3"
#
#     elif q_type == "ambiguous_selection":
#         opt_text = "\n".join([f"{i + 1}. {opt}" for i, opt in enumerate(options)])
#         question = f"🔍 找到多个匹配用户：\n{opt_text}\n\n请选择数字 (1-{len(options)})"
#
#     elif q_type == "confirm_action":
#         user_id = state.get("user_id", "该用户")
#         question = f"⚠️ {user_id} 被判定为高风险，是否需要冻结账户？(yes/no)"
#
#     else:
#         question = state.get("pending_question", "请提供更多信息")
#
#     AML_logger.info(f"[Supervisor] 追问: {question}")
#
#     new_messages = state.get("messages", []) + [
#         {"role": "assistant", "content": question}
#     ]
#
#     return {
#         "final_response": question,
#         "messages": new_messages,
#         "need_clarification": False  # 重置，等待用户下一轮输入
#     }


# ========== 5. 并行执行节点 ==========
async def execute_parallel(state: RiskState):
    """并行调用所有专业 Agent"""
    AML_logger.info(f"[Supervisor] 开始并行执行 {len(state['sub_tasks'])} 个任务")

    tasks = []
    task_names = []

    # 构建用户问题（带上 user_id 和 time_range）
    query = f"分析用户 {state['user_id']}，时间范围 {state.get('time_range', 30)} 天"

    for task in state["sub_tasks"]:
        if task == "trade":
            tasks.append(asyncio.to_thread(trade_client.ask, query))
            task_names.append("trade")
        elif task == "network":
            tasks.append(asyncio.to_thread(network_client.ask, query))
            task_names.append("network")
        elif task == "risk":
            tasks.append(asyncio.to_thread(risk_client.ask, query))
            task_names.append("risk")

    results = await asyncio.gather(*tasks)

    result_dict = {
        "trade_result": "",
        "network_result": "",
        "risk_result": ""
    }
    for name, result in zip(task_names, results):
        if name == "trade":
            result_dict["trade_result"] = result
        elif name == "network":
            result_dict["network_result"] = result
        elif name == "risk":
            result_dict["risk_result"] = result

    AML_logger.info(f"[Supervisor] 并行执行完成")
    return result_dict


# ========== 6. 结果聚合节点 ==========
async def aggregate_results(state: RiskState):
    """汇总所有结果，用 LLM 生成最终回答"""
    llm = init_chat_model(**AMLConfig.GPT41_MINI)

    parts = []
    if state.get("trade_result"):
        parts.append(f"【交易分析结果】\n{state['trade_result']}")
    if state.get("network_result"):
        parts.append(f"【网络分析结果】\n{state['network_result']}")
    if state.get("risk_result"):
        parts.append(f"【风险评估结果】\n{state['risk_result']}")

    all_results = "\n\n".join(parts) if parts else "暂无分析结果"

    prompt = f"""
用户问题: {state['user_input']}
用户ID: {state['user_id']}
时间范围: {state.get('time_range', 30)}天

分析结果:
{all_results}

请根据以上结果，用简洁、专业的方式回答用户的问题。
如果是风险评估，要给出明确的风险等级和建议。
"""

    response = await llm.ainvoke(prompt)
    final = response.content.strip()

    new_messages = state.get("messages", []) + [
        {"role": "user", "content": state["user_input"]},
        {"role": "assistant", "content": final}
    ]

    return {"final_response": final, "messages": new_messages}


# ========== 7. 错误处理节点 ==========
async def error_handler(state: RiskState):
    error_msg = state.get("error_message", "无法理解您的请求")
    new_messages = state.get("messages", []) + [
        {"role": "user", "content": state["user_input"]},
        {"role": "assistant", "content": error_msg}
    ]
    return {"final_response": error_msg, "messages": new_messages}


# ========== 8. 对话历史日志 ==========
LOG_DIR = Path(__file__).parent / "conversationLogs"
LOG_DIR.mkdir(exist_ok=True)


def save_conversation_log(thread_id: str, user_input: str, final_response: str, state_snapshot: dict):
    today = datetime.now().strftime("%Y-%m-%d")
    log_file = LOG_DIR / f"{today}.jsonl"
    log_entry = {
        "ts": datetime.now().isoformat(),
        "thread_id": thread_id,
        "user_input": user_input,
        "response": final_response,
        "state": {
            "user_id": state_snapshot.get("user_id"),
            "time_range": state_snapshot.get("time_range"),
            "analysis_type": state_snapshot.get("analysis_type"),
            "sub_tasks": state_snapshot.get("sub_tasks", []),
        }
    }

    with open(log_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")

    AML_logger.info(f"对话日志已保存: thread_id={thread_id}")


# ========== 🆕 8.5 会话索引保存 ==========
def save_session_index(thread_id: str, user_input: str, state_snapshot: dict):
    """保存会话索引，用于 --list-sessions"""
    index_file = Path("conversationLogs/sessions.json")
    sessions = []

    if index_file.exists():
        with open(index_file, "r", encoding="utf-8") as f:
            sessions = json.load(f)

    # 检查是否已有该会话
    existing = None
    for s in sessions:
        if s["session_id"] == thread_id:
            existing = s
            break

    if existing:
        existing["last_message"] = user_input[:50]
        existing["last_updated"] = datetime.now().isoformat()
        existing["turn_count"] = existing.get("turn_count", 0) + 1
    else:
        sessions.append({
            "session_id": thread_id,
            "created_at": datetime.now().isoformat(),
            "last_message": user_input[:50],
            "last_updated": datetime.now().isoformat(),
            "turn_count": 1
        })

    # 只保留最近 50 个会话
    sessions = sessions[-50:]

    with open(index_file, "w", encoding="utf-8") as f:
        json.dump(sessions, f, ensure_ascii=False, indent=2)


# ========== 9. 路由函数 ==========
def router(state: RiskState) -> str:
    # if state.get("need_clarification"):
    #     return "clarify"
    if not state.get("is_valid", True):
        return "error"
    if state.get("sub_tasks"):
        return "execute"
    return "error"


# ========== 10. 构建 LangGraph ==========
async def build_risk_supervisor(checkpointer):
    workflow = StateGraph(RiskState)

    workflow.add_node("decompose", decompose_tasks)
    workflow.add_node("execute", execute_parallel)
    workflow.add_node("aggregate", aggregate_results)
    workflow.add_node("error", error_handler)

    workflow.set_entry_point("decompose")
    workflow.add_conditional_edges("decompose", router, {
        "error": "error",
        "execute": "execute"
    })

    workflow.add_edge("execute", "aggregate")
    workflow.add_edge("aggregate", END)
    workflow.add_edge("error", END)

    return workflow.compile(checkpointer=checkpointer)



# ========== 11. 处理用户回复中的选择 ==========
def process_user_selection(user_input: str, state: dict) -> str:
    """解析用户对追问的回复"""
    # 从 state 中获取 clarification_type
    clarification_type = state.get("clarification_type", "")

    AML_logger.info(f"解析用户选择: clarification_type={clarification_type}, input={user_input}")

    if clarification_type == "missing_type":
        if user_input == "1":
            return "帮我分析交易"
        elif user_input == "2":
            return "帮我分析网络"
        elif user_input == "3":
            return "帮我全面风险评估"

    elif clarification_type == "missing_time":
        try:
            days = int(user_input)
            if days > 0:
                return f"查询最近{days}天的交易"
        except:
            pass

    elif clarification_type == "missing_user_id":
        # 用户输入的可能就是 user_id
        if user_input.startswith("USER_"):
            return f"分析用户 {user_input}"
        else:
            return f"分析用户 {user_input}"

    elif clarification_type == "ambiguous_selection":
        try:
            idx = int(user_input) - 1
            options = state.get("pending_options", [])
            if 0 <= idx < len(options):
                return f"分析用户 {options[idx]}"
        except:
            pass

    return user_input

# ========== 🆕 12. 流式输出辅助函数 ==========
async def stream_text(text: str, delay: float = 0.02):
    """逐字输出文本（打字机效果）"""
    for char in text:
        print(char, end="", flush=True)
        await asyncio.sleep(delay)
    print()  # 换行


async def stream_node_output(event: dict):
    """处理单个节点输出，实时显示"""
    for node_name, node_output in event.items():
        # 追问节点
        if node_name == "clarify" and "final_response" in node_output:
            await stream_text(node_output["final_response"])
            return True, node_output

        # 聚合节点（最终回答）
        elif node_name == "aggregate" and "final_response" in node_output:
            await stream_text(node_output["final_response"])
            return True, node_output

        # 错误节点
        elif node_name == "error" and "final_response" in node_output:
            await stream_text(node_output["final_response"])
            return True, node_output

    return False, None


# ========== 🆕 13. 主函数（带流式输出）==========
async def main_func():
    print("风控多 Agent 协作系统（ 支持流式输出）")
    print("职责：智能拆解 → 并行调用 → 结果聚合 → 智能追问")
    print("\n请确保以下服务已启动：")
    print("  - TradeAgent: http://127.0.0.1:4052")
    print("  - NetworkAgent: http://127.0.0.1:4051")
    print("  - RiskAgent: http://127.0.0.1:4053")
    print("\n示例问题：")
    print("  - USER_001 有没有洗钱风险")
    print("  - 分析一下风险（会追问 user_id）")
    print("  - 查一下 USER_001 的交易（会追问时间范围）")
    print("  - USER_001 有没有异常（会追问分析类型）")

    # ========== 命令行参数解析 ==========
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", help="恢复会话 ID")
    parser.add_argument("--list-sessions", action="store_true", help="列出所有历史会话")
    args = parser.parse_args()

    # ========== 列出历史会话 ==========
    if args.list_sessions:
        index_file = Path("conversationLogs/sessions.json")
        if index_file.exists():
            with open(index_file, "r", encoding="utf-8") as f:
                sessions = json.load(f)
            print("\n📋 历史会话:")
            for s in sessions:
                print(
                    f"  {s['session_id']}  |  {s['created_at'][:19]}  |  {s.get('turn_count', 0)}轮  |  {s['last_message'][:30]}...")
        else:
            print("📭 暂无历史会话")
        return

    # ========== 创建 SQLite checkpointer 并保持连接 ==========


    db_dir = Path("db")
    db_dir.mkdir(exist_ok=True)
    db_path = db_dir / "checkpoints.db"

    async with AsyncSqliteSaver.from_conn_string(str(db_path)) as checkpointer:
        # 构建图
        app = await build_risk_supervisor(checkpointer)

        # ========== 会话 ID 管理 ==========
        if args.resume:
            thread_id = args.resume
            print(f"恢复会话: {thread_id}")
        else:
            thread_id = str(uuid.uuid4())[:8]
            print(f"新会话 ID: {thread_id}")
        config = {"configurable": {"thread_id": thread_id}}

        # ========== 恢复之前的状态 ==========
        state = await app.aget_state(config)
        if state and state.values:
            messages = state.values.get("messages", [])
            print(f"📜 已有 {len(messages)} 条历史消息")

        print(f"\n💡 提示: 下次可使用 --resume {thread_id} 恢复此会话")

        # ========== 历史消息和状态变量 ==========
        all_messages = []
        last_state = None

        while True:
            query = input("\n请输入你的问题: ").strip()
            if query.lower() == "quit":
                print("再见！")
                break
            if not query:
                continue

            # 如果是追问回复，需要结合上一轮的状态
            current_input = query
            if last_state and last_state.get("need_clarification"):
                current_input = process_user_selection(query, last_state)
                AML_logger.info(f"用户选择解析: {query} → {current_input}")

            print(f"\n🤖 风控助手: ", end="", flush=True)

            # 运行图
            result_state = None
            async for event in app.astream({
                "messages": all_messages,
                "user_input": current_input,
                "user_id": "",
                "time_range": 30,
                "analysis_type": "all",
                "is_valid": True,
                "sub_tasks": [],
                "error_message": "",
                "trade_result": "",
                "network_result": "",
                "risk_result": "",
                "final_response": "",
                "need_clarification": False,
                "clarification_type": "",
                "pending_question": "",
                "pending_options": []
            }, config=config):
                displayed, node_output = await stream_node_output(event)

                if node_output and "messages" in node_output:
                    all_messages = node_output["messages"]

                if node_output:
                    result_state = node_output

            print("-" * 40)

            # 保存状态用于下一轮
            if result_state:
                last_state = result_state
                save_conversation_log(
                    thread_id=thread_id,
                    user_input=query,
                    final_response=result_state.get('final_response', ''),
                    state_snapshot=result_state
                )
                save_session_index(thread_id, query, result_state)

if __name__ == "__main__":
    asyncio.run(main_func())