from fastapi import APIRouter
from app.models.agent import ParseRequest, ParseResponse
from app.services.dsl_parser import get_parser

router = APIRouter()


@router.post("/parse", response_model=ParseResponse)
async def parse_dsl(request: ParseRequest):
    """
    解析 DSL 代码，返回 AST
    """
    parser = get_parser()
    ast, errors = parser.parse(request.code)

    return ParseResponse(
        ast=ast,
        errors=errors
    )
