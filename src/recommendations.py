"""Explainable, verified remedial actions (redispatch, then load shedding)."""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy import linalg
from scipy.optimize import linprog

from .contingency import ScenarioResult, run_n1
from .network import Network, six_bus_network
from .power_flow import (PowerFlowResult, Status, ptdf_matrix, select_slack,
                         solve_dc_power_flow)

SHED_SLACK_MW = 1e-7    # solver round-off allowed in the second stage
ACTION_TOL_MW = 1e-5


@dataclass(frozen=True)
class Recommendation:
    warnings: list[str]
    actions: list[str]
    verified: bool                          # actions re-solved with no overload
    after: PowerFlowResult | None = None
    network_after: Network | None = None


def _describe(s: ScenarioResult) -> list[str]:
    """State each violation using calculated values only."""
    flow, out = s.flow, []
    if s.deficit_mw:
        out.append(f"{s.name}: load exceeds available capacity by {s.deficit_mw:.1f} MW.")
    if flow.status == Status.ISLANDED:
        for island in flow.islands:
            load = sum(d.p_mw for d in s.network.loads if d.bus in island)
            cap = sum(g.p_max_mw for g in s.network.generators
                      if g.in_service and g.bus in island)
            out.append(f"{s.name}: island with buses {list(island)} has "
                       f"{load:.1f} MW load and {cap:.1f} MW capacity.")
    for ln in s.network.lines:
        if ln.name in flow.overloaded_lines or ln.name in flow.warning_lines:
            f = flow.flows_mw[ln.name]
            start, end = (ln.from_bus, ln.to_bus) if f >= 0 else (ln.to_bus, ln.from_bus)
            level = "OVERLOAD" if ln.name in flow.overloaded_lines else "Warning"
            out.append(f"{level} after {s.name}: {ln.name} carries {abs(f):.1f} MW "
                       f"from bus {start} to bus {end}, "
                       f"{flow.loading_pct[ln.name]:.1f}% of its "
                       f"{ln.rating_mw:.0f} MW rating.")
    return out


def recommend(s: ScenarioResult) -> Recommendation:
    """Respect all ratings with minimum shedding, then minimum redispatch."""
    warnings = _describe(s)
    status, net = s.flow.status, s.network
    if status == Status.OK and not s.flow.overloaded_lines:
        return Recommendation(warnings, ["No corrective action required."], True,
                              s.flow, net)
    if status not in (Status.OK, Status.GENERATION_DEFICIT):
        return Recommendation(warnings + [s.flow.message], [
            "No numerical remedy: this model does not solve this case."], False)

    slack = select_slack(net)
    if slack is None:
        return Recommendation(warnings, ["No generator is in service."], False)

    lines = [ln for ln in net.lines if ln.in_service]
    gens = [g for g in net.generators if g.in_service]
    loads = list(net.loads)
    ng, nd = len(gens), len(loads)
    index = {b.id: i for i, b in enumerate(net.buses)}
    try:
        h = ptdf_matrix(net, slack)
    except linalg.LinAlgError as exc:
        return Recommendation(warnings, [f"No numerical remedy: {exc}"], False)
    hg = h[:, [index[g.bus] for g in gens]]
    hd = h[:, [index[d.bus] for d in loads]]
    demand = np.array([d.p_mw for d in loads])
    rating = np.array([ln.rating_mw for ln in lines])
    pg0 = np.array([g.p_mw for g in gens])

    # Variables: [Pg (ng), shed (nd), t (ng)], where t >= |Pg - Pg0|.
    zero = np.zeros((len(lines), ng))
    eye, gap = np.eye(ng), np.zeros((ng, nd))
    a_ub = np.vstack([np.hstack([hg, hd, zero]),       #  F <= rating
                      np.hstack([-hg, -hd, zero]),     # -F <= rating
                      np.hstack([eye, gap, -eye]),     #  Pg - t <= Pg0
                      np.hstack([-eye, gap, -eye])])   # -Pg - t <= -Pg0
    b_ub = np.r_[rating + hd @ demand, rating - hd @ demand, pg0, -pg0]
    a_eq = np.r_[np.ones(ng + nd), np.zeros(ng)][None, :]
    bounds = ([(0, g.p_max_mw) for g in gens] + [(0, d) for d in demand]
              + [(0, None)] * ng)
    # Stage 1: minimise load shed. Stage 2: keep that shed, minimise redispatch.
    shed_row = np.r_[np.zeros(ng), np.ones(nd), np.zeros(ng)]
    options = dict(A_eq=a_eq, b_eq=[demand.sum()], bounds=bounds, method="highs")
    res = linprog(shed_row, A_ub=a_ub, b_ub=b_ub, **options)
    if res.success:
        move_cost = np.r_[np.zeros(ng + nd), np.ones(ng)]
        res = linprog(move_cost, A_ub=np.vstack([a_ub, shed_row]),
                      b_ub=np.r_[b_ub, res.fun + SHED_SLACK_MW], **options)
    if not res.success:
        return Recommendation(warnings, [f"Optimiser failed: {res.message}"], False)

    pg = np.clip(res.x[:ng], 0, [g.p_max_mw for g in gens])
    shed = np.clip(res.x[ng:ng + nd], 0, demand)
    new_p = dict(zip((g.name for g in gens), pg.tolist()))
    after_net = replace(
        net,
        generators=tuple(replace(g, p_mw=new_p[g.name]) if g.in_service else g
                         for g in net.generators),
        loads=tuple(replace(d, p_mw=d.p_mw - float(x)) for d, x in zip(loads, shed)))
    after = solve_dc_power_flow(after_net)
    verified = after.status == Status.OK and not after.overloaded_lines
    if not verified:
        return Recommendation(warnings, ["Proposed correction failed verification."],
                              False, after)

    actions = []
    for g, new, old in zip(gens, pg, pg0):
        if abs(new - old) > ACTION_TOL_MW:
            verb = "Raise" if new > old else "Lower"
            actions.append(f"{verb} {g.name} (bus {g.bus}) from {old:.2f} "
                           f"to {new:.2f} MW.")
    for d, x in zip(loads, shed):
        if x > ACTION_TOL_MW:
            actions.append(f"Shed {x:.2f} MW of load at bus {d.bus} (last resort).")
    for ln in lines:
        if ln.name in s.flow.overloaded_lines:
            actions.append(f"Verified effect on {ln.name}: {s.flow.loading_pct[ln.name]:.1f}% "
                           f"-> {after.loading_pct[ln.name]:.1f}%.")
    return Recommendation(warnings, actions, True, after, after_net)


if __name__ == "__main__":
    print("SIMULATED DATA - DC approximation - ranked N-1 results")
    for rank, case in enumerate(run_n1(six_bus_network()), 1):
        rec = recommend(case)
        print(f"\n{rank}. {case.name} [{case.flow.status.value}]")
        for text in rec.warnings + rec.actions:
            print("  -", text)
