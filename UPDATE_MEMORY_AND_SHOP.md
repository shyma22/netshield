# Update: conversation memory + demo shop

## What changed
- **Memory.** NetShield now remembers each session's last 10 messages (`MAX_HISTORY_MESSAGES`). Only checked
  content is remembered: blocked or flagged prompts are never stored, and only the cleaned (redacted) reply is.
- **New endpoint** `POST /chat/reset` (client key): forgets a session's history and uploaded documents.
- **React pages**: both chat screens keep one session and have a "New conversation" button.
- **`PERSONA`** setting: change who the assistant is without touching code.
- **`demo-shop/`**: a pretend shop with a chat box (its own server, port 9000). See `demo-shop/README.md`.
- **`examples/api_demo.py`**: a script that calls the API and prints each step.
- `backend/pytest.ini`: so plain `pytest -q` works too.

## Known limits (say these honestly if asked)
- Memory lives in RAM: it resets when the backend restarts, and only works with one backend process.
- Attack detection looks at one message at a time, so an attack split across several messages is not caught.
  Row for the future: scan the joined recent history as well.

## Apply
Copy the files over your folder (same paths), then:
    cd backend ; python -m pytest -q        (expect 35 passed)
    cd ..\frontend ; npm run build          (only to check; dev mode needs no build)
