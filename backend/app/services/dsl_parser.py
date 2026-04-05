from typing import List, Tuple, Optional
from lark import Lark, Transformer, v_args, UnexpectedInput
from app.models.agent import AgentNode, AgentEdge, AST, DataField, ParseError, SubAgentConfig
import os

# 获取语法文件路径
GRAMMAR_PATH = os.path.join(os.path.dirname(__file__), '..', 'grammar', 'agent.lark')


class AgentTransformer(Transformer):
    """将解析树转换为 AST 数据结构"""

    def NAME(self, token):
        return str(token)

    def ID(self, token):
        return str(token)

    def NUMBER(self, token):
        return int(token)

    def TYPE_NAME(self, token):
        return str(token).strip()

    def CAP_TEXT(self, token):
        return str(token).strip()

    def NAME_LIST(self, token):
        # 解析依赖列表 "a, b, c"
        return [name.strip() for name in str(token).split(',')]

    def ROLE_TEXT(self, token):
        return str(token).strip()

    @v_args(inline=True)
    def role_block(self, role_text):
        return str(role_text).strip() if role_text else ""

    @v_args(inline=True)
    def capability_line(self, content):
        return str(content).strip() if content else ""

    def capability_block(self, items):
        return [line for line in items if line and isinstance(line, str) and line.strip()]

    @v_args(inline=True)
    def data_item(self, name, type_name):
        return DataField(field=str(name), type=str(type_name))

    def datascope_block(self, items):
        return [item for item in items if isinstance(item, DataField)]

    @v_args(inline=True)
    def seq_attr(self, number):
        return ('seq', int(number))

    @v_args(inline=True)
    def depends_attr(self, name_list):
        return ('depends', name_list if isinstance(name_list, list) else [name_list])

    def subagent_attr(self, items):
        return items[0] if items else None

    def subagent_attrs(self, items):
        # 收集所有属性
        attrs = {'seq': 0, 'depends': []}
        for item in items:
            if item and isinstance(item, tuple):
                key, value = item
                if key == 'seq':
                    attrs['seq'] = value
                elif key == 'depends':
                    attrs['depends'] = value
        return attrs

    @v_args(inline=True)
    def subagent_item(self, name, attrs=None):
        if attrs is None:
            attrs = {'seq': 0, 'depends': []}
        return SubAgentConfig(
            agent_id=str(name),
            sequence=attrs.get('seq', 0),
            depends_on=attrs.get('depends', [])
        )

    def subagents_block(self, items):
        return [item for item in items if isinstance(item, SubAgentConfig)]

    def agent_def(self, items):
        # 解析参数：name, agent_id, [role], capability, datascope, subagents
        name = items[0]
        agent_id = items[1]

        # 检查是否有 role（可选字段）
        idx = 2
        role = None
        if idx < len(items) and isinstance(items[idx], str) and not isinstance(items[idx], list):
            # 如果第三个参数是字符串且不是列表，则为 role
            # 需要区分 role 和 capability（capability 是列表）
            next_item = items[idx]
            # role_block 返回的是字符串，capability_block 返回的是列表
            if not isinstance(next_item, list):
                role = next_item
                idx += 1

        capability = items[idx] if idx < len(items) and isinstance(items[idx], list) else []
        idx += 1
        datascope = items[idx] if idx < len(items) and isinstance(items[idx], list) else []
        idx += 1
        subagents = items[idx] if idx < len(items) and isinstance(items[idx], list) else []

        return AgentNode(
            id=str(agent_id),
            class_name=str(name),
            role=role,
            capability=capability,
            data_scope=datascope,
            sub_agent_configs=subagents
        )

    def start(self, items):
        return [item for item in items if isinstance(item, AgentNode)]


class DSLParser:
    """DSL 解析器"""

    def __init__(self):
        # 读取语法文件
        with open(GRAMMAR_PATH, 'r', encoding='utf-8') as f:
            grammar = f.read()

        # 不在构造时使用 transformer，以便获取位置信息
        self.parser = Lark(
            grammar,
            parser='lalr',
            propagate_positions=True  # 启用位置信息传播
        )
        self.transformer = AgentTransformer()

    def parse(self, code: str) -> Tuple[Optional[AST], List[ParseError]]:
        """
        解析 DSL 代码
        返回: (AST, 错误列表)
        """
        errors = []

        try:
            # 确保代码以换行结尾
            if not code.endswith('\n'):
                code += '\n'

            # 先解析得到树
            tree = self.parser.parse(code)

            # 提取每个 agent_def 的位置信息
            agent_ranges = {}
            for subtree in tree.iter_subtrees():
                if subtree.data == 'agent_def':
                    # 获取 agent_id（第二个子节点）
                    if len(subtree.children) >= 2:
                        agent_id_token = subtree.children[1]
                        if hasattr(agent_id_token, 'value'):
                            agent_id = str(agent_id_token.value)
                        else:
                            agent_id = str(agent_id_token)
                        # 获取位置信息
                        if hasattr(subtree, 'meta') and subtree.meta:
                            agent_ranges[agent_id] = {
                                'startLine': subtree.meta.line,
                                'endLine': subtree.meta.end_line
                            }

            # 应用 transformer
            agents = self.transformer.transform(tree)

            # 将位置信息添加到 agents
            for agent in agents:
                if agent.id in agent_ranges:
                    agent.range = agent_ranges[agent.id]

            # 构建边关系
            edges = []
            for agent in agents:
                for config in agent.sub_agent_configs:
                    edges.append(AgentEdge(
                        source=agent.id,
                        target=config.agent_id,
                        type='compose',
                        sequence=config.sequence
                    ))
                    # 添加依赖边
                    for dep_id in config.depends_on:
                        edges.append(AgentEdge(
                            source=config.agent_id,
                            target=dep_id,
                            type='depend'
                        ))

            ast = AST(agents=agents, edges=edges)
            return ast, errors

        except UnexpectedInput as e:
            errors.append(ParseError(
                line=e.line,
                column=e.column,
                message=str(e)
            ))
            return None, errors

        except Exception as e:
            errors.append(ParseError(
                line=1,
                column=1,
                message=f"解析错误: {str(e)}"
            ))
            return None, errors


# 单例
_parser = None


def get_parser() -> DSLParser:
    global _parser
    if _parser is None:
        _parser = DSLParser()
    return _parser
