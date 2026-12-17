"""Draw the league-average holdout comparison from the calibration report."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
report = json.loads((ROOT / 'reports/calibration.json').read_text(encoding='utf-8'))
metrics = report['metrics_by_batter_style_and_phase']['League Average']
parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 245" role="img" aria-label="League average model and observed runs per legal ball">',
         '<rect width="560" height="245" rx="12" fill="#101c30"/>',
         '<g font-family="Arial,sans-serif" fill="#e6edf7">',
         '<text x="20" y="27" font-size="16" font-weight="bold">2026 holdout · runs per legal ball</text>',
         '<rect x="20" y="40" width="12" height="12" fill="#58c6df"/><text x="38" y="50" font-size="12">Model</text>',
         '<rect x="105" y="40" width="12" height="12" fill="#f2b66d"/><text x="123" y="50" font-size="12">Observed</text>']
for i, phase in enumerate(('Powerplay', 'Middle', 'Death')):
    y = 78 + i * 49
    parts.append(f'<text x="20" y="{y+13}" font-size="13">{phase}</text>')
    for j, (key, color) in enumerate((('model_runs_per_legal_ball', '#58c6df'), ('observed_runs_per_legal_ball', '#f2b66d'))):
        value = metrics[phase][key]
        width = min(value / 2 * 340, 340)
        parts.append(f'<rect x="110" y="{y+j*17}" width="{width:.1f}" height="12" rx="3" fill="{color}"/>'
                     f'<text x="{116+width:.1f}" y="{y+j*17+11}" font-size="11">{value:.3f}</text>')
parts.append('<text x="20" y="235" font-size="11" fill="#a8bdd5">Source: reports/calibration.json · league-average model</text></g></svg>\n')
out = ROOT / 'docs/holdout-comparison.svg'
out.parent.mkdir(exist_ok=True)
out.write_text(''.join(parts), encoding='utf-8')
