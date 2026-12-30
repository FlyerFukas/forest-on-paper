"""Weights taken from published studies: fixed weights with AHP, and random draws."""

from typing import NamedTuple

import numpy as np
import pandas as pd

from .config import DRAWS, GROUPS, SEED

# Saaty's random consistency index by matrix size
RANDOM_INDEX = {1: 0.0, 2: 0.0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45}


class Literature(NamedTuple):
    """Shares found in the published studies."""

    conditions: pd.DataFrame  # climate, vegetation and human share, one row per study, sum 1
    past_fire: pd.Series  # share of past fire, one value per study that uses it


class Draws(NamedTuple):
    """One set of random weights per row."""

    groups: np.ndarray  # (draws, 4), each row sums to 1
    within: list  # per group (draws, criteria in the group), each row sums to 1

    def criteria(self):
        """Weight of each criterion: group weight times the share inside the group."""
        return np.hstack([self.groups[:, [i]] * w for i, w in enumerate(self.within)])


def load_literature(root):
    """Rescale the published weights. Topography is left out and the rest is scaled to 1."""
    folder = root / "data/literature"
    table = pd.read_csv(folder / "group_weights.csv").set_index("study")
    conditions = table[["climate", "vegetation", "human"]]
    fire = pd.read_csv(folder / "past_fire_weights.csv").set_index("study")
    parts = fire[["past_fire", "climate", "vegetation", "human"]].fillna(0)
    return Literature(conditions.div(conditions.sum(axis=1), axis=0), parts.past_fire / parts.sum(axis=1))


def ahp(matrix):
    """Priorities of a pairwise comparison matrix and its consistency ratio.

    The priorities are the principal eigenvector scaled to 1 (Saaty 1977).
    """
    matrix = np.asarray(matrix, float)
    n = len(matrix)
    if matrix.shape != (n, n) or not np.allclose(matrix * matrix.T, 1):
        raise ValueError("a pairwise matrix has to be square and reciprocal")
    values, vectors = np.linalg.eig(matrix)
    k = int(np.argmax(values.real))
    vector = np.abs(vectors[:, k].real)
    index = RANDOM_INDEX[n]
    ratio = (values[k].real - n) / (n - 1) / index if index else 0.0
    return vector / vector.sum(), max(float(ratio), 0.0)


def _geometric_mean(values):
    return np.exp(np.log(values).mean())


def pairwise_matrix(literature):
    """Pairwise matrix of the four groups, filled with the ratios of the published shares."""
    fire, rest = _geometric_mean(literature.past_fire), _geometric_mean(1 - literature.past_fire)
    fire = fire / (fire + rest)
    conditions = _geometric_mean(literature.conditions)
    conditions = conditions / conditions.sum()
    share = np.r_[fire, (1 - fire) * conditions[["climate", "vegetation", "human"]]]
    return share[:, None] / share[None, :]


def fixed_weights(literature):
    """Group weights of the single fixed-weight score."""
    weights, ratio = ahp(pairwise_matrix(literature))
    return pd.Series(weights, index=list(GROUPS)), ratio


def draw_weights(literature, draws=DRAWS, seed=SEED):
    """Random weights that stay inside what the studies cover (Equation 6 in docs/METHOD.md).

    Every draw mixes the studies with Dirichlet(1, ..., 1) coefficients, once for the three
    condition groups and once for the share of past fire. The split inside a group is drawn
    from Dirichlet(1, 1). The order of the calls is part of the result: with the same seed
    and NumPy's PCG64 generator the reference probabilities come out again.
    """
    rng = np.random.default_rng(seed)
    conditions, fire = literature.conditions.to_numpy(), literature.past_fire.to_numpy()
    groups = np.empty((draws, len(GROUPS)))
    within = [np.empty((draws, len(members))) for members in GROUPS.values()]
    for k in range(draws):
        mixed = rng.dirichlet(np.ones(len(conditions))) @ conditions
        share = rng.dirichlet(np.ones(len(fire))) @ fire
        groups[k] = np.r_[share, (1 - share) * mixed]
        for part in within:
            part[k] = rng.dirichlet(np.ones(part.shape[1]))
    return Draws(groups, within)
