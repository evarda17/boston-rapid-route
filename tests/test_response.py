import numpy as np

from rapidroute import (AMBULANCE, ResponseModel, Router, Station, best_extra_ambulance, practice_grid,
                        simulate, travel_matrix)

NO_DELAY = {"call_handling_s": (0, 0, 0.01), "turnout_s": (0, 0, 0.01)}


def _setup():
    r = Router(practice_grid(), None, AMBULANCE)
    nodes, T = travel_matrix(r, [Station("A", 13), Station("B", 130)])
    return r, nodes, T


def test_no_delays_and_no_busy_units_equals_travel_time():
    _, _, T = _setup()
    t = simulate(T, [1, 1], ResponseModel(busy_prob=0, **NO_DELAY))
    assert np.allclose(np.median(t, axis=0), T.min(axis=0), atol=0.05)


def test_handling_time_makes_responses_slower():
    _, _, T = _setup()
    assert np.median(simulate(T, [1, 1], ResponseModel(busy_prob=0))) > np.median(T.min(axis=0)) + 90


def test_busier_ambulances_lower_the_chance_of_arriving_in_time():
    _, _, T = _setup()
    share = [(simulate(T, [1, 1], ResponseModel(busy_prob=b)) <= 240).mean() for b in (0.1, 0.5)]
    assert share[1] < share[0]


def test_more_ambulances_at_a_station_help():
    _, _, T = _setup()
    one, three = [(simulate(T, [n, n]) <= 240).mean() for n in (1, 3)]
    assert three > one


def test_everything_busy_means_nobody_arrives():
    _, _, T = _setup()
    assert np.isinf(simulate(T, [1, 1], ResponseModel(busy_prob=1.0))).all()


def test_extra_ambulance_improves_coverage():
    r, nodes, T = _setup()
    node, gain = best_extra_ambulance(r, simulate(T, [1, 1]), nodes, 240, sample=20)
    assert node in r.G and gain > 0
