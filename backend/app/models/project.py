from pydantic import BaseModel
from typing import List, Optional, Literal
from datetime import datetime


class Project(BaseModel):
    """项目信息"""
    name: str
    created_at: str
    updated_at: str


class ProjectCreate(BaseModel):
    """创建项目请求"""
    name: str


class ProjectResponse(BaseModel):
    """项目响应"""
    success: bool
    project: Optional[Project] = None
    message: Optional[str] = None


class ProjectListResponse(BaseModel):
    """项目列表响应"""
    projects: List[Project]


class FileNode(BaseModel):
    """文件树节点"""
    name: str
    path: str
    type: Literal['file', 'directory']
    children: Optional[List['FileNode']] = None


class FileTreeResponse(BaseModel):
    """文件树响应"""
    tree: List[FileNode]


class FileContent(BaseModel):
    """文件内容"""
    path: str
    content: str


class FileContentRequest(BaseModel):
    """保存文件请求"""
    content: str


class FileCreateRequest(BaseModel):
    """创建文件/文件夹请求"""
    type: Literal['file', 'directory']
    content: Optional[str] = None  # 文件时可提供初始内容


class FileRenameRequest(BaseModel):
    """重命名请求"""
    new_path: str


class FileResponse(BaseModel):
    """文件操作响应"""
    success: bool
    message: Optional[str] = None
