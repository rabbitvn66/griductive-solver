"""Render report figures from the existing experiment CSV; requires matplotlib.

Run with a Python environment containing matplotlib. This does not rerun solvers.
"""
import argparse
import csv
import os
import statistics
import tempfile
from pathlib import Path

os.environ.setdefault('MPLCONFIGDIR', str(Path(tempfile.gettempdir()) / 'griductive-report-mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, ScalarFormatter

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT / 'experiments/report_2026-11-26/main/results.csv')
    parser.add_argument('--output', type=Path, default=ROOT / 'docs/figures')
    args = parser.parse_args()
    rows = list(csv.DictReader(args.input.open(encoding='utf-8')))
    assert len(rows) == 72 and all(r['outcome'] == 'SOLVED' for r in rows)
    ids = sorted({r['puzzle_id'] for r in rows})
    assert len(ids) == 6
    configs = [('baseline', 'step'), ('shortcut', 'step'), ('baseline', 'wave'), ('shortcut', 'wave')]
    def group(pid, variant, mode):
        group_rows = [r for r in rows if (r['puzzle_id'], r['variant'], r['mode']) == (pid, variant, mode)]
        assert len(group_rows) == 3 and {r['repeat'] for r in group_rows} == {'1', '2', '3'}
        return group_rows

    args.output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'svg.fonttype': 'none', 'pdf.fonttype': 42})
    labels = [f'{pid}  ({int(group(pid, "baseline", "step")[0]["size"])}×{int(group(pid, "baseline", "step")[0]["size"])})' for pid in ids]

    def save(fig, name):
        for extension in ('png', 'svg', 'pdf'):
            fig.savefig(args.output / f'{name}.{extension}', dpi=300, bbox_inches='tight')
            if extension == 'svg':
                path = args.output / f'{name}.{extension}'
                path.write_text('\n'.join(line.rstrip() for line in path.read_text(encoding='utf-8').splitlines())+'\n', encoding='utf-8')
        plt.close(fig)

    reductions = []
    fig, ax = plt.subplots(figsize=(9.3, 5.7), layout='constrained')
    for mode, offset, color, hatch in [('step', -0.19, '#0072B2', ''), ('wave', 0.19, '#D55E00', '//')]:
        values = []
        for pid in ids:
            base = {int(r['sat_calls']) for r in group(pid, 'baseline', mode)}
            short = {int(r['sat_calls']) for r in group(pid, 'shortcut', mode)}
            assert len(base) == len(short) == 1
            b, s = base.pop(), short.pop()
            value = 100 * (b - s) / b
            values.append(value)
            reductions.append([pid, mode, b, s, value])
        bars = ax.barh([i+offset for i in range(6)], values, height=0.33,
                       color=color, label=mode, hatch=hatch, edgecolor='white')
        ax.bar_label(bars, labels=[f'{v:.1f}%' for v in values], padding=5, fontsize=10)
    ax.set_yticks(range(6), labels)
    ax.invert_yaxis()
    ax.set_xlim(0, 45)
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    ax.axvline(0, color='#222222', linewidth=1.1)
    ax.set_axisbelow(True)
    ax.grid(axis='x', alpha=0.2)
    ax.set_xlabel('Mức giảm SAT calls khi bật shortcut (%)')
    ax.set_title('Shortcut giảm số truy vấn trên cả sáu puzzle', loc='left', pad=46, weight='bold')
    ax.legend(loc='lower left', bbox_to_anchor=(0, 1.01), ncol=2, frameon=False)
    save(fig, 'sat_calls_shortcut_reduction')

    timing = []
    fig, ax = plt.subplots(figsize=(9.8, 7.1), layout='constrained')
    for (variant, mode), offset, color, marker in zip(configs, [-0.27, -0.09, 0.09, 0.27],
            ['#0072B2', '#D55E00', '#009E73', '#CC79A7'], ['o', 's', '^', 'D']):
        mids, lows, highs = [], [], []
        for pid in ids:
            values = [float(r['solve_runtime_ms']) for r in group(pid, variant, mode)]
            lo, mid, hi = min(values), statistics.median(values), max(values)
            assert 0 < lo <= mid <= hi
            mids.append(mid); lows.append(mid-lo); highs.append(hi-mid)
            timing.append([pid, variant, mode, lo, mid, hi])
        ax.errorbar(mids, [i+offset for i in range(6)], xerr=[lows, highs],
                    fmt=marker, color=color, markersize=6, capsize=3, linewidth=1.4,
                    label=f'{variant}/{mode}', linestyle='none')
    ax.set_yticks(range(6), labels)
    ax.invert_yaxis()
    ax.set_xscale('log')
    ax.set_xlim(4, 10000)
    ax.set_xticks([5, 10, 50, 100, 500, 1000, 5000, 10000])
    ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.set_axisbelow(True)
    ax.grid(axis='x', which='major', alpha=0.25)
    ax.set_xlabel('Thời gian giải (ms, trục log) · điểm: trung vị; thanh: min–max của 3 lượt')
    ax.set_title('Thời gian giải và dao động giữa các lần lặp', loc='left', pad=65, weight='bold')
    ax.legend(loc='lower left', bbox_to_anchor=(0, 1.01), ncol=2, frameon=False, fontsize=10)
    save(fig, 'solve_runtime_comparison')

    for filename, header, data in [
        ('sat_calls_shortcut_reduction.csv', ['puzzle_id', 'mode', 'baseline_calls', 'shortcut_calls', 'reduction_percent'], reductions),
        ('solve_runtime_comparison.csv', ['puzzle_id', 'variant', 'mode', 'min_ms', 'median_ms', 'max_ms'], timing),
    ]:
        with (args.output / filename).open('w', newline='', encoding='utf-8') as handle:
            writer = csv.writer(handle); writer.writerow(header); writer.writerows(data)
    print(f'Exported 2 figures (PNG/SVG/PDF) and 2 data tables to {args.output}')


if __name__ == '__main__':
    main()
