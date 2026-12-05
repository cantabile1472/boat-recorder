# 戦略Z4の答え合わせ：data/*/z4_bets.csv を netkeiba の結果ページで照合（単勝100円）
#  使い方: python3 tools/z4_eval.py 開始日YYYYMMDD
import sys, os, csv, glob, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jra_scrape
start = sys.argv[1] if len(sys.argv) > 1 else '20261205'
CACHE = 'data/z4_results.json'
res = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
rows = []
for f in sorted(glob.glob('data/2*/z4_bets.csv')):
    d = f.split('/')[1]
    if d < start: continue
    for r in csv.DictReader(open(f, encoding='utf-8')): rows.append((d, r))
for d, r in rows:
    rid = r['id']
    if rid in res: continue
    h = jra_scrape.get(f'https://db.netkeiba.com/race/{rid}/', 'euc-jp')
    if 'race_table_01' not in h: continue
    race = jra_scrape.parse_result(h)
    win = {}
    t = race['pays'].get('単勝')
    if t:
        for n, p in zip(t[0].split(), t[1].split()): win[n] = int(p.replace(',', ''))
    res[rid] = {'win': win, 'final': {str(x['num']): x['odds'] for x in race['horses']}}
json.dump(res, open(CACHE, 'w'), ensure_ascii=False)
by = {}
for d, r in rows:
    x = res.get(r['id'])
    pay = (x or {}).get('win', {}).get(r['num'], 0) if x else None
    b = by.setdefault(d, [0, 0, 0, 0]); b[0] += 1
    if pay is None: b[3] += 1; continue
    b[1] += pay; b[2] += pay > 0
tot = [0, 0, 0, 0]
for d in sorted(by):
    b = by[d]; tot = [a + c for a, c in zip(tot, b)]
    print(f"{d}: {b[0]}点 的中{b[2]} 払戻{b[1]}円 回収{b[1] / max(1, (b[0] - b[3]) * 100) * 100:.0f}%" + (f"（未照合{b[3]}）" if b[3] else ''))
print(f"累計: {tot[0]}点 的中{tot[2]} 購入{(tot[0] - tot[3]) * 100}円 払戻{tot[1]}円 回収{tot[1] / max(1, (tot[0] - tot[3]) * 100) * 100:.0f}%")
