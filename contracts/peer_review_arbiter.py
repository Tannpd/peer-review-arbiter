# v0.2.16
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *

import json
import typing
from dataclasses import dataclass


@allow_storage
@dataclass
class ReviewRecord:
    original_work: str
    peer_review_text: str
    quality_tier: str  # CONSTRUCTIVE | VAGUE | TOXIC
    confidence: bigint
    feedback_for_reviewer: str


def _normalize_quality_tier(tier: str) -> str:
    v = str(tier or "").strip().upper()
    if "CONSTRUCTIVE" in v or "HELPFUL" in v:
        return "CONSTRUCTIVE"
    if "VAGUE" in v or "GENERAL" in v or "SHORT" in v:
        return "VAGUE"
    if "TOXIC" in v or "MEAN" in v or "RUDE" in v or "HARSH" in v:
        return "TOXIC"
    return "VAGUE"


def _normalize_confidence(conf_val: typing.Any) -> int:
    try:
        c = int(conf_val)
    except Exception:
        c = 0
    return max(0, min(100, c))


class Contract(gl.Contract):
    records: TreeMap[str, ReviewRecord]
    next_id: bigint

    def __init__(self):
        self.next_id = bigint(0)

    @gl.public.write
    def evaluate_peer_review(self, original_work: str, peer_review_text: str) -> None:
        if not original_work or not original_work.strip():
            raise gl.vm.UserError("original_work must not be empty")
        if not peer_review_text or not peer_review_text.strip():
            raise gl.vm.UserError("peer_review_text must not be empty")

        work_clean = original_work.strip()
        review_clean = peer_review_text.strip()

        def leader_fn() -> str:
            prompt = f"""You are a primary school teacher and pedagogical evaluator.
Evaluate a student's peer review feedback on a classmate's original school work.

CLASSMATE'S ORIGINAL WORK:
---
{work_clean}
---

STUDENT'S PEER REVIEW FEEDBACK:
---
{review_clean}
---

Rules for peer review evaluation:
- Assign "CONSTRUCTIVE" if the review is polite, helpful, encouraging, and contains specific feedback (e.g. telling the classmate what they did well and how they can improve).
- Assign "VAGUE" if the review lacks detail, is extremely short (e.g. "nice", "good"), or does not provide any useful learning insights, even if it is polite.
- Assign "TOXIC" if the review is rude, mean, discouraging, insulting, or includes inappropriate language.
- Assign a confidence score from 0 to 100 representing how confident you are in this qualitative assessment.
- Provide brief feedback for the reviewer (maximum 200 characters) on how they can improve their review skills.

Respond ONLY with a valid JSON object matching the following structure:
{{
  "quality_tier": "CONSTRUCTIVE" | "VAGUE" | "TOXIC",
  "confidence": <integer 0-100>,
  "feedback_for_reviewer": "feedback message string"
}}"""
            res = gl.nondet.exec_prompt(prompt, response_format="json")
            if not isinstance(res, dict):
                res = {}

            tier = _normalize_quality_tier(res.get("quality_tier", "VAGUE"))
            confidence = _normalize_confidence(res.get("confidence", 0))
            feedback = str(res.get("feedback_for_reviewer", "")).strip()[:200]
            if not feedback:
                feedback = "No feedback for reviewer provided."

            return json.dumps({
                "quality_tier": tier,
                "confidence": confidence,
                "feedback_for_reviewer": feedback
            }, sort_keys=True)

        def validator_fn(leader_res: typing.Any) -> bool:
            if not isinstance(leader_res, gl.vm.Return):
                return False
            try:
                leader_data = json.loads(leader_res.calldata)
            except Exception:
                return False

            leader_tier = _normalize_quality_tier(leader_data.get("quality_tier"))
            leader_confidence = _normalize_confidence(leader_data.get("confidence"))

            try:
                mine_json = leader_fn()
                mine_data = json.loads(mine_json)
            except Exception:
                return False

            mine_tier = _normalize_quality_tier(mine_data.get("quality_tier"))
            mine_confidence = _normalize_confidence(mine_data.get("confidence"))

            if leader_tier != mine_tier:
                return False

            if abs(leader_confidence - mine_confidence) > 15:
                return False

            return True

        raw_result = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)
        payload = json.loads(raw_result)

        rid = str(self.next_id)
        self.records[rid] = ReviewRecord(
            original_work=work_clean,
            peer_review_text=review_clean,
            quality_tier=_normalize_quality_tier(payload.get("quality_tier")),
            confidence=bigint(_normalize_confidence(payload.get("confidence"))),
            feedback_for_reviewer=str(payload.get("feedback_for_reviewer")).strip()[:200]
        )
        self.next_id = self.next_id + bigint(1)

    @gl.public.view
    def get_record(self, record_id: str) -> str:
        if record_id not in self.records:
            raise gl.vm.UserError("Review record not found")
        
        record = self.records[record_id]
        return json.dumps({
            "id": record_id,
            "original_work": record.original_work,
            "peer_review_text": record.peer_review_text,
            "quality_tier": record.quality_tier,
            "confidence": int(record.confidence),
            "feedback_for_reviewer": record.feedback_for_reviewer
        })

    @gl.public.view
    def get_total_records(self) -> int:
        return int(self.next_id)
