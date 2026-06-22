import pandas as pd

from openclaw_and_tape.analysis import classify_sweep_summary


def test_classify_minimal_and_core_candidates() -> None:
    df = pd.DataFrame(
        [
            {
                "mu": 0.0,
                "seed": 0,
                "final_machine_diversity": 1,
                "final_tape_diversity": 1,
                "tail_mean_active_error": 0.0,
                "tail_mean_readable_pairs": 1.0,
                "cycles_len_le_8": 2,
                "graph_edges": 2,
            },
            {
                "mu": 0.055,
                "seed": 1,
                "final_machine_diversity": 12,
                "final_tape_diversity": 21,
                "tail_mean_active_error": 0.11,
                "tail_mean_readable_pairs": 80.0,
                "cycles_len_le_8": 50,
                "graph_edges": 120,
            },
        ]
    )
    classified = classify_sweep_summary(df)
    labels = set(classified["core_label"])
    assert "minimal_loop" in labels
    assert "rich_core_candidate" in labels
    rich = classified[classified["core_label"] == "rich_core_candidate"].iloc[0]
    minimal = classified[classified["core_label"] == "minimal_loop"].iloc[0]
    assert rich["core_score"] > minimal["core_score"]
