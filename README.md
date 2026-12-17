# GridSentinel
 
**An explainable power grid resilience and contingency analysis platform**
 
![Python](https://img.shields.io/badge/Python-3.12.3-blue)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-red)
![Tests](https://img.shields.io/badge/tests-21-informational)
 
> Trip a line. Watch power redistribute. Identify overloaded equipment. Find a corrective action and verify it by solving the network again.
 
GridSentinel is an interactive simulation that shows how transmission outages and changing demand affect a power network. It combines DC power-flow analysis, N-1 contingency screening, overload detection and corrective-action optimisation in one explainable dashboard.
 
![GridSentinel main dashboard](docs/images/dashboard.png)
 
## Contents
 
- [Why GridSentinel](#why-gridsentinel)
- [Features](#features)
- [Quick start](#quick-start)
- [Screenshots](#screenshots)
- [Sample results](#sample-results)
- [How it works](#how-it-works)
- [Testing](#testing)
- [Limitations](#limitations)
- [Roadmap](#roadmap)
- [Acknowledgments](#acknowledgments)
 
## Why GridSentinel
 
Power grids are interconnected, so losing a single line or generator can redistribute flows across the whole network and overload equipment that was previously operating normally. Knowing what failed is not enough. Engineers also need to see where the power goes, which constraints are violated and what would restore a feasible operating condition.
 
GridSentinel models an illustrative six-bus network and makes these interactions visible. Every reported overload identifies the affected line, calculated flow and thermal rating, and every proposed correction is re-solved before it is presented.
 
## Features
 
**Scenario simulation**
- Line and generator outages
- Network-wide or single-bus demand increases
- Multiple disturbances in one scenario
- Detection of islands and generation deficits
 
**Power-flow analysis**
- DC power flow using a bus-susceptance matrix, with reference-bus angle handling
- Per-bus power-balance checks
- Line flow and loading calculations
 
**N-1 contingency screening**
- Automated screening of all 9 transmission lines and 3 generators
- Ranking by explicitly stated rules
- Identification of overloads, generation deficits and islanding
- No power-flow results reported for unsolved islanded cases
 
**Corrective-action optimisation**
- Two stages: minimise load shed first, then generation adjustments
- Corrected network is re-solved and the resulting condition reported
 
**Visualisation**
- Interactive one-line diagram showing loading, flow direction and equipment status
- Baseline versus disturbed-scenario comparison
- Worked line-flow equation
- Five-step guided demonstration
 
## Quick start
 
**Requirements:** Python 3.12.3 (the tested version; others have not been verified).
 
```bash
git clone https://github.com/strayjet/GridSentinel.git
cd GridSentinel/gridsentinel_submission
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
 
The dashboard opens at <http://localhost:8501>.
 
To generate a text report of all N-1 contingency cases:
 
```bash
python -m src.recommendations
```
 
## Screenshots
 
### Network topology
![Six-bus network topology](docs/images/topology.png)
 
### Contingency analysis
![Contingency analysis results](docs/images/contingency.png)
 
### Scenario comparison
![Before and after scenario comparison](docs/images/comparison.png)
 
## Sample results
 
**Base case:** 270 MW total demand, 500 MW installed generation capacity, highest line loading 74.2%.
 
| Scenario | Observed result | Proposed correction |
|---|---|---|
| Trip L1-4 | L1-2 at 120.0%; L2-4 at 103.5% | G1: 120 → 100 MW; G3: 60 → 80 MW |
| Trip L2-5 | L4-5 at 102.0% | G1: 120 → 117.14 MW; G3: 60 → 62.86 MW |
| Trip L3-6 | L5-6 at 133.3% | G3: 60 → 40 MW; shed 20 MW at bus 6 |
| Trip G1 | 20 MW generation deficit | Shed 20 MW |
| Trip L3-6 and L5-6 | Bus 6 islanded; 80 MW unsupplied | None computed |
| Demand +30% | No overload; peak loading 95.6% | None required |
 
Where several optimal corrections exist, the solver returns one of them. All figures are model outputs from simulated data, not measurements from a real network.
 
## How it works
 
### Mathematical model
 
GridSentinel uses the lossless DC power-flow approximation. Net bus injections $P$, voltage angles $\theta$ and the bus-susceptance matrix $B$ are related by:
 
$$P = B\theta$$
 
One reference-bus angle is fixed and the reduced linear system is solved for the rest. The real-power flow from bus $i$ to bus $j$ is:
 
$$F_{ij} = S_{\text{base}}\frac{\theta_i-\theta_j}{x_{ij}}$$
 
where $S_{\text{base}}$ is the 100 MVA system base and $x_{ij}$ is the per-unit line reactance. Loading is the absolute flow compared with the line's rating.
 
### Architecture
 
The power-system model and optimisation logic live in `src/`, separate from the Streamlit dashboard in `app.py`.
 
| Technology | Purpose |
|---|---|
| Python | Core implementation |
| NumPy | Numerical and matrix operations |
| SciPy | Linear algebra and linear programming (`linprog` with HiGHS) |
| NetworkX | Connectivity and island detection |
| pandas | Tabular data |
| Plotly | Network diagrams and charts |
| Streamlit | Web interface |
| pytest | Automated testing |
 
Further reading: [Architecture](docs/ARCHITECTURE.md) · [Mathematical model](docs/MATHEMATICAL_MODEL.md) · [Testing](docs/TESTING.md)
 
## Testing
 
```bash
python -m pytest -v
```
 
The 21 automated tests cover the mathematical engine, contingency analysis, corrective recommendations and application behaviour.
 
## Limitations
 
GridSentinel is an educational and demonstrative simulation.
 
- **DC approximation:** assumes a lossless network and ignores voltage magnitudes, reactive power and short-circuit currents.
- **Steady state only:** no transient stability, protection actions or cascading failures.
- **Islanding:** islands are detected but not solved independently.
- **Simplified corrections:** generation costs, ramp rates and response times are not considered.
- **Post-correction security:** corrections are not checked against a further outage.
- **Line ratings:** a corrected line may operate at exactly 100% of its rating.
- **N-1 table:** the dashboard always screens the baseline network, not the current scenario.
- **Network model:** one fixed six-bus system, not validated against field data or commercial tools.
 
## Roadmap
 
- Security-constrained corrective actions that survive an additional outage
- Generator operating costs and ramp-rate constraints
- Import of IEEE test networks and user-defined data
- AC power flow for comparison with the DC approximation
- Independent solutions for each island
- More operational constraints and sensitivity analysis
 
## Acknowledgments
 
Built with NumPy, SciPy, NetworkX, pandas, Plotly, Streamlit and pytest.
 
Developed with assistance from Claude, an AI model by Anthropic, for design exploration, code development and documentation. The implementation and behaviour were reviewed and tested as part of the project workflow.
 
**Team:** Faaiz
 
