import numpy as np
import pytest
from revenue import make_data, total_python, total_numpy, total_stream, total_dask, validate_size, MAX_ROWS


def test_known_amount():
    nights = np.array([2, 3, 1], dtype=np.int64)
    prices = np.array([10_000, 5_000, 12_500], dtype=np.int64)
    assert total_python(nights, prices) == total_numpy(nights, prices) == 47_500


@pytest.mark.parametrize('n,chunk', [(0, 10), (1, 10), (103, 20), (1000, 100)])
def test_exact_equality_with_partial_chunks(n, chunk):
    expected = total_stream(n, chunk, 'python')
    assert total_stream(n, chunk) == expected
    assert total_dask(n, chunk, workers=1) == expected
    assert total_dask(n, chunk, workers=2) == expected


def test_seed_reproducibility():
    a, b = make_data(100, seed=7)
    c, d = make_data(100, seed=7)
    assert np.array_equal(a, c) and np.array_equal(b, d)


@pytest.mark.parametrize('n,chunk', [(-1, 10), (1, 0), (MAX_ROWS + 1, 10)])
def test_invalid_configuration(n, chunk):
    with pytest.raises(ValueError):
        validate_size(n, chunk)


def test_invalid_method_and_workers():
    with pytest.raises(ValueError):
        total_stream(10, 5, 'unknown')
    with pytest.raises(ValueError):
        total_dask(10, 5, workers=0)
