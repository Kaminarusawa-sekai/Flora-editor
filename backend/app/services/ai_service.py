"""
AI 服务 - 支持 DashScope (Qwen) 和 OpenAI
支持分层生成：组织架构 → 骨架，接口文档 → 叶子节点
支持长文档分块解析
"""
import json
import logging
import re
from typing import Dict, Any, Optional, List, Tuple
from abc import ABC, abstractmethod
from enum import Enum
from app.config import settings
from app.models.agent import AgentNode, AgentEdge, AST, DataField, SubAgentConfig

logger = logging.getLogger(__name__)


class DocumentType(Enum):
    """文档类型枚举"""
    ORG_STRUCTURE = "org_structure"      # 组织架构文档 → 生成树骨架（父节点）
    API_DOC = "api_doc"                  # 接口文档 → 生成叶子节点（能力+数据）
    DB_SCHEMA = "db_schema"              # 数据库 Schema → 填充 DataScope
    GENERAL = "general"                  # 通用文档


# 文档分块配置
CHUNK_SIZE = 3000           # 每块最大字符数
CHUNK_OVERLAP = 200         # 块之间重叠字符数


class BaseAIProvider(ABC):
    """AI 提供商基类"""

    @abstractmethod
    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.3, max_tokens: int = 2000) -> str:
        pass

    @property
    @abstractmethod
    def is_available(self) -> bool:
        pass


class DashScopeProvider(BaseAIProvider):
    """阿里云 DashScope (Qwen) 提供商"""

    def __init__(self):
        self.api_key = settings.DASHSCOPE_API_KEY
        self.model = settings.DASHSCOPE_MODEL

    @property
    def is_available(self) -> bool:
        return bool(self.api_key)

    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.3, max_tokens: int = 2000) -> str:
        try:
            import dashscope
            from dashscope import Generation

            dashscope.api_key = self.api_key

            response = Generation.call(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                result_format='message'
            )

            if response.status_code == 200:
                return response.output.choices[0].message.content
            else:
                raise Exception(f"DashScope API error: {response.code} - {response.message}")
        except ImportError:
            raise Exception("dashscope package not installed. Run: pip install dashscope")


class OpenAIProvider(BaseAIProvider):
    """OpenAI 提供商（兼容）"""

    def __init__(self):
        self.client = None
        if settings.OPENAI_API_KEY:
            from openai import OpenAI
            self.client = OpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL if settings.OPENAI_BASE_URL else None
            )

    @property
    def is_available(self) -> bool:
        return self.client is not None

    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.3, max_tokens: int = 2000) -> str:
        response = self.client.chat.completions.create(
            model=settings.OPENAI_MODEL or "gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=temperature,
            max_tokens=max_tokens
        )
        return response.choices[0].message.content


class AIService:
    """AI 服务类 - 统一接口"""

    def __init__(self):
        # 根据配置选择提供商
        if settings.AI_PROVIDER == "dashscope":
            self.provider = DashScopeProvider()
            # 如果 DashScope 不可用，回退到 OpenAI
            if not self.provider.is_available:
                logger.warning("DashScope not available, falling back to OpenAI")
                self.provider = OpenAIProvider()
        else:
            self.provider = OpenAIProvider()
            # 如果 OpenAI 不可用，尝试 DashScope
            if not self.provider.is_available:
                logger.warning("OpenAI not available, trying DashScope")
                self.provider = DashScopeProvider()

    @property
    def is_available(self) -> bool:
        return self.provider.is_available

    def analyze_content(self, content: str, file_type: str) -> Dict[str, Any]:
        """分析文件内容，提取实体和关系"""
        if not self.is_available:
            return self._mock_analysis(content, file_type)

        system_prompt = "你是一个智能体架构分析专家，擅长从业务文档中提取智能体定义。"
        user_prompt = f"""分析以下{file_type}内容，提取可能的智能体实体和它们之间的关系。

内容:
{content[:4000]}

请以 JSON 格式返回分析结果，包含:
1. entities: 识别出的实体列表，每个实体包含 name, type, description
2. relationships: 实体之间的关系，每个关系包含 source, target, type
3. suggested_agents: 建议创建的智能体列表，每个包含 name, capability, data_fields, dependencies

只返回 JSON，不要其他内容。"""

        try:
            result_text = self.provider.chat(system_prompt, user_prompt, temperature=0.3, max_tokens=2000)
            return self._parse_json_response(result_text)
        except Exception as e:
            logger.error(f"AI analysis failed: {e}")
            return self._mock_analysis(content, file_type)

    def generate_agents(self, metadata: Dict[str, Any]) -> tuple[Optional[AST], str]:
        """根据元数据生成智能体定义"""
        if not self.is_available:
            return self._mock_generate(metadata)

        suggested_agents = metadata.get("suggested_agents", [])
        if not suggested_agents:
            return None, ""

        system_prompt = "你是一个智能体架构设计专家，擅长设计多智能体系统。"
        user_prompt = f"""根据以下智能体建议，生成完整的智能体 DSL 定义。

建议的智能体:
{json.dumps(suggested_agents, ensure_ascii=False, indent=2)}

请为每个智能体生成以下格式的 DSL 代码:

Class: <类名>
ID: <小写下划线格式的ID>
Capability:
> <能力描述1>
> <能力描述2>
DataScope:
- <字段名> # 类型: <类型>
SubAgents:
- AgentRef: <子智能体ID> [seq: <顺序>, depends: <依赖列表>]

要求:
1. 类名使用 PascalCase
2. ID 使用 snake_case
3. 能力描述要具体，使用 [动作]/[感知]/[目标] 等标签
4. 合理设置智能体之间的组合关系和执行顺序
5. 根据业务逻辑设置依赖关系

只返回 DSL 代码，不要其他内容。"""

        try:
            code = self.provider.chat(system_prompt, user_prompt, temperature=0.5, max_tokens=3000)
            code = self._clean_code_response(code)

            # 解析生成的代码
            from app.services.dsl_parser import get_parser
            parser = get_parser()
            ast, errors = parser.parse(code)

            if errors:
                logger.warning(f"Generated code has parse errors: {errors}")

            return ast, code
        except Exception as e:
            logger.error(f"AI generation failed: {e}")
            return self._mock_generate(metadata)

    def _parse_json_response(self, text: str) -> Dict[str, Any]:
        """解析 JSON 响应"""
        try:
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]
            return json.loads(text.strip())
        except json.JSONDecodeError:
            logger.warning("Failed to parse AI response as JSON")
            return {"entities": [], "relationships": [], "suggested_agents": [], "raw": text}

    def _clean_code_response(self, code: str) -> str:
        """清理代码响应"""
        if "```" in code:
            code = code.replace("```dsl", "").replace("```", "").strip()
        return code

    # ==================== 分层生成方法 ====================

    def detect_document_type(self, content: str, file_type: str) -> DocumentType:
        """自动检测文档类型"""
        content_lower = content.lower()

        # 组织架构特征
        org_keywords = ['部门', '组织', '架构', '团队', '职责', '汇报', '层级', 'department', 'organization', 'team']
        org_score = sum(1 for kw in org_keywords if kw in content_lower)

        # API 文档特征
        api_keywords = ['api', 'endpoint', '接口', 'request', 'response', 'get', 'post', 'put', 'delete', 'path', 'parameter']
        api_score = sum(1 for kw in api_keywords if kw in content_lower)

        # 数据库 Schema 特征
        db_keywords = ['table', 'column', 'primary key', 'foreign key', 'varchar', 'integer', 'create table', '字段', '表']
        db_score = sum(1 for kw in db_keywords if kw in content_lower)

        scores = {
            DocumentType.ORG_STRUCTURE: org_score,
            DocumentType.API_DOC: api_score,
            DocumentType.DB_SCHEMA: db_score,
        }

        max_type = max(scores, key=scores.get)
        if scores[max_type] >= 2:
            return max_type
        return DocumentType.GENERAL

    def chunk_document(self, content: str) -> List[str]:
        """将长文档分块"""
        if len(content) <= CHUNK_SIZE:
            return [content]

        chunks = []
        # 尝试按段落分割
        paragraphs = re.split(r'\n\s*\n', content)

        current_chunk = ""
        for para in paragraphs:
            if len(current_chunk) + len(para) + 2 <= CHUNK_SIZE:
                current_chunk += para + "\n\n"
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                # 如果单个段落超过 CHUNK_SIZE，强制分割
                if len(para) > CHUNK_SIZE:
                    for i in range(0, len(para), CHUNK_SIZE - CHUNK_OVERLAP):
                        chunks.append(para[i:i + CHUNK_SIZE])
                else:
                    current_chunk = para + "\n\n"

        if current_chunk.strip():
            chunks.append(current_chunk.strip())

        logger.info(f"Document chunked into {len(chunks)} parts")
        return chunks

    def analyze_org_structure(self, content: str) -> Dict[str, Any]:
        """
        分析组织架构文档 → 生成树骨架（父节点，叶子为空）
        """
        if not self.is_available:
            return self._mock_org_analysis()

        system_prompt = """你是一个智能体架构分析专家。
分析组织架构文档，提取层级结构，生成智能体骨架。
每个部门/角色对应一个智能体，只定义层级关系，不定义具体能力。"""

        user_prompt = f"""分析以下组织架构文档，提取层级结构：

{content[:4000]}

请以 JSON 格式返回：
{{
    "skeleton": [
        {{
            "id": "部门ID（snake_case）",
            "name": "部门名称（PascalCase类名）",
            "role": "角色描述",
            "parent_id": "父部门ID（顶层为null）",
            "level": 层级数字（0为顶层）
        }}
    ],
    "hierarchy_summary": "层级结构简述"
}}

只返回 JSON，不要其他内容。"""

        try:
            result_text = self.provider.chat(system_prompt, user_prompt, temperature=0.3, max_tokens=3000)
            result = self._parse_json_response(result_text)
            result["doc_type"] = "org_structure"
            return result
        except Exception as e:
            logger.error(f"Org structure analysis failed: {e}")
            return self._mock_org_analysis()

    def analyze_api_doc(self, content: str) -> Dict[str, Any]:
        """
        分析接口文档 → 生成叶子节点（能力 + 数据字段）
        """
        if not self.is_available:
            return self._mock_api_analysis()

        system_prompt = """你是一个智能体架构分析专家。
分析 API 接口文档，为每个接口/功能模块生成叶子智能体。
重点提取：能力描述、输入输出数据字段。"""

        user_prompt = f"""分析以下 API 文档，提取接口信息：

{content[:4000]}

请以 JSON 格式返回：
{{
    "leaf_agents": [
        {{
            "id": "接口ID（snake_case）",
            "name": "接口名称（PascalCase类名）",
            "role": "接口角色描述",
            "capability": ["[动作] 具体能力1", "[感知] 具体能力2"],
            "data_scope": [
                {{"field": "字段名", "type": "类型"}}
            ],
            "suggested_parent": "建议的父智能体ID（可选）"
        }}
    ],
    "api_summary": "接口概述"
}}

只返回 JSON，不要其他内容。"""

        try:
            result_text = self.provider.chat(system_prompt, user_prompt, temperature=0.3, max_tokens=3000)
            result = self._parse_json_response(result_text)
            result["doc_type"] = "api_doc"
            return result
        except Exception as e:
            logger.error(f"API doc analysis failed: {e}")
            return self._mock_api_analysis()

    def analyze_db_schema(self, content: str) -> Dict[str, Any]:
        """
        分析数据库 Schema → 生成 DataScope 字段映射
        """
        if not self.is_available:
            return self._mock_db_analysis()

        system_prompt = """你是一个智能体架构分析专家。
分析数据库 Schema，提取表和字段信息，映射到智能体的 DataScope。"""

        user_prompt = f"""分析以下数据库 Schema：

{content[:4000]}

请以 JSON 格式返回：
{{
    "data_mappings": [
        {{
            "table_name": "表名",
            "suggested_agent_id": "建议关联的智能体ID",
            "fields": [
                {{"field": "字段名", "type": "类型", "description": "描述"}}
            ]
        }}
    ],
    "schema_summary": "Schema 概述"
}}

只返回 JSON，不要其他内容。"""

        try:
            result_text = self.provider.chat(system_prompt, user_prompt, temperature=0.3, max_tokens=3000)
            result = self._parse_json_response(result_text)
            result["doc_type"] = "db_schema"
            return result
        except Exception as e:
            logger.error(f"DB schema analysis failed: {e}")
            return self._mock_db_analysis()

    def analyze_chunked_document(self, content: str, doc_type: DocumentType) -> Dict[str, Any]:
        """
        分块分析长文档，然后合并结果
        """
        chunks = self.chunk_document(content)

        if len(chunks) == 1:
            # 短文档，直接分析
            return self._analyze_by_type(chunks[0], doc_type)

        # 长文档，分块分析后合并
        all_results = []
        for i, chunk in enumerate(chunks):
            logger.info(f"Analyzing chunk {i+1}/{len(chunks)}")
            result = self._analyze_by_type(chunk, doc_type)
            all_results.append(result)

        # 合并结果
        return self._merge_analysis_results(all_results, doc_type)

    def _analyze_by_type(self, content: str, doc_type: DocumentType) -> Dict[str, Any]:
        """根据文档类型选择分析方法"""
        if doc_type == DocumentType.ORG_STRUCTURE:
            return self.analyze_org_structure(content)
        elif doc_type == DocumentType.API_DOC:
            return self.analyze_api_doc(content)
        elif doc_type == DocumentType.DB_SCHEMA:
            return self.analyze_db_schema(content)
        else:
            return self.analyze_content(content, "general")

    def _merge_analysis_results(self, results: List[Dict], doc_type: DocumentType) -> Dict[str, Any]:
        """合并多个分块的分析结果"""
        merged = {"doc_type": doc_type.value}

        if doc_type == DocumentType.ORG_STRUCTURE:
            all_skeleton = []
            seen_ids = set()
            for r in results:
                for item in r.get("skeleton", []):
                    if item.get("id") not in seen_ids:
                        all_skeleton.append(item)
                        seen_ids.add(item.get("id"))
            merged["skeleton"] = all_skeleton

        elif doc_type == DocumentType.API_DOC:
            all_leaves = []
            seen_ids = set()
            for r in results:
                for item in r.get("leaf_agents", []):
                    if item.get("id") not in seen_ids:
                        all_leaves.append(item)
                        seen_ids.add(item.get("id"))
            merged["leaf_agents"] = all_leaves

        elif doc_type == DocumentType.DB_SCHEMA:
            all_mappings = []
            seen_tables = set()
            for r in results:
                for item in r.get("data_mappings", []):
                    if item.get("table_name") not in seen_tables:
                        all_mappings.append(item)
                        seen_tables.add(item.get("table_name"))
            merged["data_mappings"] = all_mappings

        else:
            # 通用合并
            all_agents = []
            seen_names = set()
            for r in results:
                for item in r.get("suggested_agents", []):
                    if item.get("name") not in seen_names:
                        all_agents.append(item)
                        seen_names.add(item.get("name"))
            merged["suggested_agents"] = all_agents

        return merged

    def merge_skeleton_and_leaves(
        self,
        skeleton_result: Dict[str, Any],
        leaf_result: Dict[str, Any],
        db_result: Optional[Dict[str, Any]] = None
    ) -> Tuple[Optional[AST], str]:
        """
        合并骨架和叶子节点，生成完整的 AST
        - skeleton_result: 组织架构分析结果（骨架）
        - leaf_result: 接口文档分析结果（叶子）
        - db_result: 数据库 Schema 分析结果（可选，填充 DataScope）
        """
        agents = []
        edges = []
        agent_map = {}  # id -> AgentNode

        # 1. 从骨架创建父节点
        for item in skeleton_result.get("skeleton", []):
            agent_id = item.get("id", "").lower().replace(" ", "_")
            agent = AgentNode(
                id=agent_id,
                class_name=item.get("name", "Unknown"),
                role=item.get("role"),
                capability=[f"[核心] {item.get('role', '管理职能')}"],
                data_scope=[],
                sub_agent_configs=[]
            )
            agents.append(agent)
            agent_map[agent_id] = agent

            # 创建父子关系边
            parent_id = item.get("parent_id")
            if parent_id:
                edges.append(AgentEdge(
                    source=parent_id.lower().replace(" ", "_"),
                    target=agent_id,
                    type="compose"
                ))

        # 2. 从叶子创建子节点
        for item in leaf_result.get("leaf_agents", []):
            agent_id = item.get("id", "").lower().replace(" ", "_")

            # 解析 data_scope
            data_scope = []
            for ds in item.get("data_scope", []):
                if isinstance(ds, dict):
                    data_scope.append(DataField(
                        field=ds.get("field", ""),
                        type=ds.get("type", "String")
                    ))

            agent = AgentNode(
                id=agent_id,
                class_name=item.get("name", "Unknown"),
                role=item.get("role"),
                capability=item.get("capability", []),
                data_scope=data_scope,
                sub_agent_configs=[]
            )
            agents.append(agent)
            agent_map[agent_id] = agent

            # 关联到建议的父节点
            suggested_parent = item.get("suggested_parent")
            if suggested_parent:
                parent_id = suggested_parent.lower().replace(" ", "_")
                if parent_id in agent_map:
                    edges.append(AgentEdge(
                        source=parent_id,
                        target=agent_id,
                        type="compose"
                    ))
                    # 更新父节点的 sub_agent_configs
                    parent_agent = agent_map[parent_id]
                    parent_agent.sub_agent_configs.append(SubAgentConfig(
                        agent_id=agent_id,
                        sequence=len(parent_agent.sub_agent_configs) + 1,
                        depends_on=[]
                    ))

        # 3. 从数据库 Schema 填充 DataScope
        if db_result:
            for mapping in db_result.get("data_mappings", []):
                suggested_id = mapping.get("suggested_agent_id", "").lower().replace(" ", "_")
                if suggested_id in agent_map:
                    agent = agent_map[suggested_id]
                    for field in mapping.get("fields", []):
                        if isinstance(field, dict):
                            # 避免重复
                            existing_fields = {f.field for f in agent.data_scope}
                            if field.get("field") not in existing_fields:
                                agent.data_scope.append(DataField(
                                    field=field.get("field", ""),
                                    type=field.get("type", "String")
                                ))

        # 4. 生成 AST 和代码
        ast = AST(agents=agents, edges=edges)

        from app.services.code_generator import get_generator
        generator = get_generator()
        code = generator.generate(ast)

        return ast, code

    def summarize_leaves_to_parent(self, leaf_agents: List[Dict]) -> str:
        """
        向上聚合：根据叶子节点能力总结父节点能力
        """
        if not self.is_available or not leaf_agents:
            return "[核心] 管理和协调子智能体"

        capabilities = []
        for leaf in leaf_agents:
            caps = leaf.get("capability", [])
            capabilities.extend(caps if isinstance(caps, list) else [caps])

        system_prompt = "你是一个智能体架构专家，擅长总结和抽象能力。"
        user_prompt = f"""以下是多个子智能体的能力列表：

{json.dumps(capabilities, ensure_ascii=False, indent=2)}

请总结这些能力，生成一个父智能体的核心能力描述（1-2句话）。
使用 [核心] 标签开头。

只返回能力描述，不要其他内容。"""

        try:
            result = self.provider.chat(system_prompt, user_prompt, temperature=0.5, max_tokens=200)
            return result.strip()
        except Exception as e:
            logger.error(f"Summarize failed: {e}")
            return "[核心] 管理和协调子智能体"

    # ==================== Mock 方法 ====================

    def _mock_org_analysis(self) -> Dict[str, Any]:
        """模拟组织架构分析结果"""
        return {
            "doc_type": "org_structure",
            "skeleton": [
                {"id": "company", "name": "Company", "role": "公司总部", "parent_id": None, "level": 0},
                {"id": "tech_dept", "name": "TechDepartment", "role": "技术部门", "parent_id": "company", "level": 1},
                {"id": "product_dept", "name": "ProductDepartment", "role": "产品部门", "parent_id": "company", "level": 1},
            ],
            "hierarchy_summary": "公司 → 技术部/产品部",
            "message": "AI 服务不可用，返回模拟数据"
        }

    def _mock_api_analysis(self) -> Dict[str, Any]:
        """模拟 API 文档分析结果"""
        return {
            "doc_type": "api_doc",
            "leaf_agents": [
                {
                    "id": "user_api",
                    "name": "UserAPI",
                    "role": "用户接口服务",
                    "capability": ["[动作] 用户注册", "[动作] 用户登录", "[感知] 获取用户信息"],
                    "data_scope": [{"field": "user_id", "type": "String"}, {"field": "username", "type": "String"}],
                    "suggested_parent": "tech_dept"
                }
            ],
            "api_summary": "用户相关 API",
            "message": "AI 服务不可用，返回模拟数据"
        }

    def _mock_db_analysis(self) -> Dict[str, Any]:
        """模拟数据库 Schema 分析结果"""
        return {
            "doc_type": "db_schema",
            "data_mappings": [
                {
                    "table_name": "users",
                    "suggested_agent_id": "user_api",
                    "fields": [
                        {"field": "id", "type": "Integer", "description": "用户ID"},
                        {"field": "email", "type": "String", "description": "邮箱"}
                    ]
                }
            ],
            "schema_summary": "用户表",
            "message": "AI 服务不可用，返回模拟数据"
        }

    def _mock_analysis(self, content: str, file_type: str) -> Dict[str, Any]:
        """模拟分析结果（AI 不可用时）"""
        return {
            "entities": [
                {"name": "用户", "type": "Actor", "description": "系统用户"},
                {"name": "订单", "type": "Entity", "description": "业务订单"},
            ],
            "relationships": [
                {"source": "用户", "target": "订单", "type": "creates"}
            ],
            "suggested_agents": [
                {
                    "name": "UserManager",
                    "capability": ["用户管理", "权限控制"],
                    "data_fields": [{"field": "user_id", "type": "String"}],
                    "dependencies": []
                },
                {
                    "name": "OrderProcessor",
                    "capability": ["订单处理", "状态管理"],
                    "data_fields": [{"field": "order_id", "type": "String"}],
                    "dependencies": ["UserManager"]
                }
            ],
            "message": "AI 服务不可用，返回模拟数据"
        }

    def _mock_generate(self, metadata: Dict[str, Any]) -> tuple[Optional[AST], str]:
        """模拟生成结果（AI 不可用时）"""
        suggested = metadata.get("suggested_agents", [])
        if not suggested:
            suggested = [
                {"name": "SampleAgent", "capability": ["示例能力"], "data_fields": [], "dependencies": []}
            ]

        agents = []
        edges = []

        for i, agent_info in enumerate(suggested):
            name = agent_info.get("name", f"Agent{i+1}")
            agent_id = name.lower().replace(" ", "_")

            capabilities = agent_info.get("capability", ["默认能力"])
            if isinstance(capabilities, str):
                capabilities = [capabilities]

            data_fields = []
            for field in agent_info.get("data_fields", []):
                if isinstance(field, dict):
                    data_fields.append(DataField(
                        field=field.get("field", "field"),
                        type=field.get("type", "String")
                    ))

            # 处理依赖关系
            dependencies = agent_info.get("dependencies", [])
            sub_agent_configs = []
            for j, dep in enumerate(dependencies):
                dep_id = dep.lower().replace(" ", "_") if isinstance(dep, str) else dep
                sub_agent_configs.append(SubAgentConfig(
                    agent_id=dep_id,
                    sequence=j + 1,
                    depends_on=[]
                ))

            agents.append(AgentNode(
                id=agent_id,
                class_name=name,
                capability=[f"[动作] {cap}" for cap in capabilities],
                data_scope=data_fields,
                sub_agent_configs=sub_agent_configs
            ))

        ast = AST(agents=agents, edges=edges)

        # 生成代码
        from app.services.code_generator import get_generator
        generator = get_generator()
        code = generator.generate(ast)

        return ast, code


# 单例
_service: Optional[AIService] = None


def get_ai_service() -> AIService:
    """获取 AI 服务单例"""
    global _service
    if _service is None:
        _service = AIService()
    return _service
