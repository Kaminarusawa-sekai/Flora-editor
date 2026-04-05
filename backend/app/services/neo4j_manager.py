from neo4j import GraphDatabase
from typing import Optional, List, Dict, Any
from contextlib import contextmanager
from app.config import settings
from app.models.agent import AgentNode, AgentEdge, AST, DataField, SubAgentConfig
import logging
import json

logger = logging.getLogger(__name__)


class Neo4jManager:
    """Neo4j 数据库管理器"""

    def __init__(self):
        self._driver = None

    def connect(self) -> bool:
        """建立数据库连接"""
        try:
            self._driver = GraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
            )
            # 验证连接
            self._driver.verify_connectivity()
            logger.info(f"Connected to Neo4j at {settings.NEO4J_URI}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            self._driver = None
            return False

    def disconnect(self):
        """关闭数据库连接"""
        if self._driver:
            self._driver.close()
            self._driver = None
            logger.info("Disconnected from Neo4j")

    @property
    def is_connected(self) -> bool:
        """检查连接状态"""
        if not self._driver:
            return False
        try:
            self._driver.verify_connectivity()
            return True
        except:
            return False

    @contextmanager
    def session(self):
        """获取数据库会话"""
        if not self._driver:
            raise RuntimeError("Not connected to Neo4j")
        session = self._driver.session()
        try:
            yield session
        finally:
            session.close()

    def init_schema(self):
        """初始化数据库 Schema（索引和约束）"""
        with self.session() as session:
            # 创建唯一约束
            session.run("""
                CREATE CONSTRAINT agent_id IF NOT EXISTS
                FOR (a:AgentDefinition) REQUIRE a.uid IS UNIQUE
            """)
            logger.info("Neo4j schema initialized")

    def save_agent(self, agent: AgentNode) -> bool:
        """保存单个智能体节点"""
        with self.session() as session:
            try:
                # 将 sub_agent_configs 转换为 JSON 字符串存储
                sub_agent_configs_json = json.dumps([
                    {
                        "agent_id": c.agent_id,
                        "sequence": c.sequence,
                        "depends_on": c.depends_on
                    }
                    for c in agent.sub_agent_configs
                ])

                session.run("""
                    MERGE (a:AgentDefinition {uid: $uid})
                    SET a.class_name = $class_name,
                        a.capability = $capability,
                        a.data_scope = $data_scope,
                        a.sub_agent_configs = $sub_agent_configs,
                        a.updated_at = timestamp()
                """, {
                    "uid": agent.id,
                    "class_name": agent.class_name,
                    "capability": agent.capability,
                    "data_scope": [{"field": d.field, "type": d.type} for d in agent.data_scope],
                    "sub_agent_configs": sub_agent_configs_json
                })
                return True
            except Exception as e:
                logger.error(f"Failed to save agent {agent.id}: {e}")
                return False

    def save_topology(self, ast: AST) -> bool:
        """保存完整拓扑结构"""
        with self.session() as session:
            try:
                # 开始事务
                tx = session.begin_transaction()

                # 1. 保存所有节点
                for agent in ast.agents:
                    # 将 sub_agent_configs 转换为 JSON 字符串存储
                    sub_agent_configs_json = json.dumps([
                        {
                            "agent_id": c.agent_id,
                            "sequence": c.sequence,
                            "depends_on": c.depends_on
                        }
                        for c in agent.sub_agent_configs
                    ])

                    # 将 data_scope 转换为 JSON 字符串存储
                    data_scope_json = json.dumps([
                        {"field": d.field, "type": d.type} for d in agent.data_scope
                    ])

                    tx.run("""
                        MERGE (a:AgentDefinition {uid: $uid})
                        SET a.class_name = $class_name,
                            a.capability = $capability,
                            a.data_scope = $data_scope,
                            a.sub_agent_configs = $sub_agent_configs,
                            a.updated_at = timestamp()
                    """, {
                        "uid": agent.id,
                        "class_name": agent.class_name,
                        "capability": agent.capability,
                        "data_scope": data_scope_json,
                        "sub_agent_configs": sub_agent_configs_json
                    })

                # 2. 删除所有旧的组合关系
                agent_ids = [a.id for a in ast.agents]
                tx.run("""
                    MATCH (a:AgentDefinition)-[r:COMPOSED_OF|DEPENDS_ON]->()
                    WHERE a.uid IN $ids
                    DELETE r
                """, {"ids": agent_ids})

                # 3. 创建新的关系
                for edge in ast.edges:
                    rel_type = "COMPOSED_OF" if edge.type == "compose" else "DEPENDS_ON"
                    # 如果有 sequence，添加到关系属性
                    if edge.sequence is not None:
                        tx.run(f"""
                            MATCH (parent:AgentDefinition {{uid: $source}})
                            MATCH (child:AgentDefinition {{uid: $target}})
                            MERGE (parent)-[r:{rel_type}]->(child)
                            SET r.sequence = $sequence
                        """, {
                            "source": edge.source,
                            "target": edge.target,
                            "sequence": edge.sequence
                        })
                    else:
                        tx.run(f"""
                            MATCH (parent:AgentDefinition {{uid: $source}})
                            MATCH (child:AgentDefinition {{uid: $target}})
                            MERGE (parent)-[:{rel_type}]->(child)
                        """, {
                            "source": edge.source,
                            "target": edge.target
                        })

                tx.commit()
                logger.info(f"Saved topology: {len(ast.agents)} agents, {len(ast.edges)} edges")
                return True

            except Exception as e:
                logger.error(f"Failed to save topology: {e}")
                import traceback
                logger.error(traceback.format_exc())
                return False

    def load_topology(self) -> Optional[AST]:
        """从数据库加载完整拓扑结构"""
        with self.session() as session:
            try:
                # 加载所有节点
                result = session.run("""
                    MATCH (a:AgentDefinition)
                    RETURN a.uid as id,
                           a.class_name as class_name,
                           a.capability as capability,
                           a.data_scope as data_scope,
                           a.sub_agent_configs as sub_agent_configs
                """)

                agents = []
                for record in result:
                    data_scope = []
                    if record["data_scope"]:
                        try:
                            # 尝试解析 JSON 字符串
                            ds_data = record["data_scope"]
                            logger.debug(f"data_scope raw: {ds_data}, type: {type(ds_data)}")
                            if isinstance(ds_data, str):
                                ds_data = json.loads(ds_data)
                            logger.debug(f"data_scope parsed: {ds_data}")
                            for ds in ds_data:
                                if isinstance(ds, dict):
                                    data_scope.append(DataField(
                                        field=ds.get("field", ""),
                                        type=ds.get("type", "String")
                                    ))
                        except (json.JSONDecodeError, TypeError) as e:
                            logger.error(f"Failed to parse data_scope: {e}")
                    logger.debug(f"Final data_scope for {record['id']}: {data_scope}")

                    # 解析 sub_agent_configs
                    sub_agent_configs = []
                    if record["sub_agent_configs"]:
                        try:
                            configs_data = json.loads(record["sub_agent_configs"])
                            for cfg in configs_data:
                                sub_agent_configs.append(SubAgentConfig(
                                    agent_id=cfg.get("agent_id", ""),
                                    sequence=cfg.get("sequence", 0),
                                    depends_on=cfg.get("depends_on", [])
                                ))
                        except json.JSONDecodeError:
                            pass

                    agents.append(AgentNode(
                        id=record["id"],
                        class_name=record["class_name"] or "Unknown",
                        capability=record["capability"] or [],
                        data_scope=data_scope,
                        sub_agent_configs=sub_agent_configs
                    ))

                # 加载所有关系
                edge_result = session.run("""
                    MATCH (parent:AgentDefinition)-[r:COMPOSED_OF|DEPENDS_ON]->(child:AgentDefinition)
                    RETURN parent.uid as source,
                           child.uid as target,
                           type(r) as rel_type,
                           r.sequence as sequence
                """)

                edges = []
                for record in edge_result:
                    edge_type = "compose" if record["rel_type"] == "COMPOSED_OF" else "depend"
                    edges.append(AgentEdge(
                        source=record["source"],
                        target=record["target"],
                        type=edge_type,
                        sequence=record["sequence"]
                    ))

                logger.info(f"Loaded topology: {len(agents)} agents, {len(edges)} edges")
                return AST(agents=agents, edges=edges)

            except Exception as e:
                logger.error(f"Failed to load topology: {e}")
                return None

    def delete_agent(self, agent_id: str) -> bool:
        """删除智能体节点及其关系"""
        with self.session() as session:
            try:
                session.run("""
                    MATCH (a:AgentDefinition {uid: $uid})
                    DETACH DELETE a
                """, {"uid": agent_id})
                logger.info(f"Deleted agent: {agent_id}")
                return True
            except Exception as e:
                logger.error(f"Failed to delete agent {agent_id}: {e}")
                return False

    def clear_all(self) -> bool:
        """清空所有数据（危险操作）"""
        with self.session() as session:
            try:
                session.run("MATCH (a:AgentDefinition) DETACH DELETE a")
                logger.info("Cleared all agent data")
                return True
            except Exception as e:
                logger.error(f"Failed to clear data: {e}")
                return False

    def detect_cycles(self) -> List[List[str]]:
        """检测循环引用"""
        with self.session() as session:
            try:
                # 使用 Cypher 检测循环
                result = session.run("""
                    MATCH path = (a:AgentDefinition)-[:COMPOSED_OF*]->(a)
                    RETURN [node in nodes(path) | node.uid] as cycle
                    LIMIT 10
                """)
                cycles = [record["cycle"] for record in result]
                if cycles:
                    logger.warning(f"Detected {len(cycles)} cycles in topology")
                return cycles
            except Exception as e:
                logger.error(f"Failed to detect cycles: {e}")
                return []

    def get_statistics(self) -> Dict[str, Any]:
        """获取数据库统计信息"""
        with self.session() as session:
            try:
                result = session.run("""
                    MATCH (a:AgentDefinition)
                    OPTIONAL MATCH (a)-[r:COMPOSED_OF]->()
                    RETURN count(DISTINCT a) as node_count,
                           count(r) as edge_count
                """)
                record = result.single()
                return {
                    "node_count": record["node_count"],
                    "edge_count": record["edge_count"]
                }
            except Exception as e:
                logger.error(f"Failed to get statistics: {e}")
                return {"node_count": 0, "edge_count": 0}

    # ==================== 按项目标签操作 ====================

    def save_topology_with_label(self, ast: AST, project_label: str) -> bool:
        """
        保存拓扑结构到指定项目标签
        采用「增量更新 + 原子替换」混合模式：
        - 按 Agent ID 原子替换（存在则更新，不存在则创建）
        - 不在 DSL 中的 Agent 标记为软删除
        - 支持版本追踪
        """
        with self.session() as session:
            try:
                tx = session.begin_transaction()

                # 获取当前 DSL 中的所有 Agent ID
                current_agent_ids = [a.id for a in ast.agents]

                # 1. 软删除：标记 DSL 中不存在的 Agent
                tx.run(f"""
                    MATCH (a:Agent:{project_label})
                    WHERE NOT a.uid IN $current_ids AND (a.deleted IS NULL OR a.deleted = false)
                    SET a.deleted = true,
                        a.deleted_at = timestamp()
                """, {"current_ids": current_agent_ids})

                # 2. 对每个 Agent 进行原子更新（MERGE + 版本递增）
                for agent in ast.agents:
                    sub_agent_configs_json = json.dumps([
                        {
                            "agent_id": c.agent_id,
                            "sequence": c.sequence,
                            "depends_on": c.depends_on
                        }
                        for c in agent.sub_agent_configs
                    ])

                    data_scope_json = json.dumps([
                        {"field": d.field, "type": d.type} for d in agent.data_scope
                    ])

                    # MERGE + 版本递增 + 取消软删除标记
                    tx.run(f"""
                        MERGE (a:Agent:{project_label} {{uid: $uid}})
                        ON CREATE SET
                            a.version = 1,
                            a.created_at = timestamp()
                        ON MATCH SET
                            a.version = coalesce(a.version, 0) + 1
                        SET a.class_name = $class_name,
                            a.role = $role,
                            a.capability = $capability,
                            a.data_scope = $data_scope,
                            a.sub_agent_configs = $sub_agent_configs,
                            a.updated_at = timestamp(),
                            a.deleted = false,
                            a.deleted_at = null
                    """, {
                        "uid": agent.id,
                        "class_name": agent.class_name,
                        "role": agent.role,
                        "capability": agent.capability,
                        "data_scope": data_scope_json,
                        "sub_agent_configs": sub_agent_configs_json
                    })

                # 3. 删除当前 Agent 的旧关系（仅删除活跃 Agent 的关系）
                tx.run(f"""
                    MATCH (a:Agent:{project_label})-[r:COMPOSED_OF|DEPENDS_ON]->()
                    WHERE a.uid IN $ids AND (a.deleted IS NULL OR a.deleted = false)
                    DELETE r
                """, {"ids": current_agent_ids})

                # 4. 创建新的关系
                for edge in ast.edges:
                    rel_type = "COMPOSED_OF" if edge.type == "compose" else "DEPENDS_ON"
                    if edge.sequence is not None:
                        tx.run(f"""
                            MATCH (parent:Agent:{project_label} {{uid: $source}})
                            MATCH (child:Agent:{project_label} {{uid: $target}})
                            WHERE (parent.deleted IS NULL OR parent.deleted = false)
                              AND (child.deleted IS NULL OR child.deleted = false)
                            MERGE (parent)-[r:{rel_type}]->(child)
                            SET r.sequence = $sequence
                        """, {
                            "source": edge.source,
                            "target": edge.target,
                            "sequence": edge.sequence
                        })
                    else:
                        tx.run(f"""
                            MATCH (parent:Agent:{project_label} {{uid: $source}})
                            MATCH (child:Agent:{project_label} {{uid: $target}})
                            WHERE (parent.deleted IS NULL OR parent.deleted = false)
                              AND (child.deleted IS NULL OR child.deleted = false)
                            MERGE (parent)-[:{rel_type}]->(child)
                        """, {
                            "source": edge.source,
                            "target": edge.target
                        })

                tx.commit()
                logger.info(f"Saved topology to {project_label}: {len(ast.agents)} agents, {len(ast.edges)} edges")
                return True

            except Exception as e:
                logger.error(f"Failed to save topology to {project_label}: {e}")
                import traceback
                logger.error(traceback.format_exc())
                return False

    def load_topology_with_label(self, project_label: str) -> Optional[AST]:
        """从指定项目标签加载拓扑结构（仅加载未删除的 Agent）"""
        with self.session() as session:
            try:
                # 加载该项目的所有未删除节点
                result = session.run(f"""
                    MATCH (a:Agent:{project_label})
                    WHERE a.deleted IS NULL OR a.deleted = false
                    RETURN a.uid as id,
                           a.class_name as class_name,
                           a.role as role,
                           a.capability as capability,
                           a.data_scope as data_scope,
                           a.sub_agent_configs as sub_agent_configs
                """)

                agents = []
                for record in result:
                    data_scope = []
                    if record["data_scope"]:
                        try:
                            ds_data = record["data_scope"]
                            if isinstance(ds_data, str):
                                ds_data = json.loads(ds_data)
                            for ds in ds_data:
                                if isinstance(ds, dict):
                                    data_scope.append(DataField(
                                        field=ds.get("field", ""),
                                        type=ds.get("type", "String")
                                    ))
                        except (json.JSONDecodeError, TypeError) as e:
                            logger.error(f"Failed to parse data_scope: {e}")

                    sub_agent_configs = []
                    if record["sub_agent_configs"]:
                        try:
                            configs_data = json.loads(record["sub_agent_configs"])
                            for cfg in configs_data:
                                sub_agent_configs.append(SubAgentConfig(
                                    agent_id=cfg.get("agent_id", ""),
                                    sequence=cfg.get("sequence", 0),
                                    depends_on=cfg.get("depends_on", [])
                                ))
                        except json.JSONDecodeError:
                            pass

                    agents.append(AgentNode(
                        id=record["id"],
                        class_name=record["class_name"] or "Unknown",
                        role=record["role"],
                        capability=record["capability"] or [],
                        data_scope=data_scope,
                        sub_agent_configs=sub_agent_configs
                    ))

                # 加载该项目的所有关系（仅未删除节点之间的关系）
                edge_result = session.run(f"""
                    MATCH (parent:Agent:{project_label})-[r:COMPOSED_OF|DEPENDS_ON]->(child:Agent:{project_label})
                    WHERE (parent.deleted IS NULL OR parent.deleted = false)
                      AND (child.deleted IS NULL OR child.deleted = false)
                    RETURN parent.uid as source,
                           child.uid as target,
                           type(r) as rel_type,
                           r.sequence as sequence
                """)

                edges = []
                for record in edge_result:
                    edge_type = "compose" if record["rel_type"] == "COMPOSED_OF" else "depend"
                    edges.append(AgentEdge(
                        source=record["source"],
                        target=record["target"],
                        type=edge_type,
                        sequence=record["sequence"]
                    ))

                logger.info(f"Loaded topology from {project_label}: {len(agents)} agents, {len(edges)} edges")
                return AST(agents=agents, edges=edges)

            except Exception as e:
                logger.error(f"Failed to load topology from {project_label}: {e}")
                return None

    def restore_agent(self, project_label: str, agent_id: str) -> bool:
        """恢复已软删除的 Agent"""
        with self.session() as session:
            try:
                result = session.run(f"""
                    MATCH (a:Agent:{project_label} {{uid: $uid}})
                    WHERE a.deleted = true
                    SET a.deleted = false,
                        a.deleted_at = null,
                        a.restored_at = timestamp()
                    RETURN a.uid as id
                """, {"uid": agent_id})

                record = result.single()
                if record:
                    logger.info(f"Restored agent {agent_id} in project {project_label}")
                    return True
                else:
                    logger.warning(f"Agent {agent_id} not found or not deleted in project {project_label}")
                    return False
            except Exception as e:
                logger.error(f"Failed to restore agent {agent_id}: {e}")
                return False

    def list_deleted_agents(self, project_label: str) -> list:
        """列出项目中所有已软删除的 Agent"""
        with self.session() as session:
            try:
                result = session.run(f"""
                    MATCH (a:Agent:{project_label})
                    WHERE a.deleted = true
                    RETURN a.uid as id,
                           a.class_name as class_name,
                           a.deleted_at as deleted_at
                    ORDER BY a.deleted_at DESC
                """)

                deleted_agents = []
                for record in result:
                    deleted_agents.append({
                        "id": record["id"],
                        "class_name": record["class_name"],
                        "deleted_at": record["deleted_at"]
                    })
                return deleted_agents
            except Exception as e:
                logger.error(f"Failed to list deleted agents: {e}")
                return []

    def purge_deleted_agents(self, project_label: str, older_than_days: int = 30) -> int:
        """永久删除超过指定天数的软删除 Agent"""
        with self.session() as session:
            try:
                # 计算截止时间戳（毫秒）
                cutoff_ms = older_than_days * 24 * 60 * 60 * 1000

                result = session.run(f"""
                    MATCH (a:Agent:{project_label})
                    WHERE a.deleted = true
                      AND a.deleted_at IS NOT NULL
                      AND timestamp() - a.deleted_at > $cutoff_ms
                    DETACH DELETE a
                    RETURN count(*) as deleted_count
                """, {"cutoff_ms": cutoff_ms})

                record = result.single()
                deleted_count = record["deleted_count"] if record else 0
                logger.info(f"Purged {deleted_count} deleted agents older than {older_than_days} days from {project_label}")
                return deleted_count
            except Exception as e:
                logger.error(f"Failed to purge deleted agents: {e}")
                return 0

    def clear_project(self, project_label: str) -> bool:
        """清空指定项目的所有数据"""
        with self.session() as session:
            try:
                session.run(f"MATCH (n:{project_label}) DETACH DELETE n")
                logger.info(f"Cleared all data for project: {project_label}")
                return True
            except Exception as e:
                logger.error(f"Failed to clear project {project_label}: {e}")
                return False


# 单例实例
_manager: Optional[Neo4jManager] = None


def get_neo4j_manager() -> Neo4jManager:
    """获取 Neo4j 管理器单例"""
    global _manager
    if _manager is None:
        _manager = Neo4jManager()
    return _manager
