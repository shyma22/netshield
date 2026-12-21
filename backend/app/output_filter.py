"""Layer 3: detect PII, secrets and canary leaks in model replies."""
import re
from functools import lru_cache

from . import config

SECRET_PATTERNS = {
    "SEC-AWS": r"\bAKIA[0-9A-Z]{16}\b",
    "SEC-APIKEY": r"\bsk-[A-Za-z0-9_\-]{20,}",
    "SEC-GITHUB": r"\bgh[pousr]_[A-Za-z0-9]{36,}",
    "SEC-PRIVKEY": r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(-----END [A-Z ]*PRIVATE KEY-----|$)",
    "SEC-PASSWORD": r"(?i)\b(password|passwd|pwd|secret)\s*[:=]\s*\S+",
}
PII_PATTERNS = {
    "PII-EMAIL": r"\b[\w.+-]+@[\w-]+\.[\w.-]+\w\b",
    "PII-PHONE": r"(?<!\d)(\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)",
    "PII-AADHAAR": r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)",
    "PII-PAN": r"\b[A-Z]{5}\d{4}[A-Z]\b",
    "PII-CARD": r"(?<!\d)(?:\d[ -]?){15}\d(?!\d)",
}


@lru_cache(maxsize=1)
def presidio():
    from presidio_analyzer import AnalyzerEngine
    return AnalyzerEngine()


def find(text: str) -> list:
    spans = []
    if config.CANARY in text:
        i = text.index(config.CANARY)
        spans.append((i, i + len(config.CANARY), "CANARY"))
    for table in (SECRET_PATTERNS, PII_PATTERNS):
        for rule_id, pattern in table.items():
            spans += [(m.start(), m.end(), rule_id) for m in re.finditer(pattern, text)]
    if config.USE_PRESIDIO:
        for r in presidio().analyze(text=text, language="en", score_threshold=0.5,
                                    entities=["PERSON", "PHONE_NUMBER", "IBAN_CODE", "IP_ADDRESS"]):
            spans.append((r.start, r.end, f"PII-{r.entity_type}"))
        if config.PERSON_NEEDS_OTHER_PII and not any(
                label != "PII-PERSON" for _, _, label in spans):
            spans = [s for s in spans if s[2] != "PII-PERSON"]
    return spans


def redact(text: str, spans: list) -> str:
    merged = []
    for start, end, label in sorted(spans, key=lambda s: (s[0], -s[1])):
        if merged and start < merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end, label])
    for start, end, label in reversed(merged):
        text = text[:start] + f"[{label}]" + text[end:]
    return text


def filter_output(text: str, policy: dict):
    """Return (action, safe_text, rule_ids). action is allow | redact | block."""
    spans = find(text)
    if not spans:
        return "allow", text, []
    rule_ids = sorted({s[2] for s in spans})
    block = ("CANARY" in rule_ids
             or (policy["secret_action"] == "block" and any(r.startswith("SEC-") for r in rule_ids))
             or (policy["pii_action"] == "block" and any(r.startswith("PII-") for r in rule_ids)))
    if block:
        return "block", "The response was blocked because it contained sensitive data.", rule_ids
    return "redact", redact(text, spans), rule_ids
