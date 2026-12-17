"""DC power flow: lossless, |V| = 1 pu, small angle differences.

P = B * theta (pu, radians);  F_ij = S_base * (theta_i - theta_j) / x_ij (MW).
Active power only. This is not an AC or short-circuit study.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import networkx as nx
import numpy as np
from scipy import linalg

from .network import Network

BALANCE_TOL_MW = 1e-6
OVERLOAD_TOL_PCT = 1e-4   # absorbs round-off for lines sitting at their limit
WARNING_PCT = 80.0
MAX_CONDITION = 1e12


class Status(str, Enum):
    OK = "OK"
    ISLANDED = "ISLANDED"
    GENERATION_DEFICIT = "GENERATION_DEFICIT"
    UNBALANCED = "UNBALANCED"
    NUMERICAL_ERROR = "NUMERICAL_ERROR"


@dataclass(frozen=True)
class PowerFlowResult:
    """Numerical fields are empty unless status is OK."""
    status: Status
    message: str
    slack_bus: int | None = None
    angles_rad: dict[int, float] = field(default_factory=dict)
    flows_mw: dict[str, float] = field(default_factory=dict)
    loading_pct: dict[str, float] = field(default_factory=dict)
    max_mismatch_mw: float | None = None
    islands: tuple[tuple[int, ...], ...] = ()

    @property
    def overloaded_lines(self) -> list[str]:
        return [n for n, v in self.loading_pct.items() if v > 100 + OVERLOAD_TOL_PCT]

    @property
    def warning_lines(self) -> list[str]:
        return [n for n, v in self.loading_pct.items()
                if WARNING_PCT <= v <= 100 + OVERLOAD_TOL_PCT]


def find_islands(net: Network) -> tuple[tuple[int, ...], ...]:
    """Connected components using in-service lines only."""
    graph = nx.Graph()
    graph.add_nodes_from(b.id for b in net.buses)
    graph.add_edges_from((ln.from_bus, ln.to_bus) for ln in net.lines if ln.in_service)
    return tuple(sorted(tuple(sorted(c)) for c in nx.connected_components(graph)))


def select_slack(net: Network) -> int | None:
    """Preferred slack if it has a live generator, else the largest-capacity bus."""
    capacity: dict[int, float] = {}
    for g in net.generators:
        if g.in_service:
            capacity[g.bus] = capacity.get(g.bus, 0.0) + g.p_max_mw
    if net.slack_bus in capacity:
        return net.slack_bus
    return max(sorted(capacity), key=capacity.__getitem__) if capacity else None


def incidence_matrix(net: Network) -> tuple[np.ndarray, np.ndarray]:
    """A (in-service lines x buses; +1 at from, -1 at to) and susceptances 1/x."""
    index = {b.id: i for i, b in enumerate(net.buses)}
    lines = [ln for ln in net.lines if ln.in_service]
    a = np.zeros((len(lines), len(net.buses)))
    for row, ln in enumerate(lines):
        a[row, index[ln.from_bus]] = 1.0
        a[row, index[ln.to_bus]] = -1.0
    return a, np.array([1.0 / ln.x_pu for ln in lines])


def bus_susceptance_matrix(net: Network) -> np.ndarray:
    """B = A^T diag(1/x) A, ordered like net.buses (pu)."""
    a, b = incidence_matrix(net)
    return a.T @ (b[:, None] * a)


def net_injections_mw(net: Network) -> np.ndarray:
    """Generation minus demand at each bus, ordered like net.buses."""
    index = {b.id: i for i, b in enumerate(net.buses)}
    p = np.zeros(len(net.buses))
    for g in net.generators:
        if g.in_service:
            p[index[g.bus]] += g.p_mw
    for d in net.loads:
        p[index[d.bus]] -= d.p_mw
    return p


def _solve_reduced(matrix: np.ndarray, rhs: np.ndarray) -> np.ndarray:
    """Solve a symmetric positive-definite system; reject ill-conditioning."""
    if matrix.size == 0:               # single-bus network
        return np.zeros_like(rhs)
    # Explicit check: a warnings filter is process-wide and unsafe with threads.
    if not np.linalg.cond(matrix) <= MAX_CONDITION:
        raise linalg.LinAlgError("Susceptance matrix is ill-conditioned.")
    return linalg.solve(matrix, rhs, assume_a="pos")


def ptdf_matrix(net: Network, slack_bus: int) -> np.ndarray:
    """MW on each in-service line per MW injected at a bus, withdrawn at slack.

    Requires a connected network. The slack column is zero.
    """
    if len(find_islands(net)) != 1:
        raise ValueError("PTDF is undefined for an islanded network.")
    a, b = incidence_matrix(net)
    keep = [i for i, bus in enumerate(net.buses) if bus.id != slack_bus]
    d_a = b[:, None] * a[:, keep]
    b_red = a[:, keep].T @ d_a
    h = np.zeros_like(a)
    h[:, keep] = _solve_reduced(b_red, d_a.T).T
    return h


def solve_dc_power_flow(net: Network) -> PowerFlowResult:
    """Solve the network as dispatched. It never rebalances generation silently."""
    islands = find_islands(net)
    if len(islands) > 1:
        return PowerFlowResult(Status.ISLANDED, f"Network splits into {islands}.",
                               islands=islands)
    imbalance = net.total_generation_mw - net.total_load_mw
    if imbalance < -BALANCE_TOL_MW:
        return PowerFlowResult(Status.GENERATION_DEFICIT,
                               f"Generation is {-imbalance:.3f} MW short of load.",
                               islands=islands)
    if imbalance > BALANCE_TOL_MW:
        return PowerFlowResult(Status.UNBALANCED,
                               f"Generation exceeds load by {imbalance:.3f} MW.",
                               islands=islands)
    slack = select_slack(net)
    if slack is None:       # balanced with no generator, so there is no load
        slack = net.slack_bus

    ids = [b.id for b in net.buses]
    keep = [i for i, bus_id in enumerate(ids) if bus_id != slack]
    a, b = incidence_matrix(net)
    b_bus = bus_susceptance_matrix(net)
    p_mw = net_injections_mw(net)
    theta = np.zeros(len(ids))
    try:
        theta[keep] = _solve_reduced(b_bus[np.ix_(keep, keep)],
                                     p_mw[keep] / net.s_base_mva)
    except (linalg.LinAlgError, ValueError) as exc:
        return PowerFlowResult(Status.NUMERICAL_ERROR, f"Solve failed: {exc}",
                               slack, islands=islands)

    flows = net.s_base_mva * b * (a @ theta)
    # Check every bus, including the slack, against Kirchhoff's current law.
    mismatch = float(np.max(np.abs(a.T @ flows - p_mw)))
    if not np.isfinite(theta).all() or not mismatch <= BALANCE_TOL_MW:
        return PowerFlowResult(Status.NUMERICAL_ERROR,
                               f"Power balance check failed ({mismatch} MW).",
                               slack, islands=islands)

    lines = [ln for ln in net.lines if ln.in_service]
    return PowerFlowResult(
        Status.OK, "Solved.", slack,
        angles_rad=dict(zip(ids, theta.tolist())),
        flows_mw={ln.name: float(f) for ln, f in zip(lines, flows)},
        loading_pct={ln.name: float(abs(f) / ln.rating_mw * 100)
                     for ln, f in zip(lines, flows)},
        max_mismatch_mw=mismatch, islands=islands)
