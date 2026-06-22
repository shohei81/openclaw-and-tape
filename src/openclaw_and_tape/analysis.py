from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

from .mt_model import MachineTapeChemistry, PopulationState, StepMetrics


def metrics_frame(metrics: list[StepMetrics], *, seed: int, run_label: str) -> pd.DataFrame:
    rows = []
    for metric in metrics:
        row = asdict(metric)
        row["seed"] = seed
        row["run_label"] = run_label
        rows.append(row)
    return pd.DataFrame(rows)


def save_timeseries_plot(df: pd.DataFrame, out: Path, title: str) -> None:
    fig, axes = plt.subplots(4, 1, figsize=(10, 10), sharex=True)
    axes[0].plot(df["step"], df["machine_diversity"], label="machines")
    axes[0].plot(df["step"], df["tape_diversity"], label="tapes")
    axes[0].set_ylabel("diversity")
    axes[0].legend(loc="upper right")

    axes[1].plot(df["step"], df["mean_active_error"], color="tab:red")
    axes[1].set_ylabel("active error")

    axes[2].plot(df["step"], df["mean_frame_length"], color="tab:green")
    axes[2].set_ylabel("frame length")

    axes[3].plot(df["step"], df["readable_pairs"], color="tab:purple")
    axes[3].set_ylabel("readable pairs")
    axes[3].set_xlabel("step")

    fig.suptitle(title)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=160)
    plt.close(fig)


def final_reaction_graph(
    state: PopulationState, *, max_nodes_per_kind: int = 80
) -> tuple[nx.DiGraph, dict[str, object]]:
    chem = MachineTapeChemistry()
    graph = nx.DiGraph()
    top_m = Counter(state.machines).most_common(max_nodes_per_kind)
    top_t = Counter(state.tapes).most_common(max_nodes_per_kind)
    machines = {m for m, _ in top_m}
    tapes = {t for t, _ in top_t}

    for m, count in top_m:
        graph.add_node(f"M{m:04x}", kind="machine", count=count)
    for t, count in top_t:
        graph.add_node(f"T{t:02x}", kind="tape", count=count)

    reactions = 0
    active_errors = []
    for m in machines:
        for t in tapes:
            for out in chem.deterministic_outcomes(m, t):
                reactions += 1
                active_errors.append(out.active_error)
                m_src = f"M{m:04x}"
                t_src = f"T{t:02x}"
                m_dst = f"M{out.machine_id:04x}"
                t_dst = f"T{out.tape_id:02x}"
                if out.machine_id in machines:
                    graph.add_edge(m_src, m_dst, kind="machine-production", tape=t_src)
                if out.tape_id in tapes:
                    graph.add_edge(t_src, t_dst, kind="tape-production", machine=m_src)

    cycles = list(nx.simple_cycles(graph, length_bound=8))
    summary: dict[str, object] = {
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "deterministic_reactions_in_top_set": reactions,
        "mean_active_error_top_set": sum(active_errors) / len(active_errors) if active_errors else 0.0,
        "cycles_len_le_8": len(cycles),
        "example_cycles": cycles[:20],
    }
    return graph, summary


def save_graph(graph: nx.DiGraph, out_graphml: Path, out_png: Path | None = None) -> None:
    out_graphml.parent.mkdir(parents=True, exist_ok=True)
    nx.write_graphml(graph, out_graphml)
    if out_png is not None:
        pos = nx.spring_layout(graph, seed=0, k=0.8)
        colors = ["tab:blue" if graph.nodes[n].get("kind") == "machine" else "tab:orange" for n in graph]
        sizes = [80 + 8 * float(graph.nodes[n].get("count", 1)) ** 0.5 for n in graph]
        plt.figure(figsize=(12, 9))
        nx.draw_networkx_nodes(graph, pos, node_color=colors, node_size=sizes, alpha=0.85)
        nx.draw_networkx_edges(graph, pos, arrows=True, width=0.7, alpha=0.45)
        nx.draw_networkx_labels(graph, pos, font_size=7)
        plt.axis("off")
        out_png.parent.mkdir(parents=True, exist_ok=True)
        plt.tight_layout()
        plt.savefig(out_png, dpi=180)
        plt.close()


def classify_sweep_summary(summary_df: pd.DataFrame) -> pd.DataFrame:
    """Classify sweep rows into minimal loops / core candidates.

    This is a deliberately transparent heuristic, not a biological claim.
    A promising Ikegami/Hashimoto-style core candidate should preserve:

    - machine and tape diversity,
    - deterministic active-error after the noise-off window,
    - readable reactions,
    - reaction cycles in the final deterministic top-set graph.
    """
    required = {
        "final_machine_diversity",
        "final_tape_diversity",
        "tail_mean_active_error",
        "tail_mean_readable_pairs",
        "cycles_len_le_8",
        "graph_edges",
    }
    missing = required.difference(summary_df.columns)
    if missing:
        raise ValueError(f"summary is missing required columns: {sorted(missing)}")

    df = summary_df.copy()
    mdiv = df["final_machine_diversity"].astype(float)
    tdiv = df["final_tape_diversity"].astype(float)
    active = df["tail_mean_active_error"].astype(float)
    readable = df["tail_mean_readable_pairs"].astype(float)
    cycles = df["cycles_len_le_8"].astype(float)
    edges = df["graph_edges"].astype(float)

    rich_core = (mdiv >= 10) & (tdiv >= 10) & (active >= 0.05) & (readable >= 25) & (cycles >= 25)
    core = (mdiv >= 3) & (tdiv >= 3) & (active >= 0.02) & (readable >= 5) & (cycles >= 4)
    active_mutator = (active >= 0.08) & (readable >= 10) & (cycles >= 2)
    minimal_loop = (mdiv <= 2) & (tdiv <= 4) & (active < 0.02) & (cycles <= 8)
    inert = (readable <= 1) | ((mdiv <= 1) & (tdiv <= 1) & (cycles <= 2))

    labels = []
    for i in range(len(df)):
        if bool(rich_core.iloc[i]):
            labels.append("rich_core_candidate")
        elif bool(core.iloc[i]):
            labels.append("core_candidate")
        elif bool(active_mutator.iloc[i]):
            labels.append("active_mutator_candidate")
        elif bool(minimal_loop.iloc[i]):
            labels.append("minimal_loop")
        elif bool(inert.iloc[i]):
            labels.append("inert_or_collapsed")
        else:
            labels.append("mixed_or_transient")

    # Score is only for triage/ranking. It rewards diversity, sustained
    # active error, readable reaction density, and cyclic closure.
    df["core_label"] = labels
    df["core_score"] = (
        mdiv
        + tdiv
        + 25.0 * active
        + 0.05 * readable
        + 0.02 * cycles.clip(upper=5000)
        + 0.1 * edges
    )
    df["core_score"] = df["core_score"].round(6)
    return df.sort_values(["core_score", "tail_mean_active_error"], ascending=[False, False]).reset_index(drop=True)


def write_candidate_report(classified_df: pd.DataFrame, out_path: Path, *, top_n: int = 20) -> None:
    """Write a compact Markdown report for human triage."""
    cols = [
        "mu",
        "seed",
        "core_label",
        "core_score",
        "final_machine_diversity",
        "final_tape_diversity",
        "tail_mean_active_error",
        "tail_mean_readable_pairs",
        "cycles_len_le_8",
        "graph_edges",
    ]
    available_cols = [col for col in cols if col in classified_df.columns]
    top = classified_df.head(top_n)

    label_counts = classified_df["core_label"].value_counts().rename_axis("label").reset_index(name="count")
    by_mu = (
        classified_df.groupby(["mu", "core_label"], as_index=False)
        .size()
        .pivot(index="mu", columns="core_label", values="size")
        .fillna(0)
        .astype(int)
        .reset_index()
        if "mu" in classified_df.columns
        else pd.DataFrame()
    )

    lines = [
        "# Core candidate classification",
        "",
        "Heuristic labels for machine/tape sweep rows.",
        "",
        "## Label counts",
        "",
        label_counts.to_markdown(index=False),
        "",
    ]
    if not by_mu.empty:
        lines += [
            "## Counts by passive-error rate",
            "",
            by_mu.to_markdown(index=False),
            "",
        ]
    lines += [
        f"## Top {min(top_n, len(top))} candidates by score",
        "",
        top[available_cols].to_markdown(index=False),
        "",
        "## Heuristic meaning",
        "",
        "- `minimal_loop`: small near-error-free attractor; useful as low-noise baseline.",
        "- `core_candidate`: diversity + active-error + cycles survive the tail window.",
        "- `rich_core_candidate`: high-priority candidate with larger diversity/cyclic structure.",
        "- `active_mutator_candidate`: high active-error but not enough diversity/cycles for core.",
        "- `mixed_or_transient`: not clearly classifiable from summary metrics alone.",
        "- `inert_or_collapsed`: little readable structure remains.",
        "",
    ]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
