"""Deterministic Python weighted scoring & match tier mapping (never trusts LLM math)."""

from __future__ import annotations

from typing import Any

from app.models import MatchTier, Rubric
from app.services.ai_provider import CVScoringAIOutput


def compute_weighted_score(rubric: Rubric, ai_output: CVScoringAIOutput) -> dict[str, Any]:
    """Compute 0-100 weighted score deterministically from rubric weights and AI criterion evaluations."""
    by_id = {item.criterion_id: item for item in ai_output.criteria_scores}

    total_weight = 0.0
    earned_weight = 0.0
    normalized_criteria: list[dict[str, Any]] = []

    for mh in rubric.must_haves_json or []:
        cid = str(mh.get("id", ""))
        weight = float(mh.get("weight", 0) or 0)
        total_weight += weight
        ev = by_id.get(cid)
        status = (ev.status or "not_found").lower() if ev else "not_found"
        if status == "met":
            factor = 1.0
        elif status == "partial":
            factor = 0.5
        else:
            status = "not_found"
            factor = 0.0
        earned_weight += weight * factor
        quote = (ev.evidence_quote.strip() if ev and ev.evidence_quote else "") or "Tidak ditemukan di CV"
        normalized_criteria.append(
            {
                "criterion_id": cid,
                "label": mh.get("label", cid),
                "category": "must_have",
                "weight": weight,
                "status": status,
                "score": None,
                "evidence_quote": quote,
                "reasoning_id": ev.reasoning_id if ev else "Tidak ditemukan di CV.",
            }
        )

    for nh in rubric.nice_to_haves_json or []:
        cid = str(nh.get("id", ""))
        weight = float(nh.get("weight", 0) or 0)
        total_weight += weight
        ev = by_id.get(cid)
        raw_score = ev.score if (ev and ev.score is not None) else 1
        clamped_score = max(1, min(5, int(raw_score)))
        earned_weight += weight * (clamped_score / 5.0)
        quote = (ev.evidence_quote.strip() if ev and ev.evidence_quote else "") or "Tidak ditemukan di CV"
        normalized_criteria.append(
            {
                "criterion_id": cid,
                "label": nh.get("label", cid),
                "category": "nice_to_have",
                "weight": weight,
                "status": None,
                "score": clamped_score,
                "evidence_quote": quote,
                "reasoning_id": ev.reasoning_id if ev else "Belum ada bukti di CV.",
            }
        )

    weighted_score = round((earned_weight / total_weight) * 100.0, 2) if total_weight > 0 else 0.0

    if weighted_score >= 75.0:
        tier = MatchTier.STRONG_MATCH
    elif weighted_score >= 50.0:
        tier = MatchTier.POTENTIAL
    else:
        tier = MatchTier.NEEDS_REVIEW

    return {
        "weighted_score": weighted_score,
        "match_tier": tier,
        "criteria_scores_json": normalized_criteria,
    }
