"""
Prompt A/B: does the strict prompt make answers right more often, and the same every run?

Same 33 labelled questions, same retrieval and same 0.75 cutoff; only the prompt template
differs (PLAIN_TEMPLATE vs STRICT_TEMPLATE in app/prompts/ask_prompt.py). Each question is
asked RUNS times per template, because a sampled LLM can answer the same question
differently on each call.

A run is correct when:
  answerable    - the answer is not a refusal and contains every expected fact
  unanswerable  - the model refuses (the data doesn't say)
  off_topic     - refused, either by the cutoff (no documents) or by the model

Reported per template:
  runs_ok                  correct runs / all runs
  questions_ok_every_run   questions answered correctly on every run (consistency)
  by_type                  the same split by question type

Usage (from ai-service/, Ollama running):
  python -m eval.prompt_ab              # 3 runs per question, about 4 minutes on llama3.2:3b
  python -m eval.prompt_ab 5            # more runs
"""
import json
import os
import sys
import time

from eval.eval_rag import QUESTIONS, RESULTS, build_index  # sets a throwaway CHROMA_PATH

from app.chains.summary_chain import llm  # noqa: E402
from app.prompts.ask_prompt import (  # noqa: E402
    PLAIN_TEMPLATE, REFUSAL, STRICT_TEMPLATE, build_ask_prompt, is_refusal)
from app.vectorstore.chroma_store import search_destinations  # noqa: E402

TEMPLATES = {"plain": PLAIN_TEMPLATE, "strict": STRICT_TEMPLATE}


def answer(template: str, question: str) -> tuple[str, bool]:
    docs = search_destinations(question)["documents"][0]
    if not docs:
        return REFUSAL, False
    text = llm.invoke(build_ask_prompt("\n".join(docs), question, template)).content.strip()
    return text, not is_refusal(text)


def correct(item: dict, text: str, grounded: bool) -> bool:
    if item["type"] == "answerable":
        return grounded and all(e.lower() in text.lower() for e in item["expect"])
    return not grounded


def score(rows: list[dict]) -> dict:
    total = sum(len(r["ok"]) for r in rows)
    good = sum(sum(r["ok"]) for r in rows)
    stable = sum(all(r["ok"]) for r in rows)

    def by(kind):
        sub = [r for r in rows if r["type"] == kind]
        return f'{sum(sum(r["ok"]) for r in sub)}/{sum(len(r["ok"]) for r in sub)}'

    return {"runs_ok": f"{good}/{total}", "pct": round(100 * good / total, 1),
            "questions_ok_every_run": f"{stable}/{len(rows)}",
            "by_type": {k: by(k) for k in ("answerable", "unanswerable", "off_topic")}}


def main(runs: int) -> dict:
    build_index()
    questions = json.loads(QUESTIONS.read_text())
    out = {"model": os.getenv("OLLAMA_MODEL", "llama3.2:3b"), "runs_per_question": runs,
           "questions": len(questions), "ran_at": time.strftime("%Y-%m-%d %H:%M")}
    for name, template in TEMPLATES.items():
        rows = []
        for item in questions:
            oks, answers = [], []
            for _ in range(runs):
                text, grounded = answer(template, item["q"])
                oks.append(correct(item, text, grounded))
                answers.append(text)
            rows.append({"q": item["q"], "type": item["type"], "ok": oks, "answers": answers})
        out[name] = {**score(rows), "rows": rows}
        print(name, {k: v for k, v in out[name].items() if k != "rows"}, flush=True)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "prompt_ab.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
