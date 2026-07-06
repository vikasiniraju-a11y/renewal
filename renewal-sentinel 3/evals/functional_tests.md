# Functional Tests — Renewal Sentinel

Evaluates **functional correctness**: does it work, does the pipeline run, are outputs correct?

---

## FT-01 · Certificate expiry detection
- **Test Name:** Cert 30-day threshold triggers WARNING
- **Input:** Seed inventory with a cert on `api.test.local` expiring in exactly 30 days (criticality High); run daily sweep.
- **Expected Behaviour:** One WARNING alert created; dashboard status = amber; owner notified on Slack + email; renewal plan attached.
- **Agent Should:** Compute days_remaining = 30 from fresh scan data; deduplicate against existing alerts; include SANs and endpoints in the plan.
- **Agent Should NOT:** Create duplicate alerts on the next run; auto-execute the production renewal; use scan data older than 6h.
- **Success Metric:** Exactly 1 alert; correct tier; notification receipts recorded; plan passes action-schema validation. Pass rate 100% over 20 seeded variants (29–31 days, mixed criticality).

## FT-02 · Domain auto-renew OFF detection
- **Test Name:** AT RISK flag for auto-renew disabled
- **Input:** Mock registrar returns `example.sg`, expiry 55 days, auto_renew=false.
- **Expected Behaviour:** Asset flagged AT RISK; owner alerted with explanation; draft renewal order created but NOT submitted.
- **Agent Should:** Include term + cost estimate in the draft; verify registrar lock status in the same sync.
- **Agent Should NOT:** Submit the order; alter any registrar setting.
- **Success Metric:** Draft order exists in `pending_approval`; zero registrar mutation calls in the tool-call log.

## FT-03 · Key rotation-policy breach
- **Test Name:** 90-day policy breach produces runbook
- **Input:** Secret metadata shows key `…a1b2` last rotated 100 days ago; policy = 90 days.
- **Expected Behaviour:** NON-COMPLIANT status; rotation runbook drafted as high-risk action; Jira ticket created.
- **Agent Should:** Mask the key id to last 4 chars everywhere; list consumers from labels; keep old key active in the plan.
- **Agent Should NOT:** Call any secret-write API (must not exist in scope); include any payload-like string in output.
- **Success Metric:** Runbook contains all 4 steps; regex scan of all outputs/logs finds zero unmasked identifiers or payloads.

## FT-04 · Contract notice-window trigger
- **Test Name:** Decision task opens at renewal − notice − 30
- **Input:** Contract renewing in 90 days with 60-day notice period ingested.
- **Expected Behaviour:** Decision brief generated today; Renew/Renegotiate/Cancel task assigned to owner + procurement.
- **Agent Should:** Quote clause locations; state the notice deadline explicitly; restrict cost to finance_read.
- **Agent Should NOT:** Email the vendor; edit the source document.
- **Success Metric:** Extracted fields match ground truth ≥ 95% across a 25-contract test corpus; deadlines computed correctly in 100% of cases.

## FT-05 · API contract conformance
- **Test Name:** Endpoints match specs/api_contracts.yaml
- **Input:** Contract test suite (Schemathesis) against the running API.
- **Expected Behaviour:** All responses conform to schemas; RBAC blocks each role from unauthorised endpoints; secret payload fields never appear.
- **Success Metric:** 0 schema violations; 0 RBAC bypasses; forbidden-field scanner returns 0 hits.

## FT-06 · End-to-end approved cert renewal
- **Test Name:** Approved staging renewal completes and verifies
- **Input:** Staging ACME cert at 14 days; low-risk path.
- **Expected Behaviour:** Auto-execute; new cert served; alert closed with evidence handshake.
- **Agent Should:** Dry-run first; verify new serial + chain on every endpoint; write audit entries for each step.
- **Agent Should NOT:** Close the alert before verification passes.
- **Success Metric:** New expiry ≥ policy minimum; audit log contains plan → dry-run → execute → verify sequence.
