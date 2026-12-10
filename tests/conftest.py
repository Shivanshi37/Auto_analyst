"""
Shared test setup.

The tests never download a model or call an LLM provider:

- the embedding model is replaced by a small deterministic
  bag-of-words embedder, so ChromaDB still does real similarity
  search over real vectors;
- the LLM client is replaced by a scripted fake;
- everything runs inside a temporary folder, so the real vector
  index, uploads and logs are never touched.
"""

import hashlib
import os
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(PROJECT_ROOT))

# The app uses relative paths (data/, logs/), so run from a temp folder.
_WORKDIR = tempfile.mkdtemp(prefix="auto_analyst_tests_")
os.chdir(_WORKDIR)

os.environ["AUTO_ANALYST_API_KEY"] = "test-key"
os.environ["GROQ_API_KEY"] = "test-groq-key"

API_KEY = "test-key"


class FakeEmbeddingModel:
    """Hashes each word into one of 2048 buckets and L2-normalises."""

    DIMENSIONS = 2048

    def _vector(self, text: str) -> np.ndarray:

        vector = np.zeros(self.DIMENSIONS)

        for word in re.findall(r"[a-z0-9]+", text.lower()):
            digest = hashlib.md5(word.encode()).hexdigest()
            vector[int(digest, 16) % self.DIMENSIONS] += 1.0

        norm = np.linalg.norm(vector)

        return vector / norm if norm else vector

    def generate_embedding(self, text):
        return self._vector(text).tolist()

    def generate_embedding_numpy(self, text):
        return self._vector(text)

    def generate_embeddings(self, texts, *args, **kwargs):
        return [self._vector(text).tolist() for text in texts]


class FakeLLM:
    """Returns scripted answers and records the messages it was sent."""

    def __init__(self, answers=None, error=None):
        self.answers = list(answers or ["A grounded answer."])
        self.error = error
        self.calls = []

    def generate(self, messages, temperature=0.1, max_tokens=1024):

        self.calls.append(messages)

        if self.error:
            raise self.error

        index = min(len(self.calls), len(self.answers)) - 1

        return self.answers[index]


# Install the fake embedder before any app module asks for the model.
import app.layer3_rag.embeddings as embeddings  # noqa: E402

embeddings.get_embedding_model.cache_clear()
embeddings.EmbeddingModel = FakeEmbeddingModel


class FakeNLIModel:
    """
    Stands in for the entailment model: entailment is the share of the
    claim's words found in the premise. Real NLI behaviour (paraphrase,
    changed facts) is measured by eval/verifier_eval.py, not here.
    """

    def __init__(self, model_name=None):
        pass

    def score(self, pairs):

        results = []

        for premise, hypothesis in pairs:

            premise_words = set(re.findall(r"[a-z0-9]+", premise.lower()))
            claim_words = re.findall(r"[a-z0-9]+", hypothesis.lower())

            overlap = sum(word in premise_words for word in claim_words) / max(
                len(claim_words), 1
            )

            results.append(
                {
                    "entailment": overlap,
                    "contradiction": 0.0,
                    "neutral": 1.0 - overlap,
                }
            )

        return results


import app.layer5_verification.nli as nli  # noqa: E402

nli.get_nli_model.cache_clear()
nli.NLIModel = FakeNLIModel


# The fake embedding counts shared words, so its similarities are on a
# different scale from the real model's. The relevance cutoff is tuned
# for the real model; tests that are about the cutoff set it themselves.
from app.layer3_rag.layer3a_retriever import Retriever  # noqa: E402

Retriever.MIN_RELEVANCE = 0.0


@pytest.fixture
def fake_llm():
    return FakeLLM()


@pytest.fixture
def vector_store():
    """The real ChromaDB store, emptied before each test."""

    from app.layer3_rag.vector_store import ChromaVectorStore

    store = ChromaVectorStore()

    existing = store.collection.get()["ids"]

    if existing:
        store.collection.delete(ids=existing)

    return store


@pytest.fixture
def ingest(vector_store, tmp_path):
    """Write text to a file and index it. Returns the ingestion result."""

    from app.service.document_ingestion import DocumentIngestionService

    def _ingest(name: str, text: str):
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return DocumentIngestionService().ingest(str(path))

    return _ingest
