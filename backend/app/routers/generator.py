from fastapi import APIRouter
from app.models.agent import GenerateRequest, GenerateResponse
from app.services.code_generator import get_generator

router = APIRouter()


@router.post("/generate", response_model=GenerateResponse)
async def generate_dsl(request: GenerateRequest):
    """
    从 AST 生成 DSL 代码
    """
    generator = get_generator()
    code = generator.generate(request.ast)

    return GenerateResponse(code=code)
