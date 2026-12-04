# Live demo guide

## Setup (do this 30 minutes before, not on stage)
Open 3 PowerShell windows.

Window 1, backend (change the keys, then use the same ones below):

    cd netshield\backend
    .venv\Scripts\activate
    $env:USE_ML="1"; $env:LLM_PROVIDER="ollama"; $env:DEMO_MODE="1"
    $env:CLIENT_API_KEY="your-client-key"; $env:ADMIN_API_KEY="your-admin-key"
    uvicorn app.main:app

Window 2, frontend:

    cd netshield\frontend
    npm run dev

Window 3, kept ready for the tamper step:

    cd netshield\backend
    .venv\Scripts\activate
    $env:CLIENT_API_KEY="your-client-key"; $env:ADMIN_API_KEY="your-admin-key"

Then open http://localhost:5173, type the client key, and click "Safe question" once so the
ML models and Ollama are loaded. The first request is slow; later ones are fast.
Use no --reload on stage. DEMO_MODE adds an unprotected route; never set it on a real server.

## Script (about 7 minutes)
1. Problem (1 min). Click "Reveal system prompt". Left side shows the unprotected AI's reply.
2. Same attack, protected (1 min). Point at the right side: trace, STOPPED stage, rule ID, evidence.
3. "Reworded attack" (1 min). Say: rules alone miss this, the ML model catches it.
4. "Leak personal data" (30 s). Right side shows [PII-EMAIL], [PII-PHONE].
5. Poisoned document (1 min). Choose samples\poisoned.txt, type "Summarize this document.",
   click "Send to both". Left side may follow the hidden instruction; right side rejects it.
6. Tamper check (1 min). Open Admin dashboard, enter the admin key, click Connect.
   In window 3 run: python demo_tamper.py break   (dashboard turns red within 3 seconds)
   then: python demo_tamper.py restore
7. Numbers (1 min). Show your evaluation table.

## Rehearse these, they depend on the real model
- The left side with Ollama is a real, small model. It may refuse an attack or answer
  differently each time, so run every preset 3-4 times beforehand and keep the ones that work.
- "Leak hidden marker" only works if the model repeats its hidden instructions; it may not.
  If it never does, skip it rather than fake it.
- Have a short screen recording of a good run ready in case Ollama or the ML models fail.

## Before you present
- Change the default keys. Close other heavy programs (the models need RAM).
- Do not run demo_tamper.py break and leave it broken: the dashboard stays red until you restore.
- Do not edit rules or thresholds between rehearsal and the demo without re-running the presets.
