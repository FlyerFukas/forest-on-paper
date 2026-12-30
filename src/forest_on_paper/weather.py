"""How much more land burns in a region when its summer weather is worse than usual?

Poisson pseudo-maximum likelihood with region fixed effects (Santos Silva and Tenreyro 2006):

    E[burned(region, year)] = exp(region effect + beta * weather deviation)

The region effects are conditioned out, so only the split of a region's burned area over its
years is used. Regions that never burned carry no information and drop out.
"""

import itertools

import numpy as np
import pandas as pd

from .config import BURNED_YEARS, WEATHER_YEARS

# label, column. The p values of the two lists were drawn from separate random streams.
MEASURES = [
    ("Fire weather (FWI)", "fwi_summer"),
    ("Maximum temperature", "tmax_summer_c"),
    ("Relative humidity", "humidity_summer_pct"),
    ("Wind", "wind_summer_ms"),
    ("Summer drought (SPEI-3)", "spei3_august"),
    ("Yearly drought (SPEI-12)", "spei12_august"),
    ("Pressure anomaly", "pressure_anomaly_summer_hpa"),
]
MORE_MEASURES = [
    ("Mean summer temperature", "temperature_summer_c"),
    ("Yearly precipitation", "precipitation_annual_mm"),
    ("Soil moisture", "soil_moisture_summer"),
]
PERMUTATIONS = 999


def to_grid(table, column, years):
    """Region by year array of one column. The table has every region and year once."""
    wide = table.pivot(index="region_id", columns="year", values=column)
    return wide[list(years)].to_numpy(float)


def deviations(values, use=None):
    """Deviation from the region mean, in units of the within-region standard deviation."""
    centred = values - values.mean(axis=1, keepdims=True)
    sample = centred if use is None else centred[use]
    return centred / np.nanstd(sample)


def fit(y, x, steps=60, tolerance=1e-8):
    """Conditional Poisson fit by Newton's method.

    y: (regions, years) burned area. x: (regions, years, variables).
    Returns coefficients, fitted year shares and the information matrix.
    """
    total = y.sum(axis=1)
    beta = np.zeros(x.shape[2])
    for _ in range(steps):
        eta = x @ beta
        share = np.exp(eta - eta.max(axis=1, keepdims=True))
        share /= share.sum(axis=1, keepdims=True)
        gradient = np.einsum("rt,rtk->k", y - total[:, None] * share, x)
        mean = np.einsum("rt,rtk->rk", share, x)
        information = np.einsum("r,rt,rtk,rtl->kl", total, share, x, x, optimize=True)
        information -= np.einsum("r,rk,rl->kl", total, mean, mean)
        step = np.linalg.solve(information + 1e-9 * np.eye(len(beta)), gradient)
        beta = beta + min(1, 2 / (np.abs(step).max() + 1e-12)) * step
        if np.abs(step).max() < tolerance:
            break
    return beta, share, information


def clustered_error(y, x, share, information, country, two_way=False):
    """Standard errors clustered by country, or by country and year (Cameron et al. 2011)."""
    mean = np.einsum("rt,rtk->rk", share, x)
    residual = y - y.sum(axis=1, keepdims=True) * share
    score = residual[:, :, None] * (x - mean[:, None, :])
    names = np.unique(country)
    cells = np.array([score[country == name].sum(axis=0) for name in names])
    inverse = np.linalg.inv(information)

    def variance(parts):
        return inverse @ (parts.T @ parts) @ inverse * len(parts) / (len(parts) - 1)

    v = variance(cells.sum(axis=1))
    if two_way:
        v = v + variance(cells.sum(axis=0)) - variance(cells.reshape(-1, x.shape[2]))
    return np.sqrt(np.clip(np.diag(v), 0, None))


def deviance(y, mean):
    """Poisson deviance."""
    logs = np.where(y > 0, y * np.log(np.where(y > 0, y, 1) / np.maximum(mean, 1e-12)), 0)
    return 2 * (logs - (y - mean)).sum()


def left_out_year(y, x):
    """Fall in the deviance when a left-out year is predicted from the other years.

    The benchmark predicts the mean of the other years. 0 means the weather adds nothing.
    """
    model = benchmark = 0.0
    years = np.arange(y.shape[1])
    for t in years:
        rest = years[years != t]
        keep = y[:, rest].sum(axis=1) > 0
        beta, _, _ = fit(y[keep][:, rest], x[keep][:, rest])
        effect = np.exp(np.clip(x @ beta, -20, 20))
        level = y[:, rest].sum(axis=1) / effect[:, rest].sum(axis=1)
        model += deviance(y[keep, t], np.maximum((level * effect[:, t])[keep], 1e-3))
        benchmark += deviance(y[keep, t], np.maximum(y[keep][:, rest].mean(axis=1), 1e-3))
    return 1 - model / benchmark


def permutation_p(y, x, beta, orders):
    """Share of year orders with an effect at least as large. All regions move together."""
    shuffled = np.array([fit(y, x[:, order], 12)[0][0] for order in orders])
    return (1 + (np.abs(shuffled) >= abs(beta)).sum()) / (len(orders) + 1)


def _row(label, beta, error, quantile=1.96, **more):
    low, high = beta - quantile * error, beta + quantile * error
    return {"model": label, "times": np.exp(beta), "low": np.exp(low), "high": np.exp(high), **more}


def main_effect(tables):
    """Effect of one standard deviation of fire weather, 2016-2026, with its checks."""
    years = np.array(BURNED_YEARS)
    y = to_grid(tables["burned_area_yearly"], "burned_natural_km2", years)
    x = deviations(to_grid(tables["fire_weather_yearly"], "fwi_summer", years))
    country = tables["regions"].sort_index().country.to_numpy()
    burned = y.sum(axis=1) > 0
    y, x, country = y[burned], x[burned][:, :, None], country[burned]

    beta, share, information = fit(y, x)
    error = clustered_error(y, x, share, information, country)[0]
    rng = np.random.default_rng(1)
    orders = [rng.permutation(len(years)) for _ in range(PERMUTATIONS)]
    rows = [
        _row(
            "2016-2026 (main result)", beta[0], error, regions=len(y),
            permutation_p=permutation_p(y, x, beta[0], orders),
            left_out_year=left_out_year(y, x),
        )
    ]
    subsets = {
        "without 2026": years != 2026,
        "2019-2025": (years >= 2019) & (years <= 2025),
        "without 2017 and 2025": ~np.isin(years, [2017, 2025]),
    }
    for label, use in subsets.items():
        keep = y[:, use].sum(axis=1) > 0
        part_y, part_x = y[keep][:, use], x[keep][:, use]
        b, s, info = fit(part_y, part_x)
        e = clustered_error(part_y, part_x, s, info, country[keep])[0]
        rows.append(_row(label, b[0], e, regions=int(keep.sum())))
    dummies = np.zeros((*y.shape, len(years) - 1))
    for j in range(1, len(years)):
        dummies[:, j, j - 1] = 1
    full = np.concatenate([x, dummies], axis=2)
    b, s, info = fit(y, full)
    e = clustered_error(y, full, s, info, country, two_way=True)[0]
    label = "with year fixed effects, errors clustered by country and year"
    rows.append(_row(label, b[0], e, quantile=2.228, regions=len(y)))  # t with 10 degrees of freedom
    equal = y / y.sum(axis=1, keepdims=True)
    b, s, info = fit(equal, x)
    e = clustered_error(equal, x, s, info, country)[0]
    rows.append(_row("every region weighted equally", b[0], e, regions=len(y)))
    return pd.DataFrame(rows)


def single_measures(tables):
    """Effect of each weather measure on its own, 2019-2025, where all of them exist."""
    years = list(WEATHER_YEARS)
    weather = tables["weather_yearly"]
    burned = tables["burned_area_yearly"]
    y_all = to_grid(burned[burned.year.isin(years)], "burned_natural_km2", years)
    country = tables["regions"].sort_index().country.to_numpy()
    grids = {column: to_grid(weather, column, years) for _, column in MEASURES + MORE_MEASURES}
    complete = np.all([np.isfinite(grids[c]).all(axis=1) for _, c in MEASURES], axis=0)
    orders = np.array(list(itertools.permutations(range(len(years)))))
    rows = []
    for seed, measures in ((1, MEASURES), (2, MORE_MEASURES)):
        rng = np.random.default_rng(seed)
        for label, column in measures:
            use = complete if seed == 1 else np.isfinite(grids[column]).all(axis=1)
            keep = use & (y_all.sum(axis=1) > 0)
            x = deviations(grids[column], use)[keep][:, :, None]
            y = y_all[keep]
            beta, share, information = fit(y, x)
            error = clustered_error(y, x, share, information, country[keep])[0]
            picked = orders[rng.choice(len(orders), PERMUTATIONS, replace=False)]
            p = permutation_p(y, x, beta[0], picked)
            rows.append(_row(label, beta[0], error, permutation_p=p, regions=int(keep.sum())))
    return pd.DataFrame(rows).rename(columns={"model": "measure"})


def fire_weather_link(tables):
    """Map layer: how much of the change in burned area goes along with fire weather, %.

    Correlation of log burned area and summer fire weather over the 11 years of a region. The
    series is short, so the values are pulled towards the mean of the country, and the country
    means towards the overall mean (empirical Bayes, on the Fisher z scale). The result is the
    square of the correlation; a negative correlation counts as 0. Empty without any fire.
    """
    years = list(BURNED_YEARS)
    y = to_grid(tables["burned_area_yearly"], "burned_natural_km2", years)
    x = to_grid(tables["fire_weather_yearly"], "fwi_summer", years)
    regions = tables["regions"].sort_index()
    burned = y.sum(axis=1) > 0
    country = regions.country.to_numpy()[burned]
    a, b = np.log10(y[burned] + 0.01), x[burned]
    a, b = a - a.mean(axis=1, keepdims=True), b - b.mean(axis=1, keepdims=True)
    r = (a * b).sum(axis=1) / np.sqrt((a**2).sum(axis=1) * (b**2).sum(axis=1))
    z = np.arctanh(np.clip(r, -0.995, 0.995))
    noise = 1 / (len(years) - 3)
    names, group = np.unique(country, return_inverse=True)
    size = np.bincount(group)
    mean = np.bincount(group, z) / size
    within = max(((z - mean[group]) ** 2).sum() / max(len(z) - len(names), 1) - noise, 0.005)
    error = (within + noise) / size
    overall = (mean / error).sum() / (1 / error).sum()
    between = max(np.average((mean - overall) ** 2 - error, weights=size), 0.005)
    centre = (mean / error + overall / between) / (1 / error + 1 / between)
    link = np.tanh(centre[group] + within / (within + noise) * (z - centre[group]))
    out = pd.Series(np.nan, regions.index)
    out[burned] = 100 * np.clip(link, 0, None) ** 2
    return out
