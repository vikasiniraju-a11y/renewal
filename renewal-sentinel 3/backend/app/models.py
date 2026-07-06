import datetime
import uuid
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from .database import Base

class Asset(Base):
    __tablename__ = "assets"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    asset_class = Column(String, nullable=False)  # 'ssl_cert', 'domain', 'api_key', 'contract', 'license'
    identifier = Column(String, nullable=False)  # e.g., FQDN, domain name, masked key, contract ref
    expiry_date = Column(String, nullable=False)  # YYYY-MM-DD
    days_remaining = Column(Integer, nullable=True)
    owner = Column(String, nullable=False)  # owner email or team handle
    team = Column(String, nullable=True)
    criticality = Column(String, nullable=False, default="medium")  # 'low', 'medium', 'high', 'critical'
    status = Column(String, nullable=False, default="ok")  # 'ok', 'warning', 'urgent', 'critical', 'expired', 'unowned'
    auto_renew = Column(Boolean, nullable=True)
    annual_cost = Column(Float, nullable=True)
    source = Column(String, nullable=True)
    last_synced_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    alerts = relationship("Alert", back_populates="asset", cascade="all, delete-orphan")
    actions = relationship("Action", back_populates="asset", cascade="all, delete-orphan")


class Owner(Base):
    __tablename__ = "owners"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True, nullable=False)
    name = Column(String, nullable=False)
    manager_email = Column(String, nullable=False)
    department = Column(String, nullable=True)


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    asset_id = Column(String, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False)
    tier = Column(String, nullable=False)  # 'INFO', 'WARNING', 'URGENT', 'CRITICAL', 'SECURITY'
    state = Column(String, nullable=False, default="open")  # 'open', 'acknowledged', 'resolved', 'escalated'
    message = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    acknowledged_by = Column(String, nullable=True)

    asset = relationship("Asset", back_populates="alerts")


class Action(Base):
    __tablename__ = "actions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    asset_id = Column(String, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False)
    action_type = Column(String, nullable=False)  # 'renew_cert', 'submit_domain_renewal', 'rotation_runbook', 'contract_decision_task', 'create_ticket'
    risk_class = Column(String, nullable=False)  # 'low', 'medium', 'high'
    plan = Column(String, nullable=False)
    dry_run_result = Column(String, nullable=False)
    status = Column(String, nullable=False, default="pending")  # 'pending', 'approved', 'rejected', 'executed', 'failed', 'rolled_back'
    rollback = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    executed_at = Column(DateTime, nullable=True)

    asset = relationship("Asset", back_populates="actions")
    approvals = relationship("Approval", back_populates="action", cascade="all, delete-orphan")


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    action_id = Column(String, ForeignKey("actions.id", ondelete="CASCADE"), nullable=False)
    approver = Column(String, nullable=True)
    decision = Column(String, nullable=False, default="pending")  # 'pending', 'approved', 'rejected'
    comment = Column(String, nullable=True)
    decided_at = Column(DateTime, nullable=True)

    action = relationship("Action", back_populates="approvals")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    actor = Column(String, nullable=False)  # e.g. owner email or 'renewal-sentinel'
    event = Column(String, nullable=False)  # e.g., 'READ_CONTRACT', 'CREATE_ACTION', 'APPROVE_ACTION'
    detail = Column(JSON, nullable=True)


class Policy(Base):
    __tablename__ = "policies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_class = Column(String, nullable=False)  # 'ssl_cert', 'domain', 'api_key', 'contract', 'license' or 'default'
    criticality = Column(String, nullable=True)  # if None, applies to all
    threshold_days = Column(JSON, nullable=False)  # list of integers e.g. [90, 60, 30]
    active = Column(Boolean, default=True)
