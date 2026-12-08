import os

from langchain_ollama import ChatOllama
from langchain_core.output_parsers import StrOutputParser
from app.prompts.destination_summary import destination_summary_prompt

llm = ChatOllama(
    model=os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
    base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
    temperature=0.2,
    num_predict=400,  # bound answer length (and latency)
    client_kwargs={"timeout": float(os.getenv("OLLAMA_TIMEOUT_S", "120"))},
)

output_parser = StrOutputParser()

summary_chain = destination_summary_prompt | llm | output_parser
