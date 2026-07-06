# Behaviour Specification — Renewal Sentinel (BDD)

## Feature: SSL/TLS Certificate Expiry Monitoring
**What capability does the agent provide?** Continuous discovery and expiry tracking of TLS certificates across public endpoints, load balancers, and internal PKI.

### Scenario: Certificate approaching expiry
- **Given:** A certificate for `api.example.com` is in the inventory with expiry in 30 days and criticality = High
- **When:** The daily monitoring job runs
- **Then:** The agent creates a `WARNING` alert, notifies the certificate owner via Slack + email, updates the dashboard status to amber, and drafts an ACME renewal plan attached to the alert

### Scenario: Certificate expired despite alerts
- **Given:** A certificate passed its expiry date and remains in `EXPIRED` state
- **When:** The monitoring job detects `days_remaining <= 0`
- **Then:** The agent raises a `CRITICAL` incident, pages the on-call channel, escalates to the owner's manager, and marks the asset red on the dashboard — it does NOT attempt an unapproved emergency renewal

**Constraints:**
- Certificate chain and SAN details are stored; private keys are never read or stored.
- Endpoint scans are read-only TLS handshakes; no more than 1 probe per endpoint per 6 hours.

---

## Feature: Domain Registration Tracking
**What capability does the agent provide?** WHOIS/registrar API monitoring of domain expiry, auto-renew status, registrar lock, and nameserver drift.

### Scenario: Domain auto-renew disabled
- **Given:** `example.sg` expires in 55 days and registrar auto-renew flag = OFF
- **When:** The daily registrar sync runs
- **Then:** The agent flags the domain as `AT RISK`, alerts the domain owner explaining that auto-renew is off, and drafts (but does not submit) a registrar renewal order for approval

### Scenario: Nameserver change detected
- **Given:** A tracked domain's nameservers differ from the last recorded baseline
- **When:** The sync detects the drift
- **Then:** The agent raises a `SECURITY` alert to the domain owner and security channel, and records a before/after diff — it never reverts the change itself

**Constraints:**
- Respect registrar API rate limits; WHOIS fallback at most once per domain per day.
- Registrar credentials are read/draft-order scope only; no transfer or DNS-write scope.

---

## Feature: API Key & Credential Lifecycle Tracking
**What capability does the agent provide?** Tracks creation date, last-rotated date, expiry (where set), and rotation-policy compliance for API keys held in secret managers (e.g., GCP Secret Manager, AWS Secrets Manager, Vault).

### Scenario: Key exceeds rotation policy
- **Given:** A production API key was last rotated 100 days ago and policy requires rotation every 90 days
- **When:** The compliance evaluation runs
- **Then:** The agent marks the key `NON-COMPLIANT`, notifies the owning team with a rotation runbook, and opens a rotation ticket — it does NOT rotate the key automatically because rotation is classified high-risk

### Scenario: Key expiring with hard deadline
- **Given:** A third-party API key has a provider-enforced expiry in 14 days
- **When:** The daily job runs
- **Then:** The agent raises an `URGENT` alert with the provider's rotation instructions and blocks the alert from auto-resolving until a new key's metadata appears in the secret manager

**Constraints:**
- The agent reads secret **metadata only** (labels, timestamps, versions) — never secret payloads.
- Key identifiers are displayed truncated (last 4 characters) on the dashboard.

---

## Feature: Contract & License Renewal Tracking
**What capability does the agent provide?** Tracks vendor contracts, SaaS subscriptions, and software licenses — renewal dates, notice periods, auto-renewal clauses, seat counts, and cost.

### Scenario: Contract notice-period window opening
- **Given:** A SaaS contract renews on 30 Nov with a 60-day cancellation notice period
- **When:** The date reaches 90 days before renewal (notice period + 30-day buffer)
- **Then:** The agent alerts the contract owner and procurement, summarises the key clauses (term, cost, auto-renew, notice deadline), and creates a decision task: *Renew / Renegotiate / Cancel*

### Scenario: License seat over-utilisation
- **Given:** A license permits 100 seats and usage telemetry shows 112 active users
- **When:** The weekly license-compliance job runs
- **Then:** The agent flags a compliance risk, quantifies the true-up exposure, and notifies the license owner and procurement — it never disables user access itself

**Constraints:**
- Contract documents are read from the designated repository only; the agent summarises but never edits source contracts.
- Cost data visible only to roles with `finance_read` permission.

---

## Feature: Unified Dashboard & Reporting
### Scenario: Manager reviews renewal posture
- **Given:** Assets exist across all four classes
- **When:** A user opens the dashboard
- **Then:** The agent presents a heat-map by days-to-expiry (red < 14, amber < 45, green otherwise), filterable by asset class, owner, team, and criticality, with a 12-month renewal-cost forecast and CSV/PDF export

**Constraints:**
- Dashboard is read-only; every action button routes through the approval workflow.
- All views respect role-based access control.
