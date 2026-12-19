from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.rate_limit import rate_limit
from app.core.rbac import get_authenticated_user, verify_victim_case_ownership
from app.schemas.assistant import (
    ChatRequest,
    ChatResponse,
    TranslateHistoryRequest,
    TranslateHistoryResponse,
)
from app.schemas.auth import UserProfile, UserRole
from app.schemas.common import ApiResponse
from app.services.assistant_service import assistant_service

router = APIRouter()


@router.post(
    "/chat",
    response_model=ApiResponse[ChatResponse],
    dependencies=[Depends(rate_limit("assistant_chat", "RATE_LIMIT_WRITE_MAX", 60))],
)
def send_assistant_message(
    req: ChatRequest,
    user: UserProfile = Depends(get_authenticated_user),
):
    """Main conversational endpoint for GoldenHour AI Emergency Assistant (authenticated users only)."""
    if req.case_id and req.case_id.strip():
        if user.role == UserRole.VICTIM:
            verify_victim_case_ownership(req.case_id.strip(), user, action_label="ASSISTANT_CASE_CHAT")
        elif user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied for case context.",
            )

    resp = assistant_service.process_chat(req)
    return ApiResponse(
        success=True,
        message="Assistant response generated.",
        data=resp,
    )


@router.post(
    "/translate-history",
    response_model=ApiResponse[TranslateHistoryResponse],
    dependencies=[Depends(rate_limit("assistant_chat", "RATE_LIMIT_WRITE_MAX", 60))],
)
def translate_assistant_history(
    req: TranslateHistoryRequest,
    user: UserProfile = Depends(get_authenticated_user),
):
    """Translates conversation history for authenticated users while preserving transaction parameters."""
    translated = assistant_service.translate_history(req.messages, req.target_language)
    return ApiResponse(
        success=True,
        message="Conversation history translated.",
        data=TranslateHistoryResponse(
            translated_messages=translated,
            target_language=req.target_language,
        ),
    )


@router.get("/topics", response_model=ApiResponse[Dict[str, List[Dict[str, str]]]])
def get_assistant_topics():
    """Returns dynamic inquiry prompt chips across English, Telugu, and Hindi."""
    topics = {
        "en": [
            {"id": "call_1930", "label": "How do I call 1930?", "topic": "HELPLINE_1930"},
            {"id": "report_upi", "label": "How do I report UPI fraud?", "topic": "CYBERCRIME_PORTAL"},
            {"id": "save_evidence", "label": "What evidence should I save?", "topic": "EVIDENCE_PRESERVATION"},
            {"id": "contact_bank", "label": "How do I contact my bank?", "topic": "BANK_DISPUTE_VS_FREEZE"},
            {"id": "money_recovery", "label": "Can my money be recovered?", "topic": "RBI_ZERO_LIABILITY"},
            {"id": "fake_qr", "label": "What should I do after a fake QR scam?", "topic": "FAKE_QR_SCAM"},
        ],
        "te": [
            {"id": "call_1930", "label": "1930 నంబర్కు ఎలా కాల్ చేయాలి?", "topic": "HELPLINE_1930"},
            {"id": "report_upi", "label": "UPI మోసాన్ని ఎలా ఫిర్యాదు చేయాలి?", "topic": "CYBERCRIME_PORTAL"},
            {"id": "save_evidence", "label": "నేను ఏ ఆధారాలను భద్రపరచాలి?", "topic": "EVIDENCE_PRESERVATION"},
            {"id": "contact_bank", "label": "నా బ్యాంకును ఎలా సంప్రదించాలి?", "topic": "BANK_DISPUTE_VS_FREEZE"},
            {"id": "money_recovery", "label": "నా డబ్బు తిరిగి వస్తుందా?", "topic": "RBI_ZERO_LIABILITY"},
            {"id": "fake_qr", "label": "నకిలీ QR కోడ్ మోసం తర్వాత ఏమి చేయాలి?", "topic": "FAKE_QR_SCAM"},
        ],
        "hi": [
            {"id": "call_1930", "label": "1930 पर कैसे कॉल करें?", "topic": "HELPLINE_1930"},
            {"id": "report_upi", "label": "UPI धोखाधड़ी की शिकायत कैसे करें?", "topic": "CYBERCRIME_PORTAL"},
            {"id": "save_evidence", "label": "कौन से सबूत सुरक्षित रखने चाहिए?", "topic": "EVIDENCE_PRESERVATION"},
            {"id": "contact_bank", "label": "बैंक से कैसे संपर्क करें?", "topic": "BANK_DISPUTE_VS_FREEZE"},
            {"id": "money_recovery", "label": "क्या मेरा पैसा वापस मिल सकता है?", "topic": "RBI_ZERO_LIABILITY"},
            {"id": "fake_qr", "label": "फर्जी QR कोड धोखाधड़ी के बाद क्या करें?", "topic": "FAKE_QR_SCAM"},
        ],
    }
    return ApiResponse(
        success=True,
        message="Assistant topics loaded.",
        data=topics,
    )


@router.get("/context-preview/{case_id}", response_model=ApiResponse[Dict[str, Any]])
def get_assistant_context_preview(
    case_id: str,
    user: UserProfile = Depends(get_authenticated_user),
):
    """Returns verified case details shared with the AI assistant strictly for owning victim (or admin)."""
    if user.role == UserRole.VICTIM:
        verify_victim_case_ownership(case_id, user, action_label="ASSISTANT_CONTEXT_PREVIEW")
    elif user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for case context.")

    ctx = assistant_service.get_case_context(case_id)
    if not ctx:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case '{case_id}' context not found.",
        )
    return ApiResponse(
        success=True,
        message="Context preview retrieved.",
        data=ctx,
    )
