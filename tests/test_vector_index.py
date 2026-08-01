import numpy as np
import pytest

from indexing.vector_index import SemanticIndex


def _unit(vec):
    v = np.array(vec, dtype="float32")
    return v / np.linalg.norm(v)


def test_search_ranks_nearest_neighbor_first():
    idx = SemanticIndex(dim=3)
    vectors = np.stack(
        [
            _unit([1.0, 0.0, 0.0]),
            _unit([0.0, 1.0, 0.0]),
            _unit([0.9, 0.1, 0.0]),
        ]
    )
    idx.build(ids=[1, 2, 3], kinds=["work", "work", "recording"], keys=["A", "B", "C"], vectors=vectors)
    assert idx.ntotal == 3

    results = idx.search(_unit([1.0, 0.0, 0.0]), k=2)

    assert results[0][:2] == ("work", "A")
    assert results[0][2] > results[1][2]
    assert results[0][2] == pytest.approx(1.0, abs=1e-5)


def test_search_returns_at_most_k_results():
    idx = SemanticIndex(dim=2)
    vectors = np.stack([_unit([1, 0]), _unit([0, 1])])
    idx.build(ids=[10, 20], kinds=["work", "recording"], keys=["X", "Y"], vectors=vectors)

    results = idx.search(_unit([1, 0]), k=5)
    assert len(results) == 2


def test_search_excludes_unmatched_slots_when_k_exceeds_index_size():
    idx = SemanticIndex(dim=2)
    idx.build(ids=[1], kinds=["work"], keys=["only"], vectors=np.stack([_unit([1, 1])]))

    results = idx.search(_unit([1, 1]), k=3)
    assert len(results) == 1
    assert results[0][:2] == ("work", "only")


def test_search_result_reports_kind_for_mixed_index():
    idx = SemanticIndex(dim=2)
    vectors = np.stack([_unit([1, 0]), _unit([1, 0.05])])
    idx.build(ids=[1, 2], kinds=["work", "recording"], keys=["W1", "R1"], vectors=vectors)

    results = idx.search(_unit([1, 0]), k=2)
    kinds = {kind for kind, _, _ in results}
    assert kinds == {"work", "recording"}
