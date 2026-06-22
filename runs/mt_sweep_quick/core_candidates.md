# Core candidate classification

Heuristic labels for machine/tape sweep rows.

## Label counts

| label                    |   count |
|:-------------------------|--------:|
| minimal_loop             |       6 |
| rich_core_candidate      |       5 |
| core_candidate           |       5 |
| mixed_or_transient       |       4 |
| active_mutator_candidate |       3 |
| inert_or_collapsed       |       1 |

## Counts by passive-error rate

|    mu |   active_mutator_candidate |   core_candidate |   inert_or_collapsed |   minimal_loop |   mixed_or_transient |   rich_core_candidate |
|------:|---------------------------:|-----------------:|---------------------:|---------------:|---------------------:|----------------------:|
| 0     |                          0 |                0 |                    0 |              3 |                    0 |                     0 |
| 0.02  |                          0 |                0 |                    0 |              2 |                    0 |                     1 |
| 0.04  |                          0 |                2 |                    0 |              1 |                    0 |                     0 |
| 0.055 |                          0 |                0 |                    0 |              0 |                    1 |                     2 |
| 0.07  |                          0 |                0 |                    0 |              0 |                    2 |                     1 |
| 0.085 |                          0 |                2 |                    1 |              0 |                    0 |                     0 |
| 0.1   |                          1 |                1 |                    0 |              0 |                    0 |                     1 |
| 0.12  |                          2 |                0 |                    0 |              0 |                    1 |                     0 |

## Top 12 candidates by score

|    mu |   seed | core_label               |   core_score |   final_machine_diversity |   final_tape_diversity |   tail_mean_active_error |   tail_mean_readable_pairs |   cycles_len_le_8 |   graph_edges |
|------:|-------:|:-------------------------|-------------:|--------------------------:|-----------------------:|-------------------------:|---------------------------:|------------------:|--------------:|
| 0.055 |      0 | rich_core_candidate      |     266.106  |                        43 |                     63 |                0.198691  |                     216.78 |             13622 |           443 |
| 0.055 |      1 | rich_core_candidate      |      65.3581 |                        13 |                     30 |                0.115482  |                     111.42 |                55 |           128 |
| 0.02  |      1 | rich_core_candidate      |      63.4941 |                        15 |                     24 |                0.126644  |                     126.96 |               119 |           126 |
| 0.04  |      2 | core_candidate           |      48.1411 |                        17 |                     18 |                0.0426022 |                      21.92 |                59 |            98 |
| 0.07  |      0 | rich_core_candidate      |      48.0304 |                        11 |                     19 |                0.148256  |                     103.68 |                47 |            82 |
| 0.1   |      1 | rich_core_candidate      |      40.3274 |                        13 |                     12 |                0.139614  |                     101.54 |                33 |            61 |
| 0.1   |      0 | core_candidate           |      29.8568 |                         6 |                      8 |                0.141353  |                     168.46 |                25 |            34 |
| 0.04  |      0 | core_candidate           |      24.2541 |                         4 |                      4 |                0.452042  |                      76.66 |                 6 |            10 |
| 0.085 |      1 | core_candidate           |      23.8154 |                         6 |                      9 |                0.0348144 |                      70.1  |                27 |            39 |
| 0.055 |      2 | mixed_or_transient       |      21.6125 |                         5 |                     11 |                0.01202   |                      26.64 |                19 |            36 |
| 0.1   |      2 | active_mutator_candidate |      17.4651 |                         2 |                      6 |                0.105966  |                     115.12 |                 8 |             9 |
| 0.07  |      2 | mixed_or_transient       |      13.8299 |                         2 |                      4 |                0.0763956 |                      99.6  |                 7 |             8 |

## Heuristic meaning

- `minimal_loop`: small near-error-free attractor; useful as low-noise baseline.
- `core_candidate`: diversity + active-error + cycles survive the tail window.
- `rich_core_candidate`: high-priority candidate with larger diversity/cyclic structure.
- `active_mutator_candidate`: high active-error but not enough diversity/cycles for core.
- `mixed_or_transient`: not clearly classifiable from summary metrics alone.
- `inert_or_collapsed`: little readable structure remains.
