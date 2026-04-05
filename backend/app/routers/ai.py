from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Any, Dict
from app.models.agent import AST
from app.services.ai_service import get_ai_service, DocumentType
import pandas as pd
import yaml
import io
import logging

router = APIRouter()
logger = logging.getLogger(__name__)


class AnalyzeResponse(BaseModel):
    metadata: dict
    message: str


class GenerateAgentsRequest(BaseModel):
    metadata: dict


class GenerateAgentsResponse(BaseModel):
    ast: Optional[AST] = None
    code: str = ""
    message: str = ""


class AIStatusResponse(BaseModel):
    available: bool
    message: str


def read_file_content(file: UploadFile) -> tuple[str, str]:
    """读取文件内容并返回内容和类型"""
    content = file.file.read()
    filename = file.filename or ""
    file_type = "text"

    try:
        if filename.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(io.BytesIO(content))
            file_type = "excel"
            return df.to_string(), file_type
        elif filename.endswith('.csv'):
            df = pd.read_csv(io.BytesIO(content))
            file_type = "csv"
            return df.to_string(), file_type
        elif filename.endswith(('.yaml', '.yml')):
            data = yaml.safe_load(content.decode('utf-8'))
            file_type = "yaml"
            return yaml.dump(data, allow_unicode=True), file_type
        elif filename.endswith('.json'):
            import json
            data = json.loads(content.decode('utf-8'))
            file_type = "json"
            return json.dumps(data, ensure_ascii=False, indent=2), file_type
        else:
            # 尝试作为文本读取
            file_type = "text"
            return content.decode('utf-8'), file_type
    except Exception as e:
        logger.warning(f"Failed to parse file {filename}: {e}")
        return content.decode('utf-8', errors='ignore'), "text"


@router.get("/status", response_model=AIStatusResponse)
async def get_ai_status():
    """
    获取 AI 服务状态
    """
    service = get_ai_service()
    return AIStatusResponse(
        available=service.is_available,
        message="AI 服务可用" if service.is_available else "AI 服务不可用，请配置 OPENAI_API_KEY"
    )


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_files(files: List[UploadFile] = File(...)):
    """
    AI 分析上传的文件
    """
    service = get_ai_service()
    all_content = []
    file_infos = []

    for file in files:
        content, file_type = read_file_content(file)
        all_content.append(f"=== {file.filename} ({file_type}) ===\n{content}\n")
        file_infos.append({
            "name": file.filename,
            "type": file_type,
            "size": len(content)
        })
        # 重置文件指针
        file.file.seek(0)

    # 合并所有内容进行分析
    combined_content = "\n".join(all_content)
    analysis_result = service.analyze_content(combined_content, "mixed")

    return AnalyzeResponse(
        metadata={
            "files": file_infos,
            "entities": analysis_result.get("entities", []),
            "relationships": analysis_result.get("relationships", []),
            "suggested_agents": analysis_result.get("suggested_agents", [])
        },
        message=f"成功分析 {len(files)} 个文件" + (
            " (使用模拟数据)" if not service.is_available else ""
        )
    )


@router.post("/generate", response_model=GenerateAgentsResponse)
async def generate_agents(request: GenerateAgentsRequest):
    """
    根据元数据生成智能体定义
    """
    service = get_ai_service()

    if not request.metadata.get("suggested_agents"):
        return GenerateAgentsResponse(
            ast=None,
            code="",
            message="没有可用的智能体建议，请先分析文件"
        )

    ast, code = service.generate_agents(request.metadata)

    return GenerateAgentsResponse(
        ast=ast,
        code=code,
        message="生成成功" + (" (使用模拟数据)" if not service.is_available else "")
    )


@router.post("/quick-generate", response_model=GenerateAgentsResponse)
async def quick_generate(prompt: str):
    """
    根据自然语言描述快速生成智能体
    """
    service = get_ai_service()

    if not service.is_available:
        return GenerateAgentsResponse(
            ast=None,
            code="",
            message="AI 服务不可用"
        )

    # 先分析提示词
    analysis = service.analyze_content(prompt, "description")

    # 然后生成智能体
    ast, code = service.generate_agents({
        "suggested_agents": analysis.get("suggested_agents", [])
    })

    return GenerateAgentsResponse(
        ast=ast,
        code=code,
        message="生成成功"
    )


# ==================== 分层生成 API ====================

class LayeredAnalyzeRequest(BaseModel):
    """分层分析请求"""
    doc_type: Optional[str] = None  # org_structure, api_doc, db_schema, auto


class LayeredAnalyzeResponse(BaseModel):
    """分层分析响应"""
    doc_type: str
    result: dict
    message: str


class MergeGenerateRequest(BaseModel):
    """合并生成请求"""
    skeleton_result: Optional[dict] = None   # 组织架构分析结果
    leaf_result: Optional[dict] = None       # 接口文档分析结果
    db_result: Optional[dict] = None         # 数据库 Schema 分析结果


@router.post("/analyze/layered", response_model=LayeredAnalyzeResponse)
async def analyze_layered(
    files: List[UploadFile] = File(...),
    doc_type: Optional[str] = None
):
    """
    分层分析文件
    - doc_type: org_structure（组织架构）, api_doc（接口文档）, db_schema（数据库Schema）, auto（自动检测）

    组织架构文档 → 生成树骨架（父节点，叶子为空）
    接口文档 → 生成叶子节点（能力 + 数据字段）
    数据库 Schema → 填充 DataScope 字段
    """
    service = get_ai_service()
    all_content = []

    for file in files:
        content, file_type = read_file_content(file)
        all_content.append(content)
        file.file.seek(0)

    combined_content = "\n\n".join(all_content)

    # 确定文档类型
    if doc_type == "auto" or doc_type is None:
        detected_type = service.detect_document_type(combined_content, "mixed")
    else:
        type_map = {
            "org_structure": DocumentType.ORG_STRUCTURE,
            "api_doc": DocumentType.API_DOC,
            "db_schema": DocumentType.DB_SCHEMA,
        }
        detected_type = type_map.get(doc_type, DocumentType.GENERAL)

    # 分块分析（支持长文档）
    result = service.analyze_chunked_document(combined_content, detected_type)

    return LayeredAnalyzeResponse(
        doc_type=detected_type.value,
        result=result,
        message=f"分析完成，文档类型: {detected_type.value}"
    )


@router.post("/generate/merge", response_model=GenerateAgentsResponse)
async def generate_merged(request: MergeGenerateRequest):
    """
    合并骨架和叶子节点，生成完整的智能体定义

    使用场景：
    1. 先用 /analyze/layered 分析组织架构文档，得到 skeleton_result
    2. 再用 /analyze/layered 分析接口文档，得到 leaf_result
    3. 可选：用 /analyze/layered 分析数据库 Schema，得到 db_result
    4. 调用此接口合并生成完整 AST
    """
    service = get_ai_service()

    if not request.skeleton_result and not request.leaf_result:
        return GenerateAgentsResponse(
            ast=None,
            code="",
            message="请至少提供 skeleton_result 或 leaf_result"
        )

    # 如果只有叶子节点，尝试向上聚合生成父节点
    if not request.skeleton_result and request.leaf_result:
        leaf_agents = request.leaf_result.get("leaf_agents", [])
        if leaf_agents:
            # 向上聚合：为叶子节点生成一个默认父节点
            parent_capability = service.summarize_leaves_to_parent(leaf_agents)
            request.skeleton_result = {
                "skeleton": [{
                    "id": "root_agent",
                    "name": "RootAgent",
                    "role": "根智能体，管理所有子智能体",
                    "parent_id": None,
                    "level": 0
                }]
            }
            # 将所有叶子节点关联到根节点
            for leaf in leaf_agents:
                if not leaf.get("suggested_parent"):
                    leaf["suggested_parent"] = "root_agent"

    ast, code = service.merge_skeleton_and_leaves(
        skeleton_result=request.skeleton_result or {"skeleton": []},
        leaf_result=request.leaf_result or {"leaf_agents": []},
        db_result=request.db_result
    )

    return GenerateAgentsResponse(
        ast=ast,
        code=code,
        message="合并生成成功"
    )


@router.post("/analyze/batch", response_model=Dict[str, Any])
async def analyze_batch(files: List[UploadFile] = File(...)):
    """
    批量分析多个文件，自动检测每个文件的类型并分别分析
    返回分类后的分析结果，可直接用于 /generate/merge
    """
    service = get_ai_service()
    results = {
        "skeleton_result": None,
        "leaf_result": None,
        "db_result": None,
        "file_types": []
    }

    org_contents = []
    api_contents = []
    db_contents = []

    for file in files:
        content, file_type = read_file_content(file)
        detected_type = service.detect_document_type(content, file_type)

        results["file_types"].append({
            "filename": file.filename,
            "detected_type": detected_type.value
        })

        if detected_type == DocumentType.ORG_STRUCTURE:
            org_contents.append(content)
        elif detected_type == DocumentType.API_DOC:
            api_contents.append(content)
        elif detected_type == DocumentType.DB_SCHEMA:
            db_contents.append(content)
        else:
            # 通用文档默认作为 API 文档处理
            api_contents.append(content)

        file.file.seek(0)

    # 分别分析各类文档
    if org_contents:
        combined = "\n\n".join(org_contents)
        results["skeleton_result"] = service.analyze_chunked_document(combined, DocumentType.ORG_STRUCTURE)

    if api_contents:
        combined = "\n\n".join(api_contents)
        results["leaf_result"] = service.analyze_chunked_document(combined, DocumentType.API_DOC)

    if db_contents:
        combined = "\n\n".join(db_contents)
        results["db_result"] = service.analyze_chunked_document(combined, DocumentType.DB_SCHEMA)

    results["message"] = f"批量分析完成: {len(files)} 个文件"
    return results
