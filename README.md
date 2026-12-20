# YatraAI

[![CI](https://github.com/piyush-qumar/yatraAI/actions/workflows/ci.yml/badge.svg)](https://github.com/piyush-qumar/yatraAI/actions/workflows/ci.yml)

A travel assistant for India that **answers only from curated data and says "I don't know" instead of making things up**. It is built as three services: a Node/Express API that owns the data, a Python AI service that runs retrieval-augmented generation (RAG) with a local LLM, and a React frontend.

```mermaid
flowchart LR
    UI["React (Vite)<br/>destinations · Ask AI"] -->|REST| API
    subgraph API["Backend · Node/Express :9090"]
        V[Joi validation] --> S[Destination service]
    end
    S <-->|source of truth| M[(MongoDB)]
    S -->|summary · index · ask| AI
    subgraph AI["AI service · FastAPI :8000"]
        E[MiniLM embeddings] --> C[(ChromaDB<br/>persistent, cosine)]
        C --> G{distance ≤ 0.75?}
        G -->|no| R[Refuse: no LLM call]
        G -->|yes| L[Strict-context prompt]
    end
    L --> O[Ollama · local LLM]
```

## What happens when…

**A destination is created** (`POST /api/destinations`):
1. Joi validates the input and MongoDB stores it. A unique index on name + country code stops duplicates.
2. The AI service writes a short summary using only the fields provided, and it is saved on the document.
3. The destination is turned into text, embedded and **upserted** into ChromaDB.
   - The AI steps are best-effort: if the AI service is down, the destination is still saved.

**A user asks a question** (`POST /api/ai/ask`):
1. The question is embedded, and the 3 closest destinations are fetched from ChromaDB.
2. Any result with a cosine distance above **0.75** is dropped. If nothing is left, the service refuses **without calling the LLM**.
3. Otherwise the LLM gets a strict prompt: answer only from this context, or reply with an exact refusal phrase.
4. The response says whether the answer is `grounded` and lists the destinations it came from. The UI shows both.

## Evaluation

`ai-service/eval/` holds 33 labelled questions:
- 21 the data can answer
- 5 about known destinations that the data can't answer, such as hotel prices
- 7 off-topic, such as tax returns or a visa for Japan

```bash
cd ai-service
python -m eval.eval_rag                        # retrieval only, seconds, no LLM
OLLAMA_MODEL=gemma4:12b python -m eval.eval_rag --llm   # end-to-end
```

**Retrieval** (10 destinations, all-MiniLM-L6-v2, cosine):

| Metric | Result |
|---|---|
| Hit@1 / Hit@3 | 92% / 96% |
| MRR | 0.94 |
| Median top-1 distance: answerable vs off-topic | 0.51 vs 0.82 |

**Choosing the relevance cutoff.** A threshold sweep shows the trade-off:

| Cutoff | Answerable questions kept | Off-topic blocked before the LLM |
|---|---|---|
| 0.50 | 48% | 100% |
| 0.70 | 90% | 86% |
| **0.75** | **100%** | **71%** |
| 1.00 | 100% | 0% |

0.75 is the strictest cutoff that never throws away an answerable question. Off-topic questions that get past it are still caught by the strict prompt, which is the second line of defence.

**End to end** (`llama3.2:3b` on an M-series Mac, full results in `eval/results/latest_llm.json`):

| Question type | Correct |
|---|---|
| Answerable: expected facts present in the answer | 18 / 21 (86%) |
| Unanswerable (about a known destination): refused | 5 / 5 (100%) |
| Off-topic: refused | 7 / 7 (100%) |
| Median latency | ~1 s |

The model never invented an answer to a question the data can't answer. Of the 3 misses on answerable questions:
- **2 are over-refusals** (Rishikesh rafting in August, Eravikulam closure). The model refused when the answer was in the context: a safe failure.
- **1 is a wrong answer.** "Can I take photos of cremations in Varanasi?" got "Yes", although the data says *"Do not photograph cremations"*. A 3B model misreads the negation.
  - Possible fixes: a larger model, or a check that the answer is supported by a quoted sentence from the context.

**Prompt A/B: plain vs strict** (`python -m eval.prompt_ab`, `llama3.2:3b`, each of the 33 questions asked 3 times per prompt; same retrieval and cutoff, only the prompt differs; full answers in `eval/results/prompt_ab.json`):

| | Plain prompt | Strict prompt |
|---|---|---|
| Correct runs | 73 / 99 (74%) | **90 / 99 (91%)** |
| Questions correct on every run | 24 / 33 | **30 / 33** |
| Answerable: expected facts present | 58 / 63 | 54 / 63 |
| Unanswerable: refused | 0 / 15 | **15 / 15** |
| Off-topic: refused | 15 / 21 | **21 / 21** |

The plain prompt ("use the following travel information to answer") answers everything, including what the data doesn't say. The strict prompt (`app/prompts/ask_prompt.py`: context only, no inference, an exact refusal phrase) turns all of those into refusals. The cost is a few over-refusals on answerable questions (58 → 54 of 63), which is the safe direction for a travel assistant.

## Design decisions

| Decision | Why |
|---|---|
| **MongoDB is the source of truth; the vector index can be rebuilt** | The backend re-indexes every destination on startup (`upsert`, so it is idempotent), and `POST /api/ai/reindex` does it on demand. A lost or corrupted index is never data loss. |
| **Two layers against hallucination** | A distance cutoff in the retriever (cheap, skips the LLM) and a strict prompt with an exact refusal phrase (catches what gets past the cutoff). Each was measured, not assumed: the cutoff by the sweep above, the prompt by the A/B. |
| **Kubernetes locally, AWS as a test** | `k8s/` runs the same images on Minikube (3 API replicas, 1 AI service, probes, volumes). `deploy/aws/` holds the AWS test deployment (EC2, S3 backups, API Gateway + Lambda feedback), since torn down. |
| **Local LLM via Ollama** | No API cost, and no user data leaves the machine. The model can be changed with `OLLAMA_MODEL`. |
| **Separate Python AI service** | The ML ecosystem (sentence-transformers, LangChain, Chroma) lives in Python, and the AI service can scale and be deployed separately from the CRUD API. |
| **The browser talks only to the backend** | One public API surface, validation in one place, and the AI service can stay on a private network. |
| **AI enrichment is best-effort** | An AI outage slows features down but never blocks writes. |
| **The embedded text is built only from fields with data** | Empty `Safety tips:` lines invite the LLM to fill gaps from general knowledge. |

## Known limitations and next steps

- **Two of 26 in-domain questions retrieve the wrong destination first.** "Pangong Lake" and "Eravikulam" are named inside a destination's details but not in its name, and the small embedding model misses them. Next step: hybrid search (BM25 + vectors) or a re-ranker.
- **One chunk per destination.** This is fine for 10 destinations. A larger knowledge base needs chunking by section, such as safety and booking.
- **Substring matching for refusals.** Structured output, such as a JSON `{answerable, answer}`, would be more robust.
- **Not built yet:** itinerary generation, auth, and update or delete for destinations.

## Running it

**Prerequisites:** [Ollama](https://ollama.com) running on the host with a model pulled (`ollama pull llama3.2:3b`, about 2 GB; any other model works via `OLLAMA_MODEL`).

### Option A: Docker (Colima; the running stack uses ~560 MB)

```bash
brew install colima docker docker-compose
colima start --cpu 2 --memory 4 --vm-type vz --vz-rosetta
docker compose up -d --build
docker compose exec backend npm run seed     # 10 curated destinations
```

Open http://localhost:5173. Run `colima stop` when you're done to free the memory.

Ollama stays on the host, so it can use the Mac GPU. Each container has a memory limit: MongoDB 512 MB (WiredTiger cache 256 MB), AI service 1.5 GB, backend 256 MB, nginx 64 MB. The AI image installs CPU-only PyTorch and includes the embedding model, so it starts offline.

### Option B: native

```bash
# AI service
cd ai-service && python -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --port 8000

# Backend (needs MongoDB on localhost:27017)
cd backend && npm install
echo "PORT=9090" > .env && npm run dev
npm run seed

# Frontend
cd frontend && npm install && npm run dev    # http://localhost:5173
```

### Option C: Kubernetes (Minikube)

See [`k8s/README.md`](k8s/README.md). The AWS test deployment is described in [`deploy/aws/README.md`](deploy/aws/README.md).

### Tests

```bash
cd ai-service && pytest -q    # API, retrieval cutoff, refusals; fake LLM, no Ollama needed
cd backend && npm test        # index text builder, validation, seed data
cd deploy/aws/feedback_lambda && pytest -q   # the feedback Lambda; no AWS needed
```

## API

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/destinations?terrain=&page=&limit=` | Paginated list with terrain filter |
| `GET` | `/api/destinations/:id` | One destination |
| `POST` | `/api/destinations` | Create (validate → summarise → index) |
| `POST` | `/api/ai/ask` | `{question}` → `{answer, grounded, sources}` |
| `POST` | `/api/ai/reindex` | Rebuild the vector index from MongoDB |
| `GET` | `/api/health` | Liveness |

## Stack

Node.js · Express · MongoDB (Mongoose) · Joi · Python · FastAPI · LangChain · Ollama · sentence-transformers · ChromaDB · React 19 · Vite · Docker · Kubernetes · AWS (EC2, S3, Lambda, API Gateway, DynamoDB) · pytest · node:test
