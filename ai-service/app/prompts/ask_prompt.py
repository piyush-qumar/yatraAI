"""The prompt for /ask: answer only from the retrieved context, or refuse with an exact phrase.

Kept here (not inline in the route) so eval/prompt_ab.py measures exactly what the API sends.
"""
REFUSAL = "I don't have enough information."

STRICT_TEMPLATE = """
You are a factual travel assistant.

Rules:
- Answer ONLY using the provided context.
- Do NOT add general knowledge.
- Do NOT infer anything.
- If the context does not explicitly answer the question, reply with exactly:
  "{refusal}"

Context:
{context}

Question:
{question}
"""

# The plain template the strict one replaced; kept only as the baseline in eval/prompt_ab.py.
PLAIN_TEMPLATE = """Use the following travel information to answer the question.

{context}

Question: {question}
Answer:"""


def build_ask_prompt(context: str, question: str, template: str = STRICT_TEMPLATE) -> str:
    return template.format(context=context, question=question, refusal=REFUSAL)


def is_refusal(answer: str) -> bool:
    return not answer or "don't have enough information" in answer.lower()
