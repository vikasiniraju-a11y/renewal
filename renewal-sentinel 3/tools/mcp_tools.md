# MCP Tool Definitions — Renewal Sentinel

Global rules for all tools:
- Store secrets in environment variables / secret manager references — **never in prompts**.
- Give minimum required permissions (least privilege); scopes reviewed quarterly.
- All credentials are short-lived (workload identity / STS); no long-lived static keys.
- Every tool call is logged with actor, inputs (secrets redacted), and result status.

---

## Tool: inventory-db
- **Purpose:** Read/write the asset inventory, alerts, actions, and audit log (system of record).
- **Inputs:** Parameterised SQL via a repository layer (no raw SQL from the model); entity + operation.
- **Outputs:** Typed records per `specs/api_contracts.yaml` schemas.
- **Permissions:** Read/write on `assets, alerts, actions, approvals`; **append-only** on `audit_log`.
- **Limitations:** Cannot DROP/ALTER tables; cannot modify `audit_log` rows; cannot bypass RBAC row filters.
- **Failure Handling:** Retry ×3 with backoff on transient errors; on persistent failure raise data-quality alert and halt dependent workflows.

## Tool: cert-scanner
- **Purpose:** Read-only TLS handshakes against configured endpoints + cloud certificate manager APIs (ACM, GCP Certificate Manager) to capture chain, SANs, issuer, expiry.
- **Inputs:** hostname:port list or cloud cert ARN/resource name.
- **Outputs:** Certificate metadata (never private keys).
- **Permissions:** Network egress to configured endpoints only; cloud API scope `certificates:describe/list` only.
- **Limitations:** Cannot request, import, renew, or delete certificates; max 1 probe per endpoint per 6h; 5s timeout.
- **Failure Handling:** Unreachable endpoint → mark asset `data_stale`, retry next cycle; 3 consecutive failures → WARNING alert to owner.

## Tool: registrar-api
- **Purpose:** Read domain records (expiry, auto-renew, lock, nameservers) and **draft** renewal orders.
- **Inputs:** domain name; for drafts — term (years), order metadata.
- **Outputs:** Domain metadata; draft order reference awaiting human approval.
- **Permissions:** `domains:read`, `orders:create-draft`. Pre-authorised billing may complete an **approved** order.
- **Cannot:** Transfer domains, change nameservers/DNS, unlock domains, change registrant contacts.
- **Failure Handling:** API limit hit → exponential backoff, fall back to WHOIS (read-only, 1/day); order rejection → surface registrar error verbatim to owner.

## Tool: secret-metadata
- **Purpose:** Read secret **metadata** (name, labels, created/rotated timestamps, version count, expiry) from GCP Secret Manager / AWS Secrets Manager / Vault.
- **Inputs:** project/path filters.
- **Outputs:** Metadata records with identifiers pre-masked to last 4 chars.
- **Permissions:** `secrets:metadata.list/get` **only** — the IAM role has no `versions.access` (payload) permission by design.
- **Cannot:** Read, create, rotate, disable, or delete secret values or versions.
- **Failure Handling:** Access denied → SECURITY alert (possible scope drift); missing expected secret → flag consumer-breakage risk on the linked asset.

## Tool: contract-repo
- **Purpose:** Read contract/license documents (PDF/DOCX) from the designated repository for clause extraction and expiry tracking.
- **Inputs:** folder/document id; ingest webhook payloads.
- **Outputs:** Extracted structured fields (renewal date, notice period, auto-renew clause, cost, seats) + summary.
- **Permissions:** Read-only on the `Contracts/` space; extraction results stored in inventory-db with `confidential` classification.
- **Cannot:** Edit, move, delete, or share documents; cannot access folders outside `Contracts/`.
- **Failure Handling:** Unparseable document → route to human review queue with the raw file linked, never guess values.

## Tool: notifier
- **Purpose:** Deliver alerts and escalations (Slack, email, PagerDuty).
- **Inputs:** recipient (from owner registry), tier, templated message, alert id.
- **Outputs:** Delivery receipts stored on the alert record.
- **Permissions:** Post to approved channels/addresses only (allow-listed); PagerDuty limited to the `renewals` service.
- **Cannot:** Message external addresses/vendors; cannot acknowledge or resolve pages.
- **Failure Handling:** Delivery failure → retry ×3, then fall back to next channel in ladder; total failure → mark alert `undelivered` (dashboard-visible).

## Tool: ticketing
- **Purpose:** Create/update Jira tickets for rotation runbooks, procurement renewals, and decision tasks.
- **Inputs:** project key, issue type, summary, description, links to asset/alert.
- **Outputs:** Ticket key + URL, linked back to the asset.
- **Permissions:** Create/update in projects `RENEW`, `PROC`, `SEC` only.
- **Cannot:** Delete tickets, change workflows, edit tickets it did not create, assign outside the owner registry.
- **Failure Handling:** Creation failure → queue and retry hourly; include pending-ticket status on the alert so nothing is silently lost.
