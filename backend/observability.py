
from contextlib import contextmanager

_sentry_sdk = None


def initialize_sentry(dsn: str, environment: str = "development") -> bool:
    global _sentry_sdk

    if not dsn:
        _sentry_sdk = None
        return False

    import sentry_sdk

    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        traces_sample_rate=1.0,
        default_integrations=False,
        auto_enabling_integrations=False,
        data_collection={
            "user_info": False,
            "http_bodies": [],
            "gen_ai": {
                "inputs": False,
                "outputs": False
            },
            "mcp": {
                "inputs": False,
                "outputs": False
            },
            "database_query_data": False,
            "frame_context_lines": 0,
            "stack_frame_variables": {
                "mode": "denylist",
                "terms": ["password", "token", "secret", "api_key", "authorization"]
            }
        }
    )

    _sentry_sdk = sentry_sdk
    return True


@contextmanager
def sentry_span(name: str, attributes: dict | None = None):
    if _sentry_sdk is None:
        yield None
        return

    with _sentry_sdk.start_span(
        name=name,
        attributes=attributes or {}
    ) as span:
        yield span


def sentry_enabled() -> bool:
    return _sentry_sdk is not None
