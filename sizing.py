"""Conceptual sizing of a solar electric UAV that flies through the night, as a geometric program.

Why geometric programming (GP)?  Aircraft sizing relations are mostly products and powers
of variables (lift = 1/2 rho V^2 CL S, power = drag x speed, ...). Written in that form the
problem is convex after taking logs, so the solver finds the global optimum or proves that
no design exists. It also returns sensitivities: how much the optimum moves per 1 % change
in each assumption, which ranks the technologies that matter most.

The model (steady level flight at one altitude, one design day):
  lift = weight                 W <= 1/2 rho V^2 CL S
  drag polar                    CD >= CD0 + CL^2 / (pi e AR)
  power for level flight        P >= 1/2 rho V^3 CD S / eta_prop
  24 hour energy balance        eta_cells A H >= (P + P_av) (t_day + t_night / eta_batt)
  battery carries the night     m_batt e_batt >= (P + P_av) t_night / eta_batt
  weight buildup                W >= g (m_pay + m_struct + m_batt + m_cells + m_motor)
H = the day's solar energy per m^2 (from NASA POWER); t_night from latitude and date.
"""
from dataclasses import dataclass

import numpy as np
from gpkit import Model, Variable
from gpkit.exceptions import Infeasible


@dataclass
class Assumptions:
    """Technology and mission assumptions. Each value is a stated assumption, not a measurement."""
    payload_kg: float = 0.5            # camera and avionics box
    avionics_w: float = 8.0            # autopilot, radio, camera
    air_density: float = 1.1           # kg/m^3, roughly 1 km altitude
    cd0: float = 0.02                  # zero lift drag coefficient, clean airframe like a sailplane
    oswald_e: float = 0.9              # span efficiency
    cl_max_cruise: float = 1.0         # margin below stall
    eta_prop: float = 0.65             # propeller x motor x controller
    eta_cells: float = 0.20            # solar cells, including wiring losses
    cell_fill: float = 0.8             # fraction of wing area covered by cells
    cell_kg_per_m2: float = 0.45       # encapsulated cells
    struct_kg_per_m2: float = 1.2      # wing and fuselage per m^2 of wing
    struct_kg_per_m: float = 0.15      # extra spar mass per metre of span
    battery_wh_per_kg: float = 250.0   # Li-ion, pack level
    eta_batt: float = 0.9              # charge/discharge round trip
    motor_w_per_kg: float = 1500.0
    min_speed_ms: float = 10.0         # must fly faster than typical winds aloft
    max_aspect_ratio: float = 30.0


def night_hours(latitude_deg, day_of_year):
    """Hours between sunset and sunrise (simple solar declination formula, from the 2025 notebook)."""
    decl = np.radians(23.44 * np.cos(np.radians((360 / 365) * (day_of_year + 10))))
    cos_ha = np.clip(-np.tan(np.radians(latitude_deg)) * np.tan(-decl), -1, 1)
    daylight = 2 * np.degrees(np.arccos(cos_ha)) / 15
    return 24 - daylight


def build_model(solar_kwh_per_m2_day, night_h, a=Assumptions()):
    # Fixed values (GPkit "constants"): Variables given a value
    g = Variable("g", 9.81, "m/s^2", "gravity")
    rho = Variable("rho", a.air_density, "kg/m^3", "air density")
    H = Variable("H", solar_kwh_per_m2_day * 3.6e6, "J/m^2", "solar energy per m^2 per day")
    t_night = Variable("t_night", night_h * 3600, "s", "night length")
    t_day = Variable("t_day", (24 - night_h) * 3600, "s", "day length")
    m_pay = Variable("m_pay", a.payload_kg, "kg", "payload mass")
    P_av = Variable("P_av", a.avionics_w, "W", "avionics power")
    CD0 = Variable("CD0", a.cd0, "-", "zero lift drag coefficient")
    e = Variable("e", a.oswald_e, "-", "span efficiency")
    eta_prop = Variable("eta_prop", a.eta_prop, "-", "propulsion efficiency")
    eta_cells = Variable("eta_cells", a.eta_cells, "-", "solar cell efficiency")
    eta_batt = Variable("eta_batt", a.eta_batt, "-", "battery round trip efficiency")
    e_batt = Variable("e_batt", a.battery_wh_per_kg * 3600, "J/kg", "battery specific energy")
    k_cells = Variable("k_cells", a.cell_kg_per_m2, "kg/m^2", "solar cell areal mass")
    k_area = Variable("k_area", a.struct_kg_per_m2, "kg/m^2", "structure mass per wing area")
    k_span = Variable("k_span", a.struct_kg_per_m, "kg/m", "spar mass per span")
    k_motor = Variable("k_motor", a.motor_w_per_kg, "W/kg", "motor power per kg")
    V_min = Variable("V_min", a.min_speed_ms, "m/s", "minimum cruise speed")

    # Design variables chosen by the optimiser
    W = Variable("W", "N", "total weight")
    S = Variable("S", "m^2", "wing area")
    b = Variable("b", "m", "wing span")
    V = Variable("V", "m/s", "cruise speed")
    CL = Variable("CL", "-", "lift coefficient")
    CD = Variable("CD", "-", "drag coefficient")
    P = Variable("P", "W", "power for level flight")
    A = Variable("A", "m^2", "solar cell area")
    m_batt = Variable("m_batt", "kg", "battery mass")

    constraints = [
        W <= 0.5 * rho * V**2 * CL * S,
        CD >= CD0 + CL**2 * S / (np.pi * e * b**2),
        P >= 0.5 * rho * V**3 * CD * S / eta_prop,
        eta_cells * A * H >= (P + P_av) * (t_day + t_night / eta_batt),
        m_batt * e_batt >= (P + P_av) * t_night / eta_batt,
        A <= a.cell_fill * S,
        W >= g * (m_pay + k_area * S + k_span * b + m_batt + k_cells * A + P / k_motor),
        CL <= a.cl_max_cruise,
        V >= V_min,
        b**2 <= a.max_aspect_ratio * S,
    ]
    return Model(W, constraints)


def size_uav(solar_kwh_per_m2_day, night_h, a=Assumptions()):
    """Lightest UAV that flies 24 h on this design day. Returns (design dict, sensitivities) or (None, None)."""
    model = build_model(solar_kwh_per_m2_day, night_h, a)
    try:
        sol = model.solve(verbosity=0)
    except Infeasible:                  # the solver proved no aircraft can do this mission
        return None, None
    v = {k.name: float(np.squeeze(val)) for k, val in sol["variables"].items()}
    design = {"mass_kg": v["W"] / 9.81, "span_m": v["b"], "wing_area_m2": v["S"], "speed_ms": v["V"],
              "power_w": v["P"], "battery_kg": v["m_batt"], "cell_area_m2": v["A"],
              "aspect_ratio": v["b"] ** 2 / v["S"], "cl": v["CL"], "cd": v["CD"]}
    sens = {k.name: float(np.squeeze(s)) for k, s in sol["sensitivities"]["variables"].items()}
    return design, sens
