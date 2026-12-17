# Solar powered UAV: can it fly through the night?

This project works out how big a solar powered UAV needs to be to fly day and night at a UK site near Cambridge (52°N), month by month. It also tests how well tomorrow's sunshine can be forecast for mission planning.

The sunshine and weather data are 24 years of daily values from NASA POWER. A GPkit geometric program finds the lightest aircraft that can fly for 24 hours on each month's design day, or proves that no design works. The aircraft sized for June is then tested against every real day in the record. Finally, machine learning models predict tomorrow's sunshine from today's weather and are compared with simple baselines.

## Results

A solar UAV at 52°N can only fly through the night from May to August. The lightest design is for June: 6.9 kg with an 8.1 m wingspan.

| Month | Design day sunshine (kWh/m²/day) | Longest night (h) | Lightest aircraft | Span | Battery |
|---|---|---|---|---|---|
| May | 3.49 | 9.4 | 10.5 kg | 10.1 m | 3.1 kg |
| June | 3.71 | 7.8 | 6.9 kg | 8.1 m | 1.8 kg |
| July | 3.68 | 8.7 | 7.6 kg | 8.4 m | 2.2 kg |
| August | 3.23 | 10.6 | 24.3 kg | 15.9 m | 8.1 kg |
| September to April | 0.35 to 2.99 | 11.3 to 16.5 | no design possible | | |

![Lightest aircraft by month](results/mass_by_month.png)

The mass goes up steeply at the ends of the season. August's longest night is 2.7 h longer than June's. That needs a battery 4.5 times heavier. Every extra kilogram then needs more wing and more power to carry it.

GPkit also reports how much the June design's mass changes for a 1% change in each assumption:

| Assumption | Mass change for a 1% increase |
|---|---|
| Minimum speed (10 m/s) | +8.5% |
| Solar cell efficiency | -3.7% |
| Sunshine per day | -3.7% |
| Propulsion efficiency | -3.6% |
| Zero lift drag | +3.0% |
| Air density | +2.4% |
| Battery efficiency | -1.9% |
| Night length | +1.9% |

The minimum speed is set so the aircraft can fly against typical winds at altitude. It is the active constraint because the optimiser would like to fly slower. That is also why denser air makes this aircraft heavier. At a fixed speed it only adds drag.

The night length sets the flying season more than the sunshine does. From 2001 to 2024 the aircraft sized for June could fly 24 hours on 79% of June days and 28% of July days. It couldn't on any other days. Many May days are sunnier than June's design day, but every May night is longer than its battery allows. A battery reserve would be the first change in a next version.

![Days the aircraft sized for June could fly 24 hours](results/availability_by_month.png)

Forecast scores on 2021 to 2024, which the models never saw:

| Model | Mean error (kWh/m²/day) | Better than climatology | Better than persistence |
|---|---|---|---|
| Random forest | 0.67 | 9% | 17% |
| Neural network (MLP) | 0.68 | 9% | 17% |
| Linear (ridge) | 0.69 | 7% | 15% |
| Climatology (baseline) | 0.74 | n/a | 8% |
| Persistence (baseline) | 0.81 | -9% | n/a |

![Forecast error by model](results/forecast_error.png)

All three models beat both baselines and are within 0.02 kWh/m²/day of each other. That suggests the limit is the information in one site's daily data rather than the choice of model. Real mission planning would add weather model forecasts as inputs.

![Example forecasts, spring 2022](results/forecast_example.png)

## How it works

The sizing model is in `sizing.py`. It assumes steady level flight at about 1 km. The optimiser picks wing area, span, speed, lift coefficient, power, solar cell area and battery mass to give the lowest total mass. The constraints are:

- lift = weight
- a drag polar
- power = drag x speed / propulsive efficiency
- a 24 hour energy balance (the cells must collect enough for the day's flight plus charging the battery for the night)
- a battery big enough for the night
- a mass buildup (payload, structure, battery, cells, motor)

Every technology value is a named assumption in `sizing.py`. Because it's a geometric program, the solver either finds the global optimum or proves the mission is impossible. It also gives the sensitivities in the table above.

Each month's design day uses that month's 20th percentile sunshine (so the aircraft keeps flying on about 4 days in 5) and its longest night.

The forecast predicts tomorrow's daily solar energy from today's and yesterday's sunshine, cloud, humidity, wind, rain and pressure, plus the season. Falling pressure often means cloud is coming. The models are trained on 2001 to 2018, tuned on 2019 to 2020 and scored on 2021 to 2024. Every model is compared with persistence (tomorrow = today) and climatology (tomorrow = the average for that date).

## Data

| | |
|---|---|
| Source | [NASA POWER](https://power.larc.nasa.gov) daily API, community "RE" |
| Solar | CERES SYN1deg (from 2001) and FLASHFlux (recent days), 1° grid |
| Weather | NASA GMAO MERRA-2 reanalysis, 0.5° x 0.625° grid |
| Site | 52.0 N, 0.12 E (near Cambridge, UK), 2001 to 2024 |

## Running it

Needs Python 3.12 or newer. No account needed.

```
python -m venv .venv
.venv\Scripts\activate           # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python 01_download_power.py      # optional, the data are already in data/
python 02_size_by_month.py
python 03_forecast_irradiance.py
pytest
```

## Project history

The first version (July 2025) was two Google Colab notebooks I built during the UKSEDS x AI Vision programme. They are kept unchanged in [`original_2025/`](original_2025/). Going back over them later showed these problems.

- The neural network was trained on about 24 days (one June at one location). The test days were also used to decide when to stop training, so the test score was optimistic.
- It predicted a day's sunshine from that same day's weather, so it wasn't really a forecast.
- Its example prediction (627 W/m²) was more than double the training average (260 W/m²).
- The GPkit "optimisation" had one constraint, panel area x efficiency x sunshine >= power. The answer to that is simply power / (efficiency x sunshine).
- The PCA anomaly detection flagged samples above a threshold, but nothing checked whether they were real faults. GPS position was an input, so an "anomaly" could just be the drone being somewhere new.
- The input files lived in the Colab session and were lost when it closed.

Version 2 uses 24 years of data with a time based split and baselines. It adds a full aircraft sizing model with sensitivities and the availability check. The 2025 anomaly detection notebook is kept for reference but wasn't rebuilt.

## Limitations

- Conceptual sizing only: one altitude, steady flight and a simple structural mass model. The assumptions are listed in `sizing.py`.
- The daily energy balance doesn't simulate the battery's charge hour by hour.
- POWER's solar data are 1° grid averages, not measurements at the site.
- The forecast only uses local daily data. Operational forecasts use weather model output.

## Author

Mohammed Ali Tahir, BEng Aerospace Engineering (First Class), Queen Mary University of London

[LinkedIn](https://www.linkedin.com/in/ali-tahir-545607240) | [GitHub](https://github.com/MoAliTahir2002)

## Acknowledgements

Data: NASA Langley Research Center (LaRC) POWER Project, funded through the NASA Earth Science Applied Science Program. Optimisation: [GPkit](https://github.com/convexengineering/gpkit).
