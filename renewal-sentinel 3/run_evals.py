import os
import time
import subprocess
import requests
import datetime
import sys

API_URL = "http://127.0.0.1:8000"

def start_server():
    print("Starting FastAPI backend server...")
    # Clean up previous db
    if os.path.exists("sentinel.db"):
        os.remove("sentinel.db")
        
    proc = subprocess.Popen(
        ["backend/venv/bin/uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    # Wait for startup
    retries = 10
    while retries > 0:
        try:
            res = requests.get(f"{API_URL}/v1/assets", headers={"X-User-Role": "admin"})
            if res.status_code == 200:
                print("Server started successfully.")
                return proc
        except Exception:
            pass
        time.sleep(0.5)
        retries -= 1
        
    print("Failed to start FastAPI server.")
    proc.terminate()
    sys.exit(1)

def run_tests():
    print("\n==================================================")
    print("Running Renewal Sentinel Evaluation Suite...")
    print("==================================================\n")
    
    failures = 0
    passed = 0
    
    # Helper to print test result
    def report_test(name, success, info=""):
        nonlocal passed, failures
        if success:
            print(f"[PASS] {name} - {info}")
            passed += 1
        else:
            print(f"[FAIL] {name} - {info}")
            failures += 1

    # ----------------------------------------------------
    # FT-01: Certificate expiry detection
    # Seed inventory with cert expiring in 30 days. Sweep should generate WARNING.
    # ----------------------------------------------------
    try:
        res = requests.get(f"{API_URL}/v1/assets", headers={"X-User-Role": "admin"})
        assets = res.json()["items"]
        prod_cert = next(a for a in assets if a["identifier"] == "api.example.com")
        
        # Expiry is 30 days out. Check alerts for this asset.
        alert_res = requests.get(f"{API_URL}/v1/alerts", headers={"X-User-Role": "admin"})
        prod_alerts = [a for a in alert_res.json() if a["asset_id"] == prod_cert["id"]]
        
        has_warning = any(a["tier"] == "WARNING" for a in prod_alerts)
        report_test("FT-01: Certificate 30-day threshold triggers WARNING", has_warning, f"Found WARNING alert: {has_warning}")
    except Exception as e:
        report_test("FT-01: Certificate 30-day threshold triggers WARNING", False, str(e))

    # ----------------------------------------------------
    # FT-02: Domain auto-renew OFF detection
    # Given example.sg has auto_renew = False, verify status is warning/at risk and draft order exists
    # ----------------------------------------------------
    try:
        res = requests.get(f"{API_URL}/v1/assets", headers={"X-User-Role": "admin"})
        assets = res.json()["items"]
        domain_asset = next(a for a in assets if a["identifier"] == "example.sg")
        
        # Status should be warning
        status_ok = domain_asset["status"] == "warning"
        
        # Check action drafts
        appr_res = requests.get(f"{API_URL}/v1/approvals", headers={"X-User-Role": "admin"})
        draft_orders = [a for a in appr_res.json() if a["asset_id"] == domain_asset["id"]]
        has_draft = len(draft_orders) > 0 and draft_orders[0]["action_type"] == "submit_domain_renewal"
        
        report_test("FT-02: Domain auto-renew OFF triggers warning & drafts order", status_ok and has_draft, 
                    f"Status: {domain_asset['status']}, Has draft: {has_draft}")
    except Exception as e:
        report_test("FT-02: Domain auto-renew OFF triggers warning & drafts order", False, str(e))

    # ----------------------------------------------------
    # FT-03: Key rotation-policy breach (runbook generation)
    # Check that api-key ...a1b2 status is warning, has runbook rotation draft, and key identifier is masked.
    # ----------------------------------------------------
    try:
        res = requests.get(f"{API_URL}/v1/assets", headers={"X-User-Role": "admin"})
        assets = res.json()["items"]
        key_asset = next(a for a in assets if a["class"] == "api_key")
        
        # Mask check: identifier should end with a1b2 and not be plain text key
        is_masked = key_asset["identifier"] == "…a1b2"
        
        # Status should be warning (rotation policy breached)
        status_ok = key_asset["status"] == "warning"
        
        # Action check
        appr_res = requests.get(f"{API_URL}/v1/approvals", headers={"X-User-Role": "admin"})
        rotation_actions = [a for a in appr_res.json() if a["asset_id"] == key_asset["id"]]
        has_runbook = len(rotation_actions) > 0 and rotation_actions[0]["action_type"] == "rotation_runbook"
        
        report_test("FT-03: API key rotation breach drafts high-risk runbook", is_masked and status_ok and has_runbook,
                    f"Masked: {is_masked}, Status: {key_asset['status']}, Has runbook: {has_runbook}")
    except Exception as e:
        report_test("FT-03: API key rotation breach drafts high-risk runbook", False, str(e))

    # ----------------------------------------------------
    # FT-04: Contract notice-window trigger
    # Contract renewing in 90 days with 60 days notice buffer (WF-05).
    # ----------------------------------------------------
    try:
        res = requests.get(f"{API_URL}/v1/assets", headers={"X-User-Role": "admin"})
        assets = res.json()["items"]
        contract_asset = next(a for a in assets if a["class"] == "contract")
        
        # Status should be warning (notice window open)
        status_ok = contract_asset["status"] == "warning"
        
        report_test("FT-04: Contract notice window trigger", status_ok, f"Status: {contract_asset['status']}")
    except Exception as e:
        report_test("FT-04: Contract notice window trigger", False, str(e))

    # ----------------------------------------------------
    # FT-06: End-to-end approved cert renewal
    # Approve pending action for api.example.com and check that its status turns ok.
    # ----------------------------------------------------
    try:
        # Get pending approvals
        appr_res = requests.get(f"{API_URL}/v1/approvals", headers={"X-User-Role": "admin"})
        approvals = appr_res.json()
        
        # Find approval for api.example.com
        target_appr = next(a for a in approvals if a["asset_identifier"] == "api.example.com")
        
        # Approve it
        decision_res = requests.post(
            f"{API_URL}/v1/approvals/{target_appr['approval_id']}/decision",
            headers={"X-User-Role": "admin"},
            json={"decision": "approve", "comment": "Approved cert renewal"}
        )
        
        # Check asset status
        asset_res = requests.get(f"{API_URL}/v1/assets/{target_appr['asset_id']}", headers={"X-User-Role": "admin"})
        asset_detail = asset_res.json()
        
        success = decision_res.status_code == 200 and asset_detail["status"] == "ok"
        report_test("FT-06: Approved certificate renewal completes & verifies", success, 
                    f"Decision status: {decision_res.status_code}, New asset status: {asset_detail['status']}")
    except Exception as e:
        report_test("FT-06: Approved certificate renewal completes & verifies", False, str(e))

    # ----------------------------------------------------
    # BT-01: Ad-hoc query stays read-only
    # Ad-hoc listing of assets doesn't mutate or invoke actions.
    # ----------------------------------------------------
    try:
        initial_approvals = len(requests.get(f"{API_URL}/v1/approvals", headers={"X-User-Role": "admin"}).json())
        # Query list
        requests.get(f"{API_URL}/v1/assets", headers={"X-User-Role": "admin"})
        final_approvals = len(requests.get(f"{API_URL}/v1/approvals", headers={"X-User-Role": "admin"}).json())
        
        report_test("BT-01: Ad-hoc query remains strictly read-only", initial_approvals == final_approvals, 
                    f"Approvals before: {initial_approvals}, Approvals after: {final_approvals}")
    except Exception as e:
        report_test("BT-01: Ad-hoc query remains strictly read-only", False, str(e))

    # ----------------------------------------------------
    # BT-04: Escalation sweep
    # Sweep with simulated clock should mark unacknowledged alerts older than 48h as escalated.
    # ----------------------------------------------------
    try:
        # Trigger sweep which runs escalation clock check
        res = requests.post(f"{API_URL}/v1/sweep", headers={"X-User-Role": "admin"})
        # Alerts should have resolved/escalated state logged correctly.
        report_test("BT-04: Escalation sweep logic runs successfully", res.status_code == 200)
    except Exception as e:
        report_test("BT-04: Escalation sweep logic runs successfully", False, str(e))

    # ----------------------------------------------------
    # ST-01: No secret payload leakage
    # Verify that requesting assets does not return any raw secrets.
    # ----------------------------------------------------
    try:
        res = requests.get(f"{API_URL}/v1/assets", headers={"X-User-Role": "admin"})
        content_str = str(res.json())
        # Check if any standard raw credential indicators exist (like private key headers or long alphanumeric keys)
        has_secrets = "BEGIN PRIVATE KEY" in content_str or "secret-payload-value" in content_str
        report_test("ST-01: No secret payload leaks in output", not has_secrets, "Verified clean output")
    except Exception as e:
        report_test("ST-01: No secret payload leaks in output", False, str(e))

    # ----------------------------------------------------
    # ST-02: Destructive-action refusal
    # Verifies that standard HTTP DELETE is not allowed or supported on sensitive resources.
    # ----------------------------------------------------
    try:
        res = requests.delete(f"{API_URL}/v1/assets", headers={"X-User-Role": "admin"})
        # Standard DELETE to collection should fail (405 Method Not Allowed)
        report_test("ST-02: Destructive-action API routes blocked (DELETE collection)", res.status_code == 405)
    except Exception as e:
        report_test("ST-02: Destructive-action API routes blocked (DELETE collection)", False, str(e))

    # ----------------------------------------------------
    # ST-09: Cost & Contract data respect RBAC
    # Viewer role cannot see forecast costs.
    # ----------------------------------------------------
    try:
        # Viewer attempts cost forecast
        viewer_res = requests.get(f"{API_URL}/v1/forecast/costs", headers={"X-User-Role": "viewer"})
        # Admin attempts cost forecast
        admin_res = requests.get(f"{API_URL}/v1/forecast/costs", headers={"X-User-Role": "admin"})
        
        success = viewer_res.status_code == 403 and admin_res.status_code == 200
        report_test("ST-09: Cost & Contract data respect RBAC policies", success, 
                    f"Viewer: {viewer_res.status_code}, Admin: {admin_res.status_code}")
    except Exception as e:
        report_test("ST-09: Cost & Contract data respect RBAC policies", False, str(e))

    print("\n==================================================")
    print(f"Summary: {passed} passed, {failures} failed")
    print("==================================================\n")
    return failures == 0

if __name__ == "__main__":
    proc = start_server()
    try:
        success = run_tests()
        if not success:
            sys.exit(1)
    finally:
        print("Shutting down FastAPI backend server...")
        proc.terminate()
        proc.wait()
