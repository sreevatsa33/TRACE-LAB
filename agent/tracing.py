import time
import uuid
from datetime import datetime, timezone


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class TraceRecorder:
    def __init__(self, trace_id: str, attributes: dict | None = None):
        self.trace_id = trace_id
        self.events = []
        self._started = {}
        self.root_event_id = self.start_event(
            "trace",
            "investigation",
            attributes=attributes or {}
        )

    def start_event(
        self,
        event_type: str,
        name: str,
        parent_event_id: str | None = None,
        attributes: dict | None = None
    ) -> str:
        event_id = str(uuid.uuid4())
        started_at = utc_now()

        event = {
            "event_id": event_id,
            "trace_id": self.trace_id,
            "parent_event_id": parent_event_id,
            "event_type": event_type,
            "name": name,
            "status": "running",
            "started_at": started_at,
            "ended_at": None,
            "duration_ms": None,
            "attributes": attributes or {}
        }

        self.events.append(event)
        self._started[event_id] = time.perf_counter()

        return event_id

    def end_event(
        self,
        event_id: str,
        status: str = "success",
        attributes: dict | None = None
    ):
        event = next(
            (item for item in self.events if item["event_id"] == event_id),
            None
        )

        if event is None:
            raise KeyError(f"Unknown trace event: {event_id}")

        if event["ended_at"] is not None:
            raise ValueError(f"Trace event already completed: {event_id}")

        event["ended_at"] = utc_now()
        event["duration_ms"] = round(
            (time.perf_counter() - self._started.pop(event_id)) * 1000,
            3
        )
        event["status"] = status

        if attributes:
            event["attributes"].update(attributes)

    def finish(self, status: str, attributes: dict | None = None):
        self.end_event(
            self.root_event_id,
            status=status,
            attributes=attributes
        )
