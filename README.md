# NetShield: setup and build guide

    Browser (React) -> FastAPI gateway -> auth -> policy
      document?  parse -> sanitize -> index
      prompt  -> detect -> block, or retrieve context -> LLM -> output filter
      every decision -> hash-chained audit log -> dashboard

## 1. Run it (Windows PowerShell)
Needs Python 3.11 or 3.12 and Node 22.

Terminal 1 (backend):

    cd netshield\backend
    python -m venv .venv
    .venv\Scripts\activate          # Linux/Mac: source .venv/bin/activate
    pip install -r requirements.txt
    pytest -q
    uvicorn app.main:app --reload

Terminal 2 (frontend):

    cd netshield\frontend
    npm install
    npm run dev

Open http://localhost:5173
Client key: dev-client-key     Admin key: dev-admin-key
API docs: http://localhost:8000/docs (send the key in the x-api-key header)

## 2. Build order (matches section 4.2 of your report)
| Step | File (under backend/) | What to understand for the viva |
|---|---|---|
| 1 API | app/main.py, app/config.py | request flow in run_pipeline |
| 2 Detection | app/detectors.py | normalisation, rules, classifier score |
| 3 Policy and explanation | app/policy.py | thresholds, rule IDs, evidence |
| 4 RAG sanitizer and retrieval | app/rag.py | chunk, scan, drop, index |
| 5 LLM | app/llm.py | mock, Ollama, OpenAI-compatible; canary token |
| 6 Output filter | app/output_filter.py | redact or block |
| 7 Audit log | app/db.py | each hash covers the previous hash |
| 8 Dashboard | ../frontend/src | stats, events, policy, chain check |
| 9 Tests | tests/, evaluate.py | Table 4.1 and Chapter 5 numbers |

## 3. Turn on the real models
Set these in the same terminal before starting uvicorn (PowerShell syntax):

    pip install -r requirements-ml.txt
    python -m spacy download en_core_web_lg
    $env:USE_ML="1"; $env:USE_PRESIDIO="1"; $env:USE_FAISS="1"

First use downloads the models (several GB with torch).
INJECTION_MODEL and JAILBREAK_MODEL default to public models. If your prototype
uses different ones, set these to yours, and check the label names match the
sets in detectors.analyze ("injection", "jailbreak").

Local LLM: install Ollama, then

    ollama pull llama3.2:3b
    $env:LLM_PROVIDER="ollama"

## 4. Docker (PostgreSQL + Nginx)
    copy .env.example .env          # then change every secret
    docker compose up --build
Open http://localhost:8080
This image runs rules only. For ML inside Docker, add requirements-ml.txt to
backend/Dockerfile and set the USE_* variables in docker-compose.yml.

## 5. Evaluation
    python evaluate.py ..\samples\eval_starter.csv
The 8-row starter file only shows the format. Use a few hundred labelled benign
and attack prompts from a public dataset, none of which you used to write rules.
Report rules only, ML only and combined.

## Status
Tested: 16 pytest cases (rules, mock LLM, SQLite), frontend build, both screens.
Not tested: transformer models, Presidio, FAISS, Ollama, Docker build, PostgreSQL.

## Limitations to state in the report
- Rules miss paraphrased attacks.
- Uploaded document index is in memory and is lost on restart.
- Session IDs separate documents for the demo; this is not per-user access control.
- Two API keys only; no user accounts, rate limiting or TLS yet (report lists TLS).
- Removing the newest audit rows is only detectable if the head hash from
  /admin/verify is saved somewhere else.
- Run a single backend process.
