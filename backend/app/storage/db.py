"""Append-Only SQLite Governance Store for AURIC (AUreka 2026 Track UC2).

Enforces immutability at the database level via BEFORE UPDATE / BEFORE DELETE
ABORT triggers on audit_events, document_records, deal_revisions, and reviewer_comments.
Original extractions and v1 snapshots can NEVER be overwritten.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from app.contracts.schemas import (
    AuditEvent,
    DealBundle,
    DealSummary,
    DocumentRecord,
    ReviewerComment,
    utc_now,
)

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS deals (
    deal_id TEXT PRIMARY KEY,
    issuer_name TEXT NOT NULL,
    symbol TEXT NOT NULL DEFAULT '',
    segment TEXT NOT NULL DEFAULT 'MAINBOARD',
    offer_structure TEXT NOT NULL DEFAULT 'OFS_ONLY',
    is_tech_led INTEGER NOT NULL DEFAULT 0,
    is_synthetic INTEGER NOT NULL DEFAULT 0,
    active_revision INTEGER NOT NULL DEFAULT 1,
    policy_version TEXT NOT NULL DEFAULT 'AU_EQ_POLICY_2026_V1',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_records (
    doc_id TEXT PRIMARY KEY,
    deal_id TEXT NOT NULL,
    file_name TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    doc_type TEXT NOT NULL,
    source_tier INTEGER NOT NULL,
    language TEXT NOT NULL,
    version_or_date TEXT NOT NULL,
    retrieved_at TEXT,
    source_owner TEXT NOT NULL,
    confidentiality TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    page_count INTEGER NOT NULL DEFAULT 0,
    is_scanned INTEGER NOT NULL DEFAULT 0,
    is_stale INTEGER NOT NULL DEFAULT 0,
    ingested_at TEXT NOT NULL,
    FOREIGN KEY (deal_id) REFERENCES deals(deal_id)
);

CREATE TABLE IF NOT EXISTS deal_revisions (
    deal_id TEXT NOT NULL,
    revision_id INTEGER NOT NULL,
    bundle_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (deal_id, revision_id),
    FOREIGN KEY (deal_id) REFERENCES deals(deal_id)
);

CREATE TABLE IF NOT EXISTS audit_events (
    seq_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT UNIQUE NOT NULL,
    deal_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    actor TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_key TEXT NOT NULL,
    source_file TEXT,
    page_or_section TEXT,
    before_value TEXT,
    after_value TEXT,
    reason TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    FOREIGN KEY (deal_id) REFERENCES deals(deal_id)
);

CREATE TABLE IF NOT EXISTS reviewer_comments (
    comment_id TEXT PRIMARY KEY,
    deal_id TEXT NOT NULL,
    revision_id INTEGER NOT NULL,
    target_type TEXT NOT NULL,
    target_key TEXT NOT NULL,
    author TEXT NOT NULL,
    author_role TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (deal_id) REFERENCES deals(deal_id)
);

CREATE TABLE IF NOT EXISTS ocr_cache (
    sha256 TEXT PRIMARY KEY,
    engine TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- Immutable DB-level guards: append-only audit trail & source documents
CREATE TRIGGER IF NOT EXISTS trg_audit_no_update
BEFORE UPDATE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'audit_events is append-only; updates are forbidden');
END;

CREATE TRIGGER IF NOT EXISTS trg_audit_no_delete
BEFORE DELETE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'audit_events is append-only; deletes are forbidden');
END;

CREATE TRIGGER IF NOT EXISTS trg_docs_no_update
BEFORE UPDATE ON document_records
BEGIN
    SELECT RAISE(ABORT, 'document_records is immutable; updates are forbidden');
END;

CREATE TRIGGER IF NOT EXISTS trg_docs_no_delete
BEFORE DELETE ON document_records
BEGIN
    SELECT RAISE(ABORT, 'document_records is immutable; deletes are forbidden');
END;

CREATE TRIGGER IF NOT EXISTS trg_revisions_no_update
BEFORE UPDATE ON deal_revisions
BEGIN
    SELECT RAISE(ABORT, 'deal_revisions snapshots are immutable; create a new revision instead');
END;

CREATE TRIGGER IF NOT EXISTS trg_revisions_no_delete
BEFORE DELETE ON deal_revisions
BEGIN
    SELECT RAISE(ABORT, 'deal_revisions snapshots are immutable; deletes are forbidden');
END;

CREATE TRIGGER IF NOT EXISTS trg_comments_no_update
BEFORE UPDATE ON reviewer_comments
BEGIN
    SELECT RAISE(ABORT, 'reviewer_comments is append-only; updates are forbidden');
END;

CREATE TRIGGER IF NOT EXISTS trg_comments_no_delete
BEFORE DELETE ON reviewer_comments
BEGIN
    SELECT RAISE(ABORT, 'reviewer_comments is append-only; deletes are forbidden');
END;
"""


class AuricStore:
    """Thread-safe SQLite store enforcing UC2 immutability invariants."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys=ON;")
            with conn:
                yield conn
        finally:
            conn.close()

    # ---- Deals ----

    def create_deal(self, summary: DealSummary) -> DealSummary:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO deals (
                    deal_id, issuer_name, symbol, segment, offer_structure,
                    is_tech_led, is_synthetic, active_revision, policy_version,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    summary.deal_id,
                    summary.issuer_name,
                    summary.symbol,
                    summary.segment,
                    summary.offer_structure,
                    int(summary.is_tech_led),
                    int(summary.is_synthetic),
                    summary.active_revision,
                    summary.policy_version,
                    summary.created_at.isoformat(),
                    summary.updated_at.isoformat(),
                ),
            )
        return summary

    def update_deal_pointer(self, summary: DealSummary) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE deals
                SET issuer_name = ?, symbol = ?, segment = ?, offer_structure = ?,
                    is_tech_led = ?, active_revision = ?, policy_version = ?, updated_at = ?
                WHERE deal_id = ?
                """,
                (
                    summary.issuer_name,
                    summary.symbol,
                    summary.segment,
                    summary.offer_structure,
                    int(summary.is_tech_led),
                    summary.active_revision,
                    summary.policy_version,
                    utc_now().isoformat(),
                    summary.deal_id,
                ),
            )

    def get_deal(self, deal_id: str) -> DealSummary | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM deals WHERE deal_id = ?", (deal_id,)).fetchone()
        if not row:
            return None
        return DealSummary(
            deal_id=row["deal_id"],
            issuer_name=row["issuer_name"],
            symbol=row["symbol"],
            segment=row["segment"],
            offer_structure=row["offer_structure"],
            is_tech_led=bool(row["is_tech_led"]),
            is_synthetic=bool(row["is_synthetic"]),
            active_revision=row["active_revision"],
            policy_version=row["policy_version"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def list_deals(self) -> list[DealSummary]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM deals ORDER BY updated_at DESC").fetchall()
        return [
            DealSummary(
                deal_id=r["deal_id"],
                issuer_name=r["issuer_name"],
                symbol=r["symbol"],
                segment=r["segment"],
                offer_structure=r["offer_structure"],
                is_tech_led=bool(r["is_tech_led"]),
                is_synthetic=bool(r["is_synthetic"]),
                active_revision=r["active_revision"],
                policy_version=r["policy_version"],
                created_at=r["created_at"],
                updated_at=r["updated_at"],
            )
            for r in rows
        ]

    # ---- Documents (Immutable) ----

    def insert_document(self, doc: DocumentRecord) -> DocumentRecord:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO document_records (
                    doc_id, deal_id, file_name, stored_path, doc_type, source_tier,
                    language, version_or_date, retrieved_at, source_owner,
                    confidentiality, sha256, page_count, is_scanned, is_stale, ingested_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc.doc_id,
                    doc.deal_id,
                    doc.file_name,
                    doc.stored_path,
                    doc.doc_type,
                    doc.source_tier,
                    doc.language,
                    doc.version_or_date,
                    doc.retrieved_at.isoformat() if doc.retrieved_at else None,
                    doc.source_owner,
                    doc.confidentiality,
                    doc.sha256,
                    doc.page_count,
                    int(doc.is_scanned),
                    int(doc.is_stale),
                    doc.ingested_at.isoformat(),
                ),
            )
        return doc

    def list_documents(self, deal_id: str) -> list[DocumentRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM document_records WHERE deal_id = ? ORDER BY source_tier ASC, ingested_at ASC",
                (deal_id,),
            ).fetchall()
        return [
            DocumentRecord(
                doc_id=r["doc_id"],
                deal_id=r["deal_id"],
                file_name=r["file_name"],
                stored_path=r["stored_path"],
                doc_type=r["doc_type"],
                source_tier=r["source_tier"],
                language=r["language"],
                version_or_date=r["version_or_date"],
                retrieved_at=r["retrieved_at"],
                source_owner=r["source_owner"],
                confidentiality=r["confidentiality"],
                sha256=r["sha256"],
                page_count=r["page_count"],
                is_scanned=bool(r["is_scanned"]),
                is_stale=bool(r["is_stale"]),
                ingested_at=r["ingested_at"],
            )
            for r in rows
        ]

    # ---- Revisions (Immutable Snapshots: v1 -> v2 -> ...) ----

    def save_revision(self, bundle: DealBundle) -> int:
        rev = bundle.deal.active_revision
        payload = bundle.model_dump_json()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO deal_revisions (deal_id, revision_id, bundle_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (bundle.deal.deal_id, rev, payload, utc_now().isoformat()),
            )
        self.update_deal_pointer(bundle.deal)
        return rev

    def get_revision(self, deal_id: str, revision_id: int | None = None) -> DealBundle | None:
        with self._connect() as conn:
            if revision_id is None:
                row = conn.execute(
                    "SELECT bundle_json FROM deal_revisions WHERE deal_id = ? ORDER BY revision_id DESC LIMIT 1",
                    (deal_id,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT bundle_json FROM deal_revisions WHERE deal_id = ? AND revision_id = ?",
                    (deal_id, revision_id),
                ).fetchone()
        if not row:
            return None
        bundle = DealBundle.model_validate_json(row["bundle_json"])
        target_rev = revision_id if revision_id is not None else bundle.deal.active_revision
        bundle.audit_events = self.list_audit_events(deal_id, max_version=target_rev)
        bundle.comments = self.list_comments(deal_id, max_revision=target_rev)
        return bundle

    def list_revisions(self, deal_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT revision_id, created_at FROM deal_revisions WHERE deal_id = ? ORDER BY revision_id ASC",
                (deal_id,),
            ).fetchall()
        return [{"revision_id": r["revision_id"], "created_at": r["created_at"]} for r in rows]

    # ---- Audit Events (Append-Only) ----

    def append_audit(self, event: AuditEvent) -> AuditEvent:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_events (
                    event_id, deal_id, version, actor, actor_role, action,
                    target_type, target_key, source_file, page_or_section,
                    before_value, after_value, reason, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.deal_id,
                    event.version,
                    event.actor,
                    event.actor_role,
                    event.action,
                    event.target_type,
                    event.target_key,
                    event.source_file,
                    event.page_or_section,
                    event.before_value,
                    event.after_value,
                    event.reason,
                    event.timestamp.isoformat(),
                ),
            )
        return event

    def list_audit_events(
        self,
        deal_id: str,
        max_version: int | None = None,
    ) -> list[AuditEvent]:
        with self._connect() as conn:
            if max_version is None:
                rows = conn.execute(
                    "SELECT * FROM audit_events WHERE deal_id = ? ORDER BY seq_id ASC",
                    (deal_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM audit_events WHERE deal_id = ? AND version <= ? ORDER BY seq_id ASC",
                    (deal_id, max_version),
                ).fetchall()
        return [
            AuditEvent(
                event_id=r["event_id"],
                deal_id=r["deal_id"],
                version=r["version"],
                actor=r["actor"],
                actor_role=r["actor_role"],
                action=r["action"],
                target_type=r["target_type"],
                target_key=r["target_key"],
                source_file=r["source_file"],
                page_or_section=r["page_or_section"],
                before_value=r["before_value"],
                after_value=r["after_value"],
                reason=r["reason"],
                timestamp=r["timestamp"],
            )
            for r in rows
        ]

    # ---- Reviewer Comments (REQ-17) ----

    def add_comment(self, comment: ReviewerComment) -> ReviewerComment:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO reviewer_comments (
                    comment_id, deal_id, revision_id, target_type, target_key,
                    author, author_role, body, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    comment.comment_id,
                    comment.deal_id,
                    comment.revision_id,
                    comment.target_type,
                    comment.target_key,
                    comment.author,
                    comment.author_role,
                    comment.body,
                    comment.created_at.isoformat(),
                ),
            )
        return comment

    def list_comments(
        self,
        deal_id: str,
        max_revision: int | None = None,
    ) -> list[ReviewerComment]:
        with self._connect() as conn:
            if max_revision is None:
                rows = conn.execute(
                    "SELECT * FROM reviewer_comments WHERE deal_id = ? ORDER BY created_at ASC",
                    (deal_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM reviewer_comments WHERE deal_id = ? AND revision_id <= ? ORDER BY created_at ASC",
                    (deal_id, max_revision),
                ).fetchall()
        return [
            ReviewerComment(
                comment_id=r["comment_id"],
                deal_id=r["deal_id"],
                revision_id=r["revision_id"],
                target_type=r["target_type"],
                target_key=r["target_key"],
                author=r["author"],
                author_role=r["author_role"],
                body=r["body"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    # ---- SHA-256 OCR Cache ----

    def get_ocr_cache(self, sha256: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM ocr_cache WHERE sha256 = ?",
                (sha256,),
            ).fetchone()
        return json.loads(row["payload_json"]) if row else None

    def set_ocr_cache(self, sha256: str, engine: str, payload: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO ocr_cache (sha256, engine, payload_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (sha256, engine, json.dumps(payload), utc_now().isoformat()),
            )
