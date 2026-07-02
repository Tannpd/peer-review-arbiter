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


class Contract(gl.Contract):
    records: TreeMap[str, ReviewRecord]
    next_id: bigint

    def __init__(self):
        self.next_id = bigint(0)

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
