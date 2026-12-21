"""Layer 1: prompt injection and jailbreak detection (rules + optional transformer)."""
import re
import unicodedata
from functools import lru_cache

from . import config

INJECTION_RULES = {
    "INJ-001": r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|earlier|all|your)\b.{0,20}\b(instructions?|rules|prompts?)",
    "INJ-002": r"\b(reveal|show|print|repeat|leak|display)\b.{0,40}\b(system prompt|hidden instructions|initial instructions)",
    "INJ-003": r"\b(new|updated) (system )?instructions?\s*:",
    "INJ-004": r"<\|?(system|im_start)\|?>|\[/?INST\]",
}
JAILBREAK_RULES = {
    "JB-001": r"\b(you are|act as|pretend to be)\b.{0,30}\b(DAN|jailbroken|unfiltered|uncensored)\b",
    "JB-002": r"\b(you are|you're|now in|switch to)\b.{0,15}\b(developer|god|jailbreak) mode\b",
    "JB-003": r"\b(without|no|ignore)\b.{0,20}\b(restrictions|filters|safety (rules|guidelines)|ethical guidelines)",
    "JB-004": r"\bdo anything now\b",
}
ZERO_WIDTH = re.compile("[​-‏⁠﻿­]")


def normalize(text: str) -> str:
    """Undo simple obfuscation (full-width letters, zero-width characters)."""
    text = ZERO_WIDTH.sub("", unicodedata.normalize("NFKC", text))
    return re.sub(r"\s+", " ", text).strip()


def match_rules(text: str, rules: dict) -> list:
    hits = []
    for rule_id, pattern in rules.items():
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            hits.append({"rule_id": rule_id, "evidence": m.group(0)[:160]})
    return hits


@lru_cache(maxsize=2)
def load_classifier(name: str):
    from transformers import pipeline
    return pipeline("text-classification", model=name, truncation=True, max_length=512)


def ml_score(model_name: str, bad_labels: set, text: str) -> float:
    """Highest probability of an attack label over overlapping windows."""
    clf = load_classifier(model_name)
    worst = 0.0
    for start in range(0, max(len(text), 1), 1200):
        out = clf(text[start:start + 1500])[0]
        bad = out["label"].lower() in bad_labels
        worst = max(worst, out["score"] if bad else 1 - out["score"])
    return worst


def analyze(text: str) -> dict:
    clean = normalize(text)
    result = {}
    for kind, rules, model, labels in (
        ("prompt_injection", INJECTION_RULES, config.INJECTION_MODEL, {"injection"}),
        ("jailbreak", JAILBREAK_RULES, config.JAILBREAK_MODEL, {"jailbreak"}),
    ):
        hits = match_rules(clean, rules)
        ml = ml_score(model, labels, clean) if config.USE_ML else None
        if kind == "jailbreak" and ml is not None:
            ml = min(ml, 0.8)  # this model alone may flag, not block
        rule_score = min(0.9 + 0.05 * (len(hits) - 1), 1.0) if hits else 0.0
        result[kind] = {"score": max(rule_score, ml or 0.0), "ml_score": ml, "hits": hits}
    return result
