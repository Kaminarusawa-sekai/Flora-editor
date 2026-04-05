import { defineStore } from 'pinia';
import type { AgentNode, AgentEdge, AST, ParseError, SubAgentConfig } from '@/types/agent';

// 历史记录快照
interface HistorySnapshot {
  agents: AgentNode[];
  edges: AgentEdge[];
}

interface ASTState {
  agents: AgentNode[];
  edges: AgentEdge[];
  activeNodeId: string | null;
  parseErrors: ParseError[];
  isDirty: boolean;
  // 历史记录
  history: HistorySnapshot[];
  historyIndex: number;
  maxHistorySize: number;
}

// 深拷贝函数
function deepClone<T>(obj: T): T {
  return JSON.parse(JSON.stringify(obj));
}

export const useASTStore = defineStore('ast', {
  state: (): ASTState => ({
    agents: [],
    edges: [],
    activeNodeId: null,
    parseErrors: [],
    isDirty: false,
    // 历史记录
    history: [],
    historyIndex: -1,
    maxHistorySize: 50,
  }),

  getters: {
    // 获取当前活动节点
    activeAgent: (state): AgentNode | undefined => {
      return state.agents.find(a => a.id === state.activeNodeId);
    },

    // 获取节点的子智能体配置
    getSubAgentConfigs: (state) => (nodeId: string): SubAgentConfig[] => {
      const agent = state.agents.find(a => a.id === nodeId);
      return agent?.subAgentConfigs || [];
    },

    // 获取按顺序排列的子智能体
    getSortedSubAgents: (state) => (nodeId: string): SubAgentConfig[] => {
      const configs = state.agents.find(a => a.id === nodeId)?.subAgentConfigs || [];
      return [...configs].sort((a, b) => a.sequence - b.sequence);
    },

    // 获取所有节点 ID
    allNodeIds: (state): string[] => {
      return state.agents.map(a => a.id);
    },

    // 是否可以撤销
    canUndo: (state): boolean => {
      return state.historyIndex > 0;
    },

    // 是否可以重做
    canRedo: (state): boolean => {
      return state.historyIndex < state.history.length - 1;
    },
  },

  actions: {
    // 保存当前状态到历史记录
    saveToHistory() {
      const snapshot: HistorySnapshot = {
        agents: deepClone(this.agents),
        edges: deepClone(this.edges),
      };

      // 如果当前不在历史末尾，删除后面的记录
      if (this.historyIndex < this.history.length - 1) {
        this.history = this.history.slice(0, this.historyIndex + 1);
      }

      // 添加新快照
      this.history.push(snapshot);

      // 限制历史记录大小
      if (this.history.length > this.maxHistorySize) {
        this.history.shift();
      } else {
        this.historyIndex++;
      }
    },

    // 撤销
    undo() {
      if (this.historyIndex > 0) {
        this.historyIndex--;
        const snapshot = this.history[this.historyIndex];
        this.agents = deepClone(snapshot.agents);
        this.edges = deepClone(snapshot.edges);
        this.isDirty = true;
      }
    },

    // 重做
    redo() {
      if (this.historyIndex < this.history.length - 1) {
        this.historyIndex++;
        const snapshot = this.history[this.historyIndex];
        this.agents = deepClone(snapshot.agents);
        this.edges = deepClone(snapshot.edges);
        this.isDirty = true;
      }
    },

    // 清空历史记录
    clearHistory() {
      this.history = [];
      this.historyIndex = -1;
    },

    setAST(ast: AST) {
      // 保存到历史记录（仅当有变化时）
      if (this.agents.length > 0 || this.edges.length > 0) {
        this.saveToHistory();
      }
      this.agents = ast.agents;
      this.edges = ast.edges;
      this.parseErrors = [];
      this.isDirty = false;
      // 保存新状态
      this.saveToHistory();
    },

    setAgents(agents: AgentNode[]) {
      this.saveToHistory();
      this.agents = agents;
      this.isDirty = true;
    },

    setEdges(edges: AgentEdge[]) {
      this.saveToHistory();
      this.edges = edges;
      this.isDirty = true;
    },

    updateAgent(id: string, updates: Partial<AgentNode>) {
      const index = this.agents.findIndex(a => a.id === id);
      if (index !== -1) {
        this.saveToHistory();
        this.agents[index] = { ...this.agents[index], ...updates };
        this.isDirty = true;
      }
    },

    addAgent(agent: AgentNode) {
      this.saveToHistory();
      this.agents.push(agent);
      this.isDirty = true;
    },

    removeAgent(id: string) {
      this.saveToHistory();
      this.agents = this.agents.filter(a => a.id !== id);
      this.edges = this.edges.filter(e => e.source !== id && e.target !== id);
      // 从其他节点的子智能体配置中移除
      this.agents.forEach(agent => {
        agent.subAgentConfigs = agent.subAgentConfigs.filter(c => c.agentId !== id);
      });
      if (this.activeNodeId === id) {
        this.activeNodeId = null;
      }
      this.isDirty = true;
    },

    // 更新子智能体配置
    updateSubAgentConfig(parentId: string, agentId: string, updates: Partial<SubAgentConfig>) {
      const parent = this.agents.find(a => a.id === parentId);
      if (parent) {
        const configIndex = parent.subAgentConfigs.findIndex(c => c.agentId === agentId);
        if (configIndex !== -1) {
          this.saveToHistory();
          parent.subAgentConfigs[configIndex] = {
            ...parent.subAgentConfigs[configIndex],
            ...updates
          };
          this.isDirty = true;
        }
      }
    },

    // 添加子智能体
    addSubAgent(parentId: string, config: SubAgentConfig) {
      const parent = this.agents.find(a => a.id === parentId);
      if (parent) {
        this.saveToHistory();
        parent.subAgentConfigs.push(config);
        // 同时添加边
        this.edges.push({
          source: parentId,
          target: config.agentId,
          type: 'compose',
          sequence: config.sequence
        });
        this.isDirty = true;
      }
    },

    // 移除子智能体
    removeSubAgent(parentId: string, agentId: string) {
      const parent = this.agents.find(a => a.id === parentId);
      if (parent) {
        this.saveToHistory();
        parent.subAgentConfigs = parent.subAgentConfigs.filter(c => c.agentId !== agentId);
        this.edges = this.edges.filter(e => !(e.source === parentId && e.target === agentId));
        this.isDirty = true;
      }
    },

    addEdge(edge: AgentEdge) {
      this.saveToHistory();
      this.edges.push(edge);
      this.isDirty = true;
    },

    removeEdge(source: string, target: string) {
      this.saveToHistory();
      this.edges = this.edges.filter(e => !(e.source === source && e.target === target));
      this.isDirty = true;
    },

    setActiveNode(id: string | null) {
      this.activeNodeId = id;
    },

    setParseErrors(errors: ParseError[]) {
      this.parseErrors = errors;
    },

    reset() {
      this.clearHistory();
      this.$reset();
    },
  },
});
