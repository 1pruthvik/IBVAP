"""Prometheus and operational metrics collector for IBVAP."""
import time
from typing import Dict
from collections import defaultdict


class MetricsCollector:
    """In-memory Prometheus-compatible metrics accumulator."""

    def __init__(self):
        self.http_requests_total = defaultdict(int)
        self.http_errors_total = defaultdict(int)
        self.http_latency_sum = defaultdict(float)
        self.http_latency_count = defaultdict(int)

        self.event_ingest_total = 0
        self.event_ingest_failures = 0
        self.event_deduplication_total = 0

        self.ws_connections_active = 0
        self.ws_connections_total = 0
        self.ws_messages_sent = 0
        self.ws_disconnects_total = 0
        self.ws_queue_overflow_total = 0

        self.redis_failures = 0
        self.minio_failures = 0
        self.postgres_failures = 0

        self.outbox_size = 0
        self.outbox_retries = 0
        self.outbox_processed_total = 0

        self.evidence_uploads_total = 0
        self.evidence_failures_total = 0

    def record_http_request(self, method: str, path: str, status_code: int, duration_seconds: float):
        key = f"{method}_{path}_{status_code}"
        self.http_requests_total[key] += 1
        if status_code >= 400:
            self.http_errors_total[key] += 1
        self.http_latency_sum[f"{method}_{path}"] += duration_seconds
        self.http_latency_count[f"{method}_{path}"] += 1

    def to_prometheus_format(self) -> str:
        lines = []
        lines.append("# HELP ibvap_http_requests_total Total HTTP requests")
        lines.append("# TYPE ibvap_http_requests_total counter")
        for key, count in self.http_requests_total.items():
            parts = key.split("_")
            method, path, status = parts[0], "_".join(parts[1:-1]), parts[-1]
            lines.append(f'ibvap_http_requests_total{{method="{method}",path="{path}",status="{status}"}} {count}')

        lines.append("# HELP ibvap_event_ingest_total Total events received")
        lines.append("# TYPE ibvap_event_ingest_total counter")
        lines.append(f"ibvap_event_ingest_total {self.event_ingest_total}")

        lines.append("# HELP ibvap_event_ingest_failures Total event ingestion failures")
        lines.append("# TYPE ibvap_event_ingest_failures counter")
        lines.append(f"ibvap_event_ingest_failures {self.event_ingest_failures}")

        lines.append("# HELP ibvap_event_deduplication_total Total duplicate events suppressed")
        lines.append("# TYPE ibvap_event_deduplication_total counter")
        lines.append(f"ibvap_event_deduplication_total {self.event_deduplication_total}")

        lines.append("# HELP ibvap_ws_connections_active Active WebSocket connections")
        lines.append("# TYPE ibvap_ws_connections_active gauge")
        lines.append(f"ibvap_ws_connections_active {self.ws_connections_active}")

        lines.append("# HELP ibvap_ws_messages_sent Total WebSocket messages broadcast")
        lines.append("# TYPE ibvap_ws_messages_sent counter")
        lines.append(f"ibvap_ws_messages_sent {self.ws_messages_sent}")

        lines.append("# HELP ibvap_ws_queue_overflow_total Total WebSocket backpressure drops")
        lines.append("# TYPE ibvap_ws_queue_overflow_total counter")
        lines.append(f"ibvap_ws_queue_overflow_total {self.ws_queue_overflow_total}")

        lines.append("# HELP ibvap_redis_failures Total Redis failures detected")
        lines.append("# TYPE ibvap_redis_failures counter")
        lines.append(f"ibvap_redis_failures {self.redis_failures}")

        lines.append("# HELP ibvap_minio_failures Total MinIO storage failures detected")
        lines.append("# TYPE ibvap_minio_failures counter")
        lines.append(f"ibvap_minio_failures {self.minio_failures}")

        lines.append("# HELP ibvap_postgres_failures Total Postgres persistence failures detected")
        lines.append("# TYPE ibvap_postgres_failures counter")
        lines.append(f"ibvap_postgres_failures {self.postgres_failures}")

        lines.append("# HELP ibvap_outbox_size Current pending events in outbox")
        lines.append("# TYPE ibvap_outbox_size gauge")
        lines.append(f"ibvap_outbox_size {self.outbox_size}")

        lines.append("# HELP ibvap_evidence_uploads_total Total evidence artifacts processed")
        lines.append("# TYPE ibvap_evidence_uploads_total counter")
        lines.append(f"ibvap_evidence_uploads_total {self.evidence_uploads_total}")

        return "\n".join(lines) + "\n"


metrics_collector = MetricsCollector()
