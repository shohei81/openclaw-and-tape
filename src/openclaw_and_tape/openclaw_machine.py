"""OpenClaw-as-Machine substrate.

Here OpenClaw is not just an orchestrator. It is the machine/interpreter that
reads a tape artifact and emits the next-generation tape.
"""

from __future__ import annotations

import difflib
import csv
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, ValidationError

Runner = Callable[[list[str], str, int], str]


class MachineHint(BaseModel):
    model_config = ConfigDict(extra="allow")

    role: str = "replicator-editor"
    temperature: str = "low"
    allowed_actions: list[str] = Field(default_factory=lambda: ["copy", "repair", "mutate"])


class TapePayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    goal: str
    replication_rule: str
    phenotype: str


class MutationPolicy(BaseModel):
    model_config = ConfigDict(extra="allow")

    passive_error_rate: float = 0.0
    active_edit_budget: str = "small"


class OpenClawTape(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    schema_id: str = Field(default="openclaw-tape/v1", alias="schema")
    id: str
    generation: int = 0
    lineage: list[str] = Field(default_factory=list)
    machine_hint: MachineHint = Field(default_factory=MachineHint)
    payload: TapePayload
    mutation_policy: MutationPolicy = Field(default_factory=MutationPolicy)
    observations: list[Any] = Field(default_factory=list)

    def canonical_json(self) -> str:
        return json.dumps(self.model_dump(mode="json", by_alias=True), ensure_ascii=False, sort_keys=True, indent=2)


@dataclass(frozen=True)
class OpenClawStepResult:
    input_tape: OpenClawTape
    perturbed_tape_json: str
    output_tape: OpenClawTape
    raw_response: str
    active_error_ratio: float
    valid: bool


@dataclass(frozen=True)
class OpenClawLineageResult:
    initial_tape: OpenClawTape
    steps: list[OpenClawStepResult]


@dataclass(frozen=True)
class OpenClawPairResult:
    input_a: OpenClawTape
    input_b: OpenClawTape
    perturbed_a_json: str
    perturbed_b_json: str
    output_a: OpenClawTape
    output_b: OpenClawTape
    raw_response: str
    active_error_a: float
    active_error_b: float
    valid: bool


def default_runner(cmd: list[str], prompt: str, timeout: int) -> str:
    completed = subprocess.run(
        cmd,
        input=prompt,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            "OpenClaw command failed\n"
            f"cmd={cmd}\n"
            f"returncode={completed.returncode}\n"
            f"stdout={completed.stdout}\n"
            f"stderr={completed.stderr}"
        )
    return completed.stdout.strip()


def inject_passive_error(text: str, *, rate: float, seed: int | None = None) -> str:
    """Inject simple character-level passive errors into a tape serialization."""
    if rate <= 0:
        return text
    rng = np.random.default_rng(seed)
    chars = list(text)
    alphabet = list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_- ")
    for i, char in enumerate(chars):
        if char in "{}[],:\"\n":
            # Keep JSON likely parseable; perturb semantic content more than syntax.
            continue
        if rng.random() < rate:
            chars[i] = str(rng.choice(alphabet))
    return "".join(chars)


def build_machine_prompt(tape_json: str) -> str:
    return f"""You are OpenClaw acting as the MACHINE in a machine-and-tape self-replication experiment.

Read the TAPE below. Produce exactly one next-generation tape.

Rules:
1. Output JSON only. No Markdown, no commentary.
2. Preserve schema: "openclaw-tape/v1".
3. Increment generation by exactly 1.
4. Append the input tape id to lineage.
5. Assign a new id derived from the input id and new generation.
6. Preserve the core replication_rule meaning.
7. Introduce at most one small non-critical heritable variation, preferably in payload.phenotype or observations.
8. The output must itself be a valid tape that can be fed back to this same machine.

TAPE:
{tape_json}
"""


def build_pair_machine_prompt(tape_a_json: str, tape_b_json: str) -> str:
    return f"""You are OpenClaw acting as the MACHINE in a two-tape machine-and-tape soup experiment.

Read TAPE_A and TAPE_B. Produce exactly two next-generation tapes, one descended primarily from TAPE_A and one descended primarily from TAPE_B.

Rules:
1. Output JSON only. No Markdown, no commentary.
2. Output shape must be: {{"tapes": [<next tape A>, <next tape B>]}}.
3. Preserve schema: "openclaw-tape/v1" for both tapes.
4. Increment each tape's generation by exactly 1 relative to its own input.
5. Append each input tape's id to its corresponding output lineage.
6. Preserve each tape's core replication_rule meaning.
7. Allow limited cross-influence: each output may add one compact observation about the other tape.
8. If one tape contains bounded-memory/compression instructions, let that instruction affect only its own output unless the other tape explicitly adopts it.
9. Both output tapes must be valid tapes that can be fed back to this same machine.

TAPE_A:
{tape_a_json}

TAPE_B:
{tape_b_json}
"""


def extract_json_object(raw: str) -> dict[str, Any]:
    stripped = raw.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        stripped = "\n".join(lines).strip()
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start < 0 or end < start:
            raise
        parsed = json.loads(stripped[start : end + 1])
    if not isinstance(parsed, dict):
        raise TypeError("OpenClaw machine response was not a JSON object")
    return parsed


def extract_pair_tapes(raw: str) -> tuple[dict[str, Any], dict[str, Any]]:
    parsed = extract_json_object(raw)
    tapes = parsed.get("tapes")
    if not isinstance(tapes, list) or len(tapes) != 2:
        raise TypeError("OpenClaw pair response must be a JSON object with exactly two entries under 'tapes'")
    if not all(isinstance(item, dict) for item in tapes):
        raise TypeError("OpenClaw pair response tapes must be JSON objects")
    return tapes[0], tapes[1]


def active_error_ratio(before: str, after: str) -> float:
    matcher = difflib.SequenceMatcher(a=before, b=after, autojunk=False)
    return 1.0 - matcher.ratio()


def replication_closure_ok(result: OpenClawStepResult) -> bool:
    """Check minimal syntactic/hereditary closure for one machine reaction."""
    return (
        result.valid
        and result.output_tape.schema_id == "openclaw-tape/v1"
        and result.output_tape.generation == result.input_tape.generation + 1
        and result.input_tape.id in result.output_tape.lineage
        and bool(result.output_tape.payload.replication_rule.strip())
    )


def lineage_step_summary(index: int, result: OpenClawStepResult) -> dict[str, Any]:
    input_json = result.input_tape.canonical_json()
    perturbed_ratio = active_error_ratio(input_json, result.perturbed_tape_json)
    input_rule = result.input_tape.payload.replication_rule
    output_rule = result.output_tape.payload.replication_rule
    rule_drift_ratio = active_error_ratio(input_rule, output_rule)
    input_phenotype = result.input_tape.payload.phenotype
    output_phenotype = result.output_tape.payload.phenotype
    phenotype_drift_ratio = active_error_ratio(input_phenotype, output_phenotype)
    return {
        "step_index": index,
        "valid": result.valid,
        "closure_ok": replication_closure_ok(result),
        "input_id": result.input_tape.id,
        "output_id": result.output_tape.id,
        "input_generation": result.input_tape.generation,
        "output_generation": result.output_tape.generation,
        "lineage_length": len(result.output_tape.lineage),
        "active_error_ratio": result.active_error_ratio,
        "passive_perturbation_ratio": perturbed_ratio,
        "rule_drift_ratio": rule_drift_ratio,
        "phenotype_drift_ratio": phenotype_drift_ratio,
        "input_json_chars": len(input_json),
        "output_json_chars": len(result.output_tape.canonical_json()),
        "raw_response_chars": len(result.raw_response),
    }


class OpenClawMachine:
    def __init__(
        self,
        *,
        openclaw_bin: str = "openclaw",
        agent: str = "main",
        session_key: str = "openclaw-machine",
        thinking: str = "low",
        timeout: int = 180,
        runner: Runner = default_runner,
    ) -> None:
        self.openclaw_bin = openclaw_bin
        self.agent = agent
        self.session_key = session_key
        self.thinking = thinking
        self.timeout = timeout
        self.runner = runner

    def step(
        self,
        tape: OpenClawTape,
        *,
        passive_error_rate: float | None = None,
        seed: int | None = None,
    ) -> OpenClawStepResult:
        input_json = tape.canonical_json()
        rate = tape.mutation_policy.passive_error_rate if passive_error_rate is None else passive_error_rate
        perturbed = inject_passive_error(input_json, rate=rate, seed=seed)
        prompt = build_machine_prompt(perturbed)
        cmd = [
            self.openclaw_bin,
            "agent",
            "--agent",
            self.agent,
            "--session-key",
            self.session_key,
            "--message",
            prompt,
            "--thinking",
            self.thinking,
            "--timeout",
            str(self.timeout),
        ]
        raw = self.runner(cmd, "", self.timeout + 10)
        parsed = extract_json_object(raw)
        try:
            output = OpenClawTape.model_validate(parsed)
            valid = True
        except ValidationError as exc:
            raise ValueError(f"OpenClaw response did not validate as OpenClawTape: {exc}\nraw={raw}") from exc
        return OpenClawStepResult(
            input_tape=tape,
            perturbed_tape_json=perturbed,
            output_tape=output,
            raw_response=raw,
            active_error_ratio=active_error_ratio(input_json, output.canonical_json()),
            valid=valid,
        )

    def lineage(
        self,
        tape: OpenClawTape,
        *,
        generations: int,
        passive_error_rate: float | None = None,
        seed: int | None = None,
    ) -> OpenClawLineageResult:
        steps: list[OpenClawStepResult] = []
        current = tape
        for index in range(generations):
            step_seed = None if seed is None else seed + index
            result = self.step(current, passive_error_rate=passive_error_rate, seed=step_seed)
            steps.append(result)
            current = result.output_tape
        return OpenClawLineageResult(initial_tape=tape, steps=steps)

    def pair_step(
        self,
        tape_a: OpenClawTape,
        tape_b: OpenClawTape,
        *,
        passive_error_rate: float | None = None,
        seed: int | None = None,
    ) -> OpenClawPairResult:
        input_a_json = tape_a.canonical_json()
        input_b_json = tape_b.canonical_json()
        rate_a = tape_a.mutation_policy.passive_error_rate if passive_error_rate is None else passive_error_rate
        rate_b = tape_b.mutation_policy.passive_error_rate if passive_error_rate is None else passive_error_rate
        perturbed_a = inject_passive_error(input_a_json, rate=rate_a, seed=seed)
        perturbed_b = inject_passive_error(input_b_json, rate=rate_b, seed=None if seed is None else seed + 1)
        prompt = build_pair_machine_prompt(perturbed_a, perturbed_b)
        cmd = [
            self.openclaw_bin,
            "agent",
            "--agent",
            self.agent,
            "--session-key",
            self.session_key,
            "--message",
            prompt,
            "--thinking",
            self.thinking,
            "--timeout",
            str(self.timeout),
        ]
        raw = self.runner(cmd, "", self.timeout + 10)
        parsed_a, parsed_b = extract_pair_tapes(raw)
        try:
            output_a = OpenClawTape.model_validate(parsed_a)
            output_b = OpenClawTape.model_validate(parsed_b)
            valid = True
        except ValidationError as exc:
            raise ValueError(f"OpenClaw pair response did not validate as OpenClawTape: {exc}\nraw={raw}") from exc
        return OpenClawPairResult(
            input_a=tape_a,
            input_b=tape_b,
            perturbed_a_json=perturbed_a,
            perturbed_b_json=perturbed_b,
            output_a=output_a,
            output_b=output_b,
            raw_response=raw,
            active_error_a=active_error_ratio(input_a_json, output_a.canonical_json()),
            active_error_b=active_error_ratio(input_b_json, output_b.canonical_json()),
            valid=valid,
        )


def load_tape(path: Path) -> OpenClawTape:
    return OpenClawTape.model_validate(json.loads(path.read_text(encoding="utf-8")))


def save_step_result(result: OpenClawStepResult, outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "input_tape.json").write_text(result.input_tape.canonical_json() + "\n", encoding="utf-8")
    (outdir / "perturbed_tape.json").write_text(result.perturbed_tape_json + "\n", encoding="utf-8")
    (outdir / "output_tape.json").write_text(result.output_tape.canonical_json() + "\n", encoding="utf-8")
    (outdir / "raw_response.txt").write_text(result.raw_response + "\n", encoding="utf-8")
    summary = {
        "valid": result.valid,
        "input_id": result.input_tape.id,
        "output_id": result.output_tape.id,
        "input_generation": result.input_tape.generation,
        "output_generation": result.output_tape.generation,
        "active_error_ratio": result.active_error_ratio,
        "lineage": result.output_tape.lineage,
    }
    (outdir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def save_lineage_result(result: OpenClawLineageResult, outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "initial_tape.json").write_text(result.initial_tape.canonical_json() + "\n", encoding="utf-8")
    metrics = []
    for index, step in enumerate(result.steps, start=1):
        step_dir = outdir / f"gen_{index:03d}"
        save_step_result(step, step_dir)
        metrics.append(lineage_step_summary(index, step))

    if metrics:
        with (outdir / "metrics.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(metrics[0]))
            writer.writeheader()
            writer.writerows(metrics)
    final_tape = result.steps[-1].output_tape if result.steps else result.initial_tape
    summary = {
        "initial_id": result.initial_tape.id,
        "final_id": final_tape.id,
        "generations_requested": len(result.steps),
        "generations_completed": len(result.steps),
        "all_valid": all(step.valid for step in result.steps),
        "all_closure_ok": all(replication_closure_ok(step) for step in result.steps),
        "final_generation": final_tape.generation,
        "final_lineage_length": len(final_tape.lineage),
        "mean_active_error_ratio": (
            sum(step.active_error_ratio for step in result.steps) / len(result.steps) if result.steps else 0.0
        ),
    }
    (outdir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (outdir / "final_tape.json").write_text(final_tape.canonical_json() + "\n", encoding="utf-8")


def pair_closure_ok(result: OpenClawPairResult) -> bool:
    return (
        result.valid
        and result.output_a.schema_id == "openclaw-tape/v1"
        and result.output_b.schema_id == "openclaw-tape/v1"
        and result.output_a.generation == result.input_a.generation + 1
        and result.output_b.generation == result.input_b.generation + 1
        and result.input_a.id in result.output_a.lineage
        and result.input_b.id in result.output_b.lineage
    )


def save_pair_result(result: OpenClawPairResult, outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "input_a.json").write_text(result.input_a.canonical_json() + "\n", encoding="utf-8")
    (outdir / "input_b.json").write_text(result.input_b.canonical_json() + "\n", encoding="utf-8")
    (outdir / "perturbed_a.json").write_text(result.perturbed_a_json + "\n", encoding="utf-8")
    (outdir / "perturbed_b.json").write_text(result.perturbed_b_json + "\n", encoding="utf-8")
    (outdir / "output_a.json").write_text(result.output_a.canonical_json() + "\n", encoding="utf-8")
    (outdir / "output_b.json").write_text(result.output_b.canonical_json() + "\n", encoding="utf-8")
    (outdir / "raw_response.txt").write_text(result.raw_response + "\n", encoding="utf-8")
    summary = {
        "valid": result.valid,
        "closure_ok": pair_closure_ok(result),
        "input_a_id": result.input_a.id,
        "input_b_id": result.input_b.id,
        "output_a_id": result.output_a.id,
        "output_b_id": result.output_b.id,
        "input_a_generation": result.input_a.generation,
        "input_b_generation": result.input_b.generation,
        "output_a_generation": result.output_a.generation,
        "output_b_generation": result.output_b.generation,
        "active_error_a": result.active_error_a,
        "active_error_b": result.active_error_b,
        "output_a_json_chars": len(result.output_a.canonical_json()),
        "output_b_json_chars": len(result.output_b.canonical_json()),
    }
    (outdir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
