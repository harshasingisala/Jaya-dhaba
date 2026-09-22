"""
AI Governance, Telemetry & Evaluation Service.
Tracks token consumption, SQL query complexity, latency, and prompt safety.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_, func
from sqlalchemy.orm import Session

from models import AIGovernanceMetric

logger = logging.getLogger(__name__)


class AIGovernanceService:
    """Production service for AI evaluation, latency monitoring, and audit logging."""

    @staticmethod
    def record_metric(
        session: Session,
        tenant_id: uuid.UUID,
        query: str,
        model_name: str = "gemini-2.0-flash",
        prompt_tokens: int = 150,
        completion_tokens: int = 45,
        latency_ms: float = 240.0,
        sql_complexity_score: int = 1,
        safety_passed: bool = True,
        feedback_rating: Optional[int] = None,
    ) -> AIGovernanceMetric:
        """Records telemetry for an AI interaction."""
        query_hash = hashlib.sha256(query.strip().lower().encode("utf-8")).hexdigest()

        metric = AIGovernanceMetric(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            query_hash=query_hash,
            model_name=model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
            sql_complexity_score=sql_complexity_score,
            safety_passed=safety_passed,
            feedback_rating=feedback_rating,
            recorded_at=datetime.now(timezone.utc),
        )
        session.add(metric)
        session.flush()
        return metric

    @staticmethod
    def get_tenant_ai_stats(session: Session, tenant_id: uuid.UUID) -> Dict[str, Any]:
        """Aggregates AI usage statistics for a tenant."""
        metrics = session.execute(
            select(AIGovernanceMetric).where(AIGovernanceMetric.tenant_id == tenant_id)
        ).scalars().all()

        if not metrics:
            return {
                "total_queries": 0,
                "avg_latency_ms": 0.0,
                "total_tokens": 0,
                "safety_pass_rate": 100.0,
            }

        total_queries = len(metrics)
        avg_latency = round(sum(m.latency_ms for m in metrics) / total_queries, 1)
        total_tokens = sum(m.prompt_tokens + m.completion_tokens for m in metrics)
        safety_passed_count = sum(1 for m in metrics if m.safety_passed)
        pass_rate = round((safety_passed_count / total_queries) * 100.0, 1)

        return {
            "total_queries": total_queries,
            "avg_latency_ms": avg_latency,
            "total_tokens": total_tokens,
            "safety_pass_rate": pass_rate,
        }
