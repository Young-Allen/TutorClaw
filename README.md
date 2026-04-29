<div align="center">

<img src="assets/logo-ver2.png" alt="TutorClaw" width="140" style="border-radius: 15px;">

# TutorClaw: Agent-Native 个性化学习助手

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?style=flat-square&logo=next.js&logoColor=white)](https://nextjs.org/)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue?style=flat-square)](LICENSE)

</div>

---

> 📚 **本项目 Fork 自 [DeepTutor](https://github.com/HKUDS/DeepTutor)，仅供学习研究使用。**
>
> 原项目 [HKUDS/DeepTutor](https://github.com/HKUDS/DeepTutor) 是一个非常有价值的开源项目，本人出于学习目的对其进行了一定的研究和修改。如有侵权请联系删除。

---

## ✨ 主要功能

- **统一聊天工作区** — 六种模式，一个线程。聊天、深度解题、智能出题、深度研究、数学动画生成、可视化共享同一上下文。
- **AI 协作写作** — 多文档 Markdown 工作区，AI 作为第一类协作者。选择文本进行重写、扩展或摘要。
- **知识中心** — 上传 PDF、Markdown 和文本文件构建 RAG 就绪的知识库。
- **自进化记忆** — 设计 Agent 学习策略沉淀机制，对复杂解题、资料研读与错误纠正过程进行自动总结；结合 Tool Trace、任务结果评估与用户确认，将高价值学习路径封装为 可复用 Skill，提升后续相似任务的辅导效率。
- **个人 TutorBot** — 集成常驻型 TutorBot 机制，为每个 Bot 提供独立工作区、人格模板、技能扩展能力，并支持基于心跳机制的主动提醒与任务触发，使系统从被动问答升级为持续陪伴式学习 Agent。

---

## 🚀 快速开始

### 前置要求

| 需求 | 版本 | 检查命令 |
|:---|:---|:---|
| [Git](https://git-scm.com/) | 任意 | `git --version` |
| [Python](https://www.python.org/downloads/) | 3.11+ | `python --version` |
| [Node.js](https://nodejs.org/) | 18+ | `node --version` |
| [npm](https://www.npmjs.com/) | 9+ | `npm --version` |

### 安装步骤

```bash
# 克隆项目
git clone https://github.com/Young-Allen/TutorClaw.git
cd TutorClaw

# 创建并激活 Python 虚拟环境
conda create -n tutorclaw python=3.11 && conda activate tutorclaw
# 或使用 venv
python -m venv .venv && source .venv/bin/activate  # macOS/Linux
python -m venv .venv && .venv\Scripts\activate       # Windows

# 安装依赖
pip install -e ".[server]"

# 配置环境变量
cp .env.example .env
# 编辑 .env 文件填入你的 API key

# 启动服务
python scripts/start_web.py
```

### 使用 Docker

```bash
cp .env.example .env
# 编辑 .env 填入 API key
docker compose up -d
```

---

## 📖 项目说明

本项目是对 [DeepTutor](https://github.com/HKUDS/DeepTutor) 的学习研究副本。

**原始项目特点：**
- 基于 Agent 原生架构的多智能体协作系统
- 集成 RAG、深度推理、多模态学习能力
- 支持 TutorBot 持久化自主学习助手
- CLI 和 Web 双界面

**本项目基于原始版本进行了以下研究性修改：**
- 代码结构重命名（DeepTutor → TutorClaw）
- 目录结构优化
- 部分功能调整

---

## 📋 环境变量配置

```dotenv
# LLM 配置（必填）
LLM_BINDING=openai
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=sk-xxx
LLM_HOST=https://api.openai.com/v1

# Embedding 配置（知识库必填）
EMBEDDING_BINDING=openai
EMBEDDING_MODEL=text-embedding-3-large
EMBEDDING_API_KEY=sk-xxx
EMBEDDING_HOST=https://api.openai.com/v1
EMBEDDING_DIMENSION=3072
```

---

## 🙏 致谢

本项目 Fork 自 [HKUDS/DeepTutor](https://github.com/HKUDS/DeepTutor)，感谢原始作者的出色工作！

**原始项目致谢：**

| 项目 | 角色 |
|:---|:---|
| [nanobot](https://github.com/HKUDS/nanobot) | 超轻量级 Agent 引擎 |
| [LlamaIndex](https://github.com/run-llama/llama_index) | RAG 管道和文档索引 |
| [ManimCat](https://github.com/Wing900/ManimCat) | 数学动画生成 |

---

## 📄 许可证

本项目遵循 Apache License 2.0 许可证。

> ⚠️ 本项目仅供学习研究使用，不得用于商业目的。如有侵权请联系删除。
