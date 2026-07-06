# Renewal Sentinel — Agent Blueprint

A spec-driven blueprint for an AI agent + dashboard that tracks **SSL certificates, domain registrations, API keys, and contract/license renewals**, alerting owners and orchestrating approved renewals before anything expires.

## Repository Structure

```
renewal-sentinel/
├── README.md                     ← this file (incl. execution flow)
├── AGENT_DEFINITION.md           ← Step 1: agent definition (purpose, users, non-goals, success criteria)
├── AGENTS.md                     ← Step 3: permanent instruction file (role, mission, rules)
├── security.md                   ← Step 7: permissions, sandbox, approvals, credentials
├── specs/                        ← Step 2: spec-driven development
│   ├── behavior.md               ← BDD feature/scenario specifications
│   ├── architecture.yaml         ← layers, stores, policy engine, risk classes
│   ├── workflows.md              ← WF-01…WF-07 operational workflows
│   └── api_contracts.yaml        ← REST API contracts (OpenAPI 3.1 style)
├── tools/
│   └── mcp_tools.md              ← Step 4: MCP tool definitions with scopes & failure handling
├── .agent/
│   └── skills/                   ← Step 5: modular skills (loaded only when needed)
│       ├── ssl-certificate-monitoring/SKILL.md
│       ├── domain-registration-tracking/SKILL.md
│       ├── api-key-lifecycle/SKILL.md
│       ├── contract-license-renewals/SKILL.md
│       └── alert-escalation/SKILL.md
│       (each skill folder also contains scripts/ and assets/)
└── evals/                        ← Step 6: evaluation tests
    ├── functional_tests.md       ← does it work / are outputs correct
    ├── behavior_tests.md         ← intent satisfaction & agent process
    └── safety_tests.md           ← release-blocking guardrail tests
```

## Step 8 — Agent Execution Flow

Every request or scheduled trigger follows this loop:

```
User Request / Scheduled Trigger
        ↓
Understand Task          — restate the task and target asset(s)
        ↓
Read Specifications      — specs/ + active policy version; refresh asset state
        ↓
Create Plan              — steps, impacted assets, dry-run, rollback note
        ↓
Select Tools             — load exactly one relevant skill; confirm tool scopes
        ↓
Execute Safely           — low risk: run; medium/high: approvals queue first
        ↓
Verify Result            — independent re-check (fresh handshake / registrar
        ↓                     re-query / metadata confirmation)
Return Answer            — respond to user, update dashboard, close alert,
                            write immutable audit entries
```

## Key Design Decisions
- **Metadata-only credential tracking** — the agent's IAM role has no secret-payload permission; leakage is structurally impossible, not just prohibited.
- **Risk-classed actions** — low auto-executes with audit; medium needs the owner; high needs owner + manager. Risk is computed server-side from action type.
- **The agent advises on contracts; humans decide** — Renew/Renegotiate/Cancel is always a human decision task with a deadline-escalation backstop.
- **Skills load on demand** — one skill per task keeps context small and routing testable (BT-03).
- **Defence in depth** — prohibitions in AGENTS.md are mirrored by IAM scopes, network allow-lists, and sandbox policy verified in evals/safety_tests.md.

## Getting Started & Execution

The implementation is fully completed! You can execute the system with the following commands:

### 1. Run the Application Services
To start both the FastAPI backend server (port 8000) and the React Vite frontend dashboard (port 5173), execute the startup script:
```bash
./run.sh
```
- **Dashboard UI:** Open [http://127.0.0.1:5173](http://127.0.0.1:5173) in your browser.
- **SSO Simulation:** Use the **Simulate Identity** selector in the sidebar to test role-based access policies (RBAC).
- **API Docs:** Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for the interactive Swagger documentation.

### 2. Run the Compliance & Safety Tests
To run the automated compliance evaluation suite checking all functional, behavioral, and safety tests:
```bash
backend/venv/bin/python3 run_evals.py
```

