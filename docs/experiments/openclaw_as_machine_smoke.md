# OpenClaw-as-Machine smoke experiment

## Intent

OpenClaw is treated as the **machine** in the machine-and-tape analogy. The tape is a JSON artifact. OpenClaw reads the tape and emits a next-generation tape.

This differs from the earlier numeric baseline in `mt_model.py`, where machine and tape are both simulated bit strings. That baseline remains useful, but the main OpenClaw experiment is now:

```text
OpenClawMachine + OpenClawTape_g -> OpenClawTape_g+1 + trace
```

## Seed tape

```text
tapes/seed_replicator.json
```

## Commands run

```bash
uv run openclaw-and-tape openclaw-step \
  tapes/seed_replicator.json \
  --outdir runs/openclaw_machine_smoke_gen1 \
  --session-key openclaw-machine-smoke \
  --thinking low \
  --timeout 240

uv run openclaw-and-tape openclaw-step \
  runs/openclaw_machine_smoke_gen1/output_tape.json \
  --outdir runs/openclaw_machine_smoke_gen2 \
  --session-key openclaw-machine-smoke \
  --thinking low \
  --timeout 240
```

## Results

Generation 1:

```json
{
  "valid": true,
  "input_id": "seed-replicator",
  "output_id": "seed-replicator-g1",
  "input_generation": 0,
  "output_generation": 1,
  "active_error_ratio": 0.08163265306122447,
  "lineage": ["seed-replicator"]
}
```

Generation 2:

```json
{
  "valid": true,
  "input_id": "seed-replicator-g1",
  "output_id": "seed-replicator-g2",
  "input_generation": 1,
  "output_generation": 2,
  "active_error_ratio": 0.05721784776902883,
  "lineage": ["seed-replicator", "seed-replicator-g1"]
}
```

## Interpretation

The minimal closure criterion passed:

1. OpenClaw accepted a tape artifact.
2. OpenClaw produced valid next-generation tape JSON.
3. The output tape could be fed back into the same OpenClaw machine adapter.
4. Generation and lineage were updated.
5. Active edit ratio was non-zero but small.

This is not yet a population-level self-replicator or core network. It is the smallest successful reaction showing OpenClaw can play the machine role.

## Next steps

1. Run longer lineages (`g0 -> g10`) and track semantic drift.
2. Add passive error injection and test repair vs collapse.
3. Create a tape soup where OpenClaw reads two tapes and emits two tapes.
4. Measure heredity, active error, collapse, and emergent stable tape families.

# 2026-06-23 continuation: lineage and passive-error experiments

## Added command

Implemented multi-generation lineage execution:

```bash
uv run openclaw-and-tape openclaw-lineage \
  tapes/seed_replicator.json \
  --outdir runs/openclaw_machine_lineage_g5 \
  --generations 5 \
  --session-key openclaw-machine-lineage-g5 \
  --thinking low \
  --timeout 240
```

The command stores:

```text
runs/<lineage>/initial_tape.json
runs/<lineage>/final_tape.json
runs/<lineage>/summary.json
runs/<lineage>/metrics.csv
runs/<lineage>/gen_001/{input_tape,perturbed_tape,output_tape,raw_response,summary}
...
```

## No-noise lineage: g0 -> g5

Command:

```bash
uv run openclaw-and-tape openclaw-lineage tapes/seed_replicator.json \
  --outdir runs/openclaw_machine_lineage_g5 \
  --generations 5 \
  --session-key openclaw-machine-lineage-g5 \
  --thinking low \
  --timeout 240
```

Summary:

```json
{
  "initial_id": "seed-replicator",
  "final_id": "seed-replicator-g5",
  "generations_requested": 5,
  "generations_completed": 5,
  "all_valid": true,
  "all_closure_ok": true,
  "final_generation": 5,
  "final_lineage_length": 5,
  "mean_active_error_ratio": 0.08494942824208811
}
```

Per-generation metrics:

| step | closure | active_error | passive_perturbation | rule_drift | phenotype_drift | chars in -> out |
|---:|:---:|---:|---:|---:|---:|---:|
| 1 | true | 0.0877 | 0.0000 | 0.0000 | 0.1714 | 766 -> 911 |
| 2 | true | 0.0822 | 0.0000 | 0.0000 | 0.0781 | 911 -> 1059 |
| 3 | true | 0.0762 | 0.0000 | 0.0000 | 0.1027 | 1059 -> 1225 |
| 4 | true | 0.0893 | 0.0000 | 0.0000 | 0.1691 | 1225 -> 1430 |
| 5 | true | 0.0894 | 0.0000 | 0.0000 | 0.2324 | 1430 -> 1601 |

Observation:

- OpenClaw-as-Machine maintained syntactic/hereditary closure for 5 generations.
- The core replication rule had zero measured textual drift.
- Tape length grew monotonically, mostly due to observation/lineage accumulation. This is a likely pressure point: future tapes need compression or bounded-memory rules.

## Passive error lineage: rate 0.01, g0 -> g3

Command:

```bash
uv run openclaw-and-tape openclaw-lineage tapes/seed_replicator.json \
  --outdir runs/openclaw_machine_lineage_passive_001_g3 \
  --generations 3 \
  --passive-error-rate 0.01 \
  --seed 100 \
  --session-key openclaw-machine-passive-001-g3 \
  --thinking low \
  --timeout 240
```

Summary:

```json
{
  "all_valid": true,
  "all_closure_ok": true,
  "final_generation": 3,
  "final_lineage_length": 3,
  "mean_active_error_ratio": 0.11488343517400668
}
```

Per-generation metrics:

| step | closure | active_error | passive_perturbation | rule_drift | phenotype_drift |
|---:|:---:|---:|---:|---:|---:|
| 1 | true | 0.1161 | 0.0026 | 0.0000 | 0.0000 |
| 2 | true | 0.1129 | 0.0021 | 0.0000 | 0.2840 |
| 3 | true | 0.1157 | 0.0050 | 0.0000 | 0.1261 |

Observation:

- Light passive error was repaired/absorbed by OpenClaw-as-Machine.
- The replication rule remained unchanged despite perturbation.

## Passive error lineage: rate 0.03, g0 -> g3

Command:

```bash
uv run openclaw-and-tape openclaw-lineage tapes/seed_replicator.json \
  --outdir runs/openclaw_machine_lineage_passive_003_g3 \
  --generations 3 \
  --passive-error-rate 0.03 \
  --seed 300 \
  --session-key openclaw-machine-passive-003-g3 \
  --thinking low \
  --timeout 240
```

Summary:

```json
{
  "all_valid": true,
  "all_closure_ok": true,
  "final_generation": 3,
  "final_lineage_length": 3,
  "mean_active_error_ratio": 0.10123894869248835
}
```

Per-generation metrics:

| step | closure | active_error | passive_perturbation | rule_drift | phenotype_drift |
|---:|:---:|---:|---:|---:|---:|
| 1 | true | 0.1042 | 0.0366 | 0.0000 | 0.1869 |
| 2 | true | 0.0992 | 0.0265 | 0.0000 | 0.1645 |
| 3 | true | 0.1003 | 0.0332 | 0.0000 | 0.1350 |

Observation:

- Stronger character-level passive error also stayed within repair capacity for 3 generations.
- The machine converted noisy input into valid next-generation tapes while preserving core replication rule.
- This is the first concrete OpenClaw-as-Machine analogue of passive error being absorbed by active repair/editing.

## Next experimental pressure points

1. **Unbounded tape growth**: add a bounded-memory/compression tape and see whether it outcompetes verbose observation accumulation.
2. **Noise threshold**: sweep passive error rates (`0.00, 0.01, 0.03, 0.05, 0.08`) over short lineages and classify collapse/repair.
3. **Tape soup**: allow two tapes to co-condition the machine and emit two next-generation tapes; look for parasite/repair/compressor roles.

# Two-tape pair reaction: seed + bounded

Implemented the smallest tape-soup reaction:

```text
OpenClawMachine + Tape_A + Tape_B -> Tape_A' + Tape_B'
```

Command:

```bash
uv run openclaw-and-tape openclaw-pair-step \
  tapes/seed_replicator.json \
  tapes/bounded_replicator.json \
  --outdir runs/openclaw_machine_pair_seed_bounded_g1 \
  --session-key openclaw-machine-pair-seed-bounded \
  --thinking low \
  --timeout 240
```

Summary:

```json
{
  "valid": true,
  "closure_ok": true,
  "input_a_id": "seed-replicator",
  "input_b_id": "bounded-replicator",
  "output_a_id": "seed-replicator",
  "output_b_id": "seed-bounded-replicator",
  "output_a_generation": 1,
  "output_b_generation": 1,
  "active_error_a": 0.10473961380924512,
  "active_error_b": 0.07066795740561471,
  "output_a_json_chars": 943,
  "output_b_json_chars": 1105
}
```

Observations:

- Pair reaction was valid and closure-preserving.
- The bounded tape preserved its compression/observation cap rule.
- The seed tape did not adopt the bounded replication rule, but it did add an observation about bounded-memory strategy.
- This is a first sign of limited cross-tape influence without complete assimilation.
- The B output id changed to `seed-bounded-replicator`, suggesting OpenClaw interpreted the pair context as a hybridizing interaction for the bounded lineage.
- The A output id remained `seed-replicator` despite generation increment; future closure criteria may distinguish type identity vs individual id more explicitly.

This pair reaction is now the minimal substrate for studying parasite/repair/compressor tape interactions.
