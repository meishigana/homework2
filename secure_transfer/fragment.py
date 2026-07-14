import base64
import hashlib
import json
import time
import uuid


def split_payload(data, transfer_id=None, shard_count=2):
    if shard_count < 2:
        raise ValueError("shard_count must be at least 2")
    transfer_id = transfer_id or uuid.uuid4().hex
    whole_hash = hashlib.sha256(data).hexdigest()
    shards = []
    step = (len(data) + shard_count - 1) // shard_count
    for index in range(shard_count):
        part = data[index * step : (index + 1) * step]
        document = {
            "version": 1,
            "transfer_id": transfer_id,
            "index": index,
            "total": shard_count,
            "created_at": int(time.time()),
            "whole_sha256": whole_hash,
            "part_sha256": hashlib.sha256(part).hexdigest(),
            "payload_b64": base64.b64encode(part).decode("ascii"),
        }
        shards.append(json.dumps(document, separators=(",", ":")).encode("utf-8"))
    return transfer_id, shards


def restore_payload(shards):
    decoded = [json.loads(item.decode("utf-8")) for item in shards]
    if not decoded:
        raise ValueError("no shards were provided")
    transfer_ids = {item["transfer_id"] for item in decoded}
    totals = {item["total"] for item in decoded}
    hashes = {item["whole_sha256"] for item in decoded}
    if len(transfer_ids) != 1 or len(totals) != 1 or len(hashes) != 1:
        raise ValueError("shards do not belong to the same transfer")
    total = totals.pop()
    if len(decoded) != total:
        raise ValueError(f"expected {total} shards, got {len(decoded)}")
    if sorted(item["index"] for item in decoded) != list(range(total)):
        raise ValueError("shard indexes are incomplete or duplicated")

    parts = []
    for item in sorted(decoded, key=lambda x: x["index"]):
        part = base64.b64decode(item["payload_b64"])
        if hashlib.sha256(part).hexdigest() != item["part_sha256"]:
            raise ValueError(f"shard {item['index']} hash check failed")
        parts.append(part)
    data = b"".join(parts)
    expected_hash = hashes.pop()
    if hashlib.sha256(data).hexdigest() != expected_hash:
        raise ValueError("restored payload hash check failed")
    return data
