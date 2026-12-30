import numpy as np
import pytest

from wildfire_priority import weather


def test_two_years_have_a_closed_form():
    # one region, two years: exp(beta) is the ratio of the two burned areas
    beta, share, _ = weather.fit(np.array([[2.0, 6.0]]), np.array([[[0.0], [1.0]]]))
    assert np.exp(beta[0]) == pytest.approx(3)
    assert share[0] == pytest.approx([0.25, 0.75])


def test_a_known_effect_is_found():
    rng = np.random.default_rng(5)
    x = weather.deviations(rng.normal(size=(400, 11)))
    y = rng.poisson(np.exp(rng.normal(2, 1, (400, 1)) + 0.6 * x)).astype(float)
    y, x = y[y.sum(axis=1) > 0], x[y.sum(axis=1) > 0]
    beta, _, _ = weather.fit(y, x[:, :, None])
    assert beta[0] == pytest.approx(0.6, abs=0.03)


def test_reference_effects(results):
    effect = results["weather_effect"].set_index("model")
    main = effect.loc["2016-2026 (main result)"]
    assert [round(main[c], 2) for c in ("times", "low", "high")] == [1.93, 1.61, 2.31]
    assert main.regions == 691 and main.permutation_p == pytest.approx(0.001)
    assert round(main.left_out_year, 2) == 0.17
    assert effect.times.round(2).tolist() == [1.93, 1.92, 1.77, 1.79, 1.80, 1.68]
    year = effect.loc["with year fixed effects, errors clustered by country and year"]
    assert [round(year.low, 2), round(year.high, 2)] == [1.54, 2.11]
    single = results["weather_measures"].set_index("measure").times
    assert round(1 / single["Relative humidity"], 2) == 2.13
    assert round(1 / single["Soil moisture"], 2) == 2.09
    assert round(single["Fire weather (FWI)"], 2) == 1.60
