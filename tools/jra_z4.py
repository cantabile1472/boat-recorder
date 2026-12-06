# 中央競馬・単勝の戦略 Z4・Z6・Z7（判定はどれも締切直後のオッズ＝jra_recorder の「締切直後」、締切8秒後）
#  戦略Z4＝1勝クラス・前走10着以下・単勝20〜80倍（過去3年 3,331頭・122%）
#  戦略Z6＝Z4のうち、1番人気が2倍超・13頭以上（過去3年 2,123頭・143%）
#  戦略Z7＝全クラス、単勝20超〜40倍、1番人気3倍超、前走より距離短縮（過去3年 1,412頭・116%）
#  出馬表（過去走）は netkeiba の shutuba_past。賭け金は戦略ごとの資金×ハーフケリー（100円単位・最低100円）。実際には買わない
#  資金 data/{z4,z6,z7}_bank.json（10万円から）、記録 data/日付/{z4,z6,z7}_bets.csv・_result.csv
#  Bluesky は config の strategy_Z4/Z6/Z7 の bsky が 'nar' のとき地方用アカウントで投稿（12/6〜 Z6・Z7 を投稿、Z4 は記録のみ）
import os, re, csv, time, json, threading, datetime, urllib.request
import jra_scrape
try:
    import nar_y5
except Exception:
    nar_y5 = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROI = {'z4': 1.21, 'z6': 1.40, 'z7': 1.15}
LOCK = threading.Lock(); CARD = {}
LO, HI, PF = 20.0, 80.0, 10


def cfg(k='z4'):
    try:
        return json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8')).get('strategy_' + k.upper(), {}) or {}
    except Exception:
        return {}


def bank(k='z4', delta=None, note=''):
    p = os.path.join(ROOT, 'data', f'{k}_bank.json')
    with LOCK:
        try:
            b = json.load(open(p, encoding='utf-8'))
        except Exception:
            b = {'bank': int(cfg(k).get('bank0', 100000)), 'log': []}
        if delta is not None:
            b['bank'] = int(round(b['bank'] + delta)); b.setdefault('log', []).append([time.strftime('%Y%m%d %H:%M'), note, int(round(delta)), b['bank']])
            json.dump(b, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
        return b['bank']


def stake(o, bk, roi):
    f = max((roi - 1) / (o - 1), 0) if o > 1 else 0
    return max(int(bk * f / 2 // 100) * 100, 100)


def bsky(k='z4'):
    return cfg(k).get('bsky') == 'nar' and nar_y5 is not None and nar_y5.ID and nar_y5.PW


def card(rid):
    """(クラス名, {馬番: 前走着順}, 今回の距離, {馬番: 前走の距離})。取れなければ None"""
    if rid in CARD: return CARD[rid]
    h = jra_scrape.get(f'https://race.netkeiba.com/race/shutuba_past.html?race_id={rid}', 'utf-8')
    if not h: return None
    i = h.find('HorseList'); head = jra_scrape.txt(h[:i if i > 0 else 20000])
    m = re.search(r'(新馬|未勝利|1勝クラス|2勝クラス|3勝クラス|オープン|\(G[1-3]\)|\(L\))', head)
    past = jra_scrape.parse_past(h)
    pf = {n: (p[0]['fin'] if p else None) for n, p in past.items()}
    md = re.search(r'(芝|ダ|障)[^0-9]{0,6}(\d{4})m', head)
    CARD[rid] = (m.group(1) if m else '', pf, int(md.group(2)) if md else None, prev_dist(h))
    return CARD[rid]


def prev_dist(h):
    """{馬番: 前走の距離}（出馬表の過去走欄の「芝1800」などから。レース名の欄は除く）"""
    out = {}
    for blk in re.findall(r'<tr class="HorseList[^"]*"[^>]*>(.*?)</tr>', h, re.S):
        mm = re.search(r'<td class="Waku">(\d+)</td>', blk)
        it = re.findall(r'<td class="Past[^"]*"[^>]*>(.*?)</td>', blk, re.S)
        if not mm or not it: continue
        t = jra_scrape.txt(re.sub(r'<div class="Data02">.*?</div>', ' ', it[0], flags=re.S))
        d = re.search(r'(芝|ダ|障)\s*(\d{4})', t)
        if d: out[int(mm.group(1))] = int(d.group(2))
    return out


def picks(tan, c):
    """{'z4': [(馬番, オッズ, メモ)], 'z6': [...], 'z7': [...]}"""
    cls, pf, dnow, pd_ = c
    fav = min(tan.values()); nh = len(tan); P = {}
    if cls == '1勝クラス':
        z4 = [(n, od, f"前走{pf.get(n)}着") for n, od in sorted(tan.items()) if LO <= od <= HI and (pf.get(n) or 0) >= PF]
        if z4: P['z4'] = z4
        if z4 and fav > 2 and nh >= 13: P['z6'] = z4
    if fav > 3 and dnow:
        z7 = [(n, od, f"{pd_[n]}→{dnow}m") for n, od in sorted(tan.items()) if 20 < od <= 40 and pd_.get(n) and dnow < pd_[n]]
        if z7: P['z7'] = z7
    return P


def judge(ddir, x, o, log=print):
    try:
        tan = {int(k): float(v) for k, v in (o.get('tan') or {}).items() if v not in (None, '', '---') and float(v) > 0}
        if len(tan) < 5: return
        c = card(x['id'])
        if not c: log(f"【Z4】{x['place']}{x['R']}R 出馬表が取れない"); return
        if not c[2] or not c[3]: log(f"【Z7】{x['place']}{x['R']}R 距離が読めない（今回{c[2]}・前走{len(c[3])}頭分）")
        for k, L in picks(tan, c).items():
            K = k.upper(); bk = bank(k); B = [(n, od, memo, stake(od, bk, ROI[k])) for n, od, memo in L]
            p = os.path.join(ddir, f'{k}_bets.csv'); new = not os.path.exists(p)
            with LOCK, open(p, 'a', encoding='utf-8', newline='') as f:
                w = csv.writer(f)
                if new: w.writerow(['time', 'id', 'place', 'R', 'post', 'num', 'odds', 'memo', 'stake', 'bank', 'fav', 'nh'])
                for n, od, memo, st in B: w.writerow([time.strftime('%H:%M:%S'), x['id'], x['place'], x['R'], f"{x['post']:%H:%M}", n, od, memo, st, bk, min(tan.values()), len(tan)])
            log(f"【{K}】{x['place']}{x['R']}R " + ' / '.join(f'{n}番 {od}倍（{memo}）{st}円' for n, od, memo, st in B))
            if bsky(k):
                r = nar_y5.postn(f"{x['place']}競馬 {x['R']}R\n単勝 " + ' / '.join(f'{n}番 {st:,}円' for n, od, memo, st in B) + f"\n#中央競馬 #競馬予想")
                if r and r[0]:
                    with LOCK, open(os.path.join(ddir, f'{k}_bsky_ref.csv'), 'a', encoding='utf-8') as f: f.write(f"{x['id']},{r[0]},{r[1]}\n")
    except Exception as e:
        log(f"【Z4】判定NG {x.get('place')}{x.get('R')}R {e!r}")


def tansho(rid):
    """{馬番(str): 単勝払戻(100円あたり)}。まだ結果が出ていなければ None。
    レース当日は db.netkeiba に結果が載るのが遅いので、先に race.netkeiba の結果ページを見る"""
    for enc in ('euc-jp', 'utf-8'):
        h = jra_scrape.get(f'https://race.netkeiba.com/race/result.html?race_id={rid}', enc)
        m = re.search(r'<tr class="Tansho">(.*?)</tr>', h or '', re.S)
        if not m or '円' not in m.group(1): continue
        tds = re.findall(r'<td class="(Result|Payout)">(.*?)</td>', m.group(1), re.S)
        nums = re.findall(r'(\d+)', jra_scrape.txt(dict(tds).get('Result', '')))
        pays = re.findall(r'([\d,]+)円', dict(tds).get('Payout', ''))
        if nums and pays and len(nums) == len(pays):
            return {n: int(p.replace(',', '')) for n, p in zip(nums, pays)}
        break
    h = jra_scrape.get(f'https://db.netkeiba.com/race/{rid}/', 'euc-jp')
    if 'race_table_01' not in (h or ''): return None
    tan = jra_scrape.parse_result(h)['pays'].get('単勝'); win = {}
    if tan:
        for n, py in zip(tan[0].split(), tan[1].split()): win[n] = int(py.replace(',', ''))
    return win


def settle(ddir, log=print):
    ok = True
    for k in ('z4', 'z6', 'z7'):
        try:
            ok = settle_k(ddir, k, log) and ok
        except Exception as e:
            log(f"【{k.upper()}】結果NG {e!r}"); ok = False
    return ok


def settle_k(ddir, k, log=print):
    """発走から10分以上たった未精算のレースを db.netkeiba の結果で照合して資金を増減。的中なら投稿"""
    K = k.upper(); pb = os.path.join(ddir, f'{k}_bets.csv'); pr = os.path.join(ddir, f'{k}_result.csv')
    if not os.path.exists(pb): return True
    bets = list(csv.DictReader(open(pb, encoding='utf-8')))
    done = {r['id'] for r in csv.DictReader(open(pr, encoding='utf-8'))} if os.path.exists(pr) else set()
    allok = True
    for rid in sorted({r['id'] for r in bets} - done):
        rs = [r for r in bets if r['id'] == rid]; hh, mm = map(int, rs[0]['post'].split(':'))
        t = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).replace(tzinfo=None)
        if t < t.replace(hour=hh, minute=mm, second=0) + datetime.timedelta(minutes=10): allok = False; continue
        win = tansho(rid)
        if win is None:
            if t > t.replace(hour=hh, minute=mm, second=0) + datetime.timedelta(minutes=40): log(f"【{K}】{rs[0]['place']}{rs[0]['R']}R 結果ページが取れない")
            allok = False; continue
        inv = sum(int(r['stake']) for r in rs); hits = [(r['num'], int(r['stake']), int(r['stake']) * win[r['num']] // 100) for r in rs if r['num'] in win]
        ret = sum(h_[2] for h_ in hits)
        new = not os.path.exists(pr)
        with LOCK, open(pr, 'a', encoding='utf-8', newline='') as f:
            w = csv.writer(f)
            if new: w.writerow(['id', 'place', 'R', 'n', 'win', 'pay', 'hit', 'inv', 'ret'])
            w.writerow([rid, rs[0]['place'], rs[0]['R'], len(rs), '/'.join(win), '/'.join(map(str, win.values())), len(hits), inv, ret])
        bank(k, ret - inv, f"{rs[0]['place']}{rs[0]['R']}R")
        log(f"【{K}結果】{rs[0]['place']}{rs[0]['R']}R 単勝{list(win)} 購入{inv}円 払戻{ret}円 資金{bank(k):,}円")
        if hits and bsky(k):
            ref = None
            pf = os.path.join(ddir, f'{k}_bsky_ref.csv')
            if os.path.exists(pf):
                for l in open(pf, encoding='utf-8'):
                    a = l.strip().split(',')
                    if a[0] == rid: ref = (a[1], a[2])
            n, st, rt = hits[0]
            nar_y5.postn(f"🎯的中🎯 {rs[0]['place']}競馬 {rs[0]['R']}R\n単勝 {n}番\n💰{st:,}円 → {rt:,}円\n#中央競馬 #競馬予想", ref)
    return allok
