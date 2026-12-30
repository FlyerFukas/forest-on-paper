"""TOPSIS (Hwang and Yoon 1981), used only to compare with the multiplicative ranking."""

import numpy as np


def closeness(matrix, weights):
    """Closeness of each row to the ideal point, 0 to 1. Every column counts as 'more is higher'.

    Columns are divided by their Euclidean norm and multiplied by the weights. The result is
    d- / (d+ + d-), where d+ and d- are the distances to the best and to the worst values.
    """
    matrix, weights = np.asarray(matrix, float), np.asarray(weights, float)
    weighted = matrix / np.sqrt((matrix**2).sum(axis=0)) * weights
    best = np.sqrt(((weighted - weighted.max(axis=0)) ** 2).sum(axis=1))
    worst = np.sqrt(((weighted - weighted.min(axis=0)) ** 2).sum(axis=1))
    return worst / (best + worst)


def scores(matrix, weight_rows):
    """Yield the closeness of all regions for every row of weights."""
    for weights in weight_rows:
        yield closeness(matrix, weights)
