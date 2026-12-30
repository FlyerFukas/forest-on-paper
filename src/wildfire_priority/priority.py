"""Multiplicative priority: weighted geometric mean of four groups under many weight draws."""

import numpy as np
import pandas as pd

from . import topsis
from .config import CRITERIA, DEFINITE, GROUPS, PROBABLE, TOP_SHARE, WITHHELD


def min_max(matrix):
    """Scale every criterion to 0-1 with its smallest and largest value (Equation 4)."""
    return (matrix - matrix.min()) / (matrix.max() - matrix.min())


def _log(values):
    with np.errstate(divide="ignore"):  # log(0) = -inf: one missing condition gives score 0
        return np.log(values)


def group_scores(matrix, draws):
    """Yield the log score of every region for each draw (Equation 5)."""
    scaled = min_max(matrix)
    parts = [scaled[members].to_numpy() for members in GROUPS.values()]
    for k, groups in enumerate(draws.groups):
        yield sum(w * _log(p @ s[k]) for w, p, s in zip(groups, parts, draws.within))


def acceptability(scores, regions, top):
    """Share of draws in which a region is among the first `top`, and its mean rank.

    Regions that tie at the bottom (score 0) share the average of their ranks.
    """
    hits, ranks, count = np.zeros(regions), np.zeros(regions), 0
    for score in scores:
        order = np.argsort(-score, kind="stable")
        hits[order[:top]] += 1
        rank = np.empty(regions)
        rank[order] = np.arange(1, regions + 1)
        zero = np.isneginf(score)
        if zero.any():
            rank[zero] = rank[zero].mean()
        ranks += rank
        count += 1
    return hits / count, ranks / count


def classify(probability):
    """Name of the class a priority probability falls into."""
    names = ["definite priority", "probable priority", "depends on weights"]
    limits = [probability >= DEFINITE, probability >= PROBABLE, probability >= 0.1]
    return np.select(limits, names, "not a priority")


def fixed_score(matrix, weights):
    """Single score with fixed group weights and equal shares inside a group."""
    scaled = min_max(matrix)
    parts = np.column_stack([scaled[members].mean(axis=1) for members in GROUPS.values()])
    return pd.Series(np.exp(_log(parts) @ weights.to_numpy()), matrix.index)


def effective_shares(matrix, weights):
    """Share of each group in the variance of the log score (Equation 8).

    Defined for the regions where all four group scores are above zero.
    """
    scaled = min_max(matrix)
    parts = np.column_stack([scaled[members].mean(axis=1) for members in GROUPS.values()])
    terms = _log(parts[(parts > 0).all(axis=1)]) * weights.to_numpy()
    total = terms.sum(axis=1)
    shares = [np.cov(terms[:, i], total)[0, 1] / total.var(ddof=1) for i in range(terms.shape[1])]
    return pd.Series(shares, index=list(GROUPS)), len(terms)


def largest_year_share(tables, index):
    """Part of the 11-year burned area that burned in the single largest year."""
    wide = tables["burned_area_yearly"].pivot(
        index="region_id", columns="year", values="burned_natural_km2"
    )
    wide = wide.reindex(index)
    return (wide.max(axis=1) / wide.sum(axis=1)).fillna(0)


def rank_regions(matrix, draws, weights, tables):
    """Full result table, including the regions that must not be published.

    Use publish() before writing the table to a file.
    """
    matrix = matrix[CRITERIA]
    n = len(matrix)
    top = round(n * TOP_SHARE)
    probability, mean_rank = acceptability(group_scores(matrix, draws), n, top)
    other, _ = acceptability(topsis.scores(matrix.to_numpy(), draws.criteria()), n, top)
    score = fixed_score(matrix, weights)
    regions = tables["regions"].reindex(matrix.index)
    return pd.DataFrame(
        {
            "name": regions["name"],
            "country": regions.country,
            "priority_probability": probability,
            "class": classify(probability),
            "mean_rank": mean_rank,
            "topsis_probability": other,
            "fixed_weight_score": score,
            "fixed_weight_rank": score.rank(ascending=False, method="min").astype("Int64"),
            "largest_year_share": largest_year_share(tables, matrix.index),
        }
    )


def publish(result):
    """Copy of the result with the withheld regions left empty."""
    out = result.copy()
    out["withheld"] = out.index.isin(WITHHELD).astype(int)
    columns = [c for c in out.columns if c not in ("name", "country", "withheld")]
    out.loc[out.withheld == 1, columns] = pd.NA
    return out.sort_values(["priority_probability", "mean_rank"], ascending=[False, True])
