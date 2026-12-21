import json
import os
import re
import uuid


MAX_REQUEST_BYTES = int(os.getenv("TRACE_LAB_MAX_REQUEST_BYTES", "1048576"))
REQUEST_ID_PATTERN = re.compile(r"^[a-f0-9-]{36}$")


class SecurityHeadersMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid.uuid4())
        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")

        if content_length is not None:
            try:
                request_size = int(content_length)
                if request_size < 0:
                    raise ValueError()
            except ValueError:
                await self.reject(send, 400, "Invalid Content-Length", request_id)
                return

            if request_size > MAX_REQUEST_BYTES:
                await self.reject(send, 413, "Request body too large", request_id)
                return

        async def secure_send(message):
            if message["type"] == "http.response.start":
                response_headers = list(message.get("headers", []))
                response_headers.extend([
                    (b"x-request-id", request_id.encode()),
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                ])
                message["headers"] = response_headers
            await send(message)

        await self.app(scope, receive, secure_send)

    async def reject(self, send, status, detail, request_id):
        body = json.dumps({"detail": detail}).encode()
        await send({
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"x-request-id", request_id.encode()),
                (b"x-content-type-options", b"nosniff"),
                (b"x-frame-options", b"DENY"),
                (b"referrer-policy", b"no-referrer"),
                (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
            ],
        })
        await send({
            "type": "http.response.body",
            "body": body,
        })
