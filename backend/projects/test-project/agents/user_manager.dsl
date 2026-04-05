Class: UserManager
ID: user_manager
Capability:
> User Authentication
> Permission Management
DataScope:
- username # 类型: String
- role # 类型: String
SubAgents:
- AgentRef: auth_agent [seq: 1]
