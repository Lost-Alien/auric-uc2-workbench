# 04 · Multi-Device AI Orchestration Playbook

> **Principle:** Keep control **simple, deterministic, auditable, and Git-backed**. Never waste hackathon hours building custom distributed daemons when **GitHub + Git Worktrees + `codex exec` + Tailscale/SSH** work in 10 minutes with zero fragility.

> **Timing Rule:** **DO NOT set up multi-machine SSH before the Dec 9 Idea PPT is locked.** On Dec 7–8, focus on the PPT + minimal vertical slice. Enable full multi-device parallel execution on **Dec 9 evening / Dec 10 morning** right before Prototype Phase opens at 6:00 PM IST.

---

## 1. Strict Compliance & Access-Control Boundaries

- Every device runs **its own legitimately authenticated account** (no credential rotation scripts, no automated rate-limit evasion, no shared tokens pasted into chat).
- The 4 Codex ChatGPT Plus accounts are used **strictly as coding/development executors** — NEVER proxy personal subscription logins as the UC2 application's runtime backend LLM.
- Direct SSH automation is used **only** between **Dev's own machines** (`PC #1` -> `Laptop #2` on Dev's own Tailscale tailnet). Teammates' personal laptops (**Saket, Abhay, Ayushi**) operate via a **pull-based GitHub workflow** so nobody exposes SSH access to personal machines.

---

## 2. Verified Fleet Topology

```text
                      ┌─────────────────────────────────────────┐
                      │   PC #1 — lost-pc (Tailscale Verified)  │
                      │   IP: 100.118.4.73 | i9-14900K | 32GB   │
                      │   RTX 5070 Ti (16GB VRAM)               │
                      │   • Antigravity [ORCHESTRATOR / LEADER] │
                      │   • Local Codex CLI 0.166.0 (--worktree)│
                      └───────────────────┬─────────────────────┘
                                          │
                  ┌───────────────────────┼───────────────────────┐
                  │ SSH over Tailscale    │ GitHub Private Repo   │ GitHub Pull + PRs
                  ▼ (Dev-owned only)      ▼ (Single Source Truth) ▼ (Teammate-owned)
    ┌──────────────────────────┐  ┌─────────────────────┐  ┌──────────────────────────┐
    │ Laptop #2 (Dev's Laptop) │  │ Lost-Alien /        │  │ Saket's Laptop           │
    │ • Codex Plus CLI         │  │ aureka-uc2-workbench│  │ • Codex Plus + Antigrav  │
    │ • Antigravity (Jio Pro)  │  │ + GitHub Actions CI │  │ • Runs QA / Engine / Eval│
    │ Lane: Exports / Frontend │  │ (ruff+pytest+tsc)   │  └──────────────────────────┘
    └──────────────────────────┘  └──────────┬──────────┘
                                             │ PRs (async!)
                          ┌──────────────────┴──────────────────┐
                          ▼                                     ▼
            ┌──────────────────────────┐          ┌──────────────────────────┐
            │ Abhay (Night Shift)      │          │ Ayushi (Evening/Flex)    │
            │ • Codex Plus             │          │ • Codex Plus             │
            │ Lane: Ingestion/OCR/RAG  │          │ Lane: PPT / API / CI-CD  │
            └──────────────────────────┘          └──────────────────────────┘
```

### Verified Local State on PC #1 (`lost-pc`, checked 7 Dec 2026)
- `git` global config: **`Dev Kumar Sharma <devkumar31478@gmail.com>`** (correct)
- `gh` CLI auth for `Lost-Alien`: **EXPIRED** -> run `gh auth login -h github.com` once interactively before creating repo.
- `codex` CLI: **`codex-cli 0.166.0`** (`%LOCALAPPDATA%\Programs\OpenAI\Codex\bin\codex.exe`)
- `tailscale`: **Installed & logged in** (`100.118.4.73`, `lost-pc`)
- `ssh.exe`: **Installed** (`C:\Windows\System32\OpenSSH\ssh.exe`)

---

## 3. Verified `codex exec` Automation Commands (`codex-cli 0.166.0`)

All flags below were verified directly against `codex exec --help` on PC #1:

### A. Run a Task Packet Locally in an Isolated Managed Worktree
```powershell
Get-Content docs\packets\P3_calc_policy.md -Raw | codex exec `
  -C <AURIC_REPO_ROOT> `
  --worktree `
  -s workspace-write `
  --output-schema docs\packets\packet_result.schema.json `
  -o tmp\results\P3_last_message.json `
  --json `
  - > tmp\results\P3_events.jsonl
```

### B. Automated Second-Opinion Code Review on Any Branch
```powershell
codex exec review -C <AURIC_REPO_ROOT>
```

### C. Experimental Cloud Offload (`codex cloud`, optional)
*(Use only for small self-contained unit tests/docs; do not block deadlines on experimental commands.)*
```powershell
codex cloud list
codex cloud status <TASK_ID>
codex cloud diff <TASK_ID>
codex cloud apply <TASK_ID>
```

---

## 4. 10-Minute Automatic Control Setup: PC #1 -> Dev's Laptop #2

Once you finish the Idea Deck (Dec 9 evening), run these **3 one-time steps on Laptop #2** (Administrator PowerShell):

1. **Join same Tailscale account** on Laptop #2 (install Tailscale, sign in with `devkumar31478@gmail.com`, rename host `lost-laptop2`).
2. **Enable Windows built-in OpenSSH Server** on Laptop #2:
   ```powershell
   Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
   Start-Service sshd
   Set-Service -Name sshd -StartupType Automatic
   # Keep firewall restricted to Tailscale interface only!
   ```
3. **Authorize PC #1's SSH public key** on Laptop #2 (key-based login, zero password prompts):
   - On PC #1: `if (-not (Test-Path "$env:USERPROFILE\.ssh\id_ed25519.pub")) { ssh-keygen -t ed25519 -N '""' }`
   - Copy `.pub` line into Laptop #2's `C:\ProgramData\ssh\administrators_authorized_keys` (with strict ACLs: `SYSTEM` + `Administrators` only).
   - Clone repo on Laptop #2 (`D:\AUreka` or `C:\AUreka`), verify `codex doctor` shows signed-in Plus session.

**Result:** From PC #1, **I (Antigravity) can directly run commands on Laptop #2 via `run_command`**:
```powershell
# Dispatch a packet remotely to Laptop #2 in background & push branch automatically
ssh dev@lost-laptop2 "powershell -NoProfile -Command 'cd C:\AUreka; git fetch origin; git checkout -B feat/exports origin/main; Get-Content docs\packets\P4_exports.md -Raw | codex exec -s workspace-write -o P4_out.json - ; git add -A; git commit -m \"feat(exports): packet P4\"; git push -u origin feat/exports'"
```
I then inspect `git fetch && git diff origin/main..origin/feat/exports`, run `pytest`, request fixes or merge straight into `main`!

---

## 5. Teammate Pull-Based Workflow (Saket, Abhay, Ayushi)

No SSH needed. Every teammate follows a **2-step, zero-confusion loop**:

1. Pull latest packets from `main`:
   ```powershell
   git fetch origin; git checkout -B <their-branch> origin/main
   ```
2. Open their assigned file in `docs/packets/P<N>_*.md` and **either**:
   - Feed it to Codex CLI: `Get-Content docs\packets\P<N>.md -Raw | codex exec -s workspace-write -`
   - **OR** paste it into Antigravity on their laptop (Saket / Dev).
3. Run the verification commands listed at the bottom of the packet (`pytest` / `ruff` / `tsc --noEmit`).
4. Push branch & open PR to `main` -> **GitHub Actions CI runs automatically** -> **Antigravity (PC #1) audits the diff and approves/merges.**

---

## 6. How to Maximize Saket (Mechatronics + Codex Plus + Antigravity)

Don't waste Saket fighting CSS or messy PDF heuristics. Give him **systems-engineering & deterministic control tasks** where Mechatronics thinking dominates:

1. **Deterministic Calculation & Boundary Test Harness (`backend/tests/test_engine_boundaries.py`):** Think of financial math like sensor tolerance/safety envelopes — test `₹1,999.99999` vs `₹2,000.00`, `0.9999%` vs `1.0000%`, `div-by-zero`, negative net worth, 6M stub vs 12M FY, unrounded anchor math (`36,48,013 × 700`).
2. **State-Machine & Cascade Audit (`backend/tests/test_cascade_state.py`):** Verify every transition (`DRAFT -> APPROVED -> NEEDS_RE_REVIEW`), confirm rejected edits without `reason` fail, confirm `v1` and raw extracts are **never mutated**.
3. **Excel Formula Verification Script:** Programmatically inspect every generated `.xlsx` cell to prove it contains **live `=` formulas** (not hardcoded floats) and zero `#REF!`, `#DIV/0!`, `#VALUE!`, `#NAME?` errors!
4. **Gold-Label Benchmark & Timing Study (`eval/`):** Measure extraction accuracy, numerical accuracy, citation coverage, and stopwatch manual-vs-workbench prep time reduction for the Dec 20 submission & Dec 28 Jaipur jury!

---

## 7. Standard Task Packet Template (`docs/packets/P<N>_<name>.md`)

Every Task Packet dispatched by the Orchestrator follows this exact structure:

```markdown
# Packet P<N> — <Short Imperative Title>
- **Branch:** `feat/<lane>` (branched from `main` @ `<commit-sha>`)
- **Owner Node:** `<PC1-Codex | Laptop2-Codex | Saket | Abhay | Ayushi>`
- **Allowed Paths (WRITE ONLY HERE):** `backend/app/<lane>/`, `backend/tests/test_<lane>*.py`
- **Forbidden Paths (NEVER EDIT):** `backend/app/contracts/`, `AGENTS.md`, other lanes' folders

## Objective
<2-3 crystal-clear sentences>

## Frozen Inputs & Contracts
- Read `AGENTS.md` and `backend/app/contracts/schemas.py`
- Fixture path: `data/synthetic/<fixture>.json`

## Required Deliverables
1. ...
2. ...

## Explicit Edge Cases to Handle
- ...

## Done Gate (Run ALL before exiting)
- `uv run ruff check backend/app/<lane>/`
- `uv run pytest backend/tests/test_<lane>*.py -v`

## Escalation Rule
If a contract change in `schemas.py` is required, DO NOT edit it. Return `status: "blocked"` with `schema_change_request`.
```

### Structured Output Schema (`docs/packets/packet_result.schema.json`)
```json
{
  "type": "object",
  "additionalProperties": false,
  "required": [
    "packet_id", "branch", "status", "files_changed",
    "commands_run", "summary", "blockers", "schema_change_requests"
  ],
  "properties": {
    "packet_id": { "type": "string" },
    "branch": { "type": "string" },
    "status": { "type": "string", "enum": ["done", "blocked", "needs_review"] },
    "files_changed": { "type": "array", "items": { "type": "string" } },
    "commands_run": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["cmd", "exit_code"],
        "properties": { "cmd": { "type": "string" }, "exit_code": { "type": "integer" } }
      }
    },
    "summary": { "type": "string" },
    "blockers": { "type": "array", "items": { "type": "string" } },
    "schema_change_requests": { "type": "array", "items": { "type": "string" } }
  }
}
```

---

## 8. GitHub Actions CI Quality Gate (Prototype Phase)

A single lightweight `.github/workflows/ci.yml` runs on every PR to `main`:
1. **`engine-purity-check`:** Fails if `backend/app/engine/` imports any LLM or HTTP library.
2. **`license-check`:** Fails if `pymupdf` / `fitz` appears in `pyproject.toml` / `requirements*.txt`.
3. **`backend-lint-test`:** `uv run ruff check backend/` + `uv run pytest backend/tests/`.
4. **`frontend-check`:** `npm ci && npx tsc --noEmit && npm run build`.
5. **`privacy-guard`:** Fails if `chat.md`, `chat.txt`, `.env`, or `data/official_pack/` files are tracked.
