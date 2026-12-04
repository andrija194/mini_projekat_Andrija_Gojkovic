"""Obračun prihoda rezervacija. Svi novčani iznosi su u centima."""
import numpy as np
import dask.array as da
from dask import delayed

MAX_NIGHTS = 30
MAX_PRICE_CENTS = 50_000
MAX_ROWS = np.iinfo(np.int64).max // (MAX_NIGHTS * MAX_PRICE_CENTS)


def validate_size(n, chunk_size):
    if not 0 <= n <= MAX_ROWS:
        raise ValueError(f'n mora biti između 0 i {MAX_ROWS}')
    if chunk_size < 1:
        raise ValueError('chunk_size mora biti pozitivan')


def make_data(n, seed=42):
    """Sintetičke validirane rezervacije: 1–30 noći, 10–500 EUR/noć."""
    rng = np.random.default_rng(seed)
    nights = rng.integers(1, MAX_NIGHTS + 1, size=n, dtype=np.int64)
    prices = rng.integers(1_000, MAX_PRICE_CENTS + 1, size=n, dtype=np.int64)
    return nights, prices


def total_python(nights, prices):
    """Sporija referentna implementacija nad istim ulaznim nizovima."""
    total = 0
    for night, price in zip(nights, prices, strict=True):
        total += int(night) * int(price)
    return total


def total_numpy(nights, prices):
    return int(np.sum(nights * prices, dtype=np.int64))


def chunks(n, chunk_size, seed=42):
    validate_size(n, chunk_size)
    for index, start in enumerate(range(0, n, chunk_size)):
        yield min(chunk_size, n - start), seed + index


def total_stream(n, chunk_size, method='numpy', seed=42):
    """Generisanje i obrada po blokovima bez cijelog skupa u memoriji."""
    if method not in ('python', 'numpy'):
        raise ValueError('Nepoznata metoda')
    function = total_python if method == 'python' else total_numpy
    return sum(function(*make_data(size, block_seed))
               for size, block_seed in chunks(n, chunk_size, seed))


def revenue_block(size, seed):
    nights, prices = make_data(size, seed)
    return nights * prices


def total_dask(n, chunk_size, workers=2, seed=42):
    """Lijeno generisanje blokova, zatim paralelno sabiranje Dask Array-a."""
    validate_size(n, chunk_size)
    if workers < 1:
        raise ValueError('workers mora biti pozitivan')
    if n == 0:
        return 0
    blocks = [da.from_delayed(delayed(revenue_block)(size, block_seed),
                              shape=(size,), dtype=np.int64)
              for size, block_seed in chunks(n, chunk_size, seed)]
    array = da.concatenate(blocks)
    return int(array.sum(dtype=np.int64).compute(scheduler='threads', num_workers=workers))
