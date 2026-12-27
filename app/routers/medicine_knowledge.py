from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.medicine_knowledge import (
    MedicineExplainRequest,
    MedicineExplainResponse,
    MedicineKnowledgeResponse,
    MedicineSearchRequest,
)
from app.services.groq_service import generate_medicine_explanation
from app.services.medicine_knowledge_service import (
    MedicineNotFoundError,
    MedicineSourceUnavailableError,
    get_medicine_information_async,
)

router = APIRouter(
    prefix="/medicine-knowledge",
    tags=["Medicine Knowledge"],
)


@router.get(
    "/search",
    response_model=MedicineKnowledgeResponse,
    status_code=status.HTTP_200_OK,
)
async def search_medicine_knowledge_get(
    medicine_name: str = Query(
        ...,
        min_length=2,
        max_length=150,
        description="Medicine brand name or generic name (e.g., Paracetamol, Dolo 650, Urimax D).",
    ),
    set_id: str | None = Query(
        default=None,
        description="Optional openFDA set_id to retrieve a specific product formulation.",
    ),
    include_explanation: bool = Query(
        default=True,
        description="Whether to generate a simple Groq LLM explanation.",
    ),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Search Indian dataset, RxNorm, and openFDA for medicine information and optional AI explanation."""
    try:
        return await get_medicine_information_async(
            medicine_name=medicine_name,
            set_id=set_id,
            include_explanation=include_explanation,
        )
    except MedicineNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except MedicineSourceUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))


@router.post(
    "/search",
    response_model=MedicineKnowledgeResponse,
    status_code=status.HTTP_200_OK,
)
async def search_medicine_knowledge_post(
    payload: MedicineSearchRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """
    Retrieve standardized medicine information from configured sources
    and generate a simple-language explanation using Groq LLM.
    """
    try:
        return await get_medicine_information_async(
            medicine_name=payload.medicine_name,
            set_id=payload.set_id,
            include_explanation=payload.include_explanation,
        )
    except MedicineNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except MedicineSourceUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))


@router.post(
    "/explain",
    response_model=MedicineExplainResponse,
    status_code=status.HTTP_200_OK,
)
async def explain_medicine_knowledge(
    payload: MedicineExplainRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Generate a simple, safety-constrained Groq explanation from structured medicine info."""
    explanation, warning = await generate_medicine_explanation(payload.medicine_info)
    warnings: list[str] = [warning] if warning else []
    return MedicineExplainResponse(
        success=True,
        query=str(payload.medicine_info.get("query") or payload.medicine_info.get("matched_product") or ""),
        match_status=str(payload.medicine_info.get("match_status") or "unverified"),
        ai_explanation=explanation,
        warnings=warnings,
    )
