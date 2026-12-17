"""Data model and six-bus sample network. ALL DATA IS SIMULATED.

Units: power in MW, reactance in per unit (pu) on S_base (MVA).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

S_BASE_MVA = 100.0


@dataclass(frozen=True)
class Bus:
    id: int
    name: str


@dataclass(frozen=True)
class Generator:
    name: str
    bus: int
    p_mw: float        # scheduled active output
    p_max_mw: float    # capacity (minimum output is taken as 0 MW)
    in_service: bool = True


@dataclass(frozen=True)
class Load:
    name: str
    bus: int
    p_mw: float        # active demand


@dataclass(frozen=True)
class Line:
    name: str
    from_bus: int      # positive flow runs from_bus -> to_bus
    to_bus: int
    x_pu: float        # series reactance
    rating_mw: float   # continuous active-power limit
    in_service: bool = True


@dataclass(frozen=True)
class Network:
    buses: tuple[Bus, ...]
    generators: tuple[Generator, ...]
    loads: tuple[Load, ...]
    lines: tuple[Line, ...]
    slack_bus: int = 1          # preferred angle-reference bus
    s_base_mva: float = S_BASE_MVA

    def __post_init__(self) -> None:
        validate(self)

    @property
    def total_load_mw(self) -> float:
        return sum(d.p_mw for d in self.loads)

    @property
    def total_generation_mw(self) -> float:
        return sum(g.p_mw for g in self.generators if g.in_service)


def validate(net: Network) -> None:
    """Raise ValueError for data that would make results meaningless."""
    ids = [b.id for b in net.buses]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Bus IDs must be present and unique.")
    if net.slack_bus not in ids:
        raise ValueError("Slack bus does not exist.")
    for group in (net.generators, net.loads, net.lines):
        names = [item.name for item in group]
        if len(names) != len(set(names)):
            raise ValueError(f"Duplicate component names: {names}")
    if not (math.isfinite(net.s_base_mva) and net.s_base_mva > 0):
        raise ValueError("S_base must be positive and finite.")
    for g in net.generators:
        values_ok = math.isfinite(g.p_mw) and math.isfinite(g.p_max_mw)
        if g.bus not in ids or not values_ok or not 0 <= g.p_mw <= g.p_max_mw + 1e-6:
            raise ValueError(f"Invalid generator {g.name}.")
    for d in net.loads:
        if d.bus not in ids or not math.isfinite(d.p_mw) or d.p_mw < 0:
            raise ValueError(f"Invalid load {d.name}.")
    for ln in net.lines:
        if ln.from_bus not in ids or ln.to_bus not in ids or ln.from_bus == ln.to_bus:
            raise ValueError(f"Invalid endpoints on line {ln.name}.")
        if not all(math.isfinite(v) and v > 0 for v in (ln.x_pu, ln.rating_mw)):
            raise ValueError(f"Reactance and rating of {ln.name} must be positive.")


def six_bus_network() -> Network:
    """Illustrative, reproducible six-bus case (270 MW load, 500 MW capacity)."""
    lines = [(1, 2, .10, 100), (1, 4, .10, 120), (2, 3, .20, 60),
             (2, 4, .10, 100), (2, 5, .20, 80), (3, 5, .15, 80),
             (3, 6, .10, 90), (4, 5, .20, 60), (5, 6, .20, 60)]
    return Network(
        buses=tuple(Bus(i, f"Bus {i}") for i in range(1, 7)),
        generators=(Generator("G1", 1, 120, 250), Generator("G2", 2, 90, 150),
                    Generator("G3", 3, 60, 100)),
        loads=(Load("D4", 4, 90), Load("D5", 5, 100), Load("D6", 6, 80)),
        lines=tuple(Line(f"L{f}-{t}", f, t, x, float(r)) for f, t, x, r in lines),
    )
