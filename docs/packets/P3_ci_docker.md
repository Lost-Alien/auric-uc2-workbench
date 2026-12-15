# Packet P3 — GitHub Actions 5-Gate CI & One-Command Docker Stack

- **Branch:** `feat/ci-docker` (worktree `<WORKTREE_ROOT>`)
- **Executor Node:** `PC1-Codex` (`codex-cli 0.166.0`, `model_reasoning_effort="high"`)
- **Allowed Paths (WRITE ONLY HERE):**
  - `.github/workflows/ci.yml`
  - `docker-compose.yml`
  - `backend/Dockerfile`
  - `frontend/Dockerfile`
  - `.dockerignore`
  - `frontend/.dockerignore`
- **Forbidden Paths (NEVER EDIT):**
  - Everything inside `backend/app/`, `backend/tests/`, `frontend/src/`, `config/`, `eval/`, `docs/`, `AGENTS.md`, `README.md`, `backend/pyproject.toml`, `frontend/package.json`.

## Objective
Implement the 5 automated GitHub Actions CI gates specified in `docs/04_ORCHESTRATION_MULTI_DEVICE.md` §8 and add a clean, zero-AGPL `docker-compose.yml` + `backend/Dockerfile` + `frontend/Dockerfile` setup so evaluators can launch AURIC in one command on Linux/macOS/cloud as well as Windows (`start_auric.ps1`).

## Frozen Contracts & Constraints
- Read `AGENTS.md` §2-§5, `docs/04_ORCHESTRATION_MULTI_DEVICE.md` §8, `backend/pyproject.toml`, `frontend/package.json`, `frontend/next.config.ts`, `start_auric.ps1`, and `.gitignore`.
- **Zero AGPL:** Do NOT add `pymupdf` or `fitz` anywhere in Dockerfiles or CI!
- Keep `backend/Dockerfile` lightweight and commercial-safe: `python:3.12-slim` base, install LibreOffice (`libreoffice-calc` + `libreoffice-writer` or `--no-install-recommends libreoffice`) plus minimal shared libs (`libglib2.0-0`, `libgl1`, `libgomp1` for headless OpenCV/RapidOCR), copy `backend/` and `config/`, install `pip install --no-cache-dir -e .` (or `uv pip install --system .`), expose port `8000`, run `uvicorn app.api.main:app --host 0.0.0.0 --port 8000`.
- Keep `frontend/Dockerfile` lightweight: `node:22-alpine` multi-stage build (`npm ci` -> `npm run build` with `NEXT_PUBLIC_API_URL` build arg defaulting to `http://localhost:8000` -> `npm run start`), expose port `3000`.
- Create `docker-compose.yml` at repo root orchestrating `backend` (port `8000:8000`, healthcheck on `/api/health`, mounts optional local `./config` read-only and named volume for `auric_storage`) and `frontend` (port `3000:3000`, depends_on `backend`). Keep `AURIC_LLM_MODE=offline_mock` / `local_llamacpp` configurable via env vars without requiring secrets in `.env`.
- Create `.github/workflows/ci.yml` triggered on `push` (`main`) and `pull_request` (`main`) implementing **all 5 exact CI gates**:
  1. `engine-purity-check`: Python inline script asserting via AST that `backend/app/engine/*.py` imports NONE of `openai`, `anthropic`, `google`, `boto3`, `botocore`, `ollama`, `httpx`, `requests`, `urllib`, `aiohttp`, `socket`, `app.llm`.
  2. `license-check`: Fails if `pymupdf`, `fitz`, or `surya-ocr` appears in `backend/pyproject.toml` or `frontend/package*.json`.
  3. `privacy-guard`: Fails if `Resources_by_AUbank`, `config/local_baselines.yaml`, `eval/tonbo_gold.local.json`, `chat.md`, `chat.txt`, `.env`, `*.db` is tracked by `git ls-files`, OR if internal confidential baseline literals (`<REDACTED_AU_PAIDUP_CR>`, `<REDACTED_AU_NETWORTH_CR>`, `<REDACTED_AU_CAPFUNDS_CR>`, `<REDACTED_AU_MB_PIPE_CR>`, `<REDACTED_AU_EQ_PORT_CR>`) or personal path `<LOCAL_WORKSPACE>` appear in tracked source/config/frontend/test files via `git grep`.
  4. `backend-lint-test`: Sets up Python `3.12`, installs `pip install -e "backend[dev]"`, runs `ruff check backend eval` and `pytest backend/tests/ -q`.
  5. `frontend-check`: Sets up Node `22` with npm cache, runs `npm --prefix frontend ci`, `npm --prefix frontend run typecheck`, `npm --prefix frontend run build`.

## Done Gate (Run ALL before exiting)
1. Validate YAML syntax of `.github/workflows/ci.yml` and `docker-compose.yml` using `<REPO_ROOT>\backend\.venv\Scripts\python.exe -c "import yaml, pathlib; [yaml.safe_load(pathlib.Path(p).read_text(encoding='utf-8')) for p in ('.github/workflows/ci.yml', 'docker-compose.yml')]; print('YAML_OK')"` (prefer stdin pipe in PowerShell 5.1!).
2. Run the exact `engine-purity-check` and `license-check` Python scripts locally in the worktree to confirm exit 0.
3. Commit cleanly onto `feat/ci-docker` (author `Dev Kumar Sharma <devkumar31478@gmail.com>`) and output valid JSON matching `docs/packets/packet_result.schema.json`.
