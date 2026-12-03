# Coding Task Factory — Harbor v0.25.x

Automated, end-to-end **Coding Task Factory** targeting `pallets/click` (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and conforming strictly to **Harbor v0.25.x**.

## Architecture

```text
coding-task-factory/
├── README.md                      # Setup, env vars, CLI & Harbor execution guide
├── pyproject.toml                 # Dependencies & `factory` CLI entrypoint
├── .env.example                   # Provider keys & target repo configuration
├── factory/
│   ├── cli.py                     # `factory generate`, `factory validate`, `factory export-evidence`
│   ├── pipeline.py                # End-to-end orchestration & evidence exporter
│   ├── repo_analyzer.py           # Clones pallets/click, verifies commit, runs baseline pytest, extracts AST
│   ├── task_generator.py          # Multi-stage LLM + deterministic generator & security guardrails
│   ├── _builtin_blueprints.py     # 5 distinct feature blueprints for offline/deterministic mode
│   ├── harbor_packager.py         # Builds Harbor v0.25.x task directories
│   ├── validator.py               # nop vs oracle verification, mutation testing, & 3-retry self-repair loop
│   └── schemas.py                 # Pydantic models (TaskSpec, HarborConfig, ValidationResult, PipelineRun)
├── web/
│   ├── app.py                     # FastAPI backend & SSE log streaming
│   └── static/index.html          # Tailwind CSS dashboard
├── generated_tasks/               # 5 validated Harbor v0.25.x task packages
└── validation_evidence/           # report.json & SUMMARY.md validation evidence
```

## Setup

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -e .
```

Copy `.env.example` to `.env` and configure your LLM provider (`anthropic`, `openai`, `gemini`, or `builtin` for deterministic offline synthesis):

```bash
cp .env.example .env
```

## CLI Usage

```bash
# 1. Generate and validate 5 distinct Harbor v0.25.x tasks
python -m factory.cli generate --count 5

# 2. Re-validate existing packages in generated_tasks/
python -m factory.cli validate

# 3. Export validation_evidence/report.json and validation_evidence/SUMMARY.md
python -m factory.cli export-evidence
```

## Harbor v0.25.x Docker Validation

When Docker daemon is running, validate any generated task directly with Harbor:

```bash
# Baseline (nop) check -> expected reward = 0.0
harbor run -p generated_tasks/task_01_option_exclusivity -a nop -k 1 -o .harbor_out/nop --no-delete -y

# Oracle check -> expected reward = 1.0
harbor run -p generated_tasks/task_01_option_exclusivity -a oracle -k 1 -o .harbor_out/oracle --no-delete -y
```

## Web Dashboard (Newsprint Editorial UI)

Start the FastAPI backend (serves the built React 19 Newsprint frontend at `http://127.0.0.1:8000`):

```bash
uvicorn web.app:app --reload --host 127.0.0.1 --port 8000
```

To run or rebuild the React 19 + Vite + Tailwind CSS frontend during development:

```bash
cd web/frontend
npm install
npm run build   # production bundle served by FastAPI
npm run dev     # Vite dev server on http://localhost:5173 (proxies /api to :8000)
```
