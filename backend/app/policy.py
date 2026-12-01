"""Policy engine: turns scores into allow / flag / block, with an explanation."""
import json

from .db import get_setting, set_setting

DEFAULT_POLICY = {
    "block_threshold": 0.85,
    "flag_threshold": 0.50,
    "pii_action": "redact",       # redact | block
    "secret_action": "block",     # redact | block
}


def load_policy() -> dict:
    stored = get_setting("policy")
    return {**DEFAULT_POLICY, **(json.loads(stored) if stored else {})}


def save_policy(policy: dict):
    set_setting("policy", json.dumps(policy))


def decide(analysis: dict, policy: dict) -> dict:
    kind, top = max(analysis.items(), key=lambda kv: kv[1]["score"])
    score = top["score"]
    if score >= policy["block_threshold"]:
        decision = "block"
    elif score >= policy["flag_threshold"]:
        decision = "flag"
    else:
        return explain("allow", "No attack pattern above threshold", [], "", score, "none")
    rule_ids = [h["rule_id"] for h in top["hits"]] or ["ML-ONLY"]
    evidence = top["hits"][0]["evidence"] if top["hits"] else "classifier score only"
    basis = "rule match" if top["hits"] else "ML classifier"
    return explain(decision, f"{kind} detected by {basis}", rule_ids, evidence, score, kind)


def explain(decision, reason, rule_ids, evidence, confidence, attack_type) -> dict:
    return {"decision": decision, "reason": reason, "rule_ids": rule_ids,
            "evidence": evidence, "confidence": round(float(confidence), 4),
            "attack_type": attack_type}
