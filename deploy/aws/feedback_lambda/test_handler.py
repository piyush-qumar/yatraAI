import json

import pytest

import handler


class FakeTable:
    def __init__(self):
        self.items = []

    def put_item(self, Item):
        self.items.append(Item)


@pytest.fixture()
def fake_table(monkeypatch):
    t = FakeTable()
    monkeypatch.setattr(handler, "_table", t)
    return t


def post(body):
    return {"httpMethod": "POST", "body": json.dumps(body) if not isinstance(body, str) else body}


GOOD = {"question": "Is alcohol allowed in Rishikesh?", "answer": "No.", "vote": "down", "sources": ["Rishikesh"]}


def test_saves_a_vote_and_returns_cors_headers(fake_table):
    res = handler.lambda_handler(post(GOOD), None)
    assert res["statusCode"] == 201
    assert res["headers"]["Access-Control-Allow-Origin"]
    saved = fake_table.items[0]
    assert saved["vote"] == "down" and saved["sources"] == ["Rishikesh"]
    assert json.loads(res["body"])["id"] == saved["id"]


def test_preflight_needs_no_body(fake_table):
    res = handler.lambda_handler({"httpMethod": "OPTIONS"}, None)
    assert res["statusCode"] == 204 and "POST" in res["headers"]["Access-Control-Allow-Methods"]
    assert fake_table.items == []


@pytest.mark.parametrize("body, message", [
    ({**GOOD, "vote": "maybe"}, "vote"),
    ({**GOOD, "question": "  "}, "question"),
    ({**GOOD, "answer": "x" * 2001}, "answer"),
    ({**GOOD, "sources": "Goa"}, "sources"),
    ("not json", "JSON"),
    ("[1, 2]", "object"),
])
def test_rejects_bad_bodies_without_writing(fake_table, body, message):
    res = handler.lambda_handler(post(body), None)
    assert res["statusCode"] == 400 and message in json.loads(res["body"])["error"]
    assert fake_table.items == []


def test_http_api_event_shape_and_wrong_method(fake_table):
    assert handler.lambda_handler({"requestContext": {"http": {"method": "GET"}}}, None)["statusCode"] == 405
