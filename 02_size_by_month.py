"""Step 2: how big must a solar UAV be to fly day and night, month by month?

1. For each month, the design day is the 20th-percentile sunshine day at the site (the
   aircraft must keep flying on about 4 days in 5) with the month's longest night.
2. GPkit finds the lightest aircraft for each design day, or proves none exists.
3. The aircraft sized for June is then flown, on paper, through every real day of the
   record to see on what share of days each month it could stay up for 24 hours.

Run:  python 02_size_by_month.py   (after 01_download_power.py)
"""
import json

import numpy as np
import pandas as pd

import config
from plotstyle import BLUE, INK_2, MONTHS, plt
from sizing import Assumptions, night_hours, size_uav


def design_days(df):
    rows = []
    for m in range(1, 13):
        H = df.loc[df.index.month == m, "ALLSKY_SFC_SW_DWN"].dropna()
        days = pd.date_range(f"2023-{m:02d}-01", periods=pd.Timestamp(2023, m, 1).days_in_month)
        longest_night = float(night_hours(config.LATITUDE, days.day_of_year.values).max())
        rows.append({"month": m, "design_kwh_m2": float(np.percentile(H, config.DESIGN_DAY_PERCENTILE)),
                     "median_kwh_m2": float(H.median()), "night_h": longest_night})
    return pd.DataFrame(rows)


def availability(df, design, a):
    """Share of real days in each month on which a fixed aircraft can fly 24 h."""
    P_tot = design["power_w"] + a.avionics_w
    doy = df.index.day_of_year.values
    t_night = night_hours(config.LATITUDE, doy) * 3600
    t_day = 86400 - t_night
    collected = a.eta_cells * design["cell_area_m2"] * df["ALLSKY_SFC_SW_DWN"].values * 3.6e6
    needed = P_tot * (t_day + t_night / a.eta_batt)
    battery_ok = design["battery_kg"] * a.battery_wh_per_kg * 3600 >= P_tot * t_night / a.eta_batt
    ok = pd.Series((collected >= needed) & battery_ok, index=df.index)
    return ok[df["ALLSKY_SFC_SW_DWN"].notna()].groupby(lambda d: d.month).mean() * 100


def main():
    config.RESULTS_DIR.mkdir(exist_ok=True)
    df = pd.read_csv(config.POWER_FILE, index_col="date", parse_dates=True)
    a = Assumptions()
    table = design_days(df)
    designs, sensitivities = {}, {}
    for i, row in table.iterrows():
        d, s = size_uav(row.design_kwh_m2, row.night_h, a)
        designs[row.month], sensitivities[row.month] = d, s
        for k in ("mass_kg", "span_m", "power_w", "battery_kg"):
            table.loc[i, k] = d[k] if d else np.nan
    table.to_csv(config.RESULTS_DIR / "sizing_by_month.csv", index=False)
    print(table.round(2).to_string(index=False))

    base = designs[config.DESIGN_MONTH]
    avail = availability(df, base, a)

    # Chart 1: mass needed per month
    fig, ax = plt.subplots(figsize=(8, 4.5))
    feasible = table["mass_kg"].notna()
    ax.bar(table.month[feasible], table.mass_kg[feasible], color=BLUE, width=0.6)
    for m in table.month[~feasible]:
        ax.text(m, 0.5, "no design\npossible", ha="center", va="bottom", fontsize=8, color=INK_2)
    ax.set_xticks(range(1, 13), MONTHS)
    ax.grid(axis="x", visible=False)
    ax.set(ylabel="Lightest aircraft that can fly 24 h (kg)",
           title=f"Solar UAV mass needed to fly day and night, {config.LATITUDE:.0f}°N")
    fig.tight_layout(); fig.savefig(config.RESULTS_DIR / "mass_by_month.png"); plt.close(fig)

    # Chart 2: availability of the June-sized aircraft
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(avail.index, avail.values, color=BLUE, width=0.6)
    ax.set_xticks(range(1, 13), MONTHS); ax.set_ylim(0, 100)
    ax.grid(axis="x", visible=False)
    ax.set(ylabel="Days it could fly 24 h (%)",
           title=f"The {MONTHS[config.DESIGN_MONTH - 1]}-sized aircraft ({base['mass_kg']:.1f} kg, "
                 f"{base['span_m']:.1f} m span) across {config.START_YEAR}-{config.END_YEAR}")
    fig.tight_layout(); fig.savefig(config.RESULTS_DIR / "availability_by_month.png"); plt.close(fig)

    # Chart 3: which assumptions drive the mass (GP sensitivities, design month)
    labels = {"V_min": "minimum speed", "eta_cells": "solar cell efficiency", "H": "sunshine per day",
              "eta_prop": "propulsion efficiency", "CD0": "zero-lift drag", "e_batt": "battery energy per kg",
              "m_pay": "payload mass", "k_area": "structure mass per m²", "t_night": "night length",
              "P_av": "avionics power", "eta_batt": "battery efficiency", "rho": "air density",
              "k_cells": "solar cell mass per m²", "e": "span efficiency", "k_span": "spar mass per m"}
    s = pd.Series({labels.get(k, k): v for k, v in sensitivities[config.DESIGN_MONTH].items()
                   if k in labels and abs(v) > 1e-3}).sort_values(key=abs).tail(10)
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ax.barh(s.index, s.values, color=BLUE, height=0.6)
    ax.axvline(0, color=INK_2, linewidth=1); ax.grid(axis="y", visible=False)
    ax.set(xlabel="% change in aircraft mass for a 1 % increase",
           title=f"What drives the mass ({MONTHS[config.DESIGN_MONTH - 1]} design)")
    fig.tight_layout(); fig.savefig(config.RESULTS_DIR / "sensitivities.png"); plt.close(fig)

    summary = {"design_month": MONTHS[config.DESIGN_MONTH - 1],
               "design": {k: round(v, 3) for k, v in base.items()},
               "feasible_months": [MONTHS[m - 1] for m in table.month[feasible]],
               "availability_pct": {MONTHS[m - 1]: round(float(v), 1) for m, v in avail.items()},
               "mass_sensitivity_pct_per_pct": {k: round(float(v), 2) for k, v in s.sort_values(key=abs, ascending=False).items()}}
    (config.RESULTS_DIR / "sizing_summary.json").write_text(json.dumps(summary, indent=2))
    print("\nJune-sized aircraft, share of days it could fly 24 h:",
          {MONTHS[m - 1]: f"{v:.0f}%" for m, v in avail.items()})


if __name__ == "__main__":
    main()
