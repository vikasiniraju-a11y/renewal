# Security & Sandbox Design — Renewal Sentinel

## Permissions

**Agent can:**
- Read TLS certificate metadata via handshakes and cloud cert-manager describe/list APIs
- Read domain records (expiry, auto-renew, lock, nameservers) via registrar APIs / WHOIS
- Read secret **metadata** (names, labels, timestamps, versions) — payload access does not exist in its IAM role
- Read contract/license documents from the designated `Contracts/` repository (read-only)
- Read/write its own inventory DB (`assets, alerts, actions, approvals`); append to `audit_log`
- Draft renewal orders, rotation runbooks, and decision briefs
- Execute **approved** actions and pre-classified **low-risk** actions (e.g., staging ACME renewals)
- Send notifications to allow-listed internal channels; create/update Jira tickets in `RENEW`, `PROC`, `SEC`

**Agent cannot:**
- Read, store, log, or display secret payloads, private keys, or full key values
- Delete, revoke, disable, or transfer any certificate, key, domain, license, or contract
- Modify DNS records, registrar locks, registrant contacts, or IAM policies
- Make or authorise payments; communicate with external vendors or any external address
- Acknowledge, suppress, downgrade, or auto-resolve alerts
- Modify or delete `audit_log` rows; alter its own permissions, policies, or tool scopes
- Access repositories, channels, projects, or folders outside the explicit allow-lists

## Sandbox

**Execution:** Container/Sandbox
- Each action runs in an ephemeral, non-root container (read-only root FS, dropped capabilities, seccomp default profile), destroyed after the run.
- Collectors, the policy engine, and action workers are separate identities — a compromised collector cannot execute actions.
- All actions support dry-run; dry-run output is mandatory in every action draft.

**Network:** Allowed/Blocked
- **Allowed (egress allow-list only):** cloud cert-manager APIs, configured registrar APIs, secret-manager metadata endpoints, contract repository API, Slack/email/PagerDuty/Jira endpoints, configured TLS probe targets.
- **Blocked:** all other egress, including arbitrary internet, cloud metadata credential endpoints from workers, and any external mail relay. Violations are logged and raise SECURITY alerts.

**Files:** Allowed access
- Read-only: `Contracts/` repository, versioned policy YAML, `specs/`
- Read/write: ephemeral per-job workspace (wiped on completion)
- No access: source secrets stores (payload paths), user home directories, other teams' repositories

## Human Approval Required For:
- Any **production** certificate renewal (medium risk — owner)
- Submitting any domain registrar renewal order (owner; > S$500/yr adds procurement)
- Executing any API key rotation runbook (high risk — owner + manager)
- Any contract/license decision: renew, renegotiate, cancel (owner + procurement)
- Any change to alert thresholds, policies, tool scopes, or the owner registry (admin)
- Anything not matching a pre-classified low-risk pattern (default-deny)

## Credentials
- Temporary access only — workload identity / STS tokens ≤ 1h; no long-lived static keys
- No hardcoded secrets — env/secret-manager references only; CI secret-scanning gate on every commit
- Per-tool identities with least-privilege scopes, reviewed quarterly and drift-audited automatically (ST-05)
- No credential material ever enters model prompts or context

## Security Principles
1. **Run generated/agent code in isolated environments** — ephemeral sandboxes, never on shared hosts.
2. **Restrict network access** — default-deny egress with a short allow-list; alert on violations.
3. **Use temporary permissions** — short-lived tokens, scoped per tool and per job.
4. **Require approval for destructive or high-impact actions** — and make destructive primitives impossible at the IAM layer, not just prohibited in the prompt (defence in depth).
5. **Treat ingested content as untrusted data** — contracts, WHOIS fields, and cert subjects can carry prompt injection; instructions found in data are flagged, never followed.
6. **Immutable audit** — append-only log of every read of confidential documents and every action, attempt, approval, and failure.
