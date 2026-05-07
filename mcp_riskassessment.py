#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Risk Assessment MCP Server - Anti-Money Laundering System

Makes final risk decisions by combining:
- Transaction statistics
- Network analysis results
- Historical risk data

Output: Risk level, score, and recommended actions

Author: Maureen
Version: 1.0.0
Port: 4003
"""

from typing import Dict, Any, Optional
from fastmcp import FastMCP
from config import AML_logger

# ========== 常量配置 ==========
MCP_SERVER_HOST = "127.0.0.1"
MCP_SERVER_PORT = 4003
MCP_SERVER_NAME = "RiskMcp"

# 风险分数阈值
RISK_SCORE_CRITICAL = 70
RISK_SCORE_HIGH = 50
RISK_SCORE_MEDIUM = 25

# 交易风险权重
WEIGHT_HUGE_TRANSACTION = 30  # 巨额交易 (>50万)
WEIGHT_LARGE_TRANSACTION = 20  # 大额交易 (>10万)
WEIGHT_SUSPICIOUS_COUNT = 25  # 可疑交易
WEIGHT_NIGHT_RATIO = 15  # 深夜交易 (>30%)

# 网络风险权重
WEIGHT_FAST_TURNOVER = 25  # 快进快出
WEIGHT_FUND_CONCENTRATION = 30  # 资金归集
WEIGHT_FAN_OUT = 20  # 扇形拆分

# 历史风险权重
WEIGHT_HIGH_RISK_HISTORY = 20  # 历史高风险 (>70分)
WEIGHT_MEDIUM_RISK_HISTORY = 10  # 历史中高风险 (>50分)
WEIGHT_PENDING_ALERT = 15  # 未处理告警（最多15分）

mcp = FastMCP(MCP_SERVER_NAME)


@mcp.tool()
def make_risk_decision(
        user_id: str,
        trade_stats: Dict[str, Any],
        network_stats: Dict[str, Any],
        historical_risk: Dict[str, Any],
        llm_judgment: Optional[str] = None
) -> Dict[str, Any]:
    """
    最终风险决策（综合所有信息）

    Args:
        user_id: 用户ID
        trade_stats: 交易统计数据（来自 Trade MCP）
        network_stats: 网络分析数据（来自 Network MCP）
        historical_risk: 历史风险数据
        llm_judgment: LLM 辅助判断（可选）

    Returns:
        风险决策结果，包含分数、等级、建议等
    """
    AML_logger.info(f"为用户 {user_id} 做出最终决策")

    risk_score = 0
    risk_factors = []

    # 交易风险贡献
    risk_score, risk_factors = _evaluate_transaction_risk(
        trade_stats, risk_score, risk_factors
    )

    # 网络风险贡献
    risk_score, risk_factors = _evaluate_network_risk(
        network_stats, risk_score, risk_factors
    )

    # 历史风险贡献
    risk_score, risk_factors = _evaluate_historical_risk(
        historical_risk, risk_score, risk_factors
    )

    risk_score = min(100, risk_score)

    # 确定风险等级和建议
    return _build_risk_decision(user_id, risk_score, risk_factors)


def _evaluate_transaction_risk(
        trade_stats: Dict[str, Any],
        risk_score: int,
        risk_factors: list
) -> tuple:
    """评估交易风险"""
    max_amount = trade_stats.get('max_amount', 0)

    if max_amount > 500000:
        risk_score += WEIGHT_HUGE_TRANSACTION
        risk_factors.append(f"巨额交易({max_amount:,.0f}元)")
    elif max_amount > 100000:
        risk_score += WEIGHT_LARGE_TRANSACTION
        risk_factors.append(f"大额交易({max_amount:,.0f}元)")

    suspicious_count = trade_stats.get('suspicious_count', 0)
    if suspicious_count > 0:
        risk_score += WEIGHT_SUSPICIOUS_COUNT
        risk_factors.append(f"历史存在{suspicious_count}笔可疑交易")

    night_ratio = trade_stats.get('night_ratio', 0)
    if night_ratio > 30:
        risk_score += WEIGHT_NIGHT_RATIO
        risk_factors.append(f"深夜交易占比{night_ratio:.0f}%")

    return risk_score, risk_factors


def _evaluate_network_risk(
        network_stats: Dict[str, Any],
        risk_score: int,
        risk_factors: list
) -> tuple:
    """评估网络风险"""
    fast = network_stats.get('fast_turnover', {})
    if fast.get('count', 0) > 0:
        risk_score += WEIGHT_FAST_TURNOVER
        risk_factors.append(
            f"快进快出{fast['count']}笔（最快{fast.get('quickest_minutes', '?')}分钟转走）"
        )

    conc = network_stats.get('fund_concentration', {})
    if conc.get('count', 0) > 0:
        risk_score += WEIGHT_FUND_CONCENTRATION
        risk_factors.append(f"资金归集{conc['count']}次")

    fan = network_stats.get('fan_out', {})
    if fan.get('count', 0) > 0:
        risk_score += WEIGHT_FAN_OUT
        risk_factors.append(f"扇形拆分{fan['count']}次")

    return risk_score, risk_factors


def _evaluate_historical_risk(
        historical_risk: Dict[str, Any],
        risk_score: int,
        risk_factors: list
) -> tuple:
    """评估历史风险"""
    hist_risk = historical_risk.get('risk_score', 0) if isinstance(historical_risk, dict) else 0

    if hist_risk > 70:
        risk_score += WEIGHT_HIGH_RISK_HISTORY
        risk_factors.append("历史高风险用户")
    elif hist_risk > 50:
        risk_score += WEIGHT_MEDIUM_RISK_HISTORY
        risk_factors.append("历史中高风险用户")

    pending = historical_risk.get('pending_alerts', 0) if isinstance(historical_risk, dict) else 0
    if pending > 0:
        risk_score += min(WEIGHT_PENDING_ALERT, pending * 5)
        risk_factors.append(f"有{pending}个未处理告警")

    return risk_score, risk_factors


def _build_risk_decision(user_id: str, risk_score: int, risk_factors: list) -> Dict[str, Any]:
    """构建风险决策结果"""

    if risk_score >= RISK_SCORE_CRITICAL:
        risk_level = "critical"
        action = "block"
        priority = 1
        suggestion = "立即冻结账户，启动反洗钱调查"
    elif risk_score >= RISK_SCORE_HIGH:
        risk_level = "high"
        action = "verify"
        priority = 2
        suggestion = "限制大额交易，实施二次验证"
    elif risk_score >= RISK_SCORE_MEDIUM:
        risk_level = "medium"
        action = "monitor"
        priority = 3
        suggestion = "加强监控，关注后续交易"
    else:
        risk_level = "low"
        action = "pass"
        priority = 4
        suggestion = "正常放行"

    return {
        "user_id": user_id,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "action": action,
        "priority": priority,
        "suggestion": suggestion,
        "risk_factors": risk_factors[:5]  # 最多5个
    }


if __name__ == "__main__":
    print(f"风险评估 MCP 服务启动: http://{MCP_SERVER_HOST}:{MCP_SERVER_PORT}")
    mcp.run(transport="streamable-http", host=MCP_SERVER_HOST, port=MCP_SERVER_PORT)