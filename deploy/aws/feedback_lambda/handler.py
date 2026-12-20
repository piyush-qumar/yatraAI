"""Thumbs up / down on an answer: API Gateway (proxy integration) -> this Lambda -> DynamoDB.

Kept off the EC2 box on purpose: feedback is tiny and bursty, costs nothing in the free tier,
and keeps working while the instance (and the model) is stopped.

POST /feedback  {"question": "...", "answer": "...", "vote": "up" | "down", "sources": ["Goa"]}
  201 {"id": "..."}       saved
  400 {"error": "..."}    bad body
OPTIONS /feedback         CORS preflight

With proxy integration API Gateway passes the Lambda's response through untouched, so the
CORS headers must come from here, not only from the console's "Enable CORS".
"""
import json
import os
import time
import uuid

ALLOWED_ORIGIN = os.environ.get("ALLOWED_ORIGIN", "*")
TABLE_NAME = os.environ.get("TABLE_NAME", "yatra-feedback")
MAX_TEXT = 2000

_table = None


def table():
    """The DynamoDB table, created once per container (warm invocations reuse it)."""
    global _table
    if _table is None:
        import boto3  # in the Lambda runtime; imported lazily so tests need no AWS SDK
        _table = boto3.resource("dynamodb").Table(TABLE_NAME)
    return _table


def response(status: int, body: dict | None = None) -> dict:
    return {
        "statusCode": status,
        "headers": {
            "Access-Control-Allow-Origin": ALLOWED_ORIGIN,
            "Access-Control-Allow-Methods": "POST,OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type",
            "Content-Type": "application/json",
        },
        "body": json.dumps(body) if body is not None else "",
    }


def validate(body: dict) -> str | None:
    if body.get("vote") not in ("up", "down"):
        return "vote must be 'up' or 'down'"
    for field in ("question", "answer"):
        value = body.get(field)
        if not isinstance(value, str) or not value.strip():
            return f"{field} is required"
        if len(value) > MAX_TEXT:
            return f"{field} is longer than {MAX_TEXT} characters"
    sources = body.get("sources", [])
    if not isinstance(sources, list) or not all(isinstance(s, str) for s in sources):
        return "sources must be a list of names"
    return None


def lambda_handler(event, context):
    method = (event.get("httpMethod") or event.get("requestContext", {}).get("http", {}).get("method", "")).upper()
    if method == "OPTIONS":
        return response(204)
    if method != "POST":
        return response(405, {"error": "use POST"})
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return response(400, {"error": "body must be JSON"})
    if not isinstance(body, dict):
        return response(400, {"error": "body must be a JSON object"})
    error = validate(body)
    if error:
        return response(400, {"error": error})

    item = {
        "id": str(uuid.uuid4()),
        "created_at": int(time.time()),
        "vote": body["vote"],
        "question": body["question"].strip(),
        "answer": body["answer"].strip(),
        "sources": body.get("sources", []),
    }
    table().put_item(Item=item)
    return response(201, {"id": item["id"]})
