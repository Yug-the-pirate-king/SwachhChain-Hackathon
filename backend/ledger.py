"""Small, auditable SHA-256 hash-chain helpers."""

import hashlib
import json

GENESIS_HASH = "0" * 64


def block_hash(event_type: str, report_id: str, timestamp: str, payload: str, previous_hash: str) -> str:
    material = {
        "event_type": event_type,
        "report_id": report_id,
        "timestamp": timestamp,
        "payload": json.loads(payload),
        "previous_hash": previous_hash,
    }
    canonical = json.dumps(material, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_blocks(blocks: list[dict]) -> bool:
    previous = GENESIS_HASH
    for block in blocks:
        if block["previous_hash"] != previous:
            return False
        expected = block_hash(
            block["event_type"],
            block["report_id"],
            block["timestamp"],
            block["payload"],
            previous,
        )
        if block["hash"] != expected:
            return False
        previous = block["hash"]
    return True
