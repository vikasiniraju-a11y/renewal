# Workflows — Renewal Sentinel

Every workflow follows the standard execution flow:

```
User Request / Scheduled Trigger
        ↓
Understand Task
        ↓
Read Specifications & Policies
        ↓
Create Plan
        ↓
Select Tools (load only required skill)
        ↓
Execute Safely (dry-run → approval if risky → execute)
        ↓
Verify Result
        ↓
Return Answer / Update Dashboard + Audit Log
```

---

## WF-01 · Daily Expiry Sweep (scheduled)
1. **Trigger:** cron 05:00 SGT daily.
2. **Collect:** refresh inventory from all collectors that ran overnight; flag stale sources (> 24h) as data-quality issues.
3. **Evaluate:** policy engine computes `days_remaining` per asset; matches against threshold ladder (90/60/30/14/7/1 or per-asset override).
4. **Alert:** create/update alerts; deduplicate against open alerts (one alert per asset per tier).
5. **Notify:** Slack + email to owner; dashboard state refresh.
6. **Escalate:** any alert unacknowledged > 48h → owner's manager; CRITICAL → PagerDuty on-call.
7. **Verify:** confirm notification delivery receipts; log everything.

## WF-02 · SSL Certificate Renewal (semi-automated)
1. **Trigger:** WARNING alert at ≤ 30 days for a certificate.
2. **Plan:** agent drafts renewal — method (ACME auto / managed cert / CSR to CA), impacted endpoints, rollback step.
3. **Risk gate:**
   - Staging/dev + ACME-capable → **low risk** → auto-execute with full audit.
   - Production → **medium risk** → owner approval required in approvals queue.
4. **Execute:** run renewal in sandboxed worker; validate new cert (chain, SANs, expiry ≥ policy minimum) via fresh handshake.
5. **Verify:** confirm serving certificate changed on all endpoints; close alert; record evidence in audit log.
6. **Failure handling:** on any validation failure, roll back is NOT attempted automatically — raise URGENT alert with diagnostics.

## WF-03 · Domain Renewal
1. **Trigger:** domain ≤ 60 days to expiry OR auto-renew = OFF at any horizon ≤ 90 days.
2. **Plan:** draft registrar renewal order (term, cost estimate, registrar lock check).
3. **Approval:** always **medium risk** minimum — owner approves; > S$500/yr also requires procurement approval.
4. **Execute:** submit order via registrar API (order scope only, no payment execution unless pre-authorised billing exists).
5. **Verify:** re-query registrar for new expiry date; confirm registrar lock and nameservers unchanged; close alert.

## WF-04 · API Key Rotation (advisory + guided)
1. **Trigger:** rotation-policy breach or provider-enforced expiry ≤ 30 days.
2. **Plan:** agent generates a rotation runbook: create new version → update consumers (list discovered from labels/config refs) → verify → schedule old-key disable date.
3. **Approval:** **high risk** — owner + manager approve the runbook.
4. **Execute:** agent performs only the metadata-safe steps (create ticket, track checklist); actual secret creation is done by humans or a scoped pipeline — the agent never touches secret payloads.
5. **Verify:** new key version metadata visible in secret manager; consumers healthy; close alert after old-key disable date passes without incident.

## WF-05 · Contract / License Renewal Decision
1. **Trigger:** date reaches (renewal_date − notice_period − 30-day buffer).
2. **Summarise:** agent extracts term, cost, auto-renew clause, notice deadline, seat entitlement vs. usage; produces a one-page decision brief.
3. **Decision task:** owner + procurement choose **Renew / Renegotiate / Cancel** in the dashboard.
4. **Execute:** agent files the outcome — creates procurement ticket, drafts internal notice memo (cancellation notices to vendors are sent by humans), updates forecast.
5. **Verify:** decision recorded before notice deadline; if deadline within 7 days with no decision → CRITICAL escalation to owner's manager and CISO/procurement lead.

## WF-06 · New Asset Onboarding (user-initiated)
1. **Trigger:** user submits asset via dashboard form, or a collector discovers an unknown asset.
2. **Validate:** required fields — class, identifier, expiry source, owner, criticality; discovered assets without owner go to an *Unowned* queue (blocking metric).
3. **Baseline:** capture current state (cert chain / WHOIS record / key metadata / contract summary).
4. **Confirm:** notify owner with the asset card; owner confirms or corrects within 5 business days.

## WF-07 · Ad-hoc Query (user-initiated, conversational)
1. **Trigger:** user asks e.g. "what expires in the next 45 days for Team Payments?"
2. **Plan:** translate to inventory query; select `inventory-query` tool only.
3. **Execute:** read-only query; respond with table + dashboard deep-link.
4. **Constraint:** conversational path can never invoke action tools directly — actions always go through the approvals queue.
