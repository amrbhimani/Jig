import numpy as np

from jig.snapshot.bvh import BVH, box_distance


def _boxes(n, seed=1):
    rng = np.random.default_rng(seed)
    lo = rng.uniform(0, 500, (n, 3))
    hi = lo + rng.uniform(1, 40, (n, 3))
    return lo, hi


def test_box_distance():
    d = box_distance(np.array([0.0, 0, 0]), np.array([1.0, 1, 1]), np.array([4.0, 5, 1]), np.array([5.0, 6, 2]))
    assert np.isclose(d, 5.0)  # gaps 3 and 4 in x and y, touching in z


def test_queries_match_brute_force():
    lo, hi = _boxes(700)
    tree = BVH(lo, hi)
    assert len(tree) == 700
    rng = np.random.default_rng(7)
    for _ in range(40):
        p = rng.uniform(0, 540, 3)
        r = float(rng.uniform(0, 30))
        want = {i for i in range(700) if box_distance(lo[i], hi[i], p, p) <= r}
        assert set(tree.query_point(p, r)) == want
        qlo = rng.uniform(0, 500, 3)
        qhi = qlo + rng.uniform(0, 80, 3)
        want = {i for i in range(700) if box_distance(lo[i], hi[i], qlo, qhi) <= r}
        assert set(tree.query_box(qlo, qhi, r)) == want


def test_pairs_match_brute_force():
    lo, hi = _boxes(300, seed=3)
    tree = BVH(lo, hi)
    for dist in (0.0, 4.0):
        want = {
            (i, j)
            for i in range(300)
            for j in range(i + 1, 300)
            if box_distance(lo[i], hi[i], lo[j], hi[j]) <= dist
        }
        got = {tuple(sorted(p)) for p in tree.pairs(dist)}
        assert got == want
        assert len(tree.pairs(dist)) == len(want)  # no duplicates


def test_empty_and_single():
    assert BVH(np.zeros((0, 3)), np.zeros((0, 3))).pairs() == []
    t = BVH(np.zeros((1, 3)), np.ones((1, 3)))
    assert t.query_point([0.5, 0.5, 0.5]) == [0] and t.pairs() == []
