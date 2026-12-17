"""Project settings in one place."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"

# Site: same UK site as the rocket project (near Cambridge)
SITE_NAME = "cambridge_uk"
LATITUDE = 52.0
LONGITUDE = 0.12

# NASA POWER daily data (no login needed). Solar values come from NASA's CERES/FLASHFlux
# satellite products; the weather values from NASA's MERRA-2 reanalysis.
START_YEAR, END_YEAR = 2001, 2024
POWER_PARAMETERS = ["ALLSKY_SFC_SW_DWN", "CLRSKY_SFC_SW_DWN", "ALLSKY_KT", "CLOUD_AMT",
                    "T2M", "RH2M", "PS", "WS10M", "WS50M", "PRECTOTCORR"]
POWER_FILE = DATA_DIR / f"power_daily_{SITE_NAME}_{START_YEAR}_{END_YEAR}.csv"

# Sizing: the aircraft must keep flying on this share of days in its design month
DESIGN_DAY_PERCENTILE = 20          # 20th percentile sunshine = flies on about 4 days in 5
DESIGN_MONTH = 6                    # size the aircraft for June, then test it in every month

# Forecast: train on early years, tune on the middle, test on the most recent (never shuffled)
TRAIN_END_YEAR = 2018
VALIDATION_END_YEAR = 2020
RANDOM_SEED = 42
