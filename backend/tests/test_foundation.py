"""Foundation governance tests: frozen contracts, append-only SQLite, confidentiality routing, prose guard.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators · AUreka 2026 UC2).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.contracts.schemas import (
    AuditEvent,
    ConfidentialityTier,
    DealBundle,
    DealSummary,
    DocumentRecord,
    ExtractedFieldRecord,
    SourceCitation,
)
from app.engine.policy import load_policy_config
from app.extraction.pipeline import draft_ic_sections
from app.llm.provider import (
    ConfidentialityViolationError,
    OpenAICompatProvider,
    ProviderConfig,
    build_llm_provider,
    verify_prose_numbers,
)
from app.storage.db import AuricStore


def test_policy_yaml_has_real_au_bank_clauses() -> None:
    cfg_path = Path(__file__).resolve().parents[2] / "config" / "policy_rules.au_v1.yaml"
    data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert data["policy_version"] == "AU_EQ_POLICY_2026_V1"
    assert data["is_verified_policy"] is True
    assert "MAINBOARD" in data["segments"]
    assert "SME" in data["segments"]
    mb_keys = {r["rule_key"] for r in data["segments"]["MAINBOARD"]["rules"]}
    assert {
        "RULE_CREDIT_RATING",
        "RULE_MIN_MCAP_2000CR",
        "RULE_PROFITABILITY_3YR",
        "RULE_FREE_FLOAT_10PCT",
        "RULE_BANK_HOLDING_LT_1PCT",
        "RULE_INDUSTRY_GROUP_50CR",
        "RULE_STOP_LOSS_5PCT",
        "RULE_INTERNAL_TOTAL_MAINBOARD_15PCT_NW",
    }.issubset(mb_keys)
    sme_keys = {r["rule_key"] for r in data["segments"]["SME"]["rules"]}
    assert {
        "RULE_SME_INTERNAL_LIMIT_1_5PCT_NW",
        "RULE_SME_PROFITABILITY_2YR",
        "RULE_SME_FREE_FLOAT_20PCT",
        "RULE_SME_BANK_HOLDING_LT_5PCT",
    }.issubset(sme_keys)


def test_local_baselines_merge_without_editing_policy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AURIC_LOCAL_BASELINES_PATH", raising=False)
    policy_path = tmp_path / "policy.yaml"
    policy_yaml = 'policy_version: public\nbank_capital_defaults:\n  net_worth_cr: "19500.00"\n  existing_cme_total_cr: "900.00"\n'
    policy_path.write_text(policy_yaml, encoding="utf-8")
    original = load_policy_config(policy_path)

    local_path = tmp_path / "local_baselines.yaml"
    local_path.write_text(
        "policy_version: ignored\nbank_capital_defaults:\n  net_worth_cr: 19600.1234567890123456789\n",
        encoding="utf-8",
    )
    merged = load_policy_config(policy_path)
    assert merged["policy_version"] == "public"
    assert merged["bank_capital_defaults"] == {
        "net_worth_cr": "19600.1234567890123456789",
        "existing_cme_total_cr": "900.00",
    }

    override_path = tmp_path / "explicit.yaml"
    override_path.write_text('bank_capital_defaults:\n  existing_cme_total_cr: "920.00"\n', encoding="utf-8")
    monkeypatch.setenv("AURIC_LOCAL_BASELINES_PATH", str(override_path))
    assert load_policy_config(policy_path)["bank_capital_defaults"] == {
        "net_worth_cr": "19500.00",
        "existing_cme_total_cr": "920.00",
    }
    monkeypatch.setenv("AURIC_LOCAL_BASELINES_PATH", str(tmp_path / "absent.yaml"))
    assert load_policy_config(policy_path) == original
    assert policy_path.read_text(encoding="utf-8") == policy_yaml


def test_sqlite_append_only_triggers_block_mutation(tmp_path: Path) -> None:
    store = AuricStore(tmp_path / "auric_test.db")
    deal = store.create_deal(DealSummary(issuer_name="Tonbo Imaging India Limited", symbol="TONBO"))
    doc = DocumentRecord(
        deal_id=deal.deal_id,
        file_name="RHP.pdf",
        doc_type="RHP",
        source_tier=1,
        sha256="a" * 64,
        page_count=554,
    )
    store.insert_document(doc)
    store.save_revision(DealBundle(deal=deal, documents=[doc]))
    ev = store.append_audit(
        AuditEvent(
            deal_id=deal.deal_id,
            version=1,
            actor="SYSTEM",
            actor_role="SYSTEM",
            action="DOC_INGESTED",
            target_type="DOCUMENT",
            target_key=doc.doc_id,
            reason="Initial ingestion",
        )
    )

    conn = sqlite3.connect(str(tmp_path / "auric_test.db"))
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        conn.execute("UPDATE audit_events SET reason = 'tampered' WHERE event_id = ?", (ev.event_id,))
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        conn.execute("DELETE FROM audit_events WHERE event_id = ?", (ev.event_id,))
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        conn.execute("UPDATE document_records SET file_name = 'fake.pdf' WHERE doc_id = ?", (doc.doc_id,))
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        conn.execute("UPDATE deal_revisions SET bundle_json = '{}' WHERE deal_id = ?", (deal.deal_id,))
    conn.close()


def test_confidentiality_blocks_public_llm_for_redacted_docs() -> None:
    cloud = OpenAICompatProvider(
        base_url="https://api.openai.com/v1",
        model="gpt-4o-mini",
        api_key="dummy",
        is_local_airgapped=False,
    )
    with pytest.raises(ConfidentialityViolationError):
        cloud.complete_json("sys", "usr", confidentiality="INTERNAL_REDACTED")
    with pytest.raises(ConfidentialityViolationError):
        cloud.draft_narrative("Compliance", {"cme": "900.00"}, confidentiality="RESTRICTED")


def test_prose_numeric_verifier_catches_hallucination() -> None:
    allowed = ["4009.75", "700", "665", "50.88", "78.81"]
    ok_clean, bad_clean = verify_prose_numbers(
        "At ₹700 per share [FE_Ad p.1], post-issue market cap is ₹4,009.75 Cr (P/E 78.81x on FY26 PAT ₹50.88 Cr).",
        allowed,
    )
    assert ok_clean is True
    assert bad_clean == []

    ok_halluc, bad_halluc = verify_prose_numbers(
        "Post-issue market cap is ₹4,009.75 Cr with projected revenue of ₹999.50 Cr.",
        allowed,
    )
    assert ok_halluc is False
    assert "₹999.50" in bad_halluc


def test_p0_7_draft_ic_sections_restricted_docs_never_calls_cloud_provider() -> None:
    """P0-7: draft_ic_sections(..., documents=restricted_docs) NEVER invokes a cloud provider on any of the 10 sections."""

    class _SpyCloudProvider:
        provider_name = "openai"
        is_local_airgapped = False

        def __init__(self) -> None:
            self.calls: list[tuple[str, ConfidentialityTier]] = []

        def complete_json(
            self,
            system_prompt: str,
            user_prompt: str,
            confidentiality: ConfidentialityTier = "PUBLIC",
            images_png: list[bytes] | None = None,
        ) -> dict[str, Any]:
            raise AssertionError("complete_json must not be called")

        def draft_narrative(
            self,
            section_name: str,
            verified_facts_payload: dict[str, Any],
            confidentiality: ConfidentialityTier = "PUBLIC",
        ) -> str:
            self.calls.append((section_name, confidentiality))
            return f"Cloud draft for {section_name}."

    deal = DealSummary(
        deal_id="deal_conf_test",
        issuer_name="Confidential Defense IPO Ltd",
        symbol="CONFDEF",
        segment="MAINBOARD",
        offer_structure="OFS_ONLY",
    )
    restricted_doc = DocumentRecord(
        doc_id="doc_restr_1",
        deal_id=deal.deal_id,
        file_name="AU_Bank_Internal_Restricted_Pack.pdf",
        doc_type="CME_EXPOSURE",
        source_tier=4,
        confidentiality="RESTRICTED",
        sha256="f" * 64,
        page_count=5,
    )
    restricted_field = ExtractedFieldRecord(
        deal_id=deal.deal_id,
        revision_id=1,
        field_key="offer_price_upper",
        field_name="Offer Price Upper",
        category="issue",
        raw_value="700",
        value="700",
        unit="INR",
        source_tier=4,
        citation=SourceCitation(
            doc_id=restricted_doc.doc_id,
            file_name=restricted_doc.file_name,
            page_number=1,
            section="Internal Memo",
            excerpt="Offer price Rs 700",
        ),
    )

    spy_all_restricted = _SpyCloudProvider()
    sections = draft_ic_sections(
        deal=deal,
        fields=[restricted_field],
        metrics=[],
        compliance_tests=[],
        exceptions=[],
        anchor_rows=[],
        peer_rows=[],
        llm_provider=spy_all_restricted,
        documents=[restricted_doc],
    )
    assert len(sections) == 10
    assert spy_all_restricted.calls == [], (
        f"Cloud provider must NEVER be called on restricted docs, got: {spy_all_restricted.calls}"
    )

    # Mixed documents: PUBLIC RHP + RESTRICTED internal doc -> section citing restricted field is blocked,
    # while a purely PUBLIC section (company_profile) may route to cloud.
    public_doc = DocumentRecord(
        doc_id="doc_pub_1",
        deal_id=deal.deal_id,
        file_name="Public_RHP.pdf",
        doc_type="RHP",
        source_tier=1,
        confidentiality="PUBLIC",
        sha256="a" * 64,
        page_count=100,
    )
    public_profile_field = ExtractedFieldRecord(
        deal_id=deal.deal_id,
        revision_id=1,
        field_key="business_overview",
        field_name="Business Overview",
        category="issuer",
        raw_value="Precision electro-optics manufacturer serving defence clients.",
        value="Precision electro-optics manufacturer serving defence clients.",
        unit="TEXT",
        source_tier=1,
        citation=SourceCitation(
            doc_id=public_doc.doc_id,
            file_name=public_doc.file_name,
            page_number=12,
            section="Our Business",
            excerpt="Precision electro-optics manufacturer",
        ),
    )
    spy_mixed = _SpyCloudProvider()
    draft_ic_sections(
        deal=deal,
        fields=[restricted_field, public_profile_field],
        metrics=[],
        compliance_tests=[],
        exceptions=[],
        anchor_rows=[],
        peer_rows=[],
        llm_provider=spy_mixed,
        documents=[public_doc, restricted_doc],
    )
    called_section_names = {name for name, _ in spy_mixed.calls}
    assert "Executive Summary & Deal Snapshot" not in called_section_names
    assert "AU Bank Investment Policy & Exposure Compliance" not in called_section_names
    assert "Liquidity, Lock-In & Post-Allotment Stop-Loss Governance" not in called_section_names
    assert "Issuer Profile, Promoters & Business Overview" in called_section_names


def test_p1_2_draft_ic_sections_word_boundary_truncation() -> None:
    """P1-2: Long TEXT highlights truncate cleanly at a word boundary with '...' instead of mid-word."""
    deal = DealSummary(issuer_name="WordWrap Optics Ltd", symbol="WWO", segment="MAINBOARD")
    long_overview = (
        "WordWrap Optics designs, engineers, and manufactures advanced thermal night-vision cameras, "
        "ruggedized surveillance payloads, and precision electroopticalsystemsdeployment modules for global OEMs."
    )
    assert len(long_overview) > 160
    fld = ExtractedFieldRecord(
        deal_id=deal.deal_id,
        revision_id=1,
        field_key="business_overview",
        field_name="Business Overview",
        category="issuer",
        raw_value=long_overview,
        value=long_overview,
        unit="TEXT",
        source_tier=1,
        citation=SourceCitation(
            doc_id="doc_1",
            file_name="RHP.pdf",
            page_number=1,
            section="Our Business",
            excerpt="Overview",
        ),
    )
    sections = draft_ic_sections(
        deal=deal,
        fields=[fld],
        metrics=[],
        compliance_tests=[],
        exceptions=[],
        anchor_rows=[],
        peer_rows=[],
    )
    profile = next(s for s in sections if s.section_key == "company_profile")
    assert "precision..." in profile.narrative
    assert "electroopticalsystems" not in profile.narrative
    assert profile.prose_numeric_verified is True


def test_p1_4_provider_config_lazy_env_and_bedrock_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    """P1-4: ProviderConfig reads env lazily at instantiation, and aws_bedrock raises NotImplementedError."""
    monkeypatch.setenv("AURIC_LLM_PROVIDER", "offline_mock")
    monkeypatch.setenv("AURIC_LOCAL_LLM_URL", "http://127.0.0.1:9999/v1")
    monkeypatch.setenv("AURIC_OPENAI_MODEL", "gpt-4.1-mini")

    cfg = ProviderConfig()
    assert cfg.mode == "offline_mock"
    assert cfg.local_base_url == "http://127.0.0.1:9999/v1"
    assert cfg.openai_model == "gpt-4.1-mini"

    with pytest.raises(NotImplementedError, match="AWS Bedrock adapter requires VPC boto3 integration"):
        build_llm_provider(ProviderConfig(mode="aws_bedrock"))
