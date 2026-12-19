from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class AuditLogEntry(BaseModel):
    id: str
    actor_user_id: str
    actor_role: str
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    result: str  # SUCCESS | DENIED | RATE_LIMITED | FAILED | ERROR
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: List[AuditLogEntry] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 25
    total_pages: int = 1
    storage_mode: str = "local_append_only"
