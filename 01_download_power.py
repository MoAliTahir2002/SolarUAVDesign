"""Step 1: download 24 years of daily sunshine and weather for the site from NASA POWER.

No account needed: POWER's API is open. One request returns every day for all parameters.
Run:  python 01_download_power.py
"""
import sys

import pandas as pd
import requests

import config

URL = "https://power.larc.nasa.gov/api/temporal/daily/point"


def main():
    params = {
        "parameters": ",".join(config.POWER_PARAMETERS),
        "community": "RE",                     # renewable-energy units: irradiance in kWh/m^2/day
        "latitude": config.LATITUDE, "longitude": config.LONGITUDE,
        "start": f"{config.START_YEAR}0101", "end": f"{config.END_YEAR}1231",
        "format": "JSON",
    }
    print(f"Requesting {config.START_YEAR}-{config.END_YEAR} for {config.SITE_NAME} from NASA POWER...")
    response = requests.get(URL, params=params, timeout=300)
    if response.status_code != 200:
        sys.exit(f"NASA POWER returned {response.status_code}:\n{response.text[:800]}")
    payload = response.json()
    fill = payload.get("header", {}).get("fill_value", -999)
    data = payload["properties"]["parameter"]

    df = pd.DataFrame(data)
    df.index = pd.to_datetime(df.index, format="%Y%m%d")
    df.index.name = "date"
    df = df.replace(fill, float("nan")).sort_index()

    config.DATA_DIR.mkdir(exist_ok=True)
    df.to_csv(config.POWER_FILE)
    units = {k: v.get("units") for k, v in payload.get("parameters", {}).items()}
    print(f"Saved {len(df)} days x {df.shape[1]} parameters to {config.POWER_FILE}")
    print("Units:", units)
    print("Missing values per column:", df.isna().sum().to_dict())
    print(df.describe().round(2).loc[["mean", "min", "max"]].to_string())


if __name__ == "__main__":
    main()
