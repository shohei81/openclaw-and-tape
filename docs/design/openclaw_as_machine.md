# OpenClaw-as-Machine 実験設計

## 前提修正

このプロジェクトでの OpenClaw の役割は、単なる実験 runner / orchestrator ではない。OpenClaw は Ikegami & Hashimoto の machine-and-tape model における **machine** 側を担う。

つまり:

| Machine-and-Tape | 本プロジェクト |
|---|---|
| machine | OpenClaw agent / Claude Code-backed interpreter |
| tape | JSON/YAML/Markdown artifact, prompt, code, experiment spec |
| machine reads tape | OpenClaw が tape artifact を読み、命令・記述・自己複製方針を解釈する |
| machine rewrites tape | OpenClaw が次世代 tape artifact を JSON として出力する |
| translated machine | tape が OpenClaw の次回動作・system prompt・tool plan・mutation policy を記述する |
| active error | OpenClaw の決定論的/準決定論的編集で tape が変化すること |
| passive error | 外部から注入する random perturbation / typo / deletion / conflicting instruction |
| core network | tape family と OpenClaw behavior の閉じた自己維持ループ |

## 重要な違い

従来実装済みの `mt_model.py` は 7-bit tape / 16-bit machine の論文モデル baseline であり、これは残す。今後の本命実験は `openclaw_machine.py` 側で、OpenClaw を実際の machine として使う。

## Tape schema v1

Tape は JSON object とする。

```json
{
  "schema": "openclaw-tape/v1",
  "id": "tape-0001",
  "generation": 0,
  "lineage": [],
  "machine_hint": {
    "role": "replicator-editor",
    "temperature": "low",
    "allowed_actions": ["copy", "compress", "repair", "mutate"]
  },
  "payload": {
    "goal": "Produce one valid next-generation tape.",
    "replication_rule": "Preserve schema and core goal; change exactly one non-critical field.",
    "phenotype": "A short description of what this tape asks the machine to do."
  },
  "mutation_policy": {
    "passive_error_rate": 0.0,
    "active_edit_budget": "small"
  },
  "observations": []
}
```

## One reaction

```text
OpenClawMachine + Tape_j -> Tape_k + MachineTrace
```

手順:

1. Python wrapper が tape JSON を読む。
2. passive error を任意に注入する。
3. `openclaw agent --agent main --session-key ...` に strict JSON output prompt を渡す。
4. OpenClaw は tape を読み、次世代 tape JSON だけを出す。
5. wrapper が JSON を parse / validate する。
6. 入力 tape と出力 tape の diff を active error として測る。
7. lineage / metrics / transcript を保存する。

## 最小 self-replication 判定

- Validity: 出力が schema-valid JSON tape である。
- Heredity: `payload.goal` / `replication_rule` の主要意味が保たれる。
- Variation: generation が増え、lineage が更新され、少なくとも一部 field が変化する。
- Closure: 出力 tape を再び OpenClawMachine に渡せる。

## Core network への拡張

単一 tape の自己複製ができたら、次は tape soup にする。

```text
OpenClawMachine + Tape_i + Tape_j -> Tape_i' + Tape_j'
```

または:

```text
OpenClawMachine(profile A) + Tape_i -> Tape_j
OpenClawMachine(profile B) + Tape_j -> Tape_k
...
```

ここで OpenClaw の machine profile は完全に別プロセスではなく、tape が machine_hint と prompt を通じて OpenClaw のふるまいを局所的に変えるものとして扱う。

## 直近の実装目標

1. `openclaw_machine.py` に OpenClaw CLI adapter を作る。
2. `openclaw-step` CLI で tape JSON を 1 世代進める。
3. `tapes/seed_replicator.json` を作る。
4. `runs/openclaw_machine_smoke/` に実際の reaction result を保存する。
5. その後、population/soup 化する。
