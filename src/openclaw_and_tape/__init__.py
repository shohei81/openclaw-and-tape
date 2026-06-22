from __future__ import annotations

from pathlib import Path
from typing import Annotated

import pandas as pd
import typer
import yaml
from rich import print

from .analysis import (
    classify_sweep_summary,
    final_reaction_graph,
    metrics_frame,
    save_graph,
    save_timeseries_plot,
    write_candidate_report,
)
from .mt_model import PopulationSimulator
from .openclaw_machine import OpenClawMachine, load_tape, save_lineage_result, save_pair_result, save_step_result

app = typer.Typer(help="OpenCLAW-oriented machine/tape self-replication experiments")


def _parse_mu_values(raw: str | None) -> list[float]:
    if raw is None or not raw.strip():
        return [0.00, 0.02, 0.04, 0.055, 0.07, 0.085, 0.10, 0.12]
    values = []
    for chunk in raw.split(","):
        stripped = chunk.strip()
        if not stripped:
            continue
        values.append(float(stripped))
    if not values:
        raise typer.BadParameter("--mus must contain at least one numeric value")
    return values


@app.command()
def run_one(
    outdir: Annotated[Path, typer.Option("--outdir", "-o")] = Path("runs/mt_one"),
    seed: Annotated[int, typer.Option("--seed")] = 0,
    steps: Annotated[int, typer.Option("--steps")] = 800,
    capacity: Annotated[int, typer.Option("--capacity")] = 1000,
    passive_error_rate: Annotated[float, typer.Option("--mu-p")] = 0.07,
    noise_off_at: Annotated[int | None, typer.Option("--noise-off-at")] = None,
) -> None:
    """Run one machine/tape population experiment and save CSV, plots and graph."""
    outdir.mkdir(parents=True, exist_ok=True)
    sim = PopulationSimulator(capacity=capacity, seed=seed)
    state = sim.random_initial_state()
    metrics = []
    for step in range(steps):
        mu = 0.0 if noise_off_at is not None and step >= noise_off_at else passive_error_rate
        state, metric = sim.step(state, step=step, passive_error_rate=mu)
        metrics.append(metric)
        if metric.machine_total == 0 or metric.tape_total == 0:
            break

    df = metrics_frame(metrics, seed=seed, run_label=f"mu={passive_error_rate:g}")
    df.to_csv(outdir / "metrics.csv", index=False)
    save_timeseries_plot(df, outdir / "timeseries.png", f"machine/tape run seed={seed} mu={passive_error_rate}")

    pd.DataFrame(
        [{"kind": "machine", "id": f"{k:04x}", "count": v} for k, v in state.machines.most_common()]
        + [{"kind": "tape", "id": f"{k:02x}", "count": v} for k, v in state.tapes.most_common()]
    ).to_csv(outdir / "final_population.csv", index=False)

    graph, summary = final_reaction_graph(state)
    save_graph(graph, outdir / "final_reaction_graph.graphml", outdir / "final_reaction_graph.png")
    (outdir / "summary.yml").write_text(yaml.safe_dump(summary, sort_keys=False), encoding="utf-8")
    print(f"[green]wrote[/green] {outdir}")
    print(summary)


@app.command()
def sweep(
    outdir: Annotated[Path, typer.Option("--outdir", "-o")] = Path("runs/mt_sweep"),
    seeds: Annotated[int, typer.Option("--seeds")] = 8,
    steps: Annotated[int, typer.Option("--steps")] = 600,
    capacity: Annotated[int, typer.Option("--capacity")] = 800,
    noise_off_at: Annotated[int | None, typer.Option("--noise-off-at")] = 450,
    mus_csv: Annotated[
        str | None,
        typer.Option("--mus", help="Comma-separated passive-error rates; default uses the coarse paper-inspired grid."),
    ] = None,
) -> None:
    """Sweep passive-error rates and summarize final diversity/active-error."""
    outdir.mkdir(parents=True, exist_ok=True)
    mus = _parse_mu_values(mus_csv)
    all_frames = []
    summaries = []
    for mu in mus:
        for seed in range(seeds):
            sim = PopulationSimulator(capacity=capacity, seed=seed)
            state = sim.random_initial_state()
            metrics = []
            for step in range(steps):
                effective_mu = 0.0 if noise_off_at is not None and step >= noise_off_at else mu
                state, metric = sim.step(state, step=step, passive_error_rate=effective_mu)
                metrics.append(metric)
                if metric.machine_total == 0 or metric.tape_total == 0:
                    break
            df = metrics_frame(metrics, seed=seed, run_label=f"mu={mu:g}")
            df["mu"] = mu
            all_frames.append(df)
            tail = df.tail(max(1, min(50, len(df))))
            graph, graph_summary = final_reaction_graph(state)
            summaries.append(
                {
                    "mu": mu,
                    "seed": seed,
                    "steps_observed": len(df),
                    "final_machine_diversity": int(df.iloc[-1]["machine_diversity"]),
                    "final_tape_diversity": int(df.iloc[-1]["tape_diversity"]),
                    "tail_mean_active_error": float(tail["mean_active_error"].mean()),
                    "tail_mean_frame_length": float(tail["mean_frame_length"].mean()),
                    "tail_mean_readable_pairs": float(tail["readable_pairs"].mean()),
                    "cycles_len_le_8": graph_summary["cycles_len_le_8"],
                    "graph_edges": graph_summary["edges"],
                }
            )

    all_df = pd.concat(all_frames, ignore_index=True)
    all_df.to_csv(outdir / "metrics_all.csv", index=False)
    summary_df = pd.DataFrame(summaries)
    summary_df.to_csv(outdir / "summary.csv", index=False)

    agg = summary_df.groupby("mu", as_index=False).agg(
        final_machine_diversity_mean=("final_machine_diversity", "mean"),
        final_tape_diversity_mean=("final_tape_diversity", "mean"),
        active_error_mean=("tail_mean_active_error", "mean"),
        cycles_mean=("cycles_len_le_8", "mean"),
    )
    ax = agg.plot(x="mu", y=["final_machine_diversity_mean", "final_tape_diversity_mean"], marker="o")
    ax.set_ylabel("final diversity (mean over seeds)")
    ax.figure.tight_layout()
    ax.figure.savefig(outdir / "diversity_vs_noise.png", dpi=170)

    ax2 = agg.plot(x="mu", y=["active_error_mean", "cycles_mean"], marker="o", secondary_y=["cycles_mean"])
    ax2.set_ylabel("active error")
    ax2.figure.tight_layout()
    ax2.figure.savefig(outdir / "activity_vs_noise.png", dpi=170)
    print(f"[green]wrote[/green] {outdir}")
    print(agg)


@app.command()
def classify_sweep(
    sweep_dir: Annotated[Path, typer.Argument(help="Directory containing sweep summary.csv")],
    top_n: Annotated[int, typer.Option("--top-n")] = 20,
) -> None:
    """Classify sweep rows and rank core-network candidates."""
    summary_path = sweep_dir / "summary.csv"
    if not summary_path.exists():
        raise typer.BadParameter(f"missing {summary_path}")
    summary_df = pd.read_csv(summary_path)
    classified = classify_sweep_summary(summary_df)
    classified_path = sweep_dir / "classified_summary.csv"
    report_path = sweep_dir / "core_candidates.md"
    classified.to_csv(classified_path, index=False)
    write_candidate_report(classified, report_path, top_n=top_n)
    print(f"[green]wrote[/green] {classified_path}")
    print(f"[green]wrote[/green] {report_path}")
    print(classified.head(top_n))


@app.command()
def openclaw_step(
    tape_path: Annotated[Path, typer.Argument(help="Input OpenClaw tape JSON")],
    outdir: Annotated[Path, typer.Option("--outdir", "-o")] = Path("runs/openclaw_machine_step"),
    session_key: Annotated[str, typer.Option("--session-key")] = "openclaw-machine",
    thinking: Annotated[str, typer.Option("--thinking")] = "low",
    passive_error_rate: Annotated[float | None, typer.Option("--passive-error-rate")] = None,
    seed: Annotated[int | None, typer.Option("--seed")] = None,
    timeout: Annotated[int, typer.Option("--timeout")] = 180,
) -> None:
    """Run one real OpenClaw-as-Machine reaction on a tape artifact."""
    tape = load_tape(tape_path)
    machine = OpenClawMachine(session_key=session_key, thinking=thinking, timeout=timeout)
    result = machine.step(tape, passive_error_rate=passive_error_rate, seed=seed)
    save_step_result(result, outdir)
    print(f"[green]wrote[/green] {outdir}")
    print(
        {
            "valid": result.valid,
            "input_id": result.input_tape.id,
            "output_id": result.output_tape.id,
            "input_generation": result.input_tape.generation,
            "output_generation": result.output_tape.generation,
            "active_error_ratio": result.active_error_ratio,
        }
    )


@app.command()
def openclaw_lineage(
    tape_path: Annotated[Path, typer.Argument(help="Initial OpenClaw tape JSON")],
    outdir: Annotated[Path, typer.Option("--outdir", "-o")] = Path("runs/openclaw_machine_lineage"),
    generations: Annotated[int, typer.Option("--generations", "-g")] = 5,
    session_key: Annotated[str, typer.Option("--session-key")] = "openclaw-machine-lineage",
    thinking: Annotated[str, typer.Option("--thinking")] = "low",
    passive_error_rate: Annotated[float | None, typer.Option("--passive-error-rate")] = None,
    seed: Annotated[int | None, typer.Option("--seed")] = None,
    timeout: Annotated[int, typer.Option("--timeout")] = 180,
) -> None:
    """Run a multi-generation OpenClaw-as-Machine tape lineage."""
    if generations < 1:
        raise typer.BadParameter("--generations must be >= 1")
    tape = load_tape(tape_path)
    machine = OpenClawMachine(session_key=session_key, thinking=thinking, timeout=timeout)
    result = machine.lineage(tape, generations=generations, passive_error_rate=passive_error_rate, seed=seed)
    save_lineage_result(result, outdir)
    final = result.steps[-1].output_tape
    mean_active = sum(step.active_error_ratio for step in result.steps) / len(result.steps)
    print(f"[green]wrote[/green] {outdir}")
    print(
        {
            "generations_completed": len(result.steps),
            "initial_id": tape.id,
            "final_id": final.id,
            "final_generation": final.generation,
            "final_lineage_length": len(final.lineage),
            "mean_active_error_ratio": mean_active,
        }
    )


@app.command()
def openclaw_pair_step(
    tape_a_path: Annotated[Path, typer.Argument(help="First input OpenClaw tape JSON")],
    tape_b_path: Annotated[Path, typer.Argument(help="Second input OpenClaw tape JSON")],
    outdir: Annotated[Path, typer.Option("--outdir", "-o")] = Path("runs/openclaw_machine_pair_step"),
    session_key: Annotated[str, typer.Option("--session-key")] = "openclaw-machine-pair",
    thinking: Annotated[str, typer.Option("--thinking")] = "low",
    passive_error_rate: Annotated[float | None, typer.Option("--passive-error-rate")] = None,
    seed: Annotated[int | None, typer.Option("--seed")] = None,
    timeout: Annotated[int, typer.Option("--timeout")] = 240,
) -> None:
    """Run one two-tape OpenClaw-as-Machine soup reaction."""
    tape_a = load_tape(tape_a_path)
    tape_b = load_tape(tape_b_path)
    machine = OpenClawMachine(session_key=session_key, thinking=thinking, timeout=timeout)
    result = machine.pair_step(tape_a, tape_b, passive_error_rate=passive_error_rate, seed=seed)
    save_pair_result(result, outdir)
    print(f"[green]wrote[/green] {outdir}")
    print(
        {
            "valid": result.valid,
            "input_a": result.input_a.id,
            "input_b": result.input_b.id,
            "output_a": result.output_a.id,
            "output_b": result.output_b.id,
            "active_error_a": result.active_error_a,
            "active_error_b": result.active_error_b,
        }
    )


def main() -> None:
    app()
