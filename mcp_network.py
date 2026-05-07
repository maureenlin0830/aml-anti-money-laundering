#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Network Analysis MCP Server - Anti-Money Laundering System

Detects abnormal transaction patterns:
- Fast-in-fast-out
- Fund concentration (smurfing)
- Fan-out splitting

Author: Maureen
Version: 1.0.0
Port: 4001
"""

from typing import Dict, Any, Optional, List
from fastmcp import FastMCP
from config import AML_logger, get_db_connection

# ========== 常量配置 ==========
DEFAULT_TIME_WINDOW_MINUTES = 60
DEFAULT_MIN_AMOUNT = 50000
MCP_SERVER_HOST = "127.0.0.1"
MCP_SERVER_PORT = 4001
MCP_SERVER_NAME = "networkMCP"

# ========== SQL 语句（常量）==========
SQL_FAST_TURNOVER = """
    SELECT 
        t1.amount as in_amount,
        t1.timestamp as in_time,
        t2.amount as out_amount,
        t2.timestamp as out_time,
        TIMESTAMPDIFF(MINUTE, t1.timestamp, t2.timestamp) as minutes_gap
    FROM transactions t1
    JOIN transactions t2 ON t1.user_id = t2.user_id
    WHERE t1.user_id = %(user_id)s
        AND t2.amount >= %(min_amount)s
        AND t1.transaction_type = 'transfer'
        AND t2.transaction_type = 'transfer'
        AND t1.amount BETWEEN t2.amount * 0.9 AND t2.amount * 1.1
        AND t1.timestamp < t2.timestamp
        AND TIMESTAMPDIFF(MINUTE, t1.timestamp, t2.timestamp) <= %(minutes)s
"""

SQL_FUND_CONCENTRATION = """
    SELECT 
        SUM(t_in.amount) as total_in,
        t_out.amount as out_amount,
        COUNT(t_in.id) as in_count
    FROM transactions t_out
    JOIN transactions t_in ON t_in.user_id = t_out.user_id
    WHERE t_out.user_id = %(user_id)s
        AND t_out.amount >= %(min_amount)s
        AND t_out.transaction_type = 'transfer'
        AND t_in.transaction_type = 'transfer'
        AND t_in.status = 'normal'
        AND t_in.timestamp < t_out.timestamp
        AND t_in.timestamp >= DATE_SUB(t_out.timestamp, INTERVAL %(minutes)s MINUTE)
    GROUP BY t_out.id
    HAVING in_count >= 3
        AND out_amount BETWEEN SUM(t_in.amount) * 0.8 AND SUM(t_in.amount) * 1.2
"""

SQL_FAN_OUT = """
    SELECT 
        t_in.amount as in_amount,
        SUM(t_out.amount) as total_out,
        COUNT(t_out.id) as out_count
    FROM transactions t_in
    JOIN transactions t_out ON t_out.user_id = t_in.user_id
    WHERE t_in.user_id = %(user_id)s
        AND t_in.amount >= %(min_amount)s
        AND t_in.transaction_type = 'transfer'
        AND t_out.transaction_type = 'transfer'
        AND t_out.timestamp > t_in.timestamp
        AND t_out.timestamp <= DATE_ADD(t_in.timestamp, INTERVAL %(minutes)s MINUTE)
    GROUP BY t_in.id
    HAVING out_count >= 3
        AND in_amount BETWEEN SUM(t_out.amount) * 0.8 AND SUM(t_out.amount) * 1.2
"""

mcp = FastMCP(MCP_SERVER_NAME)


@mcp.tool()
def get_user_network_stats(
        user_id: str,
        minutes: int = DEFAULT_TIME_WINDOW_MINUTES,
        min_amount: float = DEFAULT_MIN_AMOUNT
) -> Dict[str, Any]:
    """
    获取用户交易网络统计

    专门回答风控人员常问的问题：
    1. 有没有快进快出？快进快出了几次？总金额多少？最快多久转走？
    2. 有没有资金归集？归集了几次？总金额多少？
    3. 有没有扇形拆分？拆分了几次？总金额多少？
    4. 整体有没有异常？

    Args:
        user_id: 用户ID
        minutes: 时间窗口（分钟），默认60分钟
        min_amount: 最小金额阈值（元），默认50000元

    Returns:
        包含网络分析结果的字典
    """
    AML_logger.info(f"分析用户 {user_id} 网络交易模式，时间窗口{minutes}分钟，金额阈值{min_amount}元")

    db = get_db_connection()
    cursor = db.cursor()

    try:
        # 执行三种模式分析
        fast_turnover = _analyze_fast_turnover(cursor, user_id, minutes, min_amount)
        fund_concentration = _analyze_fund_concentration(cursor, user_id, minutes, min_amount)
        fan_out = _analyze_fan_out(cursor, user_id, minutes, min_amount)

        # 汇总结果
        return _build_response(user_id, minutes, min_amount, fast_turnover, fund_concentration, fan_out)

    except Exception as e:
        AML_logger.error(f"网络分析失败: {e}", exc_info=True)
        return _build_error_response(user_id, str(e))
    finally:
        cursor.close()
        db.close()


def _analyze_fast_turnover(cursor, user_id: str, minutes: int, min_amount: float) -> List[Dict]:
    """分析快进快出模式"""
    cursor.execute(SQL_FAST_TURNOVER, {
        "user_id": user_id,
        "minutes": minutes,
        "min_amount": min_amount
    })
    return cursor.fetchall()


def _analyze_fund_concentration(cursor, user_id: str, minutes: int, min_amount: float) -> List[Dict]:
    """分析资金归集模式"""
    cursor.execute(SQL_FUND_CONCENTRATION, {
        "user_id": user_id,
        "minutes": minutes,
        "min_amount": min_amount
    })
    return cursor.fetchall()


def _analyze_fan_out(cursor, user_id: str, minutes: int, min_amount: float) -> List[Dict]:
    """分析扇形拆分模式"""
    cursor.execute(SQL_FAN_OUT, {
        "user_id": user_id,
        "minutes": minutes,
        "min_amount": min_amount
    })
    return cursor.fetchall()


def _build_response(
        user_id: str,
        minutes: int,
        min_amount: float,
        fast_turnover: List[Dict],
        fund_concentration: List[Dict],
        fan_out: List[Dict]
) -> Dict[str, Any]:
    """构建成功响应"""

    # 快进快出统计
    fast_count = len(fast_turnover)
    fast_total = sum(f['in_amount'] for f in fast_turnover) if fast_turnover else 0
    fast_quickest = min(f['minutes_gap'] for f in fast_turnover) if fast_turnover else None

    # 资金归集统计
    conc_count = len(fund_concentration)
    conc_total = sum(f['total_in'] for f in fund_concentration) if fund_concentration else 0

    # 扇形拆分统计
    fan_count = len(fan_out)
    fan_total = sum(f['in_amount'] for f in fan_out) if fan_out else 0

    # 汇总异常信息
    has_abnormal = fast_count > 0 or conc_count > 0 or fan_count > 0

    abnormal_items = []
    if fast_count > 0:
        abnormal_items.append(f"快进快出{fast_count}笔（最快{fast_quickest}分钟转走）")
    if conc_count > 0:
        abnormal_items.append(f"资金归集{conc_count}次")
    if fan_count > 0:
        abnormal_items.append(f"扇形拆分{fan_count}次")

    return {
        "user_id": user_id,
        "time_window_minutes": minutes,
        "min_amount_threshold": min_amount,
        "has_abnormal": has_abnormal,
        "abnormal_summary": ";".join(abnormal_items) if abnormal_items else "无异常",
        "fast_turnover": {
            "count": fast_count,
            "total_amount": fast_total,
            "quickest_minutes": fast_quickest,
            "has_abnormal": fast_count > 0,
            "details": [
                {
                    "in_amount": f['in_amount'],
                    "out_amount": f['out_amount'],
                    "minutes_gap": f['minutes_gap']
                } for f in fast_turnover[:5]
            ] if fast_turnover else []
        },
        "fund_concentration": {
            "count": conc_count,
            "total_amount": conc_total,
            "has_abnormal": conc_count > 0
        },
        "fan_out": {
            "count": fan_count,
            "total_amount": fan_total,
            "has_abnormal": fan_count > 0
        }
    }


def _build_error_response(user_id: str, error_msg: str) -> Dict[str, Any]:
    """构建错误响应"""
    return {
        "user_id": user_id,
        "error": error_msg,
        "has_abnormal": False,
        "abnormal_summary": f"分析失败: {error_msg[:100]}",
        "fast_turnover": {"count": 0, "total_amount": 0, "quickest_minutes": None, "has_abnormal": False},
        "fund_concentration": {"count": 0, "total_amount": 0, "has_abnormal": False},
        "fan_out": {"count": 0, "total_amount": 0, "has_abnormal": False}
    }


if __name__ == "__main__":
    print(f"网络分析 MCP 服务启动: http://{MCP_SERVER_HOST}:{MCP_SERVER_PORT}")
    mcp.run(transport="streamable-http", host=MCP_SERVER_HOST, port=MCP_SERVER_PORT)