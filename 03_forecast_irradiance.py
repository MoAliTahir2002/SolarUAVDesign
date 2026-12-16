"""Step 3: forecast tomorrow's sunshine from today's weather, and be honest about how well it works.

A mission planner wants to know tonight whether tomorrow will charge the batteries.
The models predict tomorrow's daily solar energy (kWh/m^2) from today's and yesterday's
measurements. Every model is compared with two simple baselines:
  - persistence: tomorrow will be like today,
  - climatology: tomorrow will be like the average of that date in past years.
A model is only useful if it beats both.

Data are split by time, never shuffled: train 2001-2018, tune 2019-2020, test 2021-2024.
Shuffling would let the model "see the future" through neighbouring days.

Run:  python 03_forecast_irradiance.py   (after 01_download_power.py)
"""
import json

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import config
from plotstyle import AQUA, BLUE, INK_2, ORANGE, plt

TARGET = "sun_tomorrow"


def build_features(df):
    f = pd.DataFrame(index=df.index)
    f["sun_today"] = df["ALLSKY_SFC_SW_DWN"]
    f["sun_yesterday"] = df["ALLSKY_SFC_SW_DWN"].shift(1)
    f["clearness_today"] = df["ALLSKY_KT"]
    f["cloud_today"] = df["CLOUD_AMT"]
    f["temp_today"] = df["T2M"]
    f["humidity_today"] = df["RH2M"]
    f["wind_today"] = df["WS10M"]
    f["rain_today"] = df["PRECTOTCORR"]
    f["pressure_today"] = df["PS"]
    f["pressure_change"] = df["PS"] - df["PS"].shift(1)     # falling pressure often means cloud is coming
    tomorrow = df.index + pd.Timedelta(days=1)
    f["season_sin"] = np.sin(2 * np.pi * tomorrow.day_of_year / 365.25)
    f["season_cos"] = np.cos(2 * np.pi * tomorrow.day_of_year / 365.25)
    f[TARGET] = df["ALLSKY_SFC_SW_DWN"].shift(-1)
    return f


def climatology(df, train_mask):
    """Average sunshine for each day of the year over the training years, smoothed over 15 days."""
    train = df.loc[train_mask, "ALLSKY_SFC_SW_DWN"]
    by_day = train.groupby(train.index.day_of_year).mean().reindex(range(1, 367)).interpolate()
    padded = pd.concat([by_day.iloc[-7:], by_day, by_day.iloc[:7]])
    smooth = padded.rolling(15, center=True).mean().iloc[7:-7]
    tomorrow = (df.index + pd.Timedelta(days=1)).day_of_year
    return pd.Series(smooth.loc[tomorrow].values, index=df.index)


def metrics(y, pred):
    return {"mae": mean_absolute_error(y, pred), "rmse": mean_squared_error(y, pred) ** 0.5, "r2": r2_score(y, pred)}


def main():
    config.RESULTS_DIR.mkdir(exist_ok=True)
    df = pd.read_csv(config.POWER_FILE, index_col="date", parse_dates=True)
    feats = build_features(df)
    years = feats.index.year
    train_mask = years <= config.TRAIN_END_YEAR
    feats["climatology"] = climatology(df, train_mask)
    feats = feats.dropna()
    years = feats.index.year
    train = feats[years <= config.TRAIN_END_YEAR]
    valid = feats[(years > config.TRAIN_END_YEAR) & (years <= config.VALIDATION_END_YEAR)]
    test = feats[years > config.VALIDATION_END_YEAR]
    X_cols = [c for c in feats.columns if c != TARGET]

    models = {
        "Linear (ridge)": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "Random forest": RandomForestRegressor(n_estimators=400, min_samples_leaf=5,
                                               random_state=config.RANDOM_SEED, n_jobs=-1),
        "Neural network (MLP)": make_pipeline(StandardScaler(), MLPRegressor(
            hidden_layer_sizes=(32, 16), alpha=1e-3, early_stopping=True,
            max_iter=2000, random_state=config.RANDOM_SEED)),
    }
    rows, preds = [], {}
    for name, ref in [("Persistence (baseline)", "sun_today"), ("Climatology (baseline)", "climatology")]:
        preds[name] = test[ref].values
        rows.append({"model": name, "valid_mae": mean_absolute_error(valid[TARGET], valid[ref]),
                     **metrics(test[TARGET], test[ref])})
    for name, model in models.items():
        model.fit(train[X_cols], train[TARGET])
        preds[name] = model.predict(test[X_cols])
        rows.append({"model": name, "valid_mae": mean_absolute_error(valid[TARGET], model.predict(valid[X_cols])),
                     **metrics(test[TARGET], preds[name])})

    table = pd.DataFrame(rows)
    clim_mae = table.loc[table.model == "Climatology (baseline)", "mae"].item()
    pers_mae = table.loc[table.model == "Persistence (baseline)", "mae"].item()
    table["skill_vs_climatology_pct"] = (1 - table["mae"] / clim_mae) * 100
    table["skill_vs_persistence_pct"] = (1 - table["mae"] / pers_mae) * 100
    table = table.sort_values("valid_mae").reset_index(drop=True)   # choose by validation, report on test
    table.to_csv(config.RESULTS_DIR / "forecast_comparison.csv", index=False)
    print(table.round(3).to_string(index=False))

    best = table.loc[~table.model.str.contains("baseline"), "model"].iloc[0]
    window = test.index[(test.index >= f"{config.VALIDATION_END_YEAR + 2}-04-01")
                        & (test.index < f"{config.VALIDATION_END_YEAR + 2}-07-01")]
    idx = test.index.get_indexer(window)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(window + pd.Timedelta(days=1), test[TARGET].values[idx], color=BLUE, linewidth=2, label="Actual")
    ax.plot(window + pd.Timedelta(days=1), preds[best][idx], color=ORANGE, linewidth=2, label=best)
    ax.plot(window + pd.Timedelta(days=1), test["climatology"].values[idx], color=AQUA, linewidth=2,
            label="Climatology (baseline)")
    ax.legend(frameon=False, loc="lower right")
    ax.set(ylabel="Solar energy (kWh/m²/day)",
           title=f"Next-day sunshine forecast, test period (April-June {config.VALIDATION_END_YEAR + 2})")
    fig.tight_layout(); fig.savefig(config.RESULTS_DIR / "forecast_example.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 4))
    t = table.sort_values("mae", ascending=False)
    ax.barh(t.model, t.mae, color=[INK_2 if "baseline" in m else BLUE for m in t.model], height=0.6)
    ax.grid(axis="y", visible=False)
    ax.set(xlabel=f"Mean absolute error on {config.VALIDATION_END_YEAR + 1}-{config.END_YEAR} (kWh/m²/day)",
           title="Forecast error: models (blue) vs baselines (grey)")
    fig.tight_layout(); fig.savefig(config.RESULTS_DIR / "forecast_error.png"); plt.close(fig)

    summary = {"best_model": best,
               "test_period": f"{config.VALIDATION_END_YEAR + 1}-{config.END_YEAR}",
               "results": table.round(4).to_dict(orient="records")}
    (config.RESULTS_DIR / "forecast_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"\nBest model by validation error: {best}")


if __name__ == "__main__":
    main()
