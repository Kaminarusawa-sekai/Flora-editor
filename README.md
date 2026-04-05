# AgentForge - Neo4j 智能体编辑器

一个支持文图双向同步的智能体 DSL 编辑器。

## 快速开始

### 方式一：Docker Compose（推荐）

```bash
# 启动所有服务
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

访问：
- 前端: http://localhost:3000
- 后端 API: http://localhost:8000
- Neo4j Browser: http://localhost:7474

### 方式二：本地开发

**前端**

```bash
cd frontend
npm install
npm run dev
```

**后端**

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## 项目结构

```
neo4jeditor/
├── frontend/                # React + TypeScript 前端
│   ├── src/
│   │   ├── components/      # UI 组件
│   │   ├── stores/          # Zustand 状态管理
│   │   ├── services/        # API 服务
│   │   └── types/           # TypeScript 类型
│   └── package.json
│
├── backend/                 # Python FastAPI 后端
│   ├── app/
│   │   ├── routers/         # API 路由
│   │   ├── services/        # 业务逻辑
│   │   ├── models/          # 数据模型
│   │   ├── grammar/         # DSL 语法定义
│   │   └── templates/       # 代码生成模板
│   └── requirements.txt
│
├── docs/plans/              # 设计文档
└── docker-compose.yml       # Docker 编排
```

## 技术栈

- **前端**: React, TypeScript, AntV X6, Monaco Editor, Zustand, TailwindCSS
- **后端**: Python, FastAPI, Lark, Jinja2
- **数据库**: Neo4j
- **AI**: OpenAI GPT-4o API

## 文档

- [完整设计方案](docs/plans/2026-01-28-neo4j-editor-design.md)
- [会话记录](docs/plans/2026-01-28-messageLog.md)
