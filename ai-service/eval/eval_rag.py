"""
Offline evaluation of the YatraAI RAG pipeline.

Builds a throwaway vector index from backend/seed/destinations.json and runs a labelled
question set (eval/questions.json) through it:

  answerable    - the data contains the answer; we expect the right destination to be
                  retrieved and the answer to contain the expected facts
  unanswerable  - about a known destination, but the data does not say; expect a refusal
  off_topic     - nothing to do with Indian travel; expect a refusal before the LLM

Usage (from ai-service/):
  python -m eval.eval_rag               # retrieval-only metrics, no LLM needed (seconds)
  python -m eval.eval_rag --llm         # end-to-end with the LLM in OLLAMA_MODEL (minutes)
"""
import argparse
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

os.environ["CHROMA_PATH"] = tempfile.mkdtemp(prefix="yatra-eval-")

from app.vectorstore import chroma_store  # noqa: E402

ROOT = Path(__file__).resolve().parent
SEED = ROOT.parent.parent / "backend" / "seed" / "destinations.json"
QUESTIONS = ROOT / "questions.json"
RESULTS = ROOT / "results"


def build_index_text(d: dict) -> str:
    """Mirror of buildIndexText in backend/src/services/ai.service.js."""
    def joined(key):
        return ", ".join(d.get(key) or [])

    lines = [
        f"Destination: {d['name']}",
        f"Region: {d['region']}",
        f"Terrain: {d['terrain']}",
        d.get("bestMonths") and f"Best months to visit: {joined('bestMonths')}",
        d.get("activities") and f"Activities: {joined('activities')}",
        d.get("averageCostPerDay") is not None and f"Average cost per day: INR {d['averageCostPerDay']}",
        d.get("safetyTips") and f"Safety tips: {joined('safetyTips')}",
        d.get("dos") and f"Dos: {joined('dos')}",
        d.get("donts") and f"Donts: {joined('donts')}",
        d.get("bookingGuide") and f"Booking guide: {joined('bookingGuide')}",
    ]
    return "\n".join(line for line in lines if line)


def build_index():
    destinations = json.loads(SEED.read_text())
    for i, d in enumerate(destinations):
        chroma_store.add_destination(
            f"dest-{i}", build_index_text(d),
            {"name": d["name"], "region": d["region"], "terrain": d["terrain"]},
        )
    return len(destinations)


def pct(n, total):
    return f"{100 * n / total:.0f}%" if total else "n/a"


def retrieval_eval(questions, k=3):
    """Ranks and top-1 distances with no cutoff, used to judge and tune the threshold."""
    rows = []
    for item in questions:
        res = chroma_store.search_destinations(item["q"], k=k, max_distance=2.0)
        names = [m["name"] for m in res["metadatas"][0]]
        rows.append({
            **item,
            "retrieved": names,
            "top_distance": res["distances"][0][0],
            "rank": names.index(item["dest"]) + 1 if item.get("dest") in names else None,
        })
    return rows


def sweep_thresholds(rows):
    in_domain = [r["top_distance"] for r in rows if r["type"] == "answerable"]
    off = [r["top_distance"] for r in rows if r["type"] == "off_topic"]
    out = []
    for t in [x / 100 for x in range(40, 101, 5)]:
        kept = sum(d <= t for d in in_domain)
        blocked = sum(d > t for d in off)
        out.append({"threshold": t, "answerable_kept": kept / len(in_domain), "off_topic_blocked": blocked / len(off)})
    return out


def llm_eval(questions):
    from app.routers.ai import ask_question
    from app.schemas.destination import AskRequest

    rows = []
    for item in questions:
        start = time.perf_counter()
        res = ask_question(AskRequest(question=item["q"]))
        latency = time.perf_counter() - start
        answer = res["answer"]
        if item["type"] == "answerable":
            correct = res["grounded"] and all(e.lower() in answer.lower() for e in item["expect"])
        else:
            correct = not res["grounded"]
        rows.append({**item, "answer": answer, "grounded": res["grounded"], "correct": correct, "latency_s": round(latency, 2)})
        print(f"  [{'PASS' if correct else 'FAIL'}] ({item['type']}) {item['q']}", flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", action="store_true", help="also run end-to-end answers through the LLM")
    args = parser.parse_args()

    questions = json.loads(QUESTIONS.read_text())
    n_docs = build_index()
    print(f"Indexed {n_docs} destinations, {len(questions)} labelled questions, cutoff={chroma_store.MAX_DISTANCE}\n")

    rows = retrieval_eval(questions)
    answerable = [r for r in rows if r["type"] == "answerable"]
    in_domain = [r for r in rows if r["type"] in ("answerable", "unanswerable")]
    off_topic = [r for r in rows if r["type"] == "off_topic"]
    cutoff = chroma_store.MAX_DISTANCE

    summary = {
        "destinations": n_docs,
        "questions": len(questions),
        "cutoff": cutoff,
        "retrieval_hit_at_1": sum(r["rank"] == 1 for r in in_domain) / len(in_domain),
        "retrieval_hit_at_3": sum(r["rank"] is not None for r in in_domain) / len(in_domain),
        "mrr": statistics.mean(1 / r["rank"] if r["rank"] else 0 for r in in_domain),
        "answerable_kept_by_cutoff": sum(r["top_distance"] <= cutoff for r in answerable) / len(answerable),
        "off_topic_blocked_by_cutoff": sum(r["top_distance"] > cutoff for r in off_topic) / len(off_topic),
        "median_top_distance_answerable": statistics.median(r["top_distance"] for r in answerable),
        "median_top_distance_off_topic": statistics.median(r["top_distance"] for r in off_topic),
    }

    print("Retrieval")
    print(f"  hit@1 {pct(summary['retrieval_hit_at_1'] * len(in_domain), len(in_domain))}"
          f"  hit@3 {pct(summary['retrieval_hit_at_3'] * len(in_domain), len(in_domain))}"
          f"  MRR {summary['mrr']:.2f}")
    print(f"  median top-1 cosine distance: answerable {summary['median_top_distance_answerable']:.2f},"
          f" off-topic {summary['median_top_distance_off_topic']:.2f}")
    print(f"  cutoff {cutoff}: keeps {pct(summary['answerable_kept_by_cutoff'] * len(answerable), len(answerable))}"
          f" of answerable, blocks {pct(summary['off_topic_blocked_by_cutoff'] * len(off_topic), len(off_topic))} of off-topic")
    misses = [r for r in in_domain if r["rank"] != 1]
    for r in misses:
        print(f"  miss: {r['q']!r} expected {r['dest']}, got {r['retrieved']}")

    sweep = sweep_thresholds(rows)
    print("\nThreshold sweep (answerable kept / off-topic blocked)")
    for s in sweep:
        print(f"  {s['threshold']:.2f}: {s['answerable_kept']:.0%} / {s['off_topic_blocked']:.0%}")

    report = {"summary": summary, "threshold_sweep": sweep, "retrieval": rows}

    if args.llm:
        model = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
        print(f"\nEnd-to-end with {model}")
        llm_rows = llm_eval(questions)
        by_type = {}
        for t in ("answerable", "unanswerable", "off_topic"):
            group = [r for r in llm_rows if r["type"] == t]
            by_type[t] = sum(r["correct"] for r in group) / len(group)
        hallucinated = [r for r in llm_rows if r["type"] != "answerable" and r["grounded"]]
        summary.update({
            "model": model,
            "answer_accuracy_answerable": by_type["answerable"],
            "refusal_accuracy_unanswerable": by_type["unanswerable"],
            "refusal_accuracy_off_topic": by_type["off_topic"],
            "hallucination_rate": len(hallucinated) / sum(r["type"] != "answerable" for r in llm_rows),
            "median_latency_s": statistics.median(r["latency_s"] for r in llm_rows),
        })
        report["end_to_end"] = llm_rows
        print(f"  answerable correct      {by_type['answerable']:.0%}")
        print(f"  unanswerable refused    {by_type['unanswerable']:.0%}")
        print(f"  off-topic refused       {by_type['off_topic']:.0%}")
        print(f"  hallucination rate      {summary['hallucination_rate']:.0%}")
        print(f"  median latency          {summary['median_latency_s']}s")

    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / ("latest_llm.json" if args.llm else "latest_retrieval.json")
    out.write_text(json.dumps(report, indent=2))
    print(f"\nWrote {out.relative_to(ROOT.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
