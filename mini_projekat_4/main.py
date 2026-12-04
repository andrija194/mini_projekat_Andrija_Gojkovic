"""Pokretanje eksperimenata: python main.py --help."""
import argparse
import cProfile
import csv
import io
import json
import os
from pathlib import Path
import platform
import pstats
import statistics
import time
from datetime import datetime, timezone
from importlib.metadata import version

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from revenue import make_data, total_python, total_numpy, total_stream, total_dask, validate_size

ROOT = Path(__file__).resolve().parent


def measure(function, repeats):
    function()  # zagrijavanje; ne ulazi u mjerenje
    times = []
    results = []
    for _ in range(repeats):
        start = time.perf_counter()
        results.append(function())
        times.append(time.perf_counter() - start)
    if len(set(results)) != 1:
        raise RuntimeError('Nedeterminističan rezultat')
    return statistics.median(times), results[0], times


def run(args):
    validate_size(args.small, args.chunk_size)
    validate_size(args.large, args.chunk_size)
    if args.small < 1 or args.large <= args.small or args.repeats < 1 or args.workers < 1:
        raise ValueError('Potrebno: 0 < small < large, repeats >= 1, workers >= 1')
    out = ROOT / 'results'
    out.mkdir(exist_ok=True)
    nights, prices = make_data(args.small)
    profiler = cProfile.Profile()
    profiler.runcall(total_python, nights, prices)
    profiler.dump_stats(str(out / 'baseline.prof'))
    stream = io.StringIO()
    pstats.Stats(profiler, stream=stream).strip_dirs().sort_stats('cumulative').print_stats(15)
    (out / 'profile.txt').write_text(stream.getvalue(), encoding='utf-8')
    rows = []
    suites = [
        ('Mali: samo obračun', args.small, [
            ('Python', lambda: total_python(nights, prices)),
            ('NumPy', lambda: total_numpy(nights, prices))]),
        ('Veliki: generisanje + obračun', args.large, [
            ('Python streaming', lambda: total_stream(args.large, args.chunk_size, 'python')),
            ('NumPy streaming', lambda: total_stream(args.large, args.chunk_size)),
            ('Dask 1 worker', lambda: total_dask(args.large, args.chunk_size, 1)),
            (f'Dask {args.workers} workers', lambda: total_dask(args.large, args.chunk_size, args.workers))])]
    for group, n, methods in suites:
        baseline = expected = None
        for method, function in methods:
            seconds, result, samples = measure(function, args.repeats)
            if baseline is None:
                baseline, expected = seconds, result
            if result != expected:
                raise RuntimeError(f'Različit rezultat: {method}')
            row = dict(group=group, n=n, method=method, seconds=seconds,
                       speedup=baseline / seconds, total_cents=result, samples=samples)
            rows.append(row)
            print(f'{method:20s} n={n:,}: {seconds:.6f} s | {row["speedup"]:.2f}x | {result} centi', flush=True)
    metadata = dict(date_utc=datetime.now(timezone.utc).isoformat(), python=platform.python_version(),
                    system=platform.platform(), cpu=platform.processor(), logical_cpus=os.cpu_count(),
                    versions={x: version(x) for x in ('numpy', 'dask', 'matplotlib')},
                    arguments=vars(args), rows=rows)
    (out / 'benchmark.json').write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding='utf-8')
    with (out / 'benchmark.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=[k for k in rows[0] if k != 'samples'])
        writer.writeheader()
        writer.writerows({k: v for k, v in row.items() if k != 'samples'} for row in rows)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), layout='constrained')
    for axis, (group, n, _) in zip(axes, suites):
        subset = [r for r in rows if r['group'] == group]
        bars = axis.bar([r['method'].replace(' ', '\n') for r in subset],
                        [r['speedup'] for r in subset], color=['#64748b', '#0f766e', '#2563eb', '#9333ea'][:len(subset)])
        axis.bar_label(bars, labels=[f'{r["speedup"]:.1f}x' for r in subset], padding=4)
        axis.set_title(f'{group}\n{n:,} rezervacija')
        axis.set_ylabel('Ubrzanje u odnosu na Python')
        axis.set_ylim(0, max(r['speedup'] for r in subset) * 1.2)
        axis.grid(axis='y', alpha=.2)
    fig.savefig(out / 'speedup.png', dpi=160)
    plt.close(fig)
    table = '| Skup | Metoda | N | Vrijeme (s) | Ubrzanje | Prihod (centi) |\n|---|---|---:|---:|---:|---:|\n'
    for row in rows:
        table += f'| {row["group"]} | {row["method"]} | {row["n"]:,} | {row["seconds"]:.6f} | {row["speedup"]:.2f}x | {row["total_cents"]} |\n'
    report = ROOT / 'README.md'
    if report.exists():
        text = report.read_text(encoding='utf-8')
        before, rest = text.split('<!-- RESULTS_START -->', 1)
        _, after = rest.split('<!-- RESULTS_END -->', 1)
        text = before + '<!-- RESULTS_START -->\n' + table + '<!-- RESULTS_END -->' + after
        small_numpy = rows[1]
        large_numpy, dask_one, dask_many = rows[3:6]
        conclusion = (
            f'Na manjem skupu NumPy je postigao **{small_numpy["speedup"]:.2f}x** ubrzanje '
            f'u odnosu na Python petlju. Uslov od najmanje 5x '
            f'{"je ispunjen" if small_numpy["speedup"] >= 5 else "nije ispunjen"}. '
            f'Na većem skupu Dask sa {args.workers} radnika postigao je '
            f'**{dask_many["speedup"]:.2f}x** ubrzanje u odnosu na Python obradu po blokovima. '
            f'Odnos vremena Dask verzije sa jednim radnikom i verzije sa {args.workers} radnika '
            f'iznosi **{dask_one["seconds"] / dask_many["seconds"]:.2f}**, '
            f'a odnos NumPy streaming vremena i vremena iste Dask verzije '
            f'**{large_numpy["seconds"] / dask_many["seconds"]:.2f}**. '
            'Odnos veći od 1 znači da je posmatrana Dask verzija brža. '
            'Sve metode unutar istog eksperimenta dale su potpuno isti rezultat.')
        environment = (
            f'Mjerenje (UTC): `{metadata["date_utc"]}`. '
            f'Okruženje: `{metadata["system"]}`, Python `{metadata["python"]}`, '
            f'NumPy `{metadata["versions"]["numpy"]}`, Dask `{metadata["versions"]["dask"]}`; '
            f'broj prijavljenih logičkih procesora: {metadata["logical_cpus"]}.')
        for name, content in [('CONCLUSION', conclusion), ('ENV', environment)]:
            start_marker, end_marker = f'<!-- {name}_START -->', f'<!-- {name}_END -->'
            if start_marker in text and end_marker in text:
                head, tail = text.split(start_marker, 1)
                _, tail = tail.split(end_marker, 1)
                text = head + start_marker + '\n' + content + '\n' + end_marker + tail
        report.write_text(text, encoding='utf-8')
    print(f'NumPy >= 5x: {rows[1]["speedup"] >= 5}. Rezultati: {out}')
    if rows[1]['speedup'] < 5:
        raise RuntimeError('Na ovom računaru nije dostignuto 5x; pogledati izmjerene rezultate.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Mini projekat 4 – optimizacija obračuna rezervacija')
    parser.add_argument('--small', type=int, default=2_000_000)
    parser.add_argument('--large', type=int, default=20_000_000)
    parser.add_argument('--chunk-size', type=int, default=1_000_000)
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--repeats', type=int, default=3)
    run(parser.parse_args())
