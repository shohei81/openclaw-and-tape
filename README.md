# openclaw-and-tape

Machine-and-tape / BFF-inspired self-replication experiments, set up with `uv`.

## Setup

Python はすべて [`uv`](https://docs.astral.sh/uv/) で管理します（`.python-version` = 3.12）。

uv が未導入の場合:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

依存をロックファイル通りに同期（クリーンに再現したい場合は `--frozen`）:

```bash
uv sync
```

> ローカルの `python` / `python3` が pyenv shim 破損などで動かない環境でも、
> 以降は `uv run ...` 経由で `.venv` の CPython 3.12 が使われるため影響を受けません。

## OpenClaw-as-Machine

OpenClaw is used as the **machine/interpreter** in the machine-and-tape analogy; JSON files under `tapes/` are the tapes.

```bash
uv run openclaw-and-tape openclaw-step tapes/seed_replicator.json --outdir runs/openclaw_machine_smoke_gen1
uv run openclaw-and-tape openclaw-lineage tapes/seed_replicator.json --generations 5 --outdir runs/openclaw_machine_lineage_g5
uv run openclaw-and-tape openclaw-pair-step tapes/seed_replicator.json tapes/bounded_replicator.json --outdir runs/openclaw_machine_pair_seed_bounded_g1
```

See `docs/design/openclaw_as_machine.md` and `docs/experiments/openclaw_as_machine_smoke.md`.

## Run

One run:

```bash
uv run openclaw-and-tape run-one --seed 0 --mu-p 0.07 --steps 800 --noise-off-at 600
```

Noise sweep:

```bash
uv run openclaw-and-tape sweep --seeds 8 --steps 600 --noise-off-at 450
```

Classify core candidates from a sweep:

```bash
uv run openclaw-and-tape classify-sweep runs/mt_sweep --top-n 20
```

Tests/lint:

```bash
uv run pytest
uv run ruff check .
```

## 再現性チェック

```bash
uv lock --locked    # lock とソースの整合性を検証
uv sync --frozen    # lock 通りに .venv を再構築
```
