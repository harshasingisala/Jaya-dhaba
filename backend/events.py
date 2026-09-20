from __future__ import annotations

import json
import logging
import queue
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from request_context import (
    DEFAULT_OUTLET_ID,
    DEFAULT_TENANT_ID,
    TenantAccessDeniedError,
    get_current_context,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DomainEvent:
    """
    Standardized SaaS DomainEvent envelope adhering to Phase 3A.0 specification.
    """
    event_type: str
    aggregate_type: str
    aggregate_id: str
    tenant_id: str
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    event_version: int = 1
    aggregate_version: int = 1
    outlet_id: str | None = None
    actor_id: str | None = None
    correlation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    idempotency_key: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    occurred_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "event_type": self.event_type,
            "event_version": self.event_version,
            "aggregate_type": self.aggregate_type,
            "aggregate_id": self.aggregate_id,
            "aggregate_version": self.aggregate_version,
            "tenant_id": self.tenant_id,
            "outlet_id": self.outlet_id,
            "actor_id": self.actor_id,
            "correlation_id": self.correlation_id,
            "idempotency_key": self.idempotency_key,
            "payload": self.payload,
            "occurred_at": self.occurred_at,
        }


class IdempotentEventConsumer:
    """
    Thread-safe deduplication consumer tracking processed event and idempotency keys.
    Prevents double execution or replay of domain events.
    """
    def __init__(self, ttl_seconds: int = 3600, max_entries: int = 10000):
        self._processed: dict[str, float] = {}
        self._lock = threading.Lock()
        self._ttl = ttl_seconds
        self._max_entries = max_entries

    def is_processed(self, key: str) -> bool:
        if not key:
            return False
        now = time.time()
        with self._lock:
            ts = self._processed.get(key)
            if ts and (now - ts) < self._ttl:
                return True
            return False

    def mark_processed(self, key: str) -> bool:
        """
        Marks key as processed. Returns True if successfully marked,
        or False if it was already processed (duplicate).
        """
        if not key:
            return True
        now = time.time()
        with self._lock:
            # Purge expired entries if cache exceeds max limit
            if len(self._processed) >= self._max_entries:
                cutoff = now - self._ttl
                self._processed = {k: v for k, v in self._processed.items() if v > cutoff}

            ts = self._processed.get(key)
            if ts and (now - ts) < self._ttl:
                return False  # Already processed
            self._processed[key] = now
            return True


default_event_consumer = IdempotentEventConsumer()


@dataclass(eq=False)
class Subscriber:
    topic: str
    events: queue.Queue = field(default_factory=lambda: queue.Queue(maxsize=100))
    created_at: float = field(default_factory=time.monotonic)
    last_heartbeat: float = field(default_factory=time.monotonic)
    tenant_id: str | None = None


class EventBroker:
    def __init__(self):
        self._lock = threading.RLock()
        self._subscribers: dict[str, set[Subscriber]] = {}
        self._cleanup_interval = 30  # seconds
        self._last_cleanup = time.monotonic()
        self._sequence = 0

    def subscribe(self, topic: str, tenant_id: str | None = None) -> Subscriber:
        subscriber = Subscriber(topic=topic, tenant_id=tenant_id)
        with self._lock:
            self._subscribers.setdefault(topic, set()).add(subscriber)
            now = time.monotonic()
            if now - self._last_cleanup > self._cleanup_interval:
                self._cleanup_dead_subscribers()
                self._last_cleanup = now
        return subscriber

    def unsubscribe(self, subscriber: Subscriber) -> None:
        """Called when client disconnects or stream ends."""
        with self._lock:
            subscribers = self._subscribers.get(subscriber.topic)
            if subscribers:
                subscribers.discard(subscriber)
                if not subscribers:
                    self._subscribers.pop(subscriber.topic, None)
            self._cleanup_dead_subscribers()

    def _cleanup_dead_subscribers(self) -> None:
        """Remove subscribers with full queues (clients not reading)."""
        now = time.monotonic()
        stale_threshold = 60
        cleaned = 0

        for topic in list(self._subscribers.keys()):
            subscribers = self._subscribers[topic]
            for sub in list(subscribers):
                if now - sub.last_heartbeat > stale_threshold:
                    try:
                        sub.events.put_nowait(None)
                        sub.events.get_nowait()
                    except queue.Full:
                        subscribers.discard(sub)
                        cleaned += 1

            if not subscribers:
                self._subscribers.pop(topic, None)

        if cleaned > 0:
            logger.debug(f"Cleaned up {cleaned} stale SSE subscribers")

    def publish(self, topic: str, event: str, payload: dict) -> None:
        with self._lock:
            self._sequence += 1
            event_id = f"{int(time.time())}-{self._sequence}"
            envelope = {"id": event_id, "event": event, "data": payload, "ts": int(time.time())}
            encoded = json.dumps(envelope, separators=(",", ":"), ensure_ascii=False)
            targets = list(self._subscribers.get(topic, set()))
            # Global broadcast only for system wildcard if any
            targets.extend(self._subscribers.get("*", set()))

        for subscriber in targets:
            try:
                subscriber.events.put_nowait(encoded)
                subscriber.last_heartbeat = time.monotonic()
            except queue.Full:
                try:
                    subscriber.events.get_nowait()
                    subscriber.events.put_nowait(encoded)
                    subscriber.last_heartbeat = time.monotonic()
                except queue.Empty:
                    logger.warning(
                        "event_broker_queue_drop_failed",
                        extra={"topic": topic, "event": event, "subscriber_age": time.monotonic() - subscriber.created_at},
                    )

    def publish_domain_event(self, domain_event: DomainEvent) -> None:
        """
        Publishes a DomainEvent to strictly isolated tenant and outlet topics.
        Also dispatches to backwards-compatible legacy channels when tenant is DEFAULT_TENANT_ID.
        """
        tenant_str = str(domain_event.tenant_id)
        payload = domain_event.to_dict()

        # 1. Tenant-scoped aggregate stream
        agg_topic = f"tenant:{tenant_str}:{domain_event.aggregate_type.lower()}s"
        self.publish(agg_topic, domain_event.event_type, payload)

        # 2. Outlet-scoped stream if outlet_id is present
        if domain_event.outlet_id:
            outlet_str = str(domain_event.outlet_id)
            outlet_topic = f"tenant:{tenant_str}:outlet:{outlet_str}:{domain_event.aggregate_type.lower()}s"
            self.publish(outlet_topic, domain_event.event_type, payload)

        # 3. Aggregate-specific stream
        entity_topic = f"tenant:{tenant_str}:{domain_event.aggregate_type.lower()}:{domain_event.aggregate_id}"
        self.publish(entity_topic, domain_event.event_type, payload)

        # 4. Backward-compatible legacy dispatch for single-restaurant installations
        if tenant_str == str(DEFAULT_TENANT_ID):
            if domain_event.aggregate_type.lower() in ("order", "kot"):
                self.publish("kitchen", domain_event.event_type, payload)
                self.publish(f"order:{domain_event.aggregate_id}", domain_event.event_type, payload)
            elif domain_event.aggregate_type.lower() == "menu":
                self.publish("menu_updates", domain_event.event_type, payload)
            elif domain_event.aggregate_type.lower() == "reservation":
                self.publish("reservations", domain_event.event_type, payload)


broker = EventBroker()


def order_topic_id(value) -> str:
    try:
        return str(uuid.UUID(str(value)))
    except (TypeError, ValueError):
        return str(value)


def sse_format(event: str, payload: dict | str, event_id: str | None = None) -> str:
    data = payload if isinstance(payload, str) else json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    id_line = f"id: {event_id}\n" if event_id else ""
    return f"{id_line}event: {event}\ndata: {data}\n\n"


def validate_topic_subscription(topic: str) -> str:
    """
    Validates that the active request context is authorized to subscribe to the requested topic.
    Raises TenantAccessDeniedError if cross-tenant subscription is attempted.
    Returns normalized canonical topic.
    """
    ctx = get_current_context()
    ctx_tenant_str = str(ctx.tenant_id if ctx else DEFAULT_TENANT_ID)

    # Disallow global wildcard outside of system context
    if topic in ("*", "tenant:*"):
        if not (ctx and ctx.is_system):
            raise TenantAccessDeniedError("Wildcard cross-tenant event subscription is strictly forbidden")

    # If explicit tenant prefix is requested: "tenant:<uuid>:..."
    if topic.startswith("tenant:"):
        parts = topic.split(":")
        if len(parts) > 1:
            req_tenant_str = parts[1]
            if req_tenant_str != ctx_tenant_str and not (ctx and ctx.is_system):
                raise TenantAccessDeniedError(
                    f"Cross-tenant event subscription denied: requested '{req_tenant_str}', authorized '{ctx_tenant_str}'"
                )

    return topic


def stream_topic(topic: str, heartbeat_seconds: int = 15):
    """
    Stream SSE events for a topic with tenant isolation validation.
    Properly cleans up on disconnect.
    """
    # Enforce tenant isolation on topic
    canonical_topic = validate_topic_subscription(topic)
    ctx = get_current_context()
    ctx_tenant_str = str(ctx.tenant_id if ctx else DEFAULT_TENANT_ID)

    subscriber = broker.subscribe(canonical_topic, tenant_id=ctx_tenant_str)
    try:
        yield sse_format("connected", {"topic": canonical_topic})
        logger.debug(f"SSE stream opened: {canonical_topic}")

        while True:
            try:
                encoded = subscriber.events.get(timeout=heartbeat_seconds)
                if encoded is None:
                    break
                envelope = json.loads(encoded)
                yield sse_format(envelope["event"], envelope["data"], envelope.get("id"))
            except queue.Empty:
                subscriber.last_heartbeat = time.monotonic()
                yield sse_format("ping", {"ts": int(time.time())})
    except GeneratorExit:
        logger.debug(f"SSE stream closed: {canonical_topic}")
    except Exception as e:
        logger.error(f"SSE stream error: {canonical_topic} — {e}")
        raise
    finally:
        broker.unsubscribe(subscriber)
        logger.debug(f"SSE unsubscribed: {canonical_topic}")
