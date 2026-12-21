import asyncio
import json

import backend.security_hardening as security
from backend.security_hardening import SecurityHeadersMiddleware


def run_asgi(app, headers=None):
    messages = []
    request_headers = headers or []
    delivered = False

    async def receive():
        nonlocal delivered
        if not delivered:
            delivered = True
            return {
                "type": "http.request",
                "body": b"",
                "more_body": False,
            }
        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)

    scope = {
        "type": "http",
        "method": "GET",
        "path": "/test",
        "headers": request_headers,
        "query_string": b"",
        "server": ("test", 8000),
        "client": ("127.0.0.1", 12345),
        "scheme": "http",
        "http_version": "1.1",
    }

    asyncio.run(app(scope, receive, send))
    return messages


async def successful_app(scope, receive, send):
    await send({
        "type": "http.response.start",
        "status": 200,
        "headers": [(b"content-type", b"application/json")],
    })
    await send({
        "type": "http.response.body",
        "body": b'{"status":"ok"}',
    })


def response_headers(messages):
    return dict(messages[0]["headers"])


def test_security_headers_are_added():
    messages = run_asgi(SecurityHeadersMiddleware(successful_app))
    headers = response_headers(messages)

    assert headers[b"x-content-type-options"] == b"nosniff"
    assert headers[b"x-frame-options"] == b"DENY"
    assert headers[b"referrer-policy"] == b"no-referrer"
    assert b"permissions-policy" in headers


def test_request_id_is_generated():
    messages = run_asgi(SecurityHeadersMiddleware(successful_app))
    request_id = response_headers(messages)[b"x-request-id"]

    assert len(request_id.decode()) == 36


def test_request_ids_are_unique():
    middleware = SecurityHeadersMiddleware(successful_app)

    first = response_headers(run_asgi(middleware))[b"x-request-id"]
    second = response_headers(run_asgi(middleware))[b"x-request-id"]

    assert first != second


def test_oversized_request_is_rejected(monkeypatch):
    monkeypatch.setattr(security, "MAX_REQUEST_BYTES", 100)

    messages = run_asgi(
        SecurityHeadersMiddleware(successful_app),
        [(b"content-length", b"101")],
    )

    assert messages[0]["status"] == 413
    body = json.loads(messages[1]["body"])
    assert body["detail"] == "Request body too large"


def test_invalid_content_length_is_rejected():
    messages = run_asgi(
        SecurityHeadersMiddleware(successful_app),
        [(b"content-length", b"invalid")],
    )

    assert messages[0]["status"] == 400


def test_negative_content_length_is_rejected():
    messages = run_asgi(
        SecurityHeadersMiddleware(successful_app),
        [(b"content-length", b"-1")],
    )

    assert messages[0]["status"] == 400


def test_normal_request_reaches_application():
    messages = run_asgi(SecurityHeadersMiddleware(successful_app))

    assert messages[0]["status"] == 200
    assert messages[1]["body"] == b'{"status":"ok"}'
