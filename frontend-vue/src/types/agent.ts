// 数据字段
export interface DataField {
  field: string;
  type: string;
}

// 子智能体配置
export interface SubAgentConfig {
  agentId: string;
  sequence: number;
  dependsOn: string[];
}

// 智能体节点
export interface AgentNode {
  id: string;
  class: string;
  role?: string;                 // 角色描述
  capability: string[];
  dataScope: DataField[];
  subAgentConfigs: SubAgentConfig[];
  _range?: { startLine: number; endLine: number };
  _position?: { x: number; y: number };
}

// 智能体边
export interface AgentEdge {
  source: string;
  target: string;
  type: 'compose' | 'depend';
  sequence?: number;
}

// AST
export interface AST {
  agents: AgentNode[];
  edges: AgentEdge[];
}

// 解析错误
export interface ParseError {
  line: number;
  column: number;
  message: string;
}

// API 格式的智能体节点
export interface AgentNodeAPI {
  id: string;
  class_name: string;
  role?: string | null;          // 角色描述
  capability: string[];
  data_scope: DataField[];
  sub_agent_configs: {
    agent_id: string;
    sequence: number;
    depends_on: string[];
  }[];
  range?: { startLine: number; endLine: number };
  position?: { x: number; y: number };
}

// API 格式的 AST
export interface ASTAPI {
  agents: AgentNodeAPI[];
  edges: AgentEdge[];
}

// API 格式转换为前端格式
export function apiToFrontend(api: AgentNodeAPI): AgentNode {
  return {
    id: api.id,
    class: api.class_name,
    role: api.role || undefined,
    capability: api.capability || [],
    dataScope: api.data_scope || [],
    subAgentConfigs: (api.sub_agent_configs || []).map(c => ({
      agentId: c.agent_id,
      sequence: c.sequence,
      dependsOn: c.depends_on || []
    })),
    _range: api.range,
    _position: api.position,
  };
}

// 前端格式转换为 API 格式
export function frontendToApi(node: AgentNode): AgentNodeAPI {
  return {
    id: node.id,
    class_name: node.class,
    role: node.role || null,
    capability: node.capability,
    data_scope: node.dataScope,
    sub_agent_configs: node.subAgentConfigs.map(c => ({
      agent_id: c.agentId,
      sequence: c.sequence,
      depends_on: c.dependsOn
    })),
    range: node._range,
    position: node._position,
  };
}
