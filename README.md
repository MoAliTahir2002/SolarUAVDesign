# Solar-powered UAV: can it fly through the night?

**Status: complete (December 2026).** At 52°N, a solar UAV can fly through the night only from May to August; the lightest design (June) weighs 6.9 kg with an 8.1 m span. Next-day sunshine forecasts beat simple baselines by 9-17 %.

A solar UAV that flies day and night must collect enough sunshine in the day to fly and to charge a battery for the night. This project asks how big that aircraft must be at a UK site in each month, and how well tomorrow's sunshine can be forecast for mission planning:

1. **Data:** 24 years of daily sunshine and weather for the site from **NASA POWER**.
2. **Sizing:** a **GPkit** geometric program finds the lightest aircraft that can fly 24 hours on a design day, or proves that none exists, and ranks which technology assumptions drive the mass.
3. **Availability:** the aircraft sized for June is tested against every real day of the record.
4. **Forecast:** machine-learning models predict tomorrow's sunshine from today's weather, compared honestly with simple baselines.

## Results

Every number below comes from the files in [`results/`](results/), which the scripts regenerate.

**A solar UAV at 52°N can fly through the night only from May to August.** For each month, the optimiser either finds the lightest aircraft that can fly 24 hours on that month's design day, or proves that none exists:

| Month | Design-day sunshine (kWh/m²/day) | Longest night (h) | Lightest aircraft | Span | Battery |
|---|---|---|---|---|---|
| May | 3.49 | 9.4 | 10.5 kg | 10.1 m | 3.1 kg |
| **June** | **3.71** | **7.8** | **6.9 kg** | **8.1 m** | **1.8 kg** |
| July | 3.68 | 8.7 | 7.6 kg | 8.4 m | 2.2 kg |
| August | 3.23 | 10.6 | 24.3 kg | 15.9 m | 8.1 kg |
| September to April | 0.35-2.99 | 11.3-16.5 | no design possible | | |

![Lightest aircraft by month](results/mass_by_month.png)

The mass climbs steeply at the edges of the season. August's longest night is 2.7 h longer than June's, so the battery must be 4.5 times heavier, and every extra kilogram needs more wing and more power to carry it.

**What drives the mass.** The geometric program reports how much the June design's mass changes for a 1 % change in each assumption:

| Assumption | Mass change for a 1 % increase |
|---|---|
| Minimum speed (10 m/s) | +8.5 % |
| Solar cell efficiency | -3.7 % |
| Sunshine per day | -3.7 % |
| Propulsion efficiency | -3.6 % |
| Zero-lift drag | +3.0 % |
| Air density | +2.4 % |
| Battery efficiency | -1.9 % |
| Night length | +1.9 % |

The minimum speed, set so the aircraft can out-fly typical winds aloft, is the active limit: the optimiser would like to fly slower. That is also why denser air makes this aircraft heavier: at a fixed speed, it only adds drag.

**The night, not the sunshine, sets the flying season.** The June-sized aircraft flew 24 hours on 79 % of June days and 28 % of July days across 2001-2024, and on no other days. Many May days are sunnier than June's design day, but every May night is longer than its battery allows. A battery reserve would be the first change in a next design iteration.

![Days the June-sized aircraft could fly 24 hours](results/availability_by_month.png)

**Forecasting tomorrow's sunshine from today's weather.** Scores on 2021-2024, years the models never saw:

| Model | Mean error (kWh/m²/day) | Better than climatology by | Better than persistence by |
|---|---|---|---|
| **Random forest** | **0.67** | **9 %** | **17 %** |
| Neural network (MLP) | 0.68 | 9 % | 17 % |
| Linear (ridge) | 0.69 | 7 % | 15 % |
| Climatology (baseline) | 0.74 | - | 8 % |
| Persistence (baseline) | 0.81 | -9 % | - |

![Forecast error by model](results/forecast_error.png)

All three models beat both baselines, and they land within 0.02 kWh/m²/day of each other, so the limit is the information in one site's daily data, not the choice of model. Real mission planning would add weather-model forecasts as inputs.

![Example forecasts, spring 2022](results/forecast_example.png)

## How it works

**Sizing model** (`sizing.py`). Steady level flight at about 1 km. The optimiser chooses wing area, span, speed, lift coefficient, power, solar cell area and battery mass to minimise total mass, subject to: lift = weight; a drag polar; power = drag x speed / propulsive efficiency; a 24-hour energy balance (cells must collect the day's flight energy plus the night's battery charge); a battery big enough for the night; and a mass build-up (payload, structure, battery, cells, motor). Every technology value is a named assumption in `sizing.py`. Because it is a geometric program, the solver either finds the global optimum or proves the mission impossible, and its sensitivities show how much the mass changes per 1 % change in each assumption.

**Design days.** For each month, the design day has that month's 20th-percentile sunshine (so the aircraft keeps flying on about 4 days in 5) and its longest night.

**Forecast.** Predict tomorrow's daily solar energy from today's and yesterday's sunshine, cloud, humidity, wind, rain and pressure (falling pressure often means cloud is coming), plus the season. Training data are 2001-2018, model choice uses 2019-2020, and the reported scores come from 2021-2024, which the models never see. Every model is compared with *persistence* (tomorrow = today) and *climatology* (tomorrow = the average for that date).

## Data

| | |
|---|---|
| Source | [NASA POWER](https://power.larc.nasa.gov) daily API, community "RE" |
| Solar | CERES SYN1deg (from 2001) and FLASHFlux (recent days), 1° grid |
| Weather | NASA GMAO MERRA-2 reanalysis, 0.5° x 0.625° grid |
| Site | 52.0 N, 0.12 E (near Cambridge, UK), 2001-2024 |

## Run it yourself

Needs Python 3.12 or newer. No account needed.

```
python -m venv .venv
.venv\Scripts\activate          (Windows)   or   source .venv/bin/activate   (macOS/Linux)
pip install -r requirements.txt
python 01_download_power.py      (optional: the downloaded data are already in data/)
python 02_size_by_month.py
python 03_forecast_irradiance.py
pytest
```

## Project history

**Version 1 (July 2025)** was two Google Colab notebooks built during the UKSEDS x AI Vision programme, kept unchanged in [`original_2025/`](original_2025/). Reviewing them in December 2026 showed:

- **Tiny dataset.** The neural network was trained on about 24 days (one June, one location), and the test days were also used to decide when to stop training, so the test score was optimistic.
- **Not a forecast.** It predicted a day's sunshine from that same day's weather.
- **Extrapolation.** Its example prediction (627 W/m²) was more than double the training average (260 W/m²).
- **GPkit doing a division.** The "optimisation" had one constraint, panel area x efficiency x sunshine >= power, whose answer is simply power / (efficiency x sunshine).
- **Anomaly detection without ground truth.** PCA flagged the samples above a threshold, but nothing checked whether they were real faults; GPS position was an input, so "anomalies" could just be the drone being somewhere new.
- **Lost data.** The input files lived in the Colab session and were deleted when it closed.

**Version 2 (December 2026)** uses 24 years of data with a time-based split and baselines, and a full aircraft sizing model with sensitivities and an availability analysis. The 2025 anomaly-detection notebook is kept for reference but was not rebuilt.

## Limitations

- Conceptual-level sizing: one altitude, steady flight, simple structural mass model. The assumptions are stated in `sizing.py`.
- The daily energy balance does not simulate the battery's charge hour by hour.
- POWER's solar data are 1° grid averages, not measurements at the site.
- The forecast uses only local daily data; operational forecasts use weather-model output.

## Author

Mohammed Ali Tahir, BEng Aerospace Engineering (First Class), Queen Mary University of London  
[LinkedIn](https://www.linkedin.com/in/ali-tahir-545607240) · [GitHub](https://github.com/MoAliTahir2002)

## Acknowledgements

Data: NASA Langley Research Center (LaRC) POWER Project, funded through the NASA Earth Science Applied Science Program. Optimisation: [GPkit](https://github.com/convexengineering/gpkit).
