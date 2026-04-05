import axios from 'axios';
import type { AST, ASTAPI, AgentNode, AgentEdge, ParseError } from '@/types/agent';
import { apiToFrontend, frontendToApi } from '@/types/agent';

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
});

// DSL 解析
export async function parseDSL(code: string): Promise<{ ast: AST | null; errors: ParseError[] }> {
  const response = await api.post('/parse', { code });
  const data = response.data;

  if (data.ast) {
    return {
      ast: {
        agents: data.ast.agents.map(apiToFrontend),
        edges: data.ast.edges,
      },
      errors: data.errors || [],
    };
  }

  return { ast: null, errors: data.errors || [] };
}

// 代码生成
export async function generateDSL(ast: AST): Promise<string> {
  const apiAST: ASTAPI = {
    agents: ast.agents.map(frontendToApi),
    edges: ast.edges,
  };
  const response = await api.post('/generate', { ast: apiAST });
  return response.data.code;
}

// Neo4j 连接
export async function connectNeo4j(): Promise<{ connected: boolean }> {
  const response = await api.get('/neo4j/connect');
  return response.data;
}

export async function disconnectNeo4j(): Promise<void> {
  await api.get('/neo4j/disconnect');
}

export async function getNeo4jStatus(): Promise<{ connected: boolean }> {
  const response = await api.get('/neo4j/status');
  return response.data;
}

// 获取拓扑
export async function getTopology(): Promise<AST | null> {
  const response = await api.get('/neo4j/topology');
  if (response.data.ast) {
    return {
      agents: response.data.ast.agents.map(apiToFrontend),
      edges: response.data.ast.edges,
    };
  }
  return null;
}

// 同步到 Neo4j
export async function syncToNeo4j(ast: AST): Promise<{ success: boolean; message?: string }> {
  const apiAST: ASTAPI = {
    agents: ast.agents.map(frontendToApi),
    edges: ast.edges,
  };
  const response = await api.post('/neo4j/sync', { ast: apiAST });
  return response.data;
}

// 删除智能体
export async function deleteAgentFromNeo4j(agentId: string): Promise<{ success: boolean }> {
  const response = await api.delete(`/neo4j/agent/${agentId}`);
  return response.data;
}

// 清空数据
export async function clearNeo4jData(): Promise<{ success: boolean }> {
  const response = await api.delete('/neo4j/clear');
  return response.data;
}

// 获取统计
export async function getNeo4jStatistics(): Promise<{ node_count: number; edge_count: number }> {
  const response = await api.get('/neo4j/statistics');
  return response.data;
}

// 检测循环
export async function detectCycles(): Promise<{ cycles: string[][]; has_cycles: boolean }> {
  const response = await api.get('/neo4j/cycles');
  return response.data;
}

// AI 分析
export async function analyzeFiles(files: File[]): Promise<{
  metadata: {
    files: string[];
    entities: any[];
    relationships: any[];
    suggested_agents: any[];
  };
  message: string;
}> {
  const formData = new FormData();
  files.forEach(file => formData.append('files', file));
  const response = await api.post('/ai/analyze', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

// AI 生成
export async function generateAgents(metadata: any): Promise<{ ast: AST | null; code: string }> {
  const response = await api.post('/ai/generate', { metadata });
  if (response.data.ast) {
    return {
      ast: {
        agents: response.data.ast.agents.map(apiToFrontend),
        edges: response.data.ast.edges,
      },
      code: response.data.code,
    };
  }
  return { ast: null, code: response.data.code || '' };
}

// AI 状态
export async function getAIStatus(): Promise<{ available: boolean; provider: string }> {
  const response = await api.get('/ai/status');
  return response.data;
}

// ==================== 项目管理 ====================

import type { Project, FileNode } from '@/stores/projectStore';

// 获取项目列表
export async function getProjects(): Promise<Project[]> {
  const response = await api.get('/projects');
  return response.data.projects;
}

// 创建项目
export async function createProject(name: string): Promise<{ success: boolean; project?: Project; message?: string }> {
  const response = await api.post('/projects', { name });
  return response.data;
}

// 删除项目
export async function deleteProject(name: string): Promise<{ success: boolean; message?: string }> {
  const response = await api.delete(`/projects/${encodeURIComponent(name)}`);
  return response.data;
}

// ==================== 文件管理 ====================

// 获取文件树
export async function getFileTree(projectName: string): Promise<FileNode[]> {
  const response = await api.get(`/projects/${encodeURIComponent(projectName)}/files`);
  return response.data.tree;
}

// 读取文件
export async function readFile(projectName: string, filePath: string): Promise<{ path: string; content: string }> {
  const response = await api.get(`/projects/${encodeURIComponent(projectName)}/files/${filePath}`);
  return response.data;
}

// 创建文件或文件夹
export async function createFile(
  projectName: string,
  filePath: string,
  type: 'file' | 'directory',
  content: string = ''
): Promise<{ success: boolean; message?: string }> {
  const response = await api.post(`/projects/${encodeURIComponent(projectName)}/files/${filePath}`, {
    type,
    content,
  });
  return response.data;
}

// 保存文件
export async function saveFile(
  projectName: string,
  filePath: string,
  content: string
): Promise<{ success: boolean; message?: string }> {
  const response = await api.put(`/projects/${encodeURIComponent(projectName)}/files/${filePath}`, {
    content,
  });
  return response.data;
}

// 删除文件或文件夹
export async function deleteFile(
  projectName: string,
  filePath: string
): Promise<{ success: boolean; message?: string }> {
  const response = await api.delete(`/projects/${encodeURIComponent(projectName)}/files/${filePath}`);
  return response.data;
}

// 重命名文件或文件夹
export async function renameFile(
  projectName: string,
  oldPath: string,
  newPath: string
): Promise<{ success: boolean; message?: string }> {
  const response = await api.patch(`/projects/${encodeURIComponent(projectName)}/files/${oldPath}`, {
    new_path: newPath,
  });
  return response.data;
}

// ==================== 项目 Neo4j 同步 ====================

// 同步项目到 Neo4j
export async function syncProjectToNeo4j(projectName: string): Promise<{ success: boolean; message?: string }> {
  const response = await api.post(`/projects/${encodeURIComponent(projectName)}/neo4j/sync`);
  return response.data;
}

// 获取项目拓扑
export async function getProjectTopology(projectName: string): Promise<AST | null> {
  const response = await api.get(`/projects/${encodeURIComponent(projectName)}/neo4j/topology`);
  if (response.data.ast) {
    return {
      agents: response.data.ast.agents.map(apiToFrontend),
      edges: response.data.ast.edges,
    };
  }
  return null;
}

// 清空项目 Neo4j 数据
export async function clearProjectNeo4j(projectName: string): Promise<{ success: boolean; message?: string }> {
  const response = await api.delete(`/projects/${encodeURIComponent(projectName)}/neo4j/clear`);
  return response.data;
}

// 获取项目所有 DSL 文件列表
export async function getProjectDslFiles(projectName: string): Promise<string[]> {
  const tree = await getFileTree(projectName);
  const dslFiles: string[] = [];

  function collectDslFiles(nodes: FileNode[]) {
    for (const node of nodes) {
      if (node.type === 'file' && node.name.endsWith('.dsl')) {
        dslFiles.push(node.path);
      } else if (node.type === 'directory' && node.children) {
        collectDslFiles(node.children);
      }
    }
  }

  collectDslFiles(tree);
  return dslFiles;
}

// 获取项目所有 DSL 文件的合并 AST
export async function getProjectAllDslAST(projectName: string): Promise<{
  files: Array<{ path: string; ast: AST | null; errors: ParseError[] }>;
  mergedAST: AST;
}> {
  const dslFiles = await getProjectDslFiles(projectName);
  const files: Array<{ path: string; ast: AST | null; errors: ParseError[] }> = [];
  const mergedAgents: AgentNode[] = [];
  const mergedEdges: AgentEdge[] = [];

  for (const filePath of dslFiles) {
    try {
      const { content } = await readFile(projectName, filePath);
      const { ast, errors } = await parseDSL(content);

      files.push({ path: filePath, ast, errors });

      if (ast) {
        // 为每个 agent 添加来源文件信息
        ast.agents.forEach(agent => {
          (agent as any)._sourceFile = filePath;
          mergedAgents.push(agent);
        });
        mergedEdges.push(...ast.edges);
      }
    } catch (error) {
      console.error(`解析文件 ${filePath} 失败:`, error);
      files.push({ path: filePath, ast: null, errors: [{ line: 1, column: 1, message: '文件读取失败' }] });
    }
  }

  return {
    files,
    mergedAST: { agents: mergedAgents, edges: mergedEdges },
  };
}
