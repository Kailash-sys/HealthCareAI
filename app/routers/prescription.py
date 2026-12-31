import logging
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.core.security import AuthenticatedUser, get_current_user, require_roles
from app.database.connection import get_supabase
from app.schemas.prescription import (
    PrescriptionListResponse,
    PrescriptionMedicineVerifyRequest,
    PrescriptionMedicineVerifyResponse,
    PrescriptionSingleResponse,
    PrescriptionUploadResponse,
    QwenHealthResponse,
)
from app.services.prescription_enrichment_service import enrich_prescription_medicines
from app.services.relationship_service import utc_now_iso
from app.services.qwen_service import (
    QwenInvalidResponseError,
    QwenTimeoutError,
    QwenUnavailableError,
    check_qwen_health,
    extract_prescription_with_qwen,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/prescription",
    tags=["Prescription Reader"],
)

PRESCRIPTIONS_TABLE = "prescriptions"
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB

PRESCRIPTION_DISCLAIMER = (
    "AI-extracted prescription details are for informational support only and are NOT verified "
    "medical instructions. Any item marked UNCLEAR or missing must be confirmed with a qualified "
    "doctor or pharmacist."
)


@router.get(
    "/health",
    response_model=QwenHealthResponse,
    status_code=status.HTTP_200_OK,
)
def prescription_ai_health(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Check whether the external Qwen2.5-VL-3B prescription reader service is reachable."""
    try:
        return check_qwen_health()
    except QwenTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc))
    except QwenUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))


async def _process_and_save_prescription(
    file: UploadFile,
    current_user: AuthenticatedUser,
) -> dict:
    """
    Validate an uploaded prescription image, extract structured prescription data via Qwen2.5-VL,
    enrich each medicine with Medicine Knowledge Service + Groq explanation,
    persist it under the authenticated patient's RLS context, and return structured results.
    """
    filename = file.filename or "prescription.jpg"
    ext = Path(filename).suffix.lower()
    content_type = (file.content_type or "image/jpeg").lower()

    if ext not in ALLOWED_EXTENSIONS or (
        file.content_type and content_type not in ALLOWED_CONTENT_TYPES
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Unsupported image format. Please upload JPG, JPEG, PNG, or WEBP.",
        )

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Uploaded image file is empty.",
        )

    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Image file exceeds the 10 MB size limit.",
        )

    try:
        extracted = extract_prescription_with_qwen(
            image_bytes=image_bytes,
            filename=filename,
            content_type=content_type,
        )
    except QwenTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc))
    except QwenUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except QwenInvalidResponseError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))

    enriched_medicines = await enrich_prescription_medicines(extracted["medicines"])

    record_payload = {
        "user_id": current_user.id,
        "filename": extracted["filename"],
        "patient_name": extracted["patient_name"],
        "doctor_name": extracted["doctor_name"],
        "extracted_text": extracted["extracted_text"],
        "medicines": enriched_medicines,
        "other_instructions": extracted["other_instructions"],
        "requires_professional_confirmation": True,
        "disclaimer": PRESCRIPTION_DISCLAIMER,
    }

    try:
        supabase = get_supabase(access_token=current_user.access_token)
        saved = supabase.table(PRESCRIPTIONS_TABLE).insert(record_payload).execute()
        if not saved.data:
            raise RuntimeError("Empty insert response from Supabase")
        row = saved.data[0]
    except Exception:
        logger.exception("Failed to save prescription for user %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Prescription was read, but could not be saved to your health records.",
        )

    return {
        "success": True,
        "prescription_id": row.get("id"),
        "filename": row.get("filename", extracted["filename"]),
        "patient_name": row.get("patient_name", ""),
        "doctor_name": row.get("doctor_name", ""),
        "medicines": row.get("medicines", enriched_medicines),
        "other_instructions": row.get("other_instructions", []),
        "extracted_text": row.get("extracted_text", ""),
        "requires_professional_confirmation": True,
        "disclaimer": PRESCRIPTION_DISCLAIMER,
        "created_at": row.get("created_at"),
    }


@router.post(
    "/upload",
    response_model=PrescriptionUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_and_read_prescription(
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Upload a prescription image, run Qwen2.5-VL OCR + Medicine Knowledge + Groq explanation."""
    return await _process_and_save_prescription(file=file, current_user=current_user)


@router.post(
    "/read",
    response_model=PrescriptionUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def read_prescription(
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Read a prescription image via Qwen2.5-VL OCR, retrieve medicine knowledge, and explain with Groq."""
    return await _process_and_save_prescription(file=file, current_user=current_user)


@router.get(
    "",
    response_model=PrescriptionListResponse,
    status_code=status.HTTP_200_OK,
)
def list_my_prescriptions(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """List all prescriptions belonging to the authenticated patient."""
    try:
        supabase = get_supabase(access_token=current_user.access_token)
        result = (
            supabase.table(PRESCRIPTIONS_TABLE)
            .select("*")
            .eq("user_id", current_user.id)
            .order("created_at", desc=True)
            .execute()
        )
        return {"prescriptions": result.data or []}
    except Exception:
        logger.exception("Error listing prescriptions for user %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve prescriptions.",
        )


@router.get(
    "/{prescription_id}",
    response_model=PrescriptionSingleResponse,
    status_code=status.HTTP_200_OK,
)
def get_my_prescription(
    prescription_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Retrieve a single prescription belonging to the authenticated patient."""
    try:
        supabase = get_supabase(access_token=current_user.access_token)
        result = (
            supabase.table(PRESCRIPTIONS_TABLE)
            .select("*")
            .eq("id", prescription_id)
            .eq("user_id", current_user.id)
            .limit(1)
            .execute()
        )
        if not result.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Prescription not found",
            )
        return {"success": True, "prescription": result.data[0]}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Error retrieving prescription %s for user %s", prescription_id, current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve prescription.",
        )


@router.patch(
    "/{prescription_id}/medicines/{medicine_index}/verify",
    response_model=PrescriptionMedicineVerifyResponse,
    status_code=status.HTTP_200_OK,
)
def verify_or_correct_prescription_medicine(
    prescription_id: str,
    medicine_index: int,
    payload: PrescriptionMedicineVerifyRequest,
    current_user: AuthenticatedUser = Depends(require_roles("patient")),
):
    """
    Allow the owning patient to review, optionally correct OCR fields, and mark
    an extracted medicine as `verified` or `correction_required`.
    Preserves `original_ocr_snapshot` and never alters reference label data.
    """
    if medicine_index < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid medicine index.",
        )

    supabase = get_supabase(access_token=current_user.access_token)
    existing = (
        supabase.table(PRESCRIPTIONS_TABLE)
        .select("*")
        .eq("id", prescription_id)
        .eq("user_id", current_user.id)
        .limit(1)
        .execute()
    )
    if not existing.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prescription not found.",
        )

    row = existing.data[0]
    medicines = list(row.get("medicines") or [])
    if medicine_index >= len(medicines):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medicine entry not found in this prescription.",
        )

    item = dict(medicines[medicine_index])

    # Preserve original OCR output untouched before any patient edits
    if not item.get("original_ocr_snapshot"):
        item["original_ocr_snapshot"] = {
            "medicine_name": item.get("medicine_name", ""),
            "dosage": item.get("dosage", ""),
            "frequency": item.get("frequency", ""),
            "duration": item.get("duration", ""),
            "instructions": item.get("instructions", ""),
            "extracted_strength": item.get("extracted_strength"),
            "extracted_dosage_form": item.get("extracted_dosage_form"),
        }

    snapshot = item["original_ocr_snapshot"]
    editable_fields = (
        "medicine_name",
        "dosage",
        "frequency",
        "duration",
        "instructions",
        "extracted_strength",
        "extracted_dosage_form",
    )
    was_edited = bool(item.get("patient_corrected", False))
    payload_dict = payload.model_dump(exclude_none=True)

    for field in editable_fields:
        if field in payload_dict:
            new_val = payload_dict[field]
            if isinstance(new_val, str):
                new_val = new_val.strip()
            item[field] = new_val
            if new_val != snapshot.get(field):
                was_edited = True

    # Keep prescribed_instructions (Section A) synchronized with patient-reviewed fields
    prescribed = dict(item.get("prescribed_instructions") or {})
    prescribed["medicine_name_as_written"] = item.get("medicine_name", "")
    prescribed["prescribed_strength"] = item.get("extracted_strength")
    prescribed["prescribed_dosage_form"] = item.get("extracted_dosage_form")
    prescribed["prescribed_frequency"] = item.get("frequency", "")
    prescribed["prescribed_duration"] = item.get("duration", "")
    prescribed["instructions"] = item.get("instructions", "")
    item["prescribed_instructions"] = prescribed

    now_iso = utc_now_iso()
    item["verified_by"] = current_user.id
    item["verified_at"] = now_iso
    item["patient_corrected"] = was_edited

    if payload.correction_notes is not None:
        item["correction_notes"] = payload.correction_notes.strip() or None

    if payload.action == "request_correction":
        item["verification_status"] = "correction_required"
        item["patient_corrected"] = True
        msg = "Medicine flagged as correction required."
    else:
        item["verification_status"] = "verified"
        item["is_unclear"] = False
        msg = "Medicine verified by patient."

    medicines[medicine_index] = item

    try:
        updated = (
            supabase.table(PRESCRIPTIONS_TABLE)
            .update({"medicines": medicines})
            .eq("id", prescription_id)
            .eq("user_id", current_user.id)
            .execute()
        )
        if not updated.data:
            raise RuntimeError("Empty update response from Supabase")
    except Exception:
        logger.exception("Error saving medicine verification for prescription %s", prescription_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save medicine verification.",
        )

    return {
        "success": True,
        "message": msg,
        "prescription_id": prescription_id,
        "medicine_index": medicine_index,
        "medicine": item,
    }
