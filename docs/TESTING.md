# Testing

```bash
python -m pytest -v
```

At the time of writing, all 21 tests passed on Python 3.12.3 with the library versions listed in `requirements.txt`. Re-run after any change. Coverage has not been measured, and no performance benchmarking has been done.

## `tests/test_engine.py` (7)

| Test | Checks |
|---|---|
| `test_hand_calculation` | Three-bus flows of 30, 60, 30 MW |
| `test_reference_choice_does_not_change_flows` | Reference fallback; PTDF agrees for three reference buses |
| `test_island_and_deficit_give_no_flows` | Unsolved cases return no flows; 20 MW deficit for G1 |
| `test_n1_cases_and_remedies` | All 12 cases produce verified remedies |
| `test_radial_feed_needs_shedding` | L3-6 outage sheds 20 MW |
| `test_bad_inputs_rejected` | Zero reactance, unknown line, NaN load factor |
| `test_heavy_load_reports_deficit` | Doubled demand gives a 40 MW deficit |

## `tests/test_review.py` (12)

| Test | Checks |
|---|---|
| `test_two_bus_analytical` | −0.1 rad and 50 MW, derived by hand |
| `test_power_conservation_at_every_bus` | Kirchhoff's current law, rebuilt from line data |
| `test_zero_load_gives_zero_flows` | No injection, no flow |
| `test_line_outage_moves_all_flow_to_survivor` | 40 + 40 MW becomes 80 MW |
| `test_disconnected_network` | Two islands, no flows |
| `test_overloaded_line` | 160% loading, 30 MW excess, 30 MW shed |
| `test_contingency_ranking` | Order of the five most severe outages |
| `test_islanding_cases_rank_by_stranded_load` | Larger unsupplied load ranks first |
| `test_no_redispatch_across_islands` | Generation cannot cross islands |
| `test_shedding_is_strictly_last_resort` | No shedding when redispatch suffices |
| `test_dead_network_with_no_load_is_not_a_numerical_error` | Zero-flow solution |
| `test_n1_flows_match_outage_distribution_factors` | Line-outage flows match a second DC method |

## `tests/test_app.py` (2)

| Test | Checks |
|---|---|
| `test_guided_demo_runs_and_returns_to_baseline` | Demo steps run without exceptions and reset |
| `test_unsolvable_cases_are_reported` | Errors appear and reset clears them |

## Not covered

Visual layout and browser behaviour are not automatically tested. The distribution-factor test shares the PTDF code and DC assumptions, so it is not validation against an external tool or AC solution.
