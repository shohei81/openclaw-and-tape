from pathlib import Path
import json

from openclaw_and_tape.openclaw_machine import (
    OpenClawMachine,
    active_error_ratio,
    load_tape,
    pair_closure_ok,
    replication_closure_ok,
)


def test_openclaw_machine_step_with_fake_runner() -> None:
    tape = load_tape(Path("tapes/seed_replicator.json"))

    def fake_runner(cmd: list[str], prompt: str, timeout: int) -> str:
        assert "openclaw" in cmd[0]
        out = tape.model_dump(mode="json")
        out["id"] = "seed-replicator-g1"
        out["generation"] = 1
        out["lineage"] = ["seed-replicator"]
        out["payload"]["phenotype"] = "A copied tape with one small descriptive variation."
        return json.dumps(out)

    machine = OpenClawMachine(runner=fake_runner)
    result = machine.step(tape)
    assert result.valid
    assert result.output_tape.generation == 1
    assert result.output_tape.lineage == ["seed-replicator"]
    assert result.active_error_ratio > 0
    assert '"schema"' in result.output_tape.canonical_json()
    assert '"schema_id"' not in result.output_tape.canonical_json()


def test_active_error_ratio_bounds() -> None:
    assert active_error_ratio("abc", "abc") == 0.0
    assert 0.0 < active_error_ratio("abc", "xyz") <= 1.0


def test_openclaw_machine_lineage_with_fake_runner() -> None:
    calls = 0

    def fake_runner(cmd: list[str], prompt: str, timeout: int) -> str:
        nonlocal calls
        calls += 1
        out = load_tape(Path("tapes/seed_replicator.json")).model_dump(mode="json", by_alias=True)
        out["id"] = f"seed-replicator-g{calls}"
        out["generation"] = calls
        out["lineage"] = ["seed-replicator"] + [f"seed-replicator-g{i}" for i in range(1, calls)]
        out["payload"]["phenotype"] = f"Fake generation {calls}."
        return json.dumps(out)

    tape = load_tape(Path("tapes/seed_replicator.json"))
    lineage = OpenClawMachine(runner=fake_runner).lineage(tape, generations=3)
    assert len(lineage.steps) == 3
    assert all(replication_closure_ok(step) for step in lineage.steps)
    assert lineage.steps[-1].output_tape.generation == 3


def test_openclaw_pair_step_with_fake_runner() -> None:
    tape_a = load_tape(Path("tapes/seed_replicator.json"))
    tape_b = load_tape(Path("tapes/bounded_replicator.json"))

    def fake_runner(cmd: list[str], prompt: str, timeout: int) -> str:
        out_a = tape_a.model_dump(mode="json", by_alias=True)
        out_b = tape_b.model_dump(mode="json", by_alias=True)
        out_a["id"] = "seed-replicator-pair-g1"
        out_b["id"] = "bounded-replicator-pair-g1"
        out_a["generation"] = 1
        out_b["generation"] = 1
        out_a["lineage"] = ["seed-replicator"]
        out_b["lineage"] = ["bounded-replicator"]
        out_a["observations"] = ["paired with bounded-replicator"]
        out_b["observations"] = ["paired with seed-replicator"]
        return json.dumps({"tapes": [out_a, out_b]})

    result = OpenClawMachine(runner=fake_runner).pair_step(tape_a, tape_b)
    assert result.valid
    assert pair_closure_ok(result)
    assert result.output_a.id == "seed-replicator-pair-g1"
    assert result.output_b.id == "bounded-replicator-pair-g1"
