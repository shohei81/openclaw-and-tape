# Machine-and-tape 実験プロトコル

## セットアップ

```bash
uv sync
uv run pytest
uv run ruff check .
```

## 単発実験

```bash
uv run openclaw-and-tape run-one \
  --seed 0 \
  --mu-p 0.055 \
  --steps 300 \
  --noise-off-at 220 \
  --capacity 500 \
  --outdir runs/mt_one_seed0_mu0055_core_candidate
```

出力:

- `metrics.csv`: step ごとの diversity / active error / frame length / readable pairs。
- `timeseries.png`: 時系列図。
- `final_population.csv`: 最終 machine/tape population。
- `final_reaction_graph.graphml`: Gephi / Cytoscape / networkx で読める反応グラフ。
- `final_reaction_graph.png`: 反応グラフの簡易可視化。
- `summary.yml`: cycle 数などの要約。

## ノイズ sweep

```bash
uv run openclaw-and-tape sweep \
  --seeds 3 \
  --steps 250 \
  --noise-off-at 180 \
  --capacity 500 \
  --outdir runs/mt_sweep_quick
```

## 暫定 core 判定

この初期実装では以下を満たす run を core candidate と呼ぶ。

1. `noise_off_at` 後も `births > 0` が続く。
2. `mean_active_error > 0` が維持される。
3. `machine_diversity` と `tape_diversity` が 1 に潰れない。
4. deterministic top-set reaction graph に cycle が残る。

厳密な再現論文ではないため、まずは candidate を集め、グラフを見ながら model fidelity を上げる。
