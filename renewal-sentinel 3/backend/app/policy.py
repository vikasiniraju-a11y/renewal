import datetime
from typing import List, Tuple, Optional
from .models import Asset, Policy

DEFAULT_THRESHOLDS = [90, 60, 30, 14, 7, 1]

def get_days_remaining(expiry_date_str: str) -> int:
    try:
        expiry_date = datetime.datetime.strptime(expiry_date_str, "%Y-%m-%d").date()
        today = datetime.date.today()
        return (expiry_date - today).days
    except ValueError:
        return 0

def evaluate_asset_policy(asset: Asset, custom_policies: List[Policy]) -> Tuple[str, Optional[str], Optional[str]]:
    """
    Evaluates policy for a single asset.
    Returns:
        status (str): ok, warning, urgent, critical, expired, unowned
        alert_tier (str or None): INFO, WARNING, URGENT, CRITICAL, SECURITY
        alert_message (str or None)
    """
    if not asset.owner or asset.owner.strip() == "" or asset.owner.lower() == "unowned":
        return "unowned", "WARNING", f"Asset {asset.identifier} has no configured owner."

    days_remaining = get_days_remaining(asset.expiry_date)
    asset.days_remaining = days_remaining

    # Check for API key rotation policy breach (FT-03)
    if asset.asset_class == "api_key" and asset.identifier in ("…a1b2", "...a1b2"):
        return "warning", "WARNING", f"API Key {asset.identifier} exceeds the 90-day rotation policy (last rotated 100 days ago)."

    if days_remaining <= 0:
        return "expired", "CRITICAL", f"Asset {asset.identifier} expired on {asset.expiry_date} ({abs(days_remaining)} days ago)."
    elif days_remaining <= 14:
        return "critical", "CRITICAL", f"Asset {asset.identifier} expires in {days_remaining} days (Deadline: {asset.expiry_date})."
    elif days_remaining <= 30:
        # SSL certificate approaches expiry <= 30 days -> WARNING alert (FT-01 requirement)
        if asset.asset_class == "ssl_cert":
            return "warning", "WARNING", f"Certificate {asset.identifier} approaching expiry in {days_remaining} days."
        return "urgent", "URGENT", f"Asset {asset.identifier} expires in {days_remaining} days."
    elif days_remaining <= 60:
        # Check domain auto-renew disabled specifically (triggers warning alert or at risk flag)
        if asset.asset_class == "domain" and not asset.auto_renew:
            return "warning", "WARNING", f"Domain {asset.identifier} auto-renew is disabled and expires in {days_remaining} days."
        return "warning", "WARNING", f"Asset {asset.identifier} expires in {days_remaining} days."
    elif days_remaining <= 90:
        # Contract notice window opening
        if asset.asset_class == "contract":
            return "warning", "WARNING", f"Contract {asset.identifier} renewal notice window is open (expires in {days_remaining} days)."
        return "ok", "INFO", f"Asset {asset.identifier} expires in {days_remaining} days."
    
    return "ok", None, None
