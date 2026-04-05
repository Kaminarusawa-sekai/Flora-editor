from jinja2 import Environment, FileSystemLoader
from app.models.agent import AST
import os

# 模板目录
TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), '..', 'templates')


class CodeGenerator:
    """DSL 代码生成器"""

    def __init__(self):
        self.env = Environment(
            loader=FileSystemLoader(TEMPLATE_DIR),
            trim_blocks=True,
            lstrip_blocks=True
        )
        self.template = self.env.get_template('agent.jinja2')

    def generate(self, ast: AST) -> str:
        """
        从 AST 生成 DSL 代码
        """
        code_blocks = []

        for agent in ast.agents:
            # 转换 sub_agent_configs 为模板可用的格式
            sub_agent_configs = [
                {
                    "agent_id": config.agent_id,
                    "sequence": config.sequence,
                    "depends_on": config.depends_on
                }
                for config in agent.sub_agent_configs
            ]

            block = self.template.render(
                class_name=agent.class_name,
                id=agent.id,
                capability=agent.capability,
                data_scope=[{"field": d.field, "type": d.type} for d in agent.data_scope],
                sub_agent_configs=sub_agent_configs
            )
            code_blocks.append(block)

        return '\n'.join(code_blocks)

    def generate_single(self, agent_dict: dict) -> str:
        """
        生成单个智能体的 DSL 代码
        """
        return self.template.render(**agent_dict)


# 单例
_generator = None


def get_generator() -> CodeGenerator:
    global _generator
    if _generator is None:
        _generator = CodeGenerator()
    return _generator
