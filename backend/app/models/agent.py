from pydantic import BaseModel
from typing import List, Optional


class DataField(BaseModel):
    field: str
    type: str


class SubAgentConfig(BaseModel):
    """子智能体配置 - 包含顺序和依赖"""
    agent_id: str
    sequence: int = 0           # 执行顺序，允许相同值
    depends_on: List[str] = []  # 依赖的其他子智能体 ID


class AgentNode(BaseModel):
    id: str
    class_name: str  # 'class' 是 Python 保留字
    role: Optional[str] = None  # 角色描述
    capability: List[str]
    data_scope: List[DataField]
    sub_agent_configs: List[SubAgentConfig] = []  # 子智能体配置（包含顺序和依赖）
    range: Optional[dict] = None
    position: Optional[dict] = None

    class Config:
        # 允许使用 'class' 作为别名
        populate_by_name = True


class AgentEdge(BaseModel):
    source: str
    target: str
    type: str  # 'compose' | 'depend'
    sequence: Optional[int] = None  # 组合关系的执行顺序


class AST(BaseModel):
    agents: List[AgentNode]
    edges: List[AgentEdge]


class ParseError(BaseModel):
    line: int
    column: int
    message: str


class ParseRequest(BaseModel):
    code: str


class ParseResponse(BaseModel):
    ast: Optional[AST] = None
    errors: List[ParseError] = []


class GenerateRequest(BaseModel):
    ast: AST


class GenerateResponse(BaseModel):
    code: str
