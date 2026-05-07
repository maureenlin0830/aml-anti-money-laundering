#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Transaction Analysis MCP Server - Anti-Money Laundering System

Provides transaction data for AML analysis:
- Transaction statistics (count, average, max, suspicious, night ratio)
- Suspicious transaction details

Author:Maureen
Version: 1.0.0
Port: 4002
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from fastmcp import FastMCP
from config import AML_logger, get_db_connection

# ========== 常量配置 ==========
MCP_SERVER_HOST = "127.0.0.1"
MCP_SERVER_PORT = 4002
MCP_SERVER_NAME = "tradeRiskMcp"

# 默认参数
DEFAULT_DAYS = 30
DEFAULT_MIN_AMOUNT = 50000
MAX_DAYS = 90
MIN_DAYS = 1
MAX_TRANSACTIONS_RETURN = 30

# 深夜交易时间段（22点 - 凌晨5点）
NIGHT_HOURS = {22, 23, 0, 1, 2, 3, 4, 5}

# 可疑交易状态
SUSPICIOUS_STATUSES = ('suspicious', 'blocked')

# SQL 语句
SQL_TRANSACTION_STATS = """
    SELECT 
        COUNT(*) as total_count,
        IFNULL(AVG(amount), 0) as avg_amount,
        IFNULL(MAX(amount), 0) as max_amount,
        SUM(CASE WHEN status IN ('suspicious', 'blocked') THEN 1 ELSE 0 END) as suspicious_count,
        SUM(CASE WHEN HOUR(timestamp) IN (22,23,0,1,2,3,4,5) THEN 1 ELSE 0 END) as night_count
    FROM transactions 
    WHERE user_id = %s AND timestamp >= DATE_SUB(NOW(), INTERVAL %s DAY)
"""

SQL_TRANSACTION_DETAILS_TEMPLATE = """
    SELECT 
        amount, transaction_type, from_account, to_account,
        timestamp, location, status
    FROM transactions 
    WHERE {conditions}
    ORDER BY amount DESC
    LIMIT %s
"""


mcp = FastMCP(MCP_SERVER_NAME)


@mcp.tool()
def query_user_transactions(user_id: str, days: int = DEFAULT_DAYS) -> Dict[str, Any]:
    """
    查询用户交易记录统计

    Args:
        user_id: 用户ID
        days: 查询最近天数，默认30天

    Returns:
        包含交易统计的字典：总笔数、平均金额、最大金额、可疑笔数、深夜交易占比
    """
    AML_logger.info(f"查询用户 {user_id} 最近 {days} 天交易")

    db = get_db_connection()
    cursor = db.cursor()

    try:
        # 参数验证
        days = max(MIN_DAYS, min(days, MAX_DAYS))

        cursor.execute(SQL_TRANSACTION_STATS, (user_id, days))
        stats = cursor.fetchone()

        total_count = stats.get('total_count', 0) or 0
        night_count = stats.get('night_count', 0) or 0

        return {
            "user_id": user_id,
            "days": days,
            "total_count": total_count,
            "avg_amount": float(stats.get('avg_amount', 0) or 0),
            "max_amount": float(stats.get('max_amount', 0) or 0),
            "suspicious_count": stats.get('suspicious_count', 0) or 0,
            "night_count": night_count,
            "night_ratio": (night_count / total_count * 100) if total_count > 0 else 0
        }

    except Exception as e:
        AML_logger.error(f"查询用户 {user_id} 交易统计失败: {e}", exc_info=True)
        return {
            "user_id": user_id,
            "days": days,
            "error": str(e),
            "total_count": 0,
            "avg_amount": 0,
            "max_amount": 0,
            "suspicious_count": 0,
            "night_count": 0,
            "night_ratio": 0
        }
    finally:
        cursor.close()
        db.close()


@mcp.tool()
def get_transaction_details(
    user_id: str,
    days: int = DEFAULT_DAYS,
    min_amount: float = DEFAULT_MIN_AMOUNT,
    only_suspicious: bool = True
) -> Dict[str, Any]:
    """
    获取用户可疑交易明细

    用于回答"哪些交易有问题"这类问题

    Args:
        user_id: 用户ID
        days: 查询最近天数，默认30天
        min_amount: 最小金额阈值（元），默认50000元
        only_suspicious: 是否只查可疑/阻断交易，默认True

    Returns:
        包含交易明细列表的字典
    """
    AML_logger.info(f"查询用户 {user_id} 可疑交易明细")

    # 参数验证
    days = max(MIN_DAYS, min(days, MAX_DAYS))
    min_amount = max(0.0, min_amount)

    db = get_db_connection()
    cursor = db.cursor()

    try:
        conditions = [
            "user_id = %s",
            "timestamp >= DATE_SUB(NOW(), INTERVAL %s DAY)",
            "amount >= %s"
        ]
        params = [user_id, days, min_amount]

        if only_suspicious:
            conditions.append("status IN ('suspicious', 'blocked')")

        sql = SQL_TRANSACTION_DETAILS_TEMPLATE.format(
            conditions=" AND ".join(conditions)
        )
        params.append(MAX_TRANSACTIONS_RETURN)

        cursor.execute(sql, params)
        details = cursor.fetchall()

        return {
            "user_id": user_id,
            "query_params": {
                "days": days,
                "min_amount": min_amount,
                "only_suspicious": only_suspicious
            },
            "total_found": len(details),
            "transactions": [
                {
                    "amount": float(d['amount']),
                    "type": d['transaction_type'],
                    "from_account": d['from_account'],
                    "to_account": d['to_account'],
                    "time": d['timestamp'].strftime('%Y-%m-%d %H:%M:%S') if d['timestamp'] else None,
                    "location": d['location'] or '未知',
                    "status": d['status']
                }
                for d in details
            ]
        }

    except Exception as e:
        AML_logger.error(f"查询用户 {user_id} 交易明细失败: {e}", exc_info=True)
        return {
            "user_id": user_id,
            "error": str(e),
            "transactions": []
        }
    finally:
        cursor.close()
        db.close()


if __name__ == "__main__":
    print(f"交易分析 MCP 服务启动: http://{MCP_SERVER_HOST}:{MCP_SERVER_PORT}")
    mcp.run(transport="streamable-http", host=MCP_SERVER_HOST, port=MCP_SERVER_PORT)