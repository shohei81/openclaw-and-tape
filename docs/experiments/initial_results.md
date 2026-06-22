# 初期実験結果

## 環境

- Python: uv managed CPython 3.12 (`.python-version` = `3.12`)
- 実行: `uv run ...`
- 主要依存: numpy, pandas, networkx, matplotlib, typer

## 検証

```text
uv run pytest -q  -> 3 passed
uv run ruff check . -> All checks passed
```

## Quick sweep

Command:

```bash
uv run openclaw-and-tape sweep --seeds 3 --steps 250 --noise-off-at 180 --capacity 500 --outdir runs/mt_sweep_quick
```

結果概要:

| mu | final machine diversity mean | final tape diversity mean | tail active error mean | cycles mean |
|---:|---:|---:|---:|---:|
| 0.000 | 1.33 | 2.00 | 0.000 | 3.67 |
| 0.020 | 6.33 | 10.67 | 0.051 | 43.67 |
| 0.040 | 7.67 | 8.00 | 0.166 | 23.00 |
| 0.055 | 20.33 | 34.67 | 0.109 | 4565.33 |
| 0.070 | 5.00 | 9.00 | 0.097 | 20.33 |
| 0.085 | 3.33 | 4.67 | 0.034 | 11.33 |
| 0.100 | 7.00 | 8.67 | 0.129 | 22.00 |
| 0.120 | 1.00 | 3.00 | 0.069 | 4.00 |

観察:

- `mu=0` はほぼ minimal loop に潰れ、active error が 0 に近い。
- `mu=0.055` 付近で diversity と reaction cycles が大きくなり、Ikegami & Hashimoto の中ノイズ core regime に似た candidate が出た。
- 高ノイズ側では今回の短い run だと複雑さは安定しにくい。

## Core candidate

Command:

```bash
uv run openclaw-and-tape run-one --seed 0 --mu-p 0.055 --steps 300 --noise-off-at 220 --capacity 500 --outdir runs/mt_one_seed0_mu0055_core_candidate
```

`summary.yml`:

```yaml
nodes: 26
edges: 47
deterministic_reactions_in_top_set: 86
mean_active_error_top_set: 0.4703488372093024
cycles_len_le_8: 16
```

最後の数 step では外部ノイズが 0 に切られているにもかかわらず、active error が 0 ではなく、readable pairs と diversity が残っている。これは「passive error が deterministic active error に吸収される」という論文の読み筋と合う。

## 注意

現時点では reproduction-grade の厳密再現ではなく、OpenCLAW で探索・改良するための first working substrate である。source update と deterministic concentration dynamics を入れると、論文との対応がさらに明確になる。

## Core candidate 自動分類

追加した分類コマンド:

```bash
uv run openclaw-and-tape classify-sweep runs/mt_sweep_quick --top-n 12
```

生成物:

```text
runs/mt_sweep_quick/classified_summary.csv
runs/mt_sweep_quick/core_candidates.md
```

分類ラベル:

- `minimal_loop`: 低ノイズ baseline として有用な小さな near-error-free loop。
- `core_candidate`: diversity、active error、readable reactions、cycles が tail window で残る。
- `rich_core_candidate`: core candidate の中でも優先調査対象。
- `active_mutator_candidate`: active error は高いが diversity/cycles が不足。
- `mixed_or_transient`: summary だけでは不明。
- `inert_or_collapsed`: readable structure がほぼ残らない。

Quick sweep の最上位候補:

| mu | seed | label | score | final machine diversity | final tape diversity | tail active error | cycles |
|---:|---:|---|---:|---:|---:|---:|---:|
| 0.055 | 0 | rich_core_candidate | 266.106 | 43 | 63 | 0.1987 | 13622 |
| 0.055 | 1 | rich_core_candidate | 65.358 | 13 | 30 | 0.1155 | 55 |
| 0.020 | 1 | rich_core_candidate | 63.494 | 15 | 24 | 0.1266 | 119 |

`mu=0.055, seed=0` は、外部ノイズ停止後も多様性・active error・反応 cycle が残るため、次の詳細 graph inspection / longer run の最優先対象とする。
