from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from datetime import datetime

class AssetBase(BaseModel):
    asset_class: str = Field(..., alias="class")
    identifier: str
    expiry_date: str  # YYYY-MM-DD
    owner: str
    team: Optional[str] = None
    criticality: str
    auto_renew: Optional[bool] = None
    annual_cost: Optional[float] = None
    source: Optional[str] = None

    class Config:
        populate_by_name = True
        from_attributes = True

class AssetCreate(AssetBase):
    pass

class AuditEvent(BaseModel):
    timestamp: datetime
    actor: str
    event: str
    detail: Optional[dict] = None

    class Config:
        from_attributes = True

class Alert(BaseModel):
    id: str
    asset_id: str
    tier: str
    state: str
    message: str
    created_at: datetime
    acknowledged_by: Optional[str] = None

    class Config:
        from_attributes = True

class Asset(AssetBase):
    id: str
    days_remaining: Optional[int] = None
    status: str
    last_synced_at: datetime

class AssetDetail(Asset):
    history: List[AuditEvent] = []
    open_alerts: List[Alert] = []

class AssetPage(BaseModel):
    items: List[Asset]
    total: int
    page: int

class ActionDraft(BaseModel):
    asset_id: str
    action_type: str  # renew_cert, submit_domain_renewal, rotation_runbook, contract_decision_task, create_ticket
    risk_class: str  # low, medium, high
    plan: str
    dry_run_result: str
    rollback: Optional[str] = None

class ApprovalDecision(BaseModel):
    decision: str  # approve, reject
    comment: Optional[str] = None

class ForecastCostItem(BaseModel):
    month: str  # YYYY-MM
    cost: float
    asset_count: int

class ForecastCostResponse(BaseModel):
    items: List[ForecastCostItem]
    total_forecast_cost: float
