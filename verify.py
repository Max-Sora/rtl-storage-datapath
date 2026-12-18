import csv
from pathlib import Path


def rows(name):
    with open(name, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


from flow import sim

for folder in ['build', 'waves', 'logs', 'raw']:
    Path(folder).mkdir(exist_ok=True)
sources = sorted(str(f) for f in Path('rtl').glob('*.sv')) + ['tests/top.sv']
for depth in (3, 16, 64):
    for mode in (['demo', 'directed', 'random'] if depth==16 else ['random']):
        label = mode+str(depth)
        sim(label, 'top', sources, 'stream_tb', [f'-Ptop.DEPTH={depth}'],
            dict(D=str(depth), MODE=mode))
        print('PASS', label)
    counts = rows(f'raw/coverage{depth}.csv')
    reference = next(r for r in rows('reports/totals.csv') if int(r['depth'])==depth)
    assert len(counts)==10
    for k in ('cycles', 'push', 'pop', 'flushed', 'end_queued', 'final_count'):
        assert sum(int(r[k]) for r in counts)==int(reference[k])
assert rows('raw/demo.csv')[6]['crc_hex']=='CBF43926'
print('PASS: 30,000 random cycles and CRC 0xCBF43926')
