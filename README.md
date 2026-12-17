
# GridSentinel

### An Explainable Power Grid Resilience and Contingency Analysis Platform

**Trip a line. Watch power redistribute. Identify overloaded equipment. Find a corrective action and verify it by solving the network again.**

GridSentinel is an interactive power-grid simulation platform that demonstrates how transmission outages and changing demand affect network operation. It combines DC power-flow analysis, N-1 contingency screening, overload detection, and corrective-action optimisation in one explainable dashboard.

> **Disclaimer:** GridSentinel is a research and educational simulation using illustrative data. It is not an operational power-grid protection, control, or planning system. Its results must not be used to make decisions about real electrical networks.

---

## 1. Problem Statement

Power grids are interconnected systems in which the loss of a single transmission line or generator can redistribute power flows throughout the network.

This redistribution can overload equipment that was operating normally before the disturbance. Understanding these effects requires more than simply identifying the failed component: engineers also need to understand where the power flows, which constraints become violated, and what corrective actions could restore a feasible operating condition.

GridSentinel makes these interactions visible through an interactive simulation, with results that can be inspected and explained.

## 2. Proposed Solution

GridSentinel models an illustrative six-bus power network and allows users to introduce disturbances such as:

- Transmission-line outages
- Generator outages
- Increased demand across the network
- Increased demand at an individual bus
- Combinations of outages and demand changes

For each scenario, the platform solves the DC power-flow equations, evaluates line loading, identifies overloads, and checks whether the network remains connected and adequately supplied.

It also performs N-1 contingency screening and proposes corrective generation adjustments, shedding load only when necessary.

Every reported overload identifies the affected line, calculated flow, and thermal rating. Proposed corrections are re-solved before being presented.

## 3. Application Screenshots

### 3.1 Main Dashboard

The central interface for configuring scenarios and inspecting power-system operating conditions.

![GridSentinel Main Dashboard](docs/images/dashboard.png)

### 3.2 Network Topology

The interactive six-bus network diagram, showing transmission-line connections, flow direction, loading, and equipment status.

![GridSentinel Network Topology](docs/images/topology.png)

### 3.3 Contingency Analysis

Results from contingency simulations, showing how individual outages affect the network and its operating constraints.

![GridSentinel Contingency Analysis](docs/images/contingency.png)

### 3.4 Scenario Comparison

A comparison of operating conditions before and after a disturbance, highlighting changes in network loading and power flows.

![GridSentinel Scenario Comparison](docs/images/comparison.png)

## 4. Key Features

### Power-Flow Analysis
- DC power flow using a bus-susceptance matrix.
- Per-bus power-balance checks.
- Transmission-line flow and loading calculations.
- Reference-bus angle handling.

### Scenario Simulation
- Transmission-line outages.
- Generator outages.
- Network-wide and individual-bus demand increases.
- Multiple disturbances in a single scenario.
- Detection of disconnected islands and generation deficits.

### N-1 Contingency Screening
- Automated screening of all 9 transmission lines and 3 generators.
- Ranking of contingencies using explicitly stated rules.
- Identification of overloads, generation deficits, and islanding conditions.
- No misleading power-flow results for unsolved islanded cases.

### Corrective-Action Optimisation
- Two-stage remedial optimisation.
- First minimises the amount of load shed.
- Then minimises generation adjustments.
- Re-solves the network after applying proposed corrections.
- Reports the resulting operating condition.

### Interactive Visualisation
- Interactive one-line network diagram.
- Line loading and power-flow direction.
- Out-of-service equipment indication.
- Baseline and disturbed-scenario comparison.
- Worked line-flow equation.
- Five-step guided demonstration.

## 5. Technical Architecture

GridSentinel separates the engineering calculations from the user interface. The power-system model and optimisation logic are implemented in `src/`, while `app.py` provides the interactive Streamlit dashboard.

| Technology | Purpose |
|---|---|
| Python | Core implementation |
| NumPy | Numerical calculations and matrix operations |
| SciPy | Linear algebra and linear programming |
| NetworkX | Network connectivity and island detection |
| pandas | Tabular results and data handling |
| Plotly | Interactive network diagrams and charts |
| Streamlit | Browser-based user interface |
| pytest | Automated testing |

The optimisation engine uses `scipy.optimize.linprog` with the HiGHS solver.

Further documentation:
- [System Architecture](docs/ARCHITECTURE.md)
- [Mathematical Model](docs/MATHEMATICAL_MODEL.md)
- [Testing Documentation](docs/TESTING.md)

## 6. Mathematical Model

GridSentinel uses the lossless DC power-flow approximation.

The relationship between net bus injections, voltage angles, and the bus-susceptance matrix is:

\[
P = B\theta
\]

One reference-bus angle is fixed, and the resulting reduced linear system is solved to obtain the remaining bus angles.

The real-power flow on a transmission line is calculated as:

\[
F_{ij} = S_{\text{base}}\frac{\theta_i-\theta_j}{x_{ij}}
\]

Where:

- \(F_{ij}\) is the real-power flow from bus \(i\) to bus \(j\).
- \(S_{\text{base}}\) is the system base power of 100 MVA.
- \(x_{ij}\) is the per-unit reactance of the transmission line.

Line loading is evaluated by comparing the absolute calculated flow against the line's specified rating.

See [Mathematical Model](docs/MATHEMATICAL_MODEL.md) for further details.

## 7. Sample Simulation Results

The following results are produced by the illustrative six-bus network.

**Base case:**
- Total demand: 270 MW
- Installed generation capacity: 500 MW
- Highest transmission-line loading: 74.2%

### Example Contingencies

| Scenario | Observed Result | Proposed Correction |
|---|---|---|
| Trip L1-4 | L1-2 at 120.0%; L2-4 at 103.5% | G1: 120 → 100 MW; G3: 60 → 80 MW |
| Trip L2-5 | L4-5 at 102.0% | G1: 120 → 117.14 MW; G3: 60 → 62.86 MW |
| Trip L3-6 | L5-6 at 133.3% | G3: 60 → 40 MW; shed 20 MW at bus 6 |
| Trip G1 | 20 MW generation deficit | Shed 20 MW |
| Trip L3-6 and L5-6 | Bus 6 becomes islanded; 80 MW unsupplied | No correction computed |
| Demand increased by 30% | No overload; peak loading 95.6% | No correction required |

Where multiple optimal corrections exist, the optimisation solver returns one valid solution.

All figures above are model outputs from simulated data, not measurements from a real power network.

## 8. Installation

**Requirements:** Python 3.12.3 (the tested version; other versions have not been verified).

Clone the repository:

```bash
git clone https://github.com/strayjet/GridSentinel.git
cd GridSentinel/gridsentinel_submission
```

Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

For Windows:

```powershell
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## 9. Running GridSentinel

Launch the interactive dashboard:

```bash
streamlit run app.py
```

The application will be available at:

```text
http://localhost:8501
```

To generate a text report of all N-1 contingency cases:

```bash
python -m src.recommendations
```

## 10. Testing

Run the automated test suite:

```bash
python -m pytest -v
```

The project includes **21 automated tests** covering the mathematical engine, contingency analysis, corrective recommendations, and application behaviour.

See [Testing Documentation](docs/TESTING.md) for further details.

## 11. Limitations

GridSentinel is intentionally designed as an educational and demonstrative simulation. Its current implementation has the following limitations:

- **DC approximation:** Assumes a lossless network and does not calculate voltage magnitudes, reactive power, real-power losses, or short-circuit currents.
- **Steady-state analysis:** Does not model transient stability, protection actions, or cascading failures.
- **Islanded networks:** Detects disconnected islands but does not solve power flow independently for each island.
- **Simplified corrective actions:** The optimisation does not account for generation costs, ramp rates, or response times.
- **Post-correction security:** Corrective actions are not checked against an additional outage.
- **Line ratings:** A corrected line may operate at exactly 100% of its specified rating.
- **Baseline N-1 screening:** The dashboard's N-1 contingency table always evaluates the baseline network.
- **Illustrative network:** Uses one fixed six-bus model that has not been validated against field data or a commercial power-system simulation tool.

## 12. Future Improvements

Potential extensions include:

- Security-constrained corrective actions that remain feasible following an additional outage.
- Generator operating costs and ramp-rate constraints.
- Importing standard IEEE test networks and user-defined network data.
- AC power-flow implementation to compare against the DC approximation.
- Independent power-flow solutions for each disconnected island.
- More detailed operational constraints and sensitivity analysis.

## 13. Acknowledgments

GridSentinel builds on the open-source Python ecosystem, including NumPy, SciPy, NetworkX, pandas, Plotly, Streamlit, and pytest.

The project was developed with assistance from Claude, an AI model by Anthropic, for design exploration, code development, and documentation. The resulting implementation and behaviour were reviewed and tested as part of the project workflow.

---

**Team:** Faaiz

**Project:** GridSentinel — An Explainable Power Grid Resilience and Contingency Analysis Platform
