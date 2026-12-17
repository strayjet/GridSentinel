"""Independent review tests. Expected values are derived by hand in the comments."""
import pytest

from src.contingency import run_n1, run_scenario, severity_key
from src.network import Bus, Generator, Line, Load, Network, six_bus_network
from src.power_flow import Status, ptdf_matrix, solve_dc_power_flow
from src.recommendations import recommend


def net(n_buses, gens, loads, lines):
    return Network(
        buses=tuple(Bus(i, str(i)) for i in range(1, n_buses + 1)),
        generators=tuple(Generator(*g) for g in gens),
        loads=tuple(Load(*d) for d in loads),
        lines=tuple(Line(*ln) for ln in lines))


def parallel(x_a=0.2, x_b=0.2, load=80.0, rating=50.0):
    return net(2, [("G", 1, load, 200)], [("D", 2, load)],
               [("A", 1, 2, x_a, rating), ("B", 1, 2, x_b, rating)])


def test_two_bus_analytical():
    # P2 = -50/100 = -0.5 pu; theta2 = P2*x = -0.1 rad; F = 100*0.1/0.2 = 50 MW.
    r = solve_dc_power_flow(net(2, [("G", 1, 50, 100)], [("D", 2, 50)],
                                [("A", 1, 2, 0.2, 100)]))
    assert r.angles_rad == pytest.approx({1: 0.0, 2: -0.1})
    assert r.flows_mw["A"] == pytest.approx(50)
    assert r.loading_pct["A"] == pytest.approx(50)


def test_power_conservation_at_every_bus():
    # Rebuild each bus balance from the Line objects, not the solver's matrices.
    n = six_bus_network()
    r = solve_dc_power_flow(n)
    for bus in n.buses:
        out = sum(r.flows_mw[l.name] for l in n.lines if l.from_bus == bus.id)
        inn = sum(r.flows_mw[l.name] for l in n.lines if l.to_bus == bus.id)
        gen = sum(g.p_mw for g in n.generators if g.bus == bus.id)
        load = sum(d.p_mw for d in n.loads if d.bus == bus.id)
        assert out - inn == pytest.approx(gen - load, abs=1e-9)


def test_zero_load_gives_zero_flows():
    r = solve_dc_power_flow(net(2, [("G", 1, 0, 100)], [], [("A", 1, 2, 0.2, 50)]))
    assert r.status == Status.OK
    assert r.flows_mw["A"] == 0 and set(r.angles_rad.values()) == {0.0}


def test_line_outage_moves_all_flow_to_survivor():
    # Equal parallel lines carry 40 MW each; after losing A, B carries 80 MW.
    assert solve_dc_power_flow(parallel()).flows_mw == pytest.approx(
        {"A": 40, "B": 40})
    case = run_scenario(parallel(), line_outages=["A"])
    assert case.flow.flows_mw == pytest.approx({"B": 80})


def test_disconnected_network():
    case = run_scenario(parallel(), line_outages=["A", "B"])
    assert case.flow.status == Status.ISLANDED
    assert case.flow.islands == ((1,), (2,))
    assert not case.flow.flows_mw


def test_overloaded_line():
    # 80 MW on a 50 MW line: 160 %, 30 MW excess. Only shedding can help.
    case = run_scenario(parallel(), line_outages=["A"])
    assert case.flow.overloaded_lines == ["B"]
    assert case.max_loading_pct == pytest.approx(160)
    assert case.excess_mw == pytest.approx(30)
    after = recommend(case).network_after
    assert after.total_load_mw == pytest.approx(50)


def test_contingency_ranking():
    # G1: 20 MW deficit. Excess MW: L1-4 23.5, L3-6 20, G3 3.2, L2-5 1.2.
    ranked = run_n1(six_bus_network())
    assert [c.name for c in ranked[:5]] == [
        "Outage G1", "Outage L1-4", "Outage L3-6", "Outage G3", "Outage L2-5"]


# --- Regression tests for defects found in review ---

def test_islanding_cases_rank_by_stranded_load():
    # Losing radial line Z strands 90 MW; losing radial line A strands 1 MW.
    n = net(3, [("G", 1, 91, 200)], [("S", 2, 1), ("L", 3, 90)],
            [("A", 1, 2, 0.1, 100), ("Z", 1, 3, 0.1, 100)])
    cases = [run_scenario(n, line_outages=[x]) for x in ("A", "Z")]
    assert [c.name for c in sorted(cases, key=severity_key)] == [
        "Outage Z", "Outage A"]
    assert cases[1].deficit_mw == pytest.approx(90)


def test_no_redispatch_across_islands():
    # G2 is lost and bus 2 is cut off: G1 cannot send power to the other island.
    n = net(2, [("G1", 1, 50, 200), ("G2", 2, 50, 100)],
            [("D1", 1, 50), ("D2", 2, 50)], [("A", 1, 2, 0.1, 100)])
    case = run_scenario(n, line_outages=["A"], generator_outages=["G2"])
    assert case.network.generators[0].p_mw == 50
    assert case.deficit_mw == pytest.approx(50)


def test_shedding_is_strictly_last_resort():
    # Moving 50 MW from G1 to G2 clears a 0.025 MW overload without shedding.
    n = net(3, [("G1", 1, 100, 200), ("G2", 2, 0, 100)], [("D", 3, 100)],
            [("13", 1, 3, 0.1, 50), ("12", 1, 2, 0.0001, 200),
             ("23", 2, 3, 0.1, 60)])
    after = recommend(run_scenario(n)).network_after
    assert after.total_load_mw == pytest.approx(100)


def test_dead_network_with_no_load_is_not_a_numerical_error():
    n = net(2, [("G", 1, 0, 100)], [], [("A", 1, 2, 0.2, 50)])
    case = run_scenario(n, generator_outages=["G"])
    assert case.flow.status == Status.OK and case.flow.flows_mw["A"] == 0


def test_n1_flows_match_outage_distribution_factors():
    # Independent method: F_l' = F_l + LODF_lk * F_k, from the intact network.
    n = six_bus_network()
    base = solve_dc_power_flow(n)
    h = ptdf_matrix(n, 1)
    for k, out in enumerate(n.lines):
        transfer = h[:, out.from_bus - 1] - h[:, out.to_bus - 1]
        after = run_scenario(n, line_outages=[out.name]).flow.flows_mw
        for i, line in enumerate(n.lines):
            if i != k:
                lodf = transfer[i] / (1 - transfer[k])
                expected = base.flows_mw[line.name] + lodf * base.flows_mw[out.name]
                assert after[line.name] == pytest.approx(expected, abs=1e-8)
