Class: Agent
ID: agent_a
Capability:
> First agent
DataScope:
- field1 # 类型: String
- ssfffs # 类型: String
- s12312 # 类型: String
SubAgents:
- AgentRef: agent_b [seq: 1]
Class: Agent
ID: agent_b
Capability:
> First agent
DataScope:
- field1 # 类型: String
- ssfffs # 类型: String
- s1231266 # 类型: String
SubAgents:
- AgentRef: agent_c [seq: 1]
- AgentRef: agent_d [seq: 1]
