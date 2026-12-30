import numpy as np
import pandas as pd
import pytest

from wildfire_priority import cli, priority, topsis, weights
from wildfire_priority.config import CRITERIA, GROUPS, WITHHELD


def test_ahp_on_a_consistent_matrix():
    share = np.array([0.5, 0.3, 0.2])
    vector, ratio = weights.ahp(share[:, None] / share[None, :])
    assert vector == pytest.approx(share)
    assert ratio == pytest.approx(0, abs=1e-9)


def test_ahp_on_an_inconsistent_matrix():
    # 3 x 3 example with principal eigenvalue 3.0385: weights 0.637, 0.258, 0.105, CR 0.033
    vector, ratio = weights.ahp([[1, 3, 5], [1 / 3, 1, 3], [1 / 5, 1 / 3, 1]])
    assert vector == pytest.approx([0.637, 0.258, 0.105], abs=1e-3)
    assert ratio == pytest.approx(0.033, abs=1e-3)
    with pytest.raises(ValueError):
        weights.ahp([[1, 2], [2, 1]])


def test_topsis_by_hand():
    # columns with norm 5 and 1; equal weights
    score = topsis.closeness([[3, 0], [4, 1]], [0.5, 0.5])
    assert score == pytest.approx([0, 1])
    middle = topsis.closeness([[0, 0], [3, 1], [4, 0]], [1, 0])[1]
    assert middle == pytest.approx(3 / 4)


def test_draws_stay_inside_the_literature(root):
    literature = weights.load_literature(root)
    draws = weights.draw_weights(literature, draws=300)
    assert draws.groups.sum(axis=1) == pytest.approx(np.ones(300))
    assert draws.criteria().sum(axis=1) == pytest.approx(np.ones(300))
    fire = draws.groups[:, 0]
    assert literature.past_fire.min() <= fire.min() and fire.max() <= literature.past_fire.max()
    human = draws.groups[:, 3] / (1 - fire)
    assert literature.conditions.human.min() <= human.min()
    assert human.max() <= literature.conditions.human.max()


def test_one_missing_condition_gives_zero(results):
    matrix, weight = results["decision_matrix"], results["fixed_weights"]
    score = priority.fixed_score(matrix, weight)
    never = matrix.burned_area == 0
    assert never.sum() == 417
    assert (score[never] == 0).all()
    assert (results["ranking"].priority_probability[never] == 0).all()


def test_tied_regions_share_their_rank():
    scores = [np.array([-np.inf, 2.0, -np.inf, 1.0])]
    probability, rank = priority.acceptability(scores, regions=4, top=1)
    assert probability.tolist() == [0, 1, 0, 0]
    assert rank.tolist() == [3.5, 1, 3.5, 2]


def test_reference_counts(results):
    ranking = results["ranking"]
    chosen = ranking.priority_probability >= 0.5
    assert chosen.sum() == 104
    assert (ranking.priority_probability >= 0.9).sum() == 80
    assert ranking[chosen].country.value_counts().to_dict() == {
        "IT": 23, "PT": 21, "ES": 17, "EL": 16, "TR": 10, "FR": 7, "HR": 4, "RO": 3,
        "BE": 1, "BG": 1, "DE": 1,
    }
    other = ranking.topsis_probability >= 0.5
    assert (other.sum(), (other & chosen).sum()) == (95, 65)
    assert ((ranking.largest_year_share >= 0.5) & chosen).sum() == 47
    top = ranking.fixed_weight_score.nlargest(104).index
    assert chosen[top].sum() == 98
    shares, regions = results["effective_shares"]
    assert regions == 660 and round(shares.past_fire, 2) == 0.85


def test_same_as_the_reference_output(root, results):
    for what, difference, allowed in cli.compare(root, results):
        assert difference <= allowed, what


def test_withheld_regions_are_empty(root, results):
    published = priority.publish(results["ranking"])
    reference = pd.read_csv(root / "data/reference/priority.csv", index_col="region_id")
    empty = published.columns.difference(["name", "country", "withheld"])
    assert set(WITHHELD) == {"TRC33", "TRB24"}
    assert published.loc[list(WITHHELD), empty].isna().all().all()
    assert reference.loc[list(WITHHELD)].isna().all().all()
    assert published.withheld.sum() == 2
    assert reference.priority_probability.notna().sum() == 1076


def test_groups_cover_the_criteria():
    assert CRITERIA == [c for g in GROUPS.values() for c in g] and len(CRITERIA) == 6
