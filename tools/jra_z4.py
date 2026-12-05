# 戦略Z4（中央競馬・単勝・記録のみ）：1勝クラスで、前走10着以下、単勝20〜80倍の馬
#  判定は締切40秒前のオッズ（jra_recorder の「40秒前」）。出馬表（過去走）は netkeiba の shutuba_past から
#  記録：data/日付/z4_bets.csv。結果の照合は tools/z4_eval.py（翌朝）
import os, re, csv, time, threading, urllib.request
import jra_scrape
LOCK = threading.Lock(); CARD = {}
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36'}
LO, HI, PF = 20.0, 80.0, 10


def card(rid):
    """(クラス名, {馬番: 前走着順})。取れなければ None"""
    if rid in CARD: return CARD[rid]
    h = jra_scrape.get(f'https://race.netkeiba.com/race/shutuba_past.html?race_id={rid}', 'utf-8')
    if not h: return None
    i = h.find('HorseList'); head = jra_scrape.txt(h[:i if i > 0 else 20000])
    m = re.search(r'(新馬|未勝利|1勝クラス|2勝クラス|3勝クラス|オープン|\(G[1-3]\)|\(L\))', head)
    past = jra_scrape.parse_past(h)
    pf = {n: (p[0]['fin'] if p else None) for n, p in past.items()}
    CARD[rid] = (m.group(1) if m else '', pf)
    return CARD[rid]


def judge(ddir, x, o, log=print):
    try:
        tan = {int(k): float(v) for k, v in (o.get('tan') or {}).items() if v not in (None, '', '---') and float(v) > 0}
        if len(tan) < 5: return
        c = card(x['id'])
        if not c: log(f"【Z4】{x['place']}{x['R']}R 出馬表が取れない"); return
        cls, pf = c
        if cls != '1勝クラス': return
        picks = [(n, od, pf.get(n)) for n, od in sorted(tan.items()) if LO <= od <= HI and (pf.get(n) or 0) >= PF]
        if not picks: return
        p = os.path.join(ddir, 'z4_bets.csv'); new = not os.path.exists(p)
        with LOCK, open(p, 'a', encoding='utf-8', newline='') as f:
            w = csv.writer(f)
            if new: w.writerow(['time', 'id', 'place', 'R', 'post', 'num', 'odds40s', 'pfin'])
            for n, od, f_ in picks: w.writerow([time.strftime('%H:%M:%S'), x['id'], x['place'], x['R'], f"{x['post']:%H:%M}", n, od, f_])
        log(f"【Z4】{x['place']}{x['R']}R " + ' / '.join(f'{n}番 {od}倍（前走{f_}着）' for n, od, f_ in picks))
    except Exception as e:
        log(f"【Z4】判定NG {x.get('place')}{x.get('R')}R {e!r}")
