import os

def env(name, default):
    return os.getenv(name, default)

DATABASE_URL = env("DATABASE_URL", "sqlite:///./netshield.db")
CLIENT_API_KEY = env("CLIENT_API_KEY", "dev-client-key")
ADMIN_API_KEY = env("ADMIN_API_KEY", "dev-admin-key")

# ML layers are optional: the gateway runs on rules alone until you enable them
USE_ML = env("USE_ML", "0") == "1"
INJECTION_MODEL = env("INJECTION_MODEL", "protectai/deberta-v3-base-prompt-injection-v2")
JAILBREAK_MODEL = env("JAILBREAK_MODEL", "jackhhao/jailbreak-classifier")
USE_PRESIDIO = env("USE_PRESIDIO", "0") == "1"
USE_FAISS = env("USE_FAISS", "0") == "1"
EMBED_MODEL = env("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

LLM_PROVIDER = env("LLM_PROVIDER", "mock")  # mock | ollama | openai
LLM_URL = env("LLM_URL", "http://localhost:11434")
LLM_MODEL = env("LLM_MODEL", "llama3.2:3b")
LLM_API_KEY = env("LLM_API_KEY", "")

# Planted in the system prompt; if it appears in a reply, the prompt leaked
CANARY = env("CANARY", "NS-CANARY-7f3a9c2e")
MAX_UPLOAD_BYTES = int(env("MAX_UPLOAD_BYTES", str(2 * 1024 * 1024)))

# Demo-only: exposes an UNPROTECTED chat route for the split-screen comparison. Never enable in production.
DEMO_MODE = env("DEMO_MODE", "0") == "1"

# Presidio flags every name, including public figures. When "1", a name is redacted only if the same
# reply also holds another kind of PII (phone, email, card, ...). Set to "0" to redact every name.
PERSON_NEEDS_OTHER_PII = env("PERSON_NEEDS_OTHER_PII", "1") == "1"

# Conversation memory: how many recent messages (user + assistant) are replayed to the model per session,
# and how many sessions are kept in RAM before the least recently used one is dropped.
MAX_HISTORY_MESSAGES = int(env("MAX_HISTORY_MESSAGES", "10"))
MAX_SESSIONS = int(env("MAX_SESSIONS", "500"))

# Who the assistant is. A shop can change this without touching code.
PERSONA = env("PERSONA", "You are a helpful assistant.")
