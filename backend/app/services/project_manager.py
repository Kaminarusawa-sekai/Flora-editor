"""
项目和文件管理服务
"""
import os
import json
import shutil
from typing import List, Optional
from datetime import datetime
from pathlib import Path
from app.models.project import Project, FileNode
from app.config import settings
import logging

logger = logging.getLogger(__name__)

# 项目根目录
PROJECTS_ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'projects')


class ProjectManager:
    """项目管理器"""

    def __init__(self):
        # 确保项目根目录存在
        os.makedirs(PROJECTS_ROOT, exist_ok=True)

    def _get_project_path(self, name: str) -> str:
        """获取项目目录路径"""
        return os.path.join(PROJECTS_ROOT, name)

    def _get_project_meta_path(self, name: str) -> str:
        """获取项目元信息文件路径"""
        return os.path.join(self._get_project_path(name), '.project.json')

    def _is_valid_name(self, name: str) -> bool:
        """验证项目/文件名是否合法"""
        # 不允许 .. 和特殊字符
        if not name or '..' in name:
            return False
        # 只允许字母、数字、下划线、中划线
        import re
        return bool(re.match(r'^[a-zA-Z0-9_\-]+$', name))

    def _name_to_label(self, name: str) -> str:
        """将项目名转换为 Neo4j 标签"""
        # 转换为 PascalCase
        parts = name.replace('-', '_').split('_')
        return ''.join(part.capitalize() for part in parts)

    def list_projects(self) -> List[Project]:
        """获取所有项目列表"""
        projects = []
        if not os.path.exists(PROJECTS_ROOT):
            return projects

        for name in os.listdir(PROJECTS_ROOT):
            project_path = self._get_project_path(name)
            meta_path = self._get_project_meta_path(name)

            if os.path.isdir(project_path) and os.path.exists(meta_path):
                try:
                    with open(meta_path, 'r', encoding='utf-8') as f:
                        meta = json.load(f)
                        projects.append(Project(
                            name=meta.get('name', name),
                            created_at=meta.get('created_at', ''),
                            updated_at=meta.get('updated_at', '')
                        ))
                except Exception as e:
                    logger.warning(f"Failed to read project meta {name}: {e}")

        # 按更新时间排序
        projects.sort(key=lambda p: p.updated_at, reverse=True)
        return projects

    def create_project(self, name: str) -> Optional[Project]:
        """创建新项目"""
        if not self._is_valid_name(name):
            logger.error(f"Invalid project name: {name}")
            return None

        project_path = self._get_project_path(name)
        if os.path.exists(project_path):
            logger.error(f"Project already exists: {name}")
            return None

        try:
            # 创建项目目录
            os.makedirs(project_path)

            # 创建元信息文件
            now = datetime.now().isoformat()
            meta = {
                'name': name,
                'created_at': now,
                'updated_at': now,
                'neo4j_label': self._name_to_label(name)
            }

            with open(self._get_project_meta_path(name), 'w', encoding='utf-8') as f:
                json.dump(meta, f, indent=2, ensure_ascii=False)

            logger.info(f"Created project: {name}")
            return Project(name=name, created_at=now, updated_at=now)

        except Exception as e:
            logger.error(f"Failed to create project {name}: {e}")
            # 清理
            if os.path.exists(project_path):
                shutil.rmtree(project_path)
            return None

    def delete_project(self, name: str) -> bool:
        """删除项目"""
        project_path = self._get_project_path(name)
        if not os.path.exists(project_path):
            logger.error(f"Project not found: {name}")
            return False

        try:
            shutil.rmtree(project_path)
            logger.info(f"Deleted project: {name}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete project {name}: {e}")
            return False

    def get_project(self, name: str) -> Optional[Project]:
        """获取项目信息"""
        meta_path = self._get_project_meta_path(name)
        if not os.path.exists(meta_path):
            return None

        try:
            with open(meta_path, 'r', encoding='utf-8') as f:
                meta = json.load(f)
                return Project(
                    name=meta.get('name', name),
                    created_at=meta.get('created_at', ''),
                    updated_at=meta.get('updated_at', '')
                )
        except Exception as e:
            logger.error(f"Failed to read project {name}: {e}")
            return None

    def get_neo4j_label(self, name: str) -> Optional[str]:
        """获取项目的 Neo4j 标签"""
        meta_path = self._get_project_meta_path(name)
        if not os.path.exists(meta_path):
            return None

        try:
            with open(meta_path, 'r', encoding='utf-8') as f:
                meta = json.load(f)
                return meta.get('neo4j_label', self._name_to_label(name))
        except Exception as e:
            logger.error(f"Failed to read project label {name}: {e}")
            return self._name_to_label(name)

    def update_project_time(self, name: str):
        """更新项目修改时间"""
        meta_path = self._get_project_meta_path(name)
        if not os.path.exists(meta_path):
            return

        try:
            with open(meta_path, 'r', encoding='utf-8') as f:
                meta = json.load(f)

            meta['updated_at'] = datetime.now().isoformat()

            with open(meta_path, 'w', encoding='utf-8') as f:
                json.dump(meta, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to update project time {name}: {e}")


class FileManager:
    """文件管理器"""

    def __init__(self, project_manager: ProjectManager):
        self.project_manager = project_manager

    def _get_full_path(self, project_name: str, relative_path: str) -> Optional[str]:
        """获取文件完整路径，并验证安全性"""
        project_path = self.project_manager._get_project_path(project_name)
        if not os.path.exists(project_path):
            return None

        # 规范化路径，防止路径遍历攻击
        full_path = os.path.normpath(os.path.join(project_path, relative_path))

        # 确保路径在项目目录内
        if not full_path.startswith(os.path.normpath(project_path)):
            logger.error(f"Path traversal attempt: {relative_path}")
            return None

        return full_path

    def _build_file_tree(self, dir_path: str, base_path: str = '') -> List[FileNode]:
        """递归构建文件树"""
        nodes = []

        try:
            items = sorted(os.listdir(dir_path))
        except Exception as e:
            logger.error(f"Failed to list directory {dir_path}: {e}")
            return nodes

        # 先处理目录，再处理文件
        dirs = []
        files = []

        for item in items:
            # 跳过隐藏文件和 .project.json
            if item.startswith('.'):
                continue

            item_path = os.path.join(dir_path, item)
            relative_path = os.path.join(base_path, item) if base_path else item

            if os.path.isdir(item_path):
                dirs.append((item, item_path, relative_path))
            else:
                files.append((item, item_path, relative_path))

        # 添加目录
        for item, item_path, relative_path in dirs:
            children = self._build_file_tree(item_path, relative_path)
            nodes.append(FileNode(
                name=item,
                path=relative_path.replace('\\', '/'),
                type='directory',
                children=children
            ))

        # 添加文件
        for item, item_path, relative_path in files:
            nodes.append(FileNode(
                name=item,
                path=relative_path.replace('\\', '/'),
                type='file'
            ))

        return nodes

    def get_file_tree(self, project_name: str) -> List[FileNode]:
        """获取项目文件树"""
        project_path = self.project_manager._get_project_path(project_name)
        if not os.path.exists(project_path):
            return []

        return self._build_file_tree(project_path)

    def read_file(self, project_name: str, relative_path: str) -> Optional[str]:
        """读取文件内容"""
        full_path = self._get_full_path(project_name, relative_path)
        if not full_path or not os.path.isfile(full_path):
            return None

        try:
            with open(full_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to read file {relative_path}: {e}")
            return None

    def write_file(self, project_name: str, relative_path: str, content: str) -> bool:
        """写入文件内容"""
        full_path = self._get_full_path(project_name, relative_path)
        if not full_path:
            return False

        try:
            # 确保父目录存在
            os.makedirs(os.path.dirname(full_path), exist_ok=True)

            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)

            # 更新项目修改时间
            self.project_manager.update_project_time(project_name)

            logger.info(f"Saved file: {project_name}/{relative_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to write file {relative_path}: {e}")
            return False

    def create_file(self, project_name: str, relative_path: str, is_directory: bool = False, content: str = '') -> bool:
        """创建文件或目录"""
        full_path = self._get_full_path(project_name, relative_path)
        if not full_path:
            # 项目不存在，尝试创建路径
            project_path = self.project_manager._get_project_path(project_name)
            if not os.path.exists(project_path):
                return False
            full_path = os.path.normpath(os.path.join(project_path, relative_path))

        if os.path.exists(full_path):
            logger.error(f"File already exists: {relative_path}")
            return False

        try:
            if is_directory:
                os.makedirs(full_path)
            else:
                # 确保父目录存在
                os.makedirs(os.path.dirname(full_path), exist_ok=True)
                with open(full_path, 'w', encoding='utf-8') as f:
                    f.write(content)

            # 更新项目修改时间
            self.project_manager.update_project_time(project_name)

            logger.info(f"Created {'directory' if is_directory else 'file'}: {project_name}/{relative_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to create {relative_path}: {e}")
            return False

    def delete_file(self, project_name: str, relative_path: str) -> bool:
        """删除文件或目录"""
        full_path = self._get_full_path(project_name, relative_path)
        if not full_path or not os.path.exists(full_path):
            return False

        try:
            if os.path.isdir(full_path):
                shutil.rmtree(full_path)
            else:
                os.remove(full_path)

            # 更新项目修改时间
            self.project_manager.update_project_time(project_name)

            logger.info(f"Deleted: {project_name}/{relative_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete {relative_path}: {e}")
            return False

    def rename_file(self, project_name: str, old_path: str, new_path: str) -> bool:
        """重命名/移动文件或目录"""
        old_full_path = self._get_full_path(project_name, old_path)
        new_full_path = self._get_full_path(project_name, new_path)

        if not old_full_path or not os.path.exists(old_full_path):
            return False

        if not new_full_path:
            return False

        if os.path.exists(new_full_path):
            logger.error(f"Target already exists: {new_path}")
            return False

        try:
            # 确保目标父目录存在
            os.makedirs(os.path.dirname(new_full_path), exist_ok=True)
            shutil.move(old_full_path, new_full_path)

            # 更新项目修改时间
            self.project_manager.update_project_time(project_name)

            logger.info(f"Renamed: {project_name}/{old_path} -> {new_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to rename {old_path}: {e}")
            return False


# 单例
_project_manager: Optional[ProjectManager] = None
_file_manager: Optional[FileManager] = None


def get_project_manager() -> ProjectManager:
    """获取项目管理器单例"""
    global _project_manager
    if _project_manager is None:
        _project_manager = ProjectManager()
    return _project_manager


def get_file_manager() -> FileManager:
    """获取文件管理器单例"""
    global _file_manager
    if _file_manager is None:
        _file_manager = FileManager(get_project_manager())
    return _file_manager
