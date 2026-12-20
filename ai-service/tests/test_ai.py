from app.vectorstore import chroma_store
from tests.conftest import GOA, LADAKH


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"


def test_index_is_idempotent(client):
    for _ in range(3):
        assert client.post("/api/index-destination", json=LADAKH).status_code == 200
    assert client.get("/api/index-stats").json() == {"indexedDestinations": 1}


def test_ask_with_empty_index_refuses_without_calling_llm(client, fake_llm):
    res = client.post("/api/ask", json={"question": "Best time to visit Ladakh?"})
    body = res.json()
    assert body["grounded"] is False
    assert body["answer"] == "I don't have enough information."
    assert fake_llm.prompts == []


def test_ask_grounded_answer_returns_sources(client, fake_llm):
    client.post("/api/index-destination", json=LADAKH)
    client.post("/api/index-destination", json=GOA)

    body = client.post("/api/ask", json={"question": "When should I visit Ladakh?"}).json()

    assert body["grounded"] is True
    assert body["sources"][0] == "Ladakh"
    # The retrieved context, not general knowledge, is what reaches the LLM.
    assert "Best months to visit: June" in fake_llm.prompts[0]


def test_off_topic_question_is_filtered_before_llm(client, fake_llm):
    client.post("/api/index-destination", json=LADAKH)
    client.post("/api/index-destination", json=GOA)

    body = client.post("/api/ask", json={"question": "How do I file my income tax return?"}).json()

    assert body["grounded"] is False
    assert fake_llm.prompts == []


def test_llm_refusal_is_normalised(client, fake_llm):
    client.post("/api/index-destination", json=LADAKH)
    fake_llm.reply = "I don't have enough information to answer that."

    body = client.post("/api/ask", json={"question": "What are the hotel prices in Ladakh?"}).json()

    assert body == {"answer": "I don't have enough information.", "grounded": False, "sources": []}


def test_ask_validates_input(client):
    assert client.post("/api/ask", json={"question": ""}).status_code == 422
    assert client.post("/api/ask", json={}).status_code == 422


def test_generate_summary_formats_lists(client, monkeypatch):
    captured = {}

    class FakeChain:
        def invoke(self, values):
            captured.update(values)
            return "A short summary."

    from app.routers import ai as ai_router
    monkeypatch.setattr(ai_router, "summary_chain", FakeChain())

    res = client.post("/api/generate-summary", json={
        "name": "Goa", "region": "Goa", "terrain": "COASTAL",
        "bestMonths": ["November", "December"], "dos": ["Wear a helmet"],
        "donts": ["Do not litter", "Do not swim at red flags"],
    })

    assert res.json() == {"summary": "A short summary."}
    assert captured["donts"] == "Do not litter, Do not swim at red flags"
    assert captured["bestMonths"] == "November, December"


def test_search_respects_distance_cutoff():
    chroma_store.add_destination(LADAKH["id"], LADAKH["text"], LADAKH["metadata"])
    loose = chroma_store.search_destinations("Ladakh", max_distance=2.0)
    strict = chroma_store.search_destinations("Ladakh", max_distance=0.0)
    assert len(loose["documents"][0]) == 1
    assert strict["documents"][0] == []


def test_empty_summary_is_an_error(client, monkeypatch):
    from app.routers import ai as ai_router

    class EmptyChain:
        def invoke(self, values):
            return "   "

    monkeypatch.setattr(ai_router, "summary_chain", EmptyChain())
    res = client.post("/api/generate-summary", json={"name": "Goa", "region": "Goa", "terrain": "COASTAL"})
    assert res.status_code == 502


def test_ask_prompt_is_strict_and_refusal_detection_matches_it():
    from app.prompts.ask_prompt import REFUSAL, build_ask_prompt, is_refusal

    prompt = build_ask_prompt("Destination: Goa", "Which airports serve Goa?")
    assert "ONLY using the provided context" in prompt and REFUSAL in prompt
    assert prompt.rstrip().endswith("Which airports serve Goa?")
    assert is_refusal(REFUSAL) and is_refusal("") and not is_refusal("Dabolim and Mopa.")
