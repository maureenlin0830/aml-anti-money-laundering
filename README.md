# AML - 反洗钱多智能体协作系统

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2.0-green.svg)](https://www.langchain.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## 📖 项目简介

基于 LangGraph + A2A 协议的多智能体协作系统，用于反洗钱(AML)风险检测。系统通过多个专业 Agent 并行协作，自动分析用户交易行为、检测异常资金流动模式，并给出综合风险评估。

## 🏗️ 系统架构图

![系统架构图](images/系统架构图.png)

## 🎯 功能特性

| 功能模块           | 说明                                           | 端口      |
| ------------------ | ---------------------------------------------- | --------- |
| **交易分析 Agent** | 查询交易统计（笔数、金额、可疑交易、深夜占比） | 4052      |
| **网络分析 Agent** | 检测快进快出、资金归集、扇形拆分               | 4051      |
| **风险评估 Agent** | 综合评分、风险等级、处置建议                   | 4053      |
| **Supervisor**     | 任务拆解、并行调度、结果聚合                   | -         |
| **MCP 服务**       | 数据访问层（MySQL/Redis）                      | 4001-4003 |

## 🔍 异常检测规则

| 异常类型 | 检测规则                    | 风险权重 |
| -------- | --------------------------- | -------- |
| 快进快出 | 60分钟内转入≈转出           | 25分     |
| 资金归集 | 3笔以上转入→1笔转出         | 30分     |
| 扇形拆分 | 1笔转入→3笔以上转出         | 20分     |
| 可疑交易 | status = suspicious/blocked | 25分     |
| 深夜交易 | 22:00-05:00 交易            | 15分     |
| 巨额交易 | 单笔 > 50万元               | 30分     |

## 🚀 快速开始

### 1. 环境要求

- Python 3.10+
- MySQL 8.0+
- Redis 7.0+（可选）

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 数据库配置

`schema.sql` 是一个**示例文件**，里面包含了创建 `transactions` 表的 SQL 语句。

你可以：
1. 打开 `schema.sql` 查看表结构
2. 根据你的实际需求修改
3. 在你的 MySQL 数据库中执行这些 SQL