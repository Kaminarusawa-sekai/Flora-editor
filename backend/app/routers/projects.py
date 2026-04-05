"""
项目和文件管理 API 路由
"""
from fastapi import APIRouter, HTTPException, Path, Query
from typing import Optional
from app.models.project import (
    Project, ProjectCreate, ProjectResponse, ProjectListResponse,
    FileNode, FileTreeResponse, FileContent, FileContentRequest,
    FileCreateRequest, FileRenameRequest, FileResponse
)
from app.models.agent import AST
from app.services.project_manager import get_project_manager, get_file_manager
from app.services.neo4j_manager import get_neo4j_manager
from app.services.dsl_parser import get_parser
import os
import logging

router = APIRouter()
logger = logging.getLogger(__name__)


# ==================== 项目管理 ====================

@router.get("", response_model=ProjectListResponse)
async def list_projects():
    """获取所有项目列表"""
    manager = get_project_manager()
    projects = manager.list_projects()
    return ProjectListResponse(projects=projects)


@router.post("", response_model=ProjectResponse)
async def create_project(request: ProjectCreate):
    """创建新项目"""
    manager = get_project_manager()

    # 验证项目名
    if not request.name or len(request.name) < 1:
        return ProjectResponse(success=False, message="项目名不能为空")

    if len(request.name) > 50:
        return ProjectResponse(success=False, message="项目名过长")

    project = manager.create_project(request.name)
    if project:
        return ProjectResponse(success=True, project=project, message="项目创建成功")
    return ProjectResponse(success=False, message="项目创建失败，可能已存在同名项目")


@router.delete("/{project_name}", response_model=ProjectResponse)
async def delete_project(project_name: str = Path(..., description="项目名称")):
    """删除项目"""
    manager = get_project_manager()

    # 同时清理 Neo4j 中的数据
    neo4j_manager = get_neo4j_manager()
    if neo4j_manager.is_connected:
        label = manager.get_neo4j_label(project_name)
        if label:
            try:
                neo4j_manager.clear_project(label)
            except Exception as e:
                logger.warning(f"Failed to clear Neo4j data for project {project_name}: {e}")

    if manager.delete_project(project_name):
        return ProjectResponse(success=True, message="项目已删除")
    return ProjectResponse(success=False, message="项目删除失败")


# ==================== 文件管理 ====================

@router.get("/{project_name}/files", response_model=FileTreeResponse)
async def get_file_tree(project_name: str = Path(..., description="项目名称")):
    """获取项目文件树"""
    project_manager = get_project_manager()
    if not project_manager.get_project(project_name):
        raise HTTPException(status_code=404, detail="项目不存在")

    file_manager = get_file_manager()
    tree = file_manager.get_file_tree(project_name)
    return FileTreeResponse(tree=tree)


@router.get("/{project_name}/files/{file_path:path}", response_model=FileContent)
async def read_file(
    project_name: str = Path(..., description="项目名称"),
    file_path: str = Path(..., description="文件路径")
):
    """读取文件内容"""
    file_manager = get_file_manager()
    content = file_manager.read_file(project_name, file_path)

    if content is None:
        raise HTTPException(status_code=404, detail="文件不存在")

    return FileContent(path=file_path, content=content)


@router.post("/{project_name}/files/{file_path:path}", response_model=FileResponse)
async def create_file(
    request: FileCreateRequest,
    project_name: str = Path(..., description="项目名称"),
    file_path: str = Path(..., description="文件路径")
):
    """创建文件或文件夹"""
    project_manager = get_project_manager()
    if not project_manager.get_project(project_name):
        raise HTTPException(status_code=404, detail="项目不存在")

    file_manager = get_file_manager()
    is_directory = request.type == 'directory'
    content = request.content or ''

    if file_manager.create_file(project_name, file_path, is_directory, content):
        return FileResponse(success=True, message=f"{'文件夹' if is_directory else '文件'}创建成功")
    return FileResponse(success=False, message="创建失败，可能已存在同名文件")


@router.put("/{project_name}/files/{file_path:path}", response_model=FileResponse)
async def save_file(
    request: FileContentRequest,
    project_name: str = Path(..., description="项目名称"),
    file_path: str = Path(..., description="文件路径")
):
    """保存文件内容"""
    file_manager = get_file_manager()

    if file_manager.write_file(project_name, file_path, request.content):
        return FileResponse(success=True, message="文件已保存")
    return FileResponse(success=False, message="保存失败")


@router.delete("/{project_name}/files/{file_path:path}", response_model=FileResponse)
async def delete_file(
    project_name: str = Path(..., description="项目名称"),
    file_path: str = Path(..., description="文件路径")
):
    """删除文件或文件夹"""
    file_manager = get_file_manager()

    if file_manager.delete_file(project_name, file_path):
        return FileResponse(success=True, message="已删除")
    return FileResponse(success=False, message="删除失败")


@router.patch("/{project_name}/files/{file_path:path}", response_model=FileResponse)
async def rename_file(
    request: FileRenameRequest,
    project_name: str = Path(..., description="项目名称"),
    file_path: str = Path(..., description="文件路径")
):
    """重命名/移动文件或文件夹"""
    file_manager = get_file_manager()

    if file_manager.rename_file(project_name, file_path, request.new_path):
        return FileResponse(success=True, message="重命名成功")
    return FileResponse(success=False, message="重命名失败")


# ==================== Neo4j 同步 (按项目) ====================

class SyncResponse(ProjectResponse):
    pass


@router.post("/{project_name}/neo4j/sync", response_model=SyncResponse)
async def sync_project_to_neo4j(project_name: str = Path(..., description="项目名称")):
    """同步项目到 Neo4j"""
    project_manager = get_project_manager()
    project = project_manager.get_project(project_name)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    neo4j_manager = get_neo4j_manager()
    if not neo4j_manager.is_connected:
        raise HTTPException(status_code=503, detail="未连接到 Neo4j")

    # 获取项目标签
    label = project_manager.get_neo4j_label(project_name)

    # 收集所有 DSL 文件
    file_manager = get_file_manager()
    all_agents = []
    all_edges = []
    parser = get_parser()

    def collect_dsl_files(tree, project_name):
        """递归收集所有 DSL 文件"""
        for node in tree:
            if node.type == 'directory' and node.children:
                collect_dsl_files(node.children, project_name)
            elif node.type == 'file' and node.name.endswith('.dsl'):
                content = file_manager.read_file(project_name, node.path)
                if content:
                    ast, errors = parser.parse(content)
                    if ast and not errors:
                        all_agents.extend(ast.agents)
                        all_edges.extend(ast.edges)

    tree = file_manager.get_file_tree(project_name)
    collect_dsl_files(tree, project_name)

    if not all_agents:
        return SyncResponse(success=True, message="项目中没有有效的智能体定义")

    # 合并 AST
    from app.models.agent import AST as ASTModel
    merged_ast = ASTModel(agents=all_agents, edges=all_edges)

    # 同步到 Neo4j (使用项目标签)
    success = neo4j_manager.save_topology_with_label(merged_ast, label)

    if success:
        return SyncResponse(success=True, message=f"同步成功: {len(all_agents)} 个智能体")
    return SyncResponse(success=False, message="同步失败")


@router.get("/{project_name}/neo4j/topology")
async def get_project_topology(project_name: str = Path(..., description="项目名称")):
    """获取项目拓扑"""
    project_manager = get_project_manager()
    project = project_manager.get_project(project_name)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    neo4j_manager = get_neo4j_manager()
    if not neo4j_manager.is_connected:
        raise HTTPException(status_code=503, detail="未连接到 Neo4j")

    label = project_manager.get_neo4j_label(project_name)
    ast = neo4j_manager.load_topology_with_label(label)

    return {"ast": ast}


@router.delete("/{project_name}/neo4j/clear", response_model=SyncResponse)
async def clear_project_neo4j(project_name: str = Path(..., description="项目名称")):
    """清空项目在 Neo4j 中的数据"""
    project_manager = get_project_manager()
    project = project_manager.get_project(project_name)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    neo4j_manager = get_neo4j_manager()
    if not neo4j_manager.is_connected:
        raise HTTPException(status_code=503, detail="未连接到 Neo4j")

    label = project_manager.get_neo4j_label(project_name)
    success = neo4j_manager.clear_project(label)

    if success:
        return SyncResponse(success=True, message="已清空项目数据")
    return SyncResponse(success=False, message="清空失败")
