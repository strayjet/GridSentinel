import numpy as np
import pytest

from src.contingency import run_n1, run_scenario
from src.network import Bus, Generator, Line, Load, Network, six_bus_network
from src.power_flow import (Status, net_injections_mw, ptdf_matrix,
                            solve_dc_power_flow)
from src.recommendations import recommend


def triangle(slack=1):
    return Network(
        buses=(Bus(1, "a"), Bus(2, "b"), Bus(3, "c")),
        generators=(Generator("G", 1, 90, 100),),
        loads=(Load("D", 3, 90),),
        lines=(Line("12", 1, 2, .1, 100), Line("13", 1, 3, .1, 100),
               Line("23", 2, 3, .1, 100)),
        slack_bus=slack)


def test_hand_calculation():
    flows = solve_dc_power_flow(triangle()).flows_mw
    assert flows == pytest.approx({"12": 30, "13": 60, "23": 30})


def test_reference_choice_does_not_change_flows():
    # Bus 2 has no generator, so prefer-slack falls back to the generator bus.
    assert solve_dc_power_flow(triangle(2)).slack_bus == 1
    net = six_bus_network()
    for slack in (1, 2, 3):
        injected = ptdf_matrix(net, slack) @ net_injections_mw(net)
        assert injected == pytest.approx(
            list(solve_dc_power_flow(net).flows_mw.values()))


def test_island_and_deficit_give_no_flows():
    net = six_bus_network()
    island = run_scenario(net, line_outages=["L3-6", "L5-6"])
    assert island.flow.status == Status.ISLANDED and not island.flow.flows_mw
    assert not recommend(island).verified
    short = run_scenario(net, generator_outages=["G1"])
    assert short.flow.status == Status.GENERATION_DEFICIT
    assert short.deficit_mw == pytest.approx(20) and not short.flow.flows_mw


def test_n1_cases_and_remedies():
    results = run_n1(six_bus_network())
    assert len(results) == 12
    for case in results:
        rec = recommend(case)
        assert rec.verified
        assert rec.after.max_mismatch_mw < 1e-6
        assert not rec.after.overloaded_lines


def test_radial_feed_needs_shedding():
    case = run_scenario(six_bus_network(), line_outages=["L3-6"])
    after = recommend(case).network_after
    assert case.network.total_load_mw - after.total_load_mw == pytest.approx(20)


def test_bad_inputs_rejected():
    with pytest.raises(ValueError):
        bad = Line("x", 1, 2, 0.0, 10)
        Network((Bus(1, "a"), Bus(2, "b")), (), (), (bad,))
    with pytest.raises(ValueError):
        run_scenario(six_bus_network(), line_outages=["nope"])
    with pytest.raises(ValueError):
        run_scenario(six_bus_network(), load_factor=float("nan"))


def test_heavy_load_reports_deficit():
    case = run_scenario(six_bus_network(), load_factor=2.0)
    assert case.deficit_mw == pytest.approx(40)
    assert np.isclose(case.network.total_generation_mw, 500)
