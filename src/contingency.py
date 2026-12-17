"""Scenario injection, redispatch, N-1 analysis and severity ranking."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace

from .network import Network
from .power_flow import (BALANCE_TOL_MW, PowerFlowResult, Status,
                         find_islands, solve_dc_power_flow)


@dataclass(frozen=True)
class ScenarioResult:
    name: str
    network: Network          # post-event, post-redispatch copy
    flow: PowerFlowResult
    deficit_mw: float         # load exceeding remaining capacity
    excess_mw: float          # sum of max(0, |flow| - rating)
    max_loading_pct: float | None


def _switch_off(items: tuple, names: set[str], kind: str, **changes) -> tuple:
    available = {i.name for i in items if i.in_service}
    if names - available:
        raise ValueError(f"Unknown or already outaged {kind}: {names - available}")
    return tuple(replace(i, in_service=False, **changes) if i.name in names else i
                 for i in items)


def apply_line_outage(net: Network, *names: str) -> Network:
    return replace(net, lines=_switch_off(net.lines, set(names), "line"))


def apply_generator_outage(net: Network, *names: str) -> Network:
    return replace(net, generators=_switch_off(
        net.generators, set(names), "generator", p_mw=0.0))


def apply_load_increase(net: Network, factor: float, bus: int | None = None) -> Network:
    """Multiply all loads, or those at one bus, by factor >= 1."""
    if not factor >= 1:
        raise ValueError("Load factor must be at least 1.")
    if bus is not None and bus not in {d.bus for d in net.loads}:
        raise ValueError(f"No load at bus {bus}.")
    return replace(net, loads=tuple(
        replace(d, p_mw=d.p_mw * factor) if bus in (None, d.bus) else d
        for d in net.loads))


def redispatch(net: Network) -> tuple[Network, float]:
    """Cover missing generation in proportion to each unit's headroom.

    Returns (network, deficit_mw). With a deficit, all units go to capacity.
    """
    needed = net.total_load_mw - net.total_generation_mw
    if needed <= BALANCE_TOL_MW:
        return net, 0.0
    headroom = sum(g.p_max_mw - g.p_mw for g in net.generators if g.in_service)
    share = min(1.0, needed / headroom) if headroom > 0 else 0.0
    gens = tuple(
        replace(g, p_mw=min(g.p_max_mw, g.p_mw + share * (g.p_max_mw - g.p_mw)))
        if g.in_service else g for g in net.generators)
    deficit = needed - headroom
    return replace(net, generators=gens), deficit if deficit > BALANCE_TOL_MW else 0.0


def island_shortfall_mw(net: Network, islands: tuple) -> float:
    """Load that cannot be supplied, summed island by island."""
    total = 0.0
    for island in islands:
        load = sum(d.p_mw for d in net.loads if d.bus in island)
        capacity = sum(g.p_max_mw for g in net.generators
                       if g.in_service and g.bus in island)
        total += max(0.0, load - capacity)
    return total


def run_scenario(net: Network, *, line_outages: Iterable[str] = (),
                 generator_outages: Iterable[str] = (), load_factor: float = 1.0,
                 load_bus: int | None = None, name: str | None = None) -> ScenarioResult:
    """Apply any combination of events to a copy of net, redispatch and solve."""
    lines, gens = tuple(line_outages), tuple(generator_outages)
    case = apply_load_increase(net, load_factor, load_bus)
    case = apply_generator_outage(apply_line_outage(case, *lines), *gens)
    islands = find_islands(case)
    if len(islands) > 1:      # power cannot cross islands, so do not redispatch
        deficit = island_shortfall_mw(case, islands)
    else:
        case, deficit = redispatch(case)
    flow = solve_dc_power_flow(case)
    excess = sum(max(0.0, abs(flow.flows_mw[ln.name]) - ln.rating_mw)
                 for ln in case.lines if ln.name in flow.overloaded_lines)
    if name is None:
        parts = [f"Outage {x}" for x in lines + gens]
        if load_factor != 1:
            where = "all buses" if load_bus is None else f"bus {load_bus}"
            parts.append(f"Load x{load_factor:g} at {where}")
        name = ", ".join(parts) or "Base case"
    return ScenarioResult(name, case, flow, deficit, excess,
                          max(flow.loading_pct.values(), default=None))


def severity_key(s: ScenarioResult) -> tuple:
    """Sort key, most severe first. No weighted scores:
    1) islanded or unsolvable, 2) deficit MW, 3) excess line MW,
    4) maximum loading, then name for a stable order.
    """
    unsolved = s.flow.status not in (Status.OK, Status.GENERATION_DEFICIT)
    return (not unsolved, -round(s.deficit_mw, 6),
            -round(s.excess_mw, 6), -round(s.max_loading_pct or 0.0, 6), s.name)


def run_n1(net: Network) -> list[ScenarioResult]:
    """Outage each in-service line and generator once; return ranked results."""
    if solve_dc_power_flow(net).status != Status.OK:
        raise ValueError("N-1 analysis requires a solvable base case.")
    cases = [run_scenario(net, line_outages=[ln.name])
             for ln in net.lines if ln.in_service]
    cases += [run_scenario(net, generator_outages=[g.name])
              for g in net.generators if g.in_service]
    return sorted(cases, key=severity_key)
