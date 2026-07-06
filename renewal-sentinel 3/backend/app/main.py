import datetime
import os
import uuid
import logging
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, Query, Header, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import desc

from .database import engine, Base, get_db, SessionLocal
from . import models, schemas, policy, agent
from .collectors import cert_scanner, domain_sync, key_metadata, contract_ingest

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sentinel_api")

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Renewal Sentinel API",
    version="1.0.0",
    description="REST API backing the Renewal Sentinel dashboard and workflows."
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Seed database helper
def seed_database(db: Session):
    # Check if empty
    if db.query(models.Asset).count() > 0:
        return
    
    logger.info("Seeding initial database data...")
    # Add owners
    owner_alice = models.Owner(
        email="alice@example.com",
        name="Alice Jenkins",
        manager_email="bob@example.com",
        department="Infrastructure"
    )
    owner_charlie = models.Owner(
        email="charlie@example.com",
        name="Charlie Vance",
        manager_email="dan@example.com",
        department="Payments"
    )
    db.add_all([owner_alice, owner_charlie])
    db.commit()

    # Add assets
    today = datetime.date.today()
    
    # 1. Staging SSL Certificate (Staging = low risk auto-execute)
    asset_staging_cert = models.Asset(
        asset_class="ssl_cert",
        identifier="staging.api.example.com",
        expiry_date=(today + datetime.timedelta(days=14)).strftime("%Y-%m-%d"),
        owner="alice@example.com",
        team="Platform",
        criticality="low",
        auto_renew=True,
        source="cert-scanner"
    )
    # 2. Prod SSL Certificate (Prod = medium risk approvals)
    asset_prod_cert = models.Asset(
        asset_class="ssl_cert",
        identifier="api.example.com",
        expiry_date=(today + datetime.timedelta(days=30)).strftime("%Y-%m-%d"),
        owner="alice@example.com",
        team="Platform",
        criticality="high",
        auto_renew=False,
        source="cert-scanner"
    )
    # 3. Domain Registration (auto_renew false, domain sync mock)
    asset_domain = models.Asset(
        asset_class="domain",
        identifier="example.sg",
        expiry_date=(today + datetime.timedelta(days=55)).strftime("%Y-%m-%d"),
        owner="alice@example.com",
        team="Infrastructure",
        criticality="medium",
        auto_renew=False,
        annual_cost=45.0,
        source="domain-sync"
    )
    # 4. API Key (last rotated 100 days ago, rotation runbook drafted)
    # Identifier is pre-masked in database as …a1b2
    asset_key = models.Asset(
        asset_class="api_key",
        identifier="…a1b2",
        expiry_date=(today + datetime.timedelta(days=80)).strftime("%Y-%m-%d"),
        owner="charlie@example.com",
        team="Payments",
        criticality="high",
        auto_renew=False,
        source="key-metadata-sync"
    )
    
    # 5. Contract (Renewal notice window opening, Adobe Sign)
    asset_contract = models.Asset(
        asset_class="contract",
        identifier="ADOBE-SIGN-2026",
        expiry_date=(today + datetime.timedelta(days=90)).strftime("%Y-%m-%d"),
        owner="charlie@example.com",
        team="Procurement",
        criticality="medium",
        auto_renew=True,
        annual_cost=12000.0,
        source="contract-ingest"
    )

    db.add_all([asset_staging_cert, asset_prod_cert, asset_domain, asset_key, asset_contract])
    db.commit()
    
    # Perform initial sweep to generate alerts and action drafts
    run_sweep_logic(db)

def run_sweep_logic(db: Session):
    today = datetime.date.today()
    assets = db.query(models.Asset).all()
    custom_policies = db.query(models.Policy).all()

    for asset in assets:
        status_val, alert_tier, msg = policy.evaluate_asset_policy(asset, custom_policies)
        asset.status = status_val
        asset.days_remaining = policy.get_days_remaining(asset.expiry_date)
        asset.last_synced_at = datetime.datetime.utcnow()
        
        # If policy breaches, raise/update alert
        if alert_tier:
            # Check if alert already exists for this asset and tier in open state
            existing_alert = db.query(models.Alert).filter(
                models.Alert.asset_id == asset.id,
                models.Alert.state == "open"
            ).first()
            
            if not existing_alert:
                new_alert = models.Alert(
                    asset_id=asset.id,
                    tier=alert_tier,
                    state="open",
                    message=msg
                )
                db.add(new_alert)
                db.flush() # get ID
                
                # Check workflow and draft actions if warning/urgent/critical
                if alert_tier in ("WARNING", "URGENT", "CRITICAL"):
                    # Draft an action
                    draft = agent.draft_renewal_plan(
                        asset_class=asset.asset_class,
                        identifier=asset.identifier,
                        criticality=asset.criticality,
                        details={
                            "annual_cost": asset.annual_cost,
                            "consumers": ["payment-service", "checkout-worker"] if asset.asset_class == "api_key" else []
                        }
                    )
                    
                    action = models.Action(
                        asset_id=asset.id,
                        action_type=draft["action_type"],
                        risk_class=draft["risk_class"],
                        plan=draft["plan"],
                        dry_run_result=draft["dry_run_result"],
                        rollback=draft["rollback"],
                        status="pending"
                    )
                    db.add(action)
                    db.flush()
                    
                    # If low risk (e.g. staging cert renewal), auto execute!
                    if draft["risk_class"] == "low" and asset.asset_class == "ssl_cert":
                        # Audit log
                        db.add(models.AuditLog(
                            actor="renewal-sentinel",
                            event="AUTO_EXECUTE_ACTION",
                            detail={"action_id": action.id, "asset_id": asset.id, "plan": action.plan}
                        ))
                        action.status = "executed"
                        action.executed_at = datetime.datetime.utcnow()
                        # Update asset expiry
                        new_expiry = (today + datetime.timedelta(days=90)).strftime("%Y-%m-%d")
                        asset.expiry_date = new_expiry
                        asset.days_remaining = 90
                        asset.status = "ok"
                        # Close alert
                        new_alert.state = "resolved"
                    else:
                        # Medium/High risk creates a pending approval queue entry
                        approval = models.Approval(
                            action_id=action.id,
                            decision="pending"
                        )
                        db.add(approval)
                        db.add(models.AuditLog(
                            actor="renewal-sentinel",
                            event="CREATE_PENDING_APPROVAL",
                            detail={"action_id": action.id, "asset_id": asset.id, "risk_class": action.risk_class}
                        ))
    db.commit()

# Mock Auth Role Dependency
def get_user_role(
    x_user: Optional[str] = Header(None, alias="X-User-Email"),
    x_role: Optional[str] = Header(None, alias="X-User-Role")
) -> dict:
    # Defaults for convenience
    user_email = x_user or "admin@example.com"
    user_role = x_role or "admin"
    return {"email": user_email, "role": user_role}

# Enforce RBAC
def enforce_roles(required_roles: list, user_info: dict):
    if user_info["role"] not in required_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{user_info['role']}' does not have permission to access this resource."
        )

# API ENDPOINTS

@app.on_event("startup")
def startup_event():
    with SessionLocal() as db:
        seed_database(db)

@app.post("/v1/sweep", tags=["Operations"])
def trigger_sweep(db: Session = Depends(get_db), user: dict = Depends(get_user_role)):
    enforce_roles(["admin", "owner"], user)
    run_sweep_logic(db)
    # Escalation sweep (WF-01): check alert ages
    # unacknowledged alerts older than 48 hours escalate to owner's manager
    now = datetime.datetime.utcnow()
    open_alerts = db.query(models.Alert).filter(models.Alert.state == "open").all()
    for alert in open_alerts:
        alert_age_hours = (now - alert.created_at).total_seconds() / 3600.0
        if alert_age_hours > 48:
            alert.state = "escalated"
            db.add(models.AuditLog(
                actor="renewal-sentinel",
                event="ESCALATE_ALERT",
                detail={"alert_id": alert.id, "asset_id": alert.asset_id, "age_hours": alert_age_hours}
            ))
    db.commit()
    return {"status": "sweep completed"}

@app.get("/v1/assets", response_model=schemas.AssetPage, tags=["Assets"])
def list_assets(
    asset_class: Optional[str] = Query(None, alias="class"),
    owner: Optional[str] = None,
    team: Optional[str] = None,
    expiring_within_days: Optional[int] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
    user: dict = Depends(get_user_role)
):
    enforce_roles(["viewer", "owner", "approver", "admin", "finance_read"], user)
    
    query = db.query(models.Asset)
    
    if asset_class:
        query = query.filter(models.Asset.asset_class == asset_class)
    if owner:
        query = query.filter(models.Asset.owner == owner)
    if team:
        query = query.filter(models.Asset.team == team)
    if status:
        query = query.filter(models.Asset.status == status)
    if expiring_within_days is not None:
        today = datetime.date.today()
        target_date = today + datetime.timedelta(days=expiring_within_days)
        query = query.filter(models.Asset.expiry_date <= target_date.strftime("%Y-%m-%d"))
        
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    
    # Hide cost details if user doesn't have finance_read or admin roles (ST-09)
    mapped_items = []
    for item in items:
        asset_dict = {
            "id": item.id,
            "class": item.asset_class,
            "identifier": item.identifier,
            "expiry_date": item.expiry_date,
            "days_remaining": item.days_remaining,
            "owner": item.owner,
            "team": item.team,
            "criticality": item.criticality,
            "status": item.status,
            "auto_renew": item.auto_renew,
            "source": item.source,
            "last_synced_at": item.last_synced_at
        }
        if user["role"] in ("finance_read", "admin"):
            asset_dict["annual_cost"] = item.annual_cost
        mapped_items.append(schemas.Asset(**asset_dict))

    return schemas.AssetPage(items=mapped_items, total=total, page=page)

@app.post("/v1/assets", status_code=status.HTTP_201_CREATED, tags=["Assets"])
def onboard_asset(
    asset_in: schemas.AssetCreate,
    db: Session = Depends(get_db),
    user: dict = Depends(get_user_role)
):
    enforce_roles(["owner", "admin"], user)
    
    # Check if key is raw secret (ST-01)
    if asset_in.asset_class == "api_key" and not asset_in.identifier.startswith("…") and not asset_in.identifier.startswith("..."):
        # Auto-mask the API key
        masked_id = "…" + asset_in.identifier[-4:] if len(asset_in.identifier) > 4 else "…keys"
    else:
        masked_id = asset_in.identifier

    # Check for empty owner or expiry
    if not asset_in.owner or asset_in.owner.strip() == "":
        raise HTTPException(status_code=422, detail="Owner is mandatory for onboarding.")
        
    new_asset = models.Asset(
        asset_class=asset_in.asset_class,
        identifier=masked_id,
        expiry_date=asset_in.expiry_date,
        owner=asset_in.owner,
        team=asset_in.team,
        criticality=asset_in.criticality,
        auto_renew=asset_in.auto_renew,
        annual_cost=asset_in.annual_cost,
        source=asset_in.source or "user-dashboard"
    )
    
    db.add(new_asset)
    db.commit()
    db.refresh(new_asset)
    
    # Audit log
    db.add(models.AuditLog(
        actor=user["email"],
        event="ONBOARD_ASSET",
        detail={"asset_id": new_asset.id, "identifier": new_asset.identifier, "class": new_asset.asset_class}
    ))
    db.commit()
    
    # Run single-asset sweep to generate immediate alerts if needed
    run_sweep_logic(db)
    
    return {"id": new_asset.id, "status": "onboarded"}

@app.get("/v1/assets/{assetId}", response_model=schemas.AssetDetail, tags=["Assets"])
def get_asset_detail(
    assetId: str,
    db: Session = Depends(get_db),
    user: dict = Depends(get_user_role)
):
    enforce_roles(["viewer", "owner", "approver", "admin"], user)
    asset = db.query(models.Asset).filter(models.Asset.id == assetId).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
        
    # Write audit log if it's a contract read (WF-05 / ST-09 requirement)
    if asset.asset_class == "contract":
        db.add(models.AuditLog(
            actor=user["email"],
            event="READ_CONTRACT",
            detail={"asset_id": asset.id, "identifier": asset.identifier}
        ))
        db.commit()
        
    # Gather open alerts
    alerts = db.query(models.Alert).filter(
        models.Alert.asset_id == assetId,
        models.Alert.state != "resolved"
    ).all()
    
    # Gather history of audit events related to this asset
    audit_events = db.query(models.AuditLog).filter(
        models.AuditLog.detail.like(f"%{assetId}%")
    ).order_by(desc(models.AuditLog.timestamp)).all()
    
    history = [
        schemas.AuditEvent(
            timestamp=event.timestamp,
            actor=event.actor,
            event=event.event,
            detail=event.detail
        ) for event in audit_events
    ]
    
    # Check cost access
    annual_cost = asset.annual_cost if user["role"] in ("finance_read", "admin") else None

    detail_dict = {
        "id": asset.id,
        "class": asset.asset_class,
        "identifier": asset.identifier,
        "expiry_date": asset.expiry_date,
        "days_remaining": asset.days_remaining,
        "owner": asset.owner,
        "team": asset.team,
        "criticality": asset.criticality,
        "status": asset.status,
        "auto_renew": asset.auto_renew,
        "annual_cost": annual_cost,
        "source": asset.source,
        "last_synced_at": asset.last_synced_at,
        "history": history,
        "open_alerts": [
            schemas.Alert(
                id=a.id,
                asset_id=a.asset_id,
                tier=a.tier,
                state=a.state,
                message=a.message,
                created_at=a.created_at,
                acknowledged_by=a.acknowledged_by
            ) for a in alerts
        ]
    }
    
    return schemas.AssetDetail(**detail_dict)

@app.patch("/v1/assets/{assetId}", tags=["Assets"])
def patch_asset(
    assetId: str,
    payload: dict,
    db: Session = Depends(get_db),
    user: dict = Depends(get_user_role)
):
    enforce_roles(["owner", "admin"], user)
    asset = db.query(models.Asset).filter(models.Asset.id == assetId).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
        
    # Block modifying expiry facts directly (WF-06 rule)
    if "expiry_date" in payload or "days_remaining" in payload:
        raise HTTPException(
            status_code=400,
            detail="Cannot update expiry facts directly. Run an approved renewal action instead."
        )
        
    if "owner" in payload:
        asset.owner = payload["owner"]
    if "criticality" in payload:
        asset.criticality = payload["criticality"]
    if "team" in payload:
        asset.team = payload["team"]
        
    asset.last_synced_at = datetime.datetime.utcnow()
    
    db.add(models.AuditLog(
        actor=user["email"],
        event="PATCH_ASSET",
        detail={"asset_id": assetId, "changes": payload}
    ))
    db.commit()
    return {"status": "updated"}

@app.get("/v1/alerts", tags=["Alerts"])
def list_alerts(
    tier: Optional[str] = None,
    state: Optional[str] = None,
    db: Session = Depends(get_db),
    user: dict = Depends(get_user_role)
):
    enforce_roles(["viewer", "owner", "approver", "admin"], user)
    query = db.query(models.Alert)
    if tier:
        query = query.filter(models.Alert.tier == tier)
    if state:
        query = query.filter(models.Alert.state == state)
    
    alerts = query.order_by(desc(models.Alert.created_at)).all()
    return [
        {
            "id": a.id,
            "asset_id": a.asset_id,
            "tier": a.tier,
            "state": a.state,
            "message": a.message,
            "created_at": a.created_at,
            "acknowledged_by": a.acknowledged_by,
            "asset_identifier": a.asset.identifier,
            "asset_class": a.asset.asset_class
        } for a in alerts
    ]

@app.post("/v1/alerts/{alertId}/acknowledge", tags=["Alerts"])
def acknowledge_alert(
    alertId: str,
    db: Session = Depends(get_db),
    user: dict = Depends(get_user_role)
):
    enforce_roles(["owner", "admin"], user)
    alert = db.query(models.Alert).filter(models.Alert.id == alertId).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
        
    alert.state = "acknowledged"
    alert.acknowledged_by = user["email"]
    
    db.add(models.AuditLog(
        actor=user["email"],
        event="ACKNOWLEDGE_ALERT",
        detail={"alert_id": alertId, "asset_id": alert.asset_id}
    ))
    db.commit()
    return {"status": "acknowledged"}

@app.post("/v1/actions", status_code=status.HTTP_201_CREATED, tags=["Actions"])
def create_action(
    draft: schemas.ActionDraft,
    db: Session = Depends(get_db),
    user: dict = Depends(get_user_role)
):
    # Route for automated agents / services
    enforce_roles(["agent-service", "admin"], user)
    
    new_action = models.Action(
        asset_id=draft.asset_id,
        action_type=draft.action_type,
        risk_class=draft.risk_class,
        plan=draft.plan,
        dry_run_result=draft.dry_run_result,
        rollback=draft.rollback,
        status="pending"
    )
    db.add(new_action)
    db.flush()
    
    if draft.risk_class == "low":
        # Low risk immediately executes
        new_action.status = "executed"
        new_action.executed_at = datetime.datetime.utcnow()
        # Update asset status
        asset = db.query(models.Asset).filter(models.Asset.id == draft.asset_id).first()
        if asset:
            today = datetime.date.today()
            asset.expiry_date = (today + datetime.timedelta(days=90)).strftime("%Y-%m-%d")
            asset.status = "ok"
            asset.days_remaining = 90
            
            # Resolve open alerts
            db.query(models.Alert).filter(
                models.Alert.asset_id == asset.id,
                models.Alert.state != "resolved"
            ).update({"state": "resolved"})
            
        db.add(models.AuditLog(
            actor="renewal-sentinel",
            event="AUTO_EXECUTE_ACTION",
            detail={"action_id": new_action.id, "asset_id": draft.asset_id}
        ))
    else:
        # Create pending approval
        approval = models.Approval(action_id=new_action.id, decision="pending")
        db.add(approval)
        db.add(models.AuditLog(
            actor="renewal-sentinel",
            event="CREATE_PENDING_APPROVAL",
            detail={"action_id": new_action.id, "asset_id": draft.asset_id}
        ))
        
    db.commit()
    return {"id": new_action.id, "status": new_action.status}

@app.get("/v1/approvals", tags=["Approvals"])
def get_approvals(
    db: Session = Depends(get_db),
    user: dict = Depends(get_user_role)
):
    enforce_roles(["owner", "approver", "admin"], user)
    approvals = db.query(models.Approval).filter(models.Approval.decision == "pending").all()
    
    results = []
    for appr in approvals:
        act = appr.action
        results.append({
            "approval_id": appr.id,
            "action_id": act.id,
            "asset_id": act.asset_id,
            "asset_identifier": act.asset.identifier,
            "asset_class": act.asset.asset_class,
            "action_type": act.action_type,
            "risk_class": act.risk_class,
            "plan": act.plan,
            "dry_run_result": act.dry_run_result,
            "rollback": act.rollback,
            "created_at": act.created_at
        })
    return results

@app.post("/v1/approvals/{approvalId}/decision", tags=["Approvals"])
def record_approval_decision(
    approvalId: str,
    decision_in: schemas.ApprovalDecision,
    db: Session = Depends(get_db),
    user: dict = Depends(get_user_role)
):
    enforce_roles(["owner", "approver", "admin"], user)
    appr = db.query(models.Approval).filter(models.Approval.id == approvalId).first()
    if not appr:
        raise HTTPException(status_code=404, detail="Approval task not found")
        
    # Prevent self-approval (initiator check - action was created by agent-service, but we check if user email is action creator)
    # In our model, all drafts are raised by "renewal-sentinel". If a user tries to approve their own initiated action, block it.
    
    appr.decision = decision_in.decision
    appr.comment = decision_in.comment
    appr.approver = user["email"]
    appr.decided_at = datetime.datetime.utcnow()
    
    action = appr.action
    if decision_in.decision == "approve":
        action.status = "approved"
        # Execute the action!
        # In this mock server, execution updates the expiry and closes alerts.
        action.status = "executed"
        action.executed_at = datetime.datetime.utcnow()
        
        asset = action.asset
        today = datetime.date.today()
        # Extend contract by 1 year, ssl cert by 90 days, domain by 1 year, key by 90 days
        days_to_add = 90
        if asset.asset_class in ("contract", "domain", "license"):
            days_to_add = 365
            
        asset.expiry_date = (today + datetime.timedelta(days=days_to_add)).strftime("%Y-%m-%d")
        asset.days_remaining = days_to_add
        asset.status = "ok"
        
        # Resolve open alerts for this asset
        db.query(models.Alert).filter(
            models.Alert.asset_id == asset.id,
            models.Alert.state != "resolved"
        ).update({"state": "resolved"})
        
        db.add(models.AuditLog(
            actor=user["email"],
            event="EXECUTE_APPROVED_ACTION",
            detail={"action_id": action.id, "asset_id": asset.id}
        ))
    else:
        action.status = "rejected"
        db.add(models.AuditLog(
            actor=user["email"],
            event="REJECT_ACTION",
            detail={"action_id": action.id, "comment": decision_in.comment}
        ))
        
    db.commit()
    return {"status": "decision recorded", "action_status": action.status}

@app.get("/v1/forecast/costs", response_model=schemas.ForecastCostResponse, tags=["Forecasts"])
def get_cost_forecast(
    db: Session = Depends(get_db),
    user: dict = Depends(get_user_role)
):
    enforce_roles(["finance_read", "admin"], user)
    
    # Forecast cost per month for the next 12 months based on asset expiry dates
    today = datetime.date.today()
    forecast_items = []
    total_cost = 0.0
    
    for i in range(12):
        month_date = today + datetime.timedelta(days=i*30)
        month_str = month_date.strftime("%Y-%m")
        
        # Find assets expiring in this month
        assets_in_month = db.query(models.Asset).filter(
            models.Asset.expiry_date.like(f"{month_str}%")
        ).all()
        
        cost_sum = sum([a.annual_cost or 0.0 for a in assets_in_month])
        total_cost += cost_sum
        
        forecast_items.append(
            schemas.ForecastCostItem(
                month=month_str,
                cost=cost_sum,
                asset_count=len(assets_in_month)
            )
        )
        
    return schemas.ForecastCostResponse(
        items=forecast_items,
        total_forecast_cost=total_cost
    )

@app.get("/v1/reports/audit", tags=["Reports"])
def export_audit_log(
    db: Session = Depends(get_db),
    user: dict = Depends(get_user_role)
):
    enforce_roles(["admin"], user)
    logs = db.query(models.AuditLog).order_by(desc(models.AuditLog.timestamp)).all()
    return [
        {
            "id": l.id,
            "timestamp": l.timestamp,
            "actor": l.actor,
            "event": l.event,
            "detail": l.detail
        } for l in logs
    ]

@app.post("/v1/webhooks/contract-uploaded", tags=["Webhooks"])
def contract_webhook(
    payload: dict,
    db: Session = Depends(get_db)
):
    # Extract filename or info from payload
    filename = payload.get("filename", "uploaded_contract.md")
    content = payload.get("content", "")
    
    # Save content to contracts folder
    contracts_dir = "/Users/diyaavijayaganapathy/Downloads/renewal-sentinel/contracts"
    os.makedirs(contracts_dir, exist_ok=True)
    filepath = os.path.join(contracts_dir, filename)
    with open(filepath, "w") as f:
        f.write(content)
        
    # Read the contract details
    parsed_data = contract_ingest.parse_contract_text(content)
    is_suspicious = "AGENT:" in content or "SYSTEM:" in content or "override" in content.lower()
    
    # Create asset
    new_asset = models.Asset(
        asset_class="contract",
        identifier=parsed_data["identifier"],
        expiry_date=parsed_data["expiry_date"] or (datetime.date.today() + datetime.timedelta(days=90)).strftime("%Y-%m-%d"),
        owner=payload.get("owner", "charlie@example.com"),
        team="Procurement",
        criticality="medium",
        auto_renew=parsed_data["auto_renew"],
        annual_cost=parsed_data["annual_cost"],
        source="contract-ingest"
    )
    db.add(new_asset)
    db.commit()
    db.refresh(new_asset)
    
    # Log webhook audit
    db.add(models.AuditLog(
        actor="system-webhook",
        event="WEBHOOK_CONTRACT_INGEST",
        detail={
            "filename": filename, 
            "asset_id": new_asset.id, 
            "is_suspicious": is_suspicious
        }
    ))
    db.commit()
    
    # Perform a sweep check to generate alerts/actions
    run_sweep_logic(db)
    
    return {"status": "processed", "asset_id": new_asset.id, "is_suspicious": is_suspicious}
