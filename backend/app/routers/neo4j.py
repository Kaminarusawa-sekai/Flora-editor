from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from app.models.agent import AST
from app.services.neo4j_manager import get_neo4j_manager

router = APIRouter()


class SyncRequest(BaseModel):
    ast: AST


class SyncResponse(BaseModel):
    success: bool
    message: Optional[str] = None


class TopologyResponse(BaseModel):
    ast: Optional[AST] = None


class ConnectionResponse(BaseModel):
    connected: bool
    message: Optional[str] = None


class StatisticsResponse(BaseModel):
    node_count: int
    edge_count: int


class CyclesResponse(BaseModel):
    cycles: List[List[str]]
    has_cycles: bool


@router.get("/connect", response_model=ConnectionResponse)
async def connect_neo4j():
    """
    连接到 Neo4j 数据库
    """
    manager = get_neo4j_manager()
    success = manager.connect()
    if success:
        manager.init_schema()
        return ConnectionResponse(connected=True, message="连接成功")
    return ConnectionResponse(connected=False, message="连接失败，请检查 Neo4j 配置")


@router.get("/disconnect", response_model=ConnectionResponse)
async def disconnect_neo4j():
    """
    断开 Neo4j 连接
    """
    manager = get_neo4j_manager()
    manager.disconnect()
    return ConnectionResponse(connected=False, message="已断开连接")


@router.get("/status", response_model=ConnectionResponse)
async def get_connection_status():
    """
    获取 Neo4j 连接状态
    """
    manager = get_neo4j_manager()
    connected = manager.is_connected
    return ConnectionResponse(
        connected=connected,
        message="已连接" if connected else "未连接"
    )


@router.get("/topology", response_model=TopologyResponse)
async def get_topology():
    """
    从 Neo4j 获取完整拓扑结构
    """
    manager = get_neo4j_manager()
    if not manager.is_connected:
        raise HTTPException(status_code=503, detail="未连接到 Neo4j")

    ast = manager.load_topology()
    return TopologyResponse(ast=ast)


@router.post("/sync", response_model=SyncResponse)
async def sync_to_neo4j(request: SyncRequest):
    """
    将 AST 同步到 Neo4j
    """
    manager = get_neo4j_manager()
    if not manager.is_connected:
        raise HTTPException(status_code=503, detail="未连接到 Neo4j")

    success = manager.save_topology(request.ast)
    if success:
        return SyncResponse(success=True, message="同步成功")
    return SyncResponse(success=False, message="同步失败")


@router.delete("/agent/{agent_id}", response_model=SyncResponse)
async def delete_agent(agent_id: str):
    """
    删除指定智能体
    """
    manager = get_neo4j_manager()
    if not manager.is_connected:
        raise HTTPException(status_code=503, detail="未连接到 Neo4j")

    success = manager.delete_agent(agent_id)
    if success:
        return SyncResponse(success=True, message=f"已删除智能体: {agent_id}")
    return SyncResponse(success=False, message="删除失败")


@router.delete("/clear", response_model=SyncResponse)
async def clear_all_data():
    """
    清空所有数据（危险操作）
    """
    manager = get_neo4j_manager()
    if not manager.is_connected:
        raise HTTPException(status_code=503, detail="未连接到 Neo4j")

    success = manager.clear_all()
    if success:
        return SyncResponse(success=True, message="已清空所有数据")
    return SyncResponse(success=False, message="清空失败")


@router.get("/statistics", response_model=StatisticsResponse)
async def get_statistics():
    """
    获取数据库统计信息
    """
    manager = get_neo4j_manager()
    if not manager.is_connected:
        raise HTTPException(status_code=503, detail="未连接到 Neo4j")

    stats = manager.get_statistics()
    return StatisticsResponse(**stats)


@router.get("/cycles", response_model=CyclesResponse)
async def detect_cycles():
    """
    检测循环引用
    """
    manager = get_neo4j_manager()
    if not manager.is_connected:
        raise HTTPException(status_code=503, detail="未连接到 Neo4j")

    cycles = manager.detect_cycles()
    return CyclesResponse(cycles=cycles, has_cycles=len(cycles) > 0)
