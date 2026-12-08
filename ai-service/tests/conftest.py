import os
import tempfile

# Point the vector store at a throwaway directory before the app is imported.
os.environ["CHROMA_PATH"] = tempfile.mkdtemp(prefix="yatra-chroma-test-")

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers import ai as ai_router
from app.vectorstore import chroma_store


class FakeMessage:
    def __init__(self, content):
        self.content = content


class FakeLLM:
    """Stands in for Ollama: records prompts and returns a canned reply."""

    def __init__(self, reply="Ladakh is best visited from June to September."):
        self.reply = reply
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return FakeMessage(self.reply)


@pytest.fixture(autouse=True)
def empty_index():
    ids = chroma_store.collection.get()["ids"]
    if ids:
        chroma_store.collection.delete(ids=ids)
    yield


@pytest.fixture
def fake_llm(monkeypatch):
    llm = FakeLLM()
    monkeypatch.setattr(ai_router, "llm", llm)
    return llm


@pytest.fixture
def client():
    return TestClient(app)


LADAKH = {
    "id": "ladakh-1",
    "text": "Destination: Ladakh\nRegion: Ladakh\nTerrain: HIMALAYAN\n"
            "Best months to visit: June, July, August, September\n"
            "Safety tips: Watch for symptoms of acute mountain sickness",
    "metadata": {"name": "Ladakh", "region": "Ladakh", "terrain": "HIMALAYAN"},
}

GOA = {
    "id": "goa-1",
    "text": "Destination: Goa\nRegion: Goa\nTerrain: COASTAL\n"
            "Best months to visit: November, December, January, February\n"
            "Donts: Do not drink alcohol on beaches",
    "metadata": {"name": "Goa", "region": "Goa", "terrain": "COASTAL"},
}
