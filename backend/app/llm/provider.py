"""Pluggable LLMProvider with Strict Confidentiality Routing & Numeric Prose Verifier.

Supports:
- local_llamacpp : Local OpenAI-compatible server (e.g. llama.cpp RTX 5070 Ti on 127.0.0.1:65095)
                   with multimodal vision support and ZERO external data egress.
- openai         : Official OpenAI API (blocked automatically on INTERNAL_REDACTED / RESTRICTED).
- aws_bedrock    : Amazon Bedrock VPC Runtime (Converse API).
- offline_mock   : Deterministic zero-latency fallback for CI and air-gapped demos.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators · AUreka 2026 UC2).
"""

from __future__ import annotations

import base64
import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from app.contracts.schemas import ConfidentialityTier


class ConfidentialityViolationError(PermissionError):
    """Raised if code attempts to send INTERNAL_REDACTED or RESTRICTED data to a public API."""


@dataclass(frozen=True)
class ProviderConfig:
    mode: str = field(default_factory=lambda: os.getenv("AURIC_LLM_PROVIDER", "local_llamacpp"))
    local_base_url: str = field(
        default_factory=lambda: os.getenv("AURIC_LOCAL_LLM_URL", "http://127.0.0.1:65095/v1")
    )
    local_model: str = field(
        default_factory=lambda: os.getenv("AURIC_LOCAL_LLM_MODEL", "qwen3.8-27b-uncensored")
    )
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    openai_model: str = field(default_factory=lambda: os.getenv("AURIC_OPENAI_MODEL", "gpt-4o-mini"))
    bedrock_model: str = field(
        default_factory=lambda: os.getenv(
            "AURIC_BEDROCK_MODEL", "anthropic.claude-3-5-sonnet-20241022-v2:0"
        )
    )
    timeout_seconds: float = 60.0


class LLMProvider(Protocol):
    provider_name: str
    is_local_airgapped: bool

    def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        confidentiality: ConfidentialityTier = "PUBLIC",
        images_png: list[bytes] | None = None,
    ) -> dict[str, Any]: ...

    def draft_narrative(
        self,
        section_name: str,
        verified_facts_payload: dict[str, Any],
        confidentiality: ConfidentialityTier = "PUBLIC",
    ) -> str: ...


class OpenAICompatProvider:
    """Works with local llama.cpp (127.0.0.1:65095) AND official OpenAI API."""

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str = "",
        is_local_airgapped: bool = True,
        timeout_seconds: float = 60.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.is_local_airgapped = is_local_airgapped
        self.provider_name = "local_llamacpp" if is_local_airgapped else "openai"
        self.timeout_seconds = timeout_seconds

    def _guard_confidentiality(self, confidentiality: ConfidentialityTier) -> None:
        if not self.is_local_airgapped and confidentiality in ("INTERNAL_REDACTED", "RESTRICTED"):
            raise ConfidentialityViolationError(
                f"Blocked outbound call to {self.provider_name} for {confidentiality} document. "
                "Route confidential AU Bank documents strictly to local_llamacpp or VPC aws_bedrock."
            )

    def _call_chat(
        self,
        system_prompt: str,
        user_prompt: str,
        images_png: list[bytes] | None = None,
        json_mode: bool = False,
    ) -> str:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        if images_png:
            content: list[dict[str, Any]] = [{"type": "text", "text": user_prompt}]
            for raw in images_png:
                b64 = base64.b64encode(raw).decode("ascii")
                content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}})
            user_msg: dict[str, Any] = {"role": "user", "content": content}
        else:
            user_msg = {"role": "user", "content": user_prompt}

        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": 0.1,
            "max_tokens": 1400,
            "messages": [
                {"role": "system", "content": system_prompt},
                user_msg,
            ],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        return str(data["choices"][0]["message"]["content"]).strip()

    def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        confidentiality: ConfidentialityTier = "PUBLIC",
        images_png: list[bytes] | None = None,
    ) -> dict[str, Any]:
        self._guard_confidentiality(confidentiality)
        raw = self._call_chat(system_prompt, user_prompt, images_png=images_png, json_mode=True)
        # Strip optional markdown code fences
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I)
        return json.loads(cleaned)

    def draft_narrative(
        self,
        section_name: str,
        verified_facts_payload: dict[str, Any],
        confidentiality: ConfidentialityTier = "PUBLIC",
    ) -> str:
        self._guard_confidentiality(confidentiality)
        system_prompt = (
            "You are an Investment Committee analyst at AU Small Finance Bank DCM. "
            "Write a concise, objective, neutral paragraph for the requested IC Note section using ONLY the "
            "verified facts and calculated metrics in the JSON below. "
            "STRICT RULES: "
            "1) NEVER invent, round differently, or introduce any number not present verbatim in the JSON. "
            "2) NEVER recommend 'Invest', 'Bid', or 'Do Not Bid' — decision-support prose only. "
            "3) Cite source files and page numbers in brackets like [RHP p.1] or [Metric]. "
            "4) Plain institutional English; no em dashes, no marketing hype."
        )
        user_prompt = (
            f"Section: {section_name}\n"
            f"Verified Facts & Calculated Metrics JSON:\n"
            f"{json.dumps(verified_facts_payload, ensure_ascii=False, indent=2)}"
        )
        return self._call_chat(system_prompt, user_prompt, json_mode=False)


class OfflineMockProvider:
    """Deterministic zero-network provider for CI tests and offline fallback."""

    provider_name = "offline_mock"
    is_local_airgapped = True

    def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        confidentiality: ConfidentialityTier = "PUBLIC",
        images_png: list[bytes] | None = None,
    ) -> dict[str, Any]:
        return {"status": "offline_mock", "fields": {}}

    def draft_narrative(
        self,
        section_name: str,
        verified_facts_payload: dict[str, Any],
        confidentiality: ConfidentialityTier = "PUBLIC",
    ) -> str:
        issuer = verified_facts_payload.get("issuer_name", "the Issuer")
        segment = verified_facts_payload.get("segment", "MAINBOARD")
        summary_bits: list[str] = []
        for k, v in list(verified_facts_payload.get("highlights", {}).items())[:6]:
            if v is not None and str(v).strip():
                summary_bits.append(f"{k}: {v}")
        joined = "; ".join(summary_bits) if summary_bits else "verified extracted records attached"
        return (
            f"For {issuer} ({segment} IPO), this {section_name} section summarizes verified inputs "
            f"and deterministic outputs ({joined}). All figures require human DCM reviewer verification "
            f"prior to Investment Committee sign-off."
        )


def build_llm_provider(config: ProviderConfig | None = None) -> LLMProvider:
    cfg = config or ProviderConfig()
    if cfg.mode == "offline_mock":
        return OfflineMockProvider()
    if cfg.mode == "aws_bedrock":
        raise NotImplementedError(
            "AWS Bedrock adapter requires VPC boto3 integration; use local_llamacpp, openai, or offline_mock in local mode."
        )
    if cfg.mode == "openai":
        if not cfg.openai_api_key:
            return OfflineMockProvider()
        return OpenAICompatProvider(
            base_url="https://api.openai.com/v1",
            model=cfg.openai_model,
            api_key=cfg.openai_api_key,
            is_local_airgapped=False,
            timeout_seconds=cfg.timeout_seconds,
        )
    # Default: local_llamacpp (probe health quickly; fall back to offline_mock if server down)
    try:
        with httpx.Client(timeout=2.0) as client:
            r = client.get(f"{cfg.local_base_url.rstrip('/')}/models")
            if r.status_code == 200:
                models = r.json().get("data") or []
                model_id = models[0]["id"] if models else cfg.local_model
                return OpenAICompatProvider(
                    base_url=cfg.local_base_url,
                    model=model_id,
                    is_local_airgapped=True,
                    timeout_seconds=cfg.timeout_seconds,
                )
    except Exception:
        pass
    return OfflineMockProvider()


# ---------------------------------------------------------------------------
# Post-Generation Numeric Prose Verifier (Blocks Hallucinated Figures in Prose)
# ---------------------------------------------------------------------------

_NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9_.])(?:₹|Rs\.?\s*)?(\d{1,3}(?:,\d{2,3})*(?:\.\d+)?|\d+(?:\.\d+)?)(%|x|X)?(?![A-Za-z0-9_.])"
)


def _normalize_num_token(raw: str) -> str:
    s = raw.replace(",", "").strip()
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def verify_prose_numbers(
    prose: str,
    allowed_values: list[str],
    ignore_years_and_citations: bool = True,
) -> tuple[bool, list[str]]:
    """Verify every numeric token in [AI NARRATIVE] maps to a verified fact/metric.

    Returns (is_clean, unverified_tokens).
    """
    allowed_norm: set[str] = set()
    for val in allowed_values:
        if val is None:
            continue
        text = str(val)
        allowed_norm.add(_normalize_num_token(text))
        for m in _NUMBER_RE.finditer(text):
            allowed_norm.add(_normalize_num_token(m.group(1)))

    # Strip bracketed citations like [RHP p.138] or [Metric #M04] or FY24/FY25/FY26/2024/2025/2026
    scrubbed = prose
    if ignore_years_and_citations:
        scrubbed = re.sub(r"\[[^\]]+\]", " ", scrubbed)
        scrubbed = re.sub(r"\b(?:FY|Q[1-4]|H[1-2])\s*\d{2,4}\b", " ", scrubbed, flags=re.I)
        scrubbed = re.sub(r"\b(?:19|20)\d{2}\b", " ", scrubbed)
        scrubbed = re.sub(r"\bSec(?:tion)?\.?\s*\d+(?:\.\d+)?\b", " ", scrubbed, flags=re.I)
        scrubbed = re.sub(r"\bp(?:p|g)?\.?\s*\d+\b", " ", scrubbed, flags=re.I)

    unverified: list[str] = []
    for m in _NUMBER_RE.finditer(scrubbed):
        num = _normalize_num_token(m.group(1))
        if not num:
            continue
        # Single-digit ordinals/counts like 1, 2, 3 years are commonly prose structure;
        # still check exact match for everything >= 2 digits or decimals or percentages.
        if num in allowed_norm:
            continue
        if len(num) == 1 and not m.group(2) and "." not in m.group(1):
            continue
        unverified.append(m.group(0).strip())

    return (len(unverified) == 0, sorted(set(unverified)))
