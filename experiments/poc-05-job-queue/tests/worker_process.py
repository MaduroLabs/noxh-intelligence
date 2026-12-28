from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from uuid import UUID

from poc03_persistence.db import make_engine
from poc05_queue import Claim, CheckpointScope, ConsumerEnvelope, claim_one, consume, heartbeat
from poc05_queue.schema import protected_state
from sqlalchemy import text
from uuid import uuid4


def main() -> int:
    engine = make_engine(os.environ["DATABASE_URL"])
    owner = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else "claim"
    gate = os.environ.get("POC05_START_GATE")
    if gate:
        gate_path = Path(gate)
        while not gate_path.exists():
            time.sleep(0.005)
    if mode == "heartbeat":
        raw = json.loads(os.environ["POC05_CLAIM_JSON"])
        claim = Claim(
            job_id=UUID(raw["job_id"]),
            association_id=UUID(raw["association_id"]),
            execution_id=UUID(raw["execution_id"]),
            lease_id=UUID(raw["lease_id"]),
            logical_key=raw["logical_key"],
            attempt_no=raw["attempt_no"],
            owner_id=raw["owner_id"],
            resource_scope_key=raw["resource_scope_key"],
            fencing_token=raw["fencing_token"],
            input_hash=raw["input_hash"],
            processor_version=raw["processor_version"],
            normalizer_version=raw["normalizer_version"],
            provenance_json=raw["provenance_json"],
            checkpoint_scope=CheckpointScope(**raw["checkpoint_scope"]),
        )
        try:
            heartbeat(engine, claim)
            print(json.dumps({"heartbeat": "accepted"}), flush=True)
            return 0
        except Exception as exc:
            print(json.dumps({"heartbeat": "rejected", "error": type(exc).__name__}), flush=True)
            return 1
    claim = claim_one(engine, owner, lease_seconds=30)
    print(json.dumps(None if claim is None else {"owner": claim.owner_id, "job_id": str(claim.job_id), "token": claim.fencing_token}), flush=True)
    if claim is not None and mode == "crash_after_claim":
        os._exit(70)
    if claim is not None and mode == "crash_in_transaction":
        with engine.begin() as conn:
            conn.execute(
                protected_state.insert().values(
                    id=uuid4(),
                    resource_scope_key=claim.resource_scope_key,
                    value_json='{"uncommitted":true}',
                    fencing_token=claim.fencing_token,
                    execution_id=claim.execution_id,
                    owner_id=claim.owner_id,
                    mutation_count=1,
                    updated_at=conn.execute(text("SELECT now()")).scalar_one(),
                )
            )
            os._exit(70)
    if claim is not None and mode == "crash_in_consumer_transaction":
        consume(
            engine,
            claim,
            ConsumerEnvelope(
                logical_key=claim.logical_key,
                actual_immutable_input="immutable text",
                protected_value={"normalized": "crashed-before-receipt"},
                processor_version=claim.processor_version,
                normalizer_version=claim.normalizer_version,
                provenance=json.loads(claim.provenance_json),
            ),
            fault_hook=lambda point: os._exit(70) if point == "after_protected_mutation_before_receipt" else None,
        )
    engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
