# GridSentinel

**An explainable power grid resilience and contingency analysis platform**

Trip a line, watch the power find another path, see which equipment it overloads, and get a correction that has been re-solved before you see it.

> **Disclaimer.** GridSentinel is a research and educational simulation using invented data. It is **not** an operational power-grid protection, control or planning system. Do not use it to make decisions about a real network.

## Problem statement

Losing one line or generator changes flows elsewhere in a network, sometimes pushing healthy equipment past its rating. Students can find this hard to see from equations alone, and a warning without a reason is hard to trust or check.

## Proposed solution

A browser-based model of a six-bus network. It solves the DC power flow for any chosen outage or demand increase, screens every single outage (N-1), and proposes generation changes, shedding load only when needed. Each warning names the line, flow and rating involved.

## Screenshots

| View | Placeholder (save the image under this name) |
|---|---|
| Main dashboard | _Add screenshot:_ `docs/images/dashboard.png` |
| Grid topology | _Add screenshot:_ `docs/images/topology.png` |
| Contingency analysis | _Add screenshot:_ `docs/images/contingency.png` |
| Scenario comparison | _Add screenshot:_ `docs/images/comparison.png` |

## Features

- DC power flow with per-bus power balance checks
- Line outages, generator outages and demand increases (all loads or one bus), singly or combined
- Interactive one-line diagram with loading, flow direction and out-of-service equipment
- N-1 screening of 9 lines and 3 generators, ranked by stated rules
- Island and generation-deficit detection, with no flows shown for unsolved cases
- Two-stage remedial optimisation: minimum load shed, then minimum generation change
- Baseline comparison, worked line-flow equation and a five-step guided demo

## Technical architecture

Python with NumPy and SciPy (linear algebra, HiGHS linear programming via `scipy.optimize.linprog`), NetworkX (connectivity), pandas (tables), Plotly (diagrams and charts), Streamlit (interface) and pytest (tests). Physics lives in `src/`; `app.py` presents it. See [Architecture](docs/ARCHITECTURE.md).

## Mathematical approach

Net bus injections `P` and voltage angles `θ` are related by `P = Bθ`. One reference angle is fixed, the reduced system is solved, and each line carries `F = S_base (θ_i − θ_j) / x_ij`, with `S_base` = 100 MVA. See [Mathematical model](docs/MATHEMATICAL_MODEL.md).

## Installation

Tested with Python 3.12.3. Other versions have not been tested.

```bash
git clone <your-repository-url>
cd <repository-folder>
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Execution

```bash
streamlit run app.py             # opens http://localhost:8501
python -m src.recommendations    # text report of all N-1 cases
```

## Testing

```bash
python -m pytest -v
```

The suite has 21 tests. See [Testing](docs/TESTING.md).

## Sample scenarios

Base case: 270 MW demand, 500 MW capacity, busiest line at 74.2%. All values are model outputs on simulated data.

| Scenario | Result | Proposed correction |
|---|---|---|
| Trip L1-4 | L1-2 at 120.0%, L2-4 at 103.5% | G1 120→100 MW, G3 60→80 MW |
| Trip L2-5 | L4-5 at 102.0% | G1 120→117.14 MW, G3 60→62.86 MW |
| Trip L3-6 | L5-6 at 133.3% | G3 60→40 MW and shed 20 MW at bus 6 |
| Trip G1 | 20 MW generation deficit | Shed 20 MW |
| Trip L3-6 and L5-6 | Bus 6 islanded, 80 MW unsupplied | None computed |
| Demand +30% | No overload, peak 95.6% | None needed |

Where several optimal corrections exist, the solver returns one of them.

## Limitations

- Lossless DC approximation: no voltage magnitudes, reactive power, losses or short-circuit currents.
- Steady state only: no transient stability, protection action or cascading trips.
- Islanded networks are detected but not solved.
- Remedies ignore cost, ramp rates and response time, and are not checked against a further outage. Lines may end at exactly 100%.
- The dashboard's N-1 table always analyses the baseline network.
- One fixed, illustrative six-bus network. It has not been validated against field data or a commercial tool.

## Future improvements

- Security-constrained remedies that stay safe after a further outage
- Generation costs and ramp limits
- Loading standard test cases from files
- AC power-flow comparison to measure the DC approximation error
- Separate solution of each island

## Acknowledgments

Built on the open-source Python, NumPy, SciPy, NetworkX, pandas, Plotly, Streamlit and pytest projects. Developed with assistance from Claude, an AI model by Anthropic, for design, code and documentation.

_Team members: add names and roles here._
