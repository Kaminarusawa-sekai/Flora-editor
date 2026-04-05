from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import parser, generator, neo4j, ai, projects

app = FastAPI(
    title="AgentForge API",
    description="Neo4j 智能体编辑器后端服务",
    version="1.0.0"
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3002"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(parser.router, prefix="/api", tags=["Parser"])
app.include_router(generator.router, prefix="/api", tags=["Generator"])
app.include_router(neo4j.router, prefix="/api/neo4j", tags=["Neo4j"])
app.include_router(ai.router, prefix="/api/ai", tags=["AI"])
app.include_router(projects.router, prefix="/api/projects", tags=["Projects"])


@app.get("/")
async def root():
    return {"message": "AgentForge API is running"}


@app.get("/health")
async def health():
    return {"status": "healthy"}
