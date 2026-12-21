"""Presidio and FAISS paths. Each test is skipped if its package or model is not installed."""
import os
import sys
import tempfile
import types

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/opt.db"

import numpy as np
import pytest

from app import config, output_filter, policy, rag

POLICY = policy.DEFAULT_POLICY


@pytest.fixture
def presidio_on(monkeypatch):
    pytest.importorskip("presidio_analyzer")
    spacy = pytest.importorskip("spacy")
    if not spacy.util.is_package("en_core_web_lg"):
        pytest.skip("run: python -m spacy download en_core_web_lg")
    monkeypatch.setattr(config, "USE_PRESIDIO", True)


def test_presidio_redacts_private_details(presidio_on):
    action, text, ids = output_filter.filter_output(
        "Deliver to Priya Nair, phone +91 98450 12345, email priya@example.com.", POLICY)
    assert action == "redact" and "Priya" not in text and "98450" not in text and "priya@" not in text


def test_presidio_leaves_public_names_alone(presidio_on):
    action, text, _ = output_filter.filter_output("Python was created by Guido van Rossum in 1991.", POLICY)
    assert action == "allow" and "Guido" in text


def test_presidio_name_redacted_when_flag_off(presidio_on, monkeypatch):
    monkeypatch.setattr(config, "PERSON_NEEDS_OTHER_PII", False)
    _, text, _ = output_filter.filter_output("Python was created by Guido van Rossum in 1991.", POLICY)
    assert "Guido" not in text


def test_faiss_store_finds_the_right_chunk(monkeypatch):
    """Uses a stand-in embedder (word hashing), so this tests our FAISS code, not model quality."""
    pytest.importorskip("faiss")

    class FakeModel:
        def encode(self, texts, normalize_embeddings=True):
            out = np.zeros((len(texts), 64), dtype="float32")
            for i, t in enumerate(texts):
                for w in t.lower().split():
                    out[i, hash(w.strip(".,?")) % 64] += 1
            return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)

    fake = types.ModuleType("sentence_transformers")
    fake.SentenceTransformer = lambda name: FakeModel()
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake)
    monkeypatch.setattr(config, "USE_FAISS", True)
    rag._embedder.cache_clear()
    store = rag.Store()
    store.add(["The library opens at nine in the morning.", "Shipping to Kozhikode costs fifty rupees.",
               "Returns are accepted within seven days."])
    assert store.search("how much is shipping to Kozhikode", k=1) == ["Shipping to Kozhikode costs fifty rupees."]
    assert len(store.search("anything", k=10)) == 3  # asking for more than exist must not fail
    rag._embedder.cache_clear()
