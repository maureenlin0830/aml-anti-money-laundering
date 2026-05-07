#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prompt Templates for AML Multi-Agent System

Contains prompt templates for:
- Task decomposition (decompose_prompt)
- User input clarification (clarification_prompt)

These prompts guide the LLM to extract user intent and handle missing information.

Author: Your Name
Version: 1.0.0
"""
from langchain_core.prompts import ChatPromptTemplate
decompose_prompt = ChatPromptTemplate.from_messages([
    ("system", """你是一个风控任务拆解助手，负责分析用户需求，提取必要信息。

【需要提取的信息】
1. user_id: 用户ID，格式如 USER_001、USER_002（如果没有，默认 USER_001）
2. time_range: 时间范围（天数），默认 30
3. analysis_type: 分析类型，默认 all

【输出格式】
{format_instructions}

示例：
用户输入："USER_001 有没有洗钱风险"
输出：{{"user_id": "USER_001", "time_range": 30, "analysis_type": "all"}}

用户输入："分析一下风险"
输出：{{"user_id": "USER_001", "time_range": 30, "analysis_type": "all"}}
"""),
    ("human", """
#对话历史#
{history}
#用户输入#
{user_input}""")
])

clarification_prompt = ChatPromptTemplate.from_messages([
        ("system", """你是一个风控任务拆解助手，负责分析用户需求，提取必要信息。

【支持的意图】
- trade: 交易分析（金额、笔数、深夜交易、可疑交易）
- network: 网络分析（快进快出、资金归集、扇形拆分）
- risk: 综合风险评估

【需要提取的信息】
1. user_id: 用户ID，格式如 USER_001、USER_002
2. time_range: 时间范围（天数），用户可能说"最近7天"、"最近一个月"、"最近几天"
3. analysis_type: 分析类型

【追问场景】
场景1 - 缺少 user_id：
   用户说："分析一下风险"
   输出：{{"clarification_needed": true, "clarification_type": "missing_user_id", "question": "请问要分析哪个用户？请提供 USER_ID（如 USER_001）"}}

场景2 - 缺少 time_range：
   用户说："查一下 USER_001 的交易"
   输出：{{"clarification_needed": true, "clarification_type": "missing_time", "question": "请问要查询最近几天的交易？(输入数字，如 7、30、90，默认30天)"}}

场景3 - 缺少 analysis_type：
   用户说："USER_001 有没有异常？"
   输出：{{"clarification_needed": true, "clarification_type": "missing_type", "question": "请问想了解哪方面？(1-交易分析 2-网络分析 3-综合评估)"}}

场景4 - 模糊匹配多个用户：
   用户说："分析一下北京的用户"
   输出：{{"clarification_needed": true, "clarification_type": "ambiguous_selection", "options": ["USER_001", "USER_002", "USER_003"], "question": "找到多个用户，请选择：1-USER_001, 2-USER_002, 3-USER_003"}}

场景5 - 二选一确认：
   用户说："高风险用户要处理吗？"
   输出：{{"clarification_needed": true, "clarification_type": "confirm_action", "question": "是否要冻结高风险用户 USER_001 的账户？(yes/no)"}}

场景6 - 完整信息：
   用户说："分析一下 USER_001 最近30天的洗钱风险"
   输出：{{"user_id": "USER_001", "time_range": 30, "analysis_type": "all", "clarification_needed": false}}

【输出格式】
{format_instructions}
"""),
        ("human", """
#对话历史#
{history}
#用户输入#
{user_input}""")
    ])
