# Architecture

## Layers

```
app.py                      interface (Streamlit, Plotly)
  src/recommendations.py    warnings and verified remedies
  src/contingency.py        scenarios, redispatch, N-1, ranking
  src/power_flow.py         islands, reference bus, DC solve, PTDF
  src/network.py            data classes, validation, six-bus case
```

Each module imports only from those below it.

## Modules

| Module | Main items |
|---|---|
| `network.py` | `Bus`, `Generator`, `Load`, `Line`, `Network`, `validate`, `six_bus_network` |
| `power_flow.py` | `solve_dc_power_flow`, `ptdf_matrix`, `find_islands`, `select_slack`, `PowerFlowResult` |
| `contingency.py` | `run_scenario`, `redispatch`, `run_n1`, `severity_key`, `ScenarioResult` |
| `recommendations.py` | `recommend`, `Recommendation` |

## Data flow for one scenario

1. Copy the immutable base network and apply demand scaling and outages.
2. Find islands. If split, sum unsupplied load per island and do not redispatch.
3. Otherwise share any missing generation in proportion to spare capacity.
4. Solve, then check balance at every bus.
5. Recommend actions, apply them to a new copy and solve again.
6. Display results only according to the returned status.

## Statuses

`OK`, `ISLANDED`, `GENERATION_DEFICIT`, `UNBALANCED`, `NUMERICAL_ERROR`. Flows and angles exist only for `OK`. Invalid input raises `ValueError`.

## Network (simulated)

| Line | x (pu) | Rating (MW) |
|---|---|---|
| L1-2 | 0.10 | 100 |
| L1-4 | 0.10 | 120 |
| L2-3 | 0.20 | 60 |
| L2-4 | 0.10 | 100 |
| L2-5 | 0.20 | 80 |
| L3-5 | 0.15 | 80 |
| L3-6 | 0.10 | 90 |
| L4-5 | 0.20 | 60 |
| L5-6 | 0.20 | 60 |

| Generator | Bus | Scheduled / maximum (MW) |
|---|---|---|
| G1 | 1 | 120 / 250 |
| G2 | 2 | 90 / 150 |
| G3 | 3 | 60 / 100 |

Loads: 90 MW at bus 4, 100 MW at bus 5, 80 MW at bus 6.

## Interface

The dashboard keeps scenario selections in Streamlit session state and caches the baseline and N-1 results. The guided demo sets the same controls a user would.
