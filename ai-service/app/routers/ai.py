import logging

from fastapi import APIRouter, HTTPException

from app.chains.summary_chain import llm, summary_chain
from app.schemas.destination import (
    AISummaryResponse,
    AskRequest,
    AskResponse,
    DestinationContext,
    IndexRequest,
)
from app.vectorstore.chroma_store import add_destination, index_count, search_destinations

logger = logging.getLogger("yatra.ai")

router = APIRouter()

REFUSAL = "I don't have enough information."


@router.post("/generate-summary", response_model=AISummaryResponse, tags=["AI"])
def generate_summary(payload: DestinationContext):
    summary = summary_chain.invoke({
        "name": payload.name,
        "region": payload.region,
        "terrain": payload.terrain,
        "bestMonths": ", ".join(payload.bestMonths),
        "dos": ", ".join(payload.dos),
        "donts": ", ".join(payload.donts),
    }).strip()
    if not summary:
        # Some models occasionally return empty content; surface it instead of saving "".
        raise HTTPException(status_code=502, detail="LLM returned an empty summary")
    return {"summary": summary}


@router.post("/index-destination", tags=["AI"])
def index_destination(payload: IndexRequest):
    add_destination(doc_id=payload.id, text=payload.text, metadata=payload.metadata)
    return {"status": "index success"}


@router.get("/index-stats", tags=["AI"])
def index_stats():
    return {"indexedDestinations": index_count()}


# NOTE:
# This endpoint uses strict RAG.
# The LLM is not allowed to infer or add general knowledge.
# If information is missing from retrieved context, it must explicitly refuse.
@router.post("/ask", response_model=AskResponse, tags=["AI"])
def ask_question(payload: AskRequest):
    query = payload.question
    results = search_destinations(query)
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0] or []
    sources = [m.get("name") for m in metadatas if m and m.get("name")]

    logger.info("QUESTION: %s | RETRIEVED DOC COUNT: %d", query, len(documents))

    if not documents:
        logger.info("ANSWER TYPE: REFUSAL (no documents)")
        return {"answer": REFUSAL, "grounded": False, "sources": []}

    context = "\n".join(documents)
    prompt = f"""
You are a factual travel assistant.

Rules:
- Answer ONLY using the provided context.
- Do NOT add general knowledge.
- Do NOT infer anything.
- If the context does not explicitly answer the question, reply with exactly:
  "{REFUSAL}"

Context:
{context}

Question:
{query}
"""
    answer_text = llm.invoke(prompt).content.strip()

    if not answer_text or "don't have enough information" in answer_text.lower():
        logger.info("ANSWER TYPE: REFUSAL")
        return {"answer": REFUSAL, "grounded": False, "sources": []}

    logger.info("ANSWER TYPE: GROUNDED")
    return {"answer": answer_text, "grounded": True, "sources": sources}
