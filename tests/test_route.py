"""tools/route.py plans drivable ground routes over the ground grid (world/terrain)."""
import math

import route
import terrain


def test_route_stays_on_land_and_reaches_the_goal():
    path = route.plan("Terrain1", (13000, 18200), (13300, -6800))
    assert path and math.dist(path[0], (13000, 18200)) < 200 and math.dist(path[-1], (13300, -6800)) < 200
    assert all(terrain.height_at("Terrain1", x, z) > route.MIN_HEIGHT for x, z in path)


def test_route_refuses_when_no_path_is_gentle_enough():
    assert route.plan("Terrain1", (13000, 18200), (13300, -6800), max_slope=0.001) is None


def test_route_command_prints_a_spec_route(capsys):
    assert route.main(["13000", "18200", "13300", "-6800", "--json"]) == 0
    assert capsys.readouterr().out.strip().startswith('[{"x"')


def test_every_leg_stays_under_the_slope_by_the_builds_own_measure():
    path = route.plan("Terrain1", (13300, -6800), (3000, -16500), max_slope=0.15)
    assert path and all(route.grade("Terrain1", a, b) <= 0.15 for a, b in zip(path, path[1:]))
