import { defineStore } from 'pinia';
import type { AgentNode, AgentEdge, AST } from '@/types/agent';

// 项目信息
export interface Project {
  name: string;
  created_at: string;
  updated_at: string;
}

// 文件树节点
export interface FileNode {
  name: string;
  path: string;
  type: 'file' | 'directory';
  children?: FileNode[];
}

// 打开的文件
export interface OpenFile {
  path: string;
  content: string;
  originalContent: string;
  isModified: boolean;
}

// DSL 文件 AST 信息
export interface DslFileAST {
  path: string;
  ast: AST | null;
  agents: AgentNode[];
  edges: AgentEdge[];
}

interface ProjectState {
  currentProject: string | null;
  projects: Project[];
  fileTree: FileNode[];
  currentFile: string | null;
  currentFileContent: string;
  isLoading: boolean;
  error: string | null;
  // 多文件支持
  openFiles: OpenFile[];
  activeFileIndex: number;
  // 项目级 AST（所有 DSL 文件合并）
  projectDslFiles: DslFileAST[];
  projectAgents: AgentNode[];
  projectEdges: AgentEdge[];
}

export const useProjectStore = defineStore('project', {
  state: (): ProjectState => ({
    currentProject: null,
    projects: [],
    fileTree: [],
    currentFile: null,
    currentFileContent: '',
    isLoading: false,
    error: null,
    // 多文件支持
    openFiles: [],
    activeFileIndex: -1,
    // 项目级 AST
    projectDslFiles: [],
    projectAgents: [],
    projectEdges: [],
  }),

  getters: {
    // 是否有项目
    hasProjects: (state): boolean => state.projects.length > 0,

    // 当前项目信息
    currentProjectInfo: (state): Project | undefined => {
      return state.projects.find(p => p.name === state.currentProject);
    },

    // 当前文件是否为 DSL 文件
    isDslFile: (state): boolean => {
      return state.currentFile?.endsWith('.dsl') || false;
    },

    // 当前活动文件
    activeFile: (state): OpenFile | null => {
      if (state.activeFileIndex >= 0 && state.activeFileIndex < state.openFiles.length) {
        return state.openFiles[state.activeFileIndex];
      }
      return null;
    },

    // 获取所有打开的 DSL 文件
    openDslFiles: (state): OpenFile[] => {
      return state.openFiles.filter(f => f.path.endsWith('.dsl'));
    },

    // 是否有未保存的文件
    hasUnsavedFiles: (state): boolean => {
      return state.openFiles.some(f => f.isModified);
    },

    // 获取所有 DSL 文件路径
    allDslFilePaths: (state): string[] => {
      return state.projectDslFiles.map(f => f.path);
    },

    // 根据 agent ID 获取其来源文件
    getAgentSourceFile: (state) => (agentId: string): string | null => {
      for (const dslFile of state.projectDslFiles) {
        if (dslFile.agents.some(a => a.id === agentId)) {
          return dslFile.path;
        }
      }
      return null;
    },
  },

  actions: {
    // 设置加载状态
    setLoading(loading: boolean) {
      this.isLoading = loading;
    },

    // 设置错误
    setError(error: string | null) {
      this.error = error;
    },

    // 设置项目列表
    setProjects(projects: Project[]) {
      this.projects = projects;
    },

    // 设置当前项目
    setCurrentProject(name: string | null) {
      this.currentProject = name;
      // 切换项目时清空文件状态
      this.currentFile = null;
      this.currentFileContent = '';
      this.fileTree = [];
    },

    // 设置文件树
    setFileTree(tree: FileNode[]) {
      this.fileTree = tree;
    },

    // 设置当前文件
    setCurrentFile(path: string | null, content: string = '') {
      this.currentFile = path;
      this.currentFileContent = content;
    },

    // 更新当前文件内容
    updateCurrentFileContent(content: string) {
      this.currentFileContent = content;
      // 同步更新 openFiles 中的内容
      if (this.activeFileIndex >= 0) {
        const file = this.openFiles[this.activeFileIndex];
        if (file) {
          file.content = content;
          file.isModified = content !== file.originalContent;
        }
      }
    },

    // 打开文件（添加到标签栏）
    openFile(path: string, content: string) {
      // 检查是否已打开
      const existingIndex = this.openFiles.findIndex(f => f.path === path);
      if (existingIndex >= 0) {
        // 已打开，切换到该标签
        this.activeFileIndex = existingIndex;
      } else {
        // 新打开
        this.openFiles.push({
          path,
          content,
          originalContent: content,
          isModified: false,
        });
        this.activeFileIndex = this.openFiles.length - 1;
      }
      // 同步旧的状态
      this.currentFile = path;
      this.currentFileContent = this.openFiles[this.activeFileIndex].content;
    },

    // 关闭文件
    closeFile(path: string) {
      const index = this.openFiles.findIndex(f => f.path === path);
      if (index < 0) return;

      this.openFiles.splice(index, 1);

      // 调整活动索引
      if (this.openFiles.length === 0) {
        this.activeFileIndex = -1;
        this.currentFile = null;
        this.currentFileContent = '';
      } else if (index <= this.activeFileIndex) {
        this.activeFileIndex = Math.max(0, this.activeFileIndex - 1);
        const activeFile = this.openFiles[this.activeFileIndex];
        this.currentFile = activeFile.path;
        this.currentFileContent = activeFile.content;
      }
    },

    // 切换到指定文件
    switchToFile(path: string) {
      const index = this.openFiles.findIndex(f => f.path === path);
      if (index >= 0) {
        this.activeFileIndex = index;
        const file = this.openFiles[index];
        this.currentFile = file.path;
        this.currentFileContent = file.content;
      }
    },

    // 标记文件已保存
    markFileSaved(path: string, content: string) {
      const file = this.openFiles.find(f => f.path === path);
      if (file) {
        file.originalContent = content;
        file.content = content;
        file.isModified = false;
      }
    },

    // 获取文件名
    getFileName(path: string): string {
      const parts = path.split('/');
      return parts[parts.length - 1];
    },

    // 添加项目到列表
    addProject(project: Project) {
      this.projects.unshift(project);
    },

    // 从列表移除项目
    removeProject(name: string) {
      this.projects = this.projects.filter(p => p.name !== name);
      if (this.currentProject === name) {
        this.currentProject = this.projects.length > 0 ? this.projects[0].name : null;
      }
    },

    // 设置项目级 DSL 文件列表
    setProjectDslFiles(files: DslFileAST[]) {
      this.projectDslFiles = files;
      // 合并所有 agents 和 edges
      this.projectAgents = [];
      this.projectEdges = [];
      for (const file of files) {
        this.projectAgents.push(...file.agents);
        this.projectEdges.push(...file.edges);
      }
    },

    // 更新单个 DSL 文件的 AST
    updateDslFileAST(path: string, ast: AST | null) {
      const index = this.projectDslFiles.findIndex(f => f.path === path);
      if (index >= 0) {
        this.projectDslFiles[index] = {
          path,
          ast,
          agents: ast?.agents || [],
          edges: ast?.edges || [],
        };
      } else {
        this.projectDslFiles.push({
          path,
          ast,
          agents: ast?.agents || [],
          edges: ast?.edges || [],
        });
      }
      // 重新合并
      this.projectAgents = [];
      this.projectEdges = [];
      for (const file of this.projectDslFiles) {
        this.projectAgents.push(...file.agents);
        this.projectEdges.push(...file.edges);
      }
    },

    // 清空项目级 AST
    clearProjectAST() {
      this.projectDslFiles = [];
      this.projectAgents = [];
      this.projectEdges = [];
    },

    // 重置状态
    reset() {
      this.$reset();
    },
  },
});
