"""Sanity checks on the sizing model. Run pytest from the project folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sizing import night_hours, size_uav  # noqa: E402


def test_equinox_night_is_about_12_hours():
    assert abs(night_hours(52.0, 80) - 12.0) < 0.5


def test_summer_nights_are_shorter_than_winter_nights_in_the_uk():
    assert night_hours(52.0, 172) < 8 < 16 < night_hours(52.0, 355)


def test_more_sunshine_gives_a_lighter_aircraft():
    sunny, _ = size_uav(5.0, 8.0)
    dull, _ = size_uav(4.0, 8.0)
    assert sunny["mass_kg"] < dull["mass_kg"]


def test_uk_midwinter_is_impossible():
    design, _ = size_uav(0.6, 16.5)
    assert design is None


def test_better_solar_cells_reduce_mass():
    _, sens = size_uav(5.0, 7.5)
    assert sens["eta_cells"] < 0          # more efficient cells give a lighter aircraft
    assert sens["m_pay"] > 0              # a heavier payload gives a heavier aircraft


def test_lift_equals_weight():
    d, _ = size_uav(5.0, 7.5)
    lift = 0.5 * 1.1 * d["speed_ms"] ** 2 * d["cl"] * d["wing_area_m2"]
    assert abs(lift / (d["mass_kg"] * 9.81) - 1) < 0.01
