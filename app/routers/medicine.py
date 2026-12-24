import logging
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.medicine import (
    MedicineExtractResponse,
    SafetyCheckRequest,
    SafetyCheckResponse,
    SafetyReportListResponse,
)
from app.services.medicine_service import (
    extract_medicines_from_images,
    get_patient_report,
    list_patient_reports,
    run_safety_check,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/medicine",
    tags=["Medicine Safety Checker"],
)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB per image
MAX_FILES_PER_REQUEST = 10


@router.post(
    "/extract",
    response_model=MedicineExtractResponse,
    status_code=status.HTTP_200_OK,
)
async def extract_medicines_from_uploaded_images(
    files: list[UploadFile] = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """
    Upload one or more medicine images, run OCR + Groq structuring,
    and return extracted medicines for patient confirmation.
    """
    if not files or len(files) > MAX_FILES_PER_REQUEST:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Please upload between 1 and {MAX_FILES_PER_REQUEST} image files.",
        )

    image_payloads: list[tuple[str, bytes]] = []
    for upload in files:
        filename = upload.filename or "image"
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Unsupported file type '{filename}'. Allowed: jpg, jpeg, png, webp.",
            )

        content = await upload.read()
        if not content:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Uploaded file '{filename}' is empty.",
            )
        if len(content) > MAX_IMAGE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"File '{filename}' exceeds the 10 MB limit.",
            )
        image_payloads.append((filename, content))

    try:
        return extract_medicines_from_images(image_payloads)
    except RuntimeError as exc:
        logger.error("Configuration error during medicine extraction: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Medicine extraction service is not configured.",
        )
    except Exception:
        logger.exception("Error extracting medicines for user %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to extract medicines from uploaded images.",
        )


@router.post(
    "/safety-check",
    response_model=SafetyCheckResponse,
    status_code=status.HTTP_201_CREATED,
)
def check_medicine_safety(
    payload: SafetyCheckRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """
    Validate confirmed or manually entered medicine names, fetch FDA label details,
    check pair-wise interactions against FDA labels, and save the report in Supabase.
    """
    try:
        medicines_data = [item.model_dump() for item in payload.medicines]
        report = run_safety_check(
            medicines=medicines_data,
            input_mode=payload.input_mode,
            user_id=current_user.id,
            access_token=current_user.access_token,
        )
        return {
            "message": "Medicine safety report generated successfully",
            "report": report,
        }
    except Exception:
        logger.exception("Error running medicine safety check for user %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to complete medicine safety check.",
        )


@router.get(
    "/reports",
    response_model=SafetyReportListResponse,
    status_code=status.HTTP_200_OK,
)
def get_my_safety_reports(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """List all medicine safety reports belonging to the authenticated patient."""
    try:
        reports = list_patient_reports(
            user_id=current_user.id,
            access_token=current_user.access_token,
        )
        return {"reports": reports}
    except Exception:
        logger.exception("Error listing safety reports for user %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve medicine safety reports.",
        )


@router.get(
    "/reports/{report_id}",
    response_model=SafetyCheckResponse,
    status_code=status.HTTP_200_OK,
)
def get_my_safety_report_by_id(
    report_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Retrieve a single medicine safety report belonging to the authenticated patient."""
    try:
        report = get_patient_report(
            report_id=report_id,
            user_id=current_user.id,
            access_token=current_user.access_token,
        )
        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Medicine safety report not found",
            )
        return {
            "message": "Medicine safety report retrieved successfully",
            "report": report,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Error retrieving safety report %s for user %s", report_id, current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve medicine safety report.",
        )
