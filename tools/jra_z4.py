# 戦略Z4（中央競馬・単勝）：1勝クラスで、前走10着以下、単勝20〜80倍の馬
#  判定は締切直後のオッズ（jra_recorder の「締切直後」＝締切8秒後）。出馬表（過去走）は netkeiba の shutuba_past から
#  賭け金：資金×ハーフケリー（想定回収率 ROI=1.21、100円単位・最低100円）。資金は data/z4_bank.json（10万円から）。実際には買わない
#  記録：data/日付/z4_bets.csv・z4_result.csv。Bluesky は config の strategy_Z4.bsky が 'nar' のとき地方用アカウントで投稿
# 試験（記録のみ・1点100円・通知もBlueskyもなし。12/6決定）→ data/日付/z67_bets.csv・z67_result.csv（rule列）
#  戦略Z6＝Z4のうち、1番人気が2倍超・13頭以上（過去3年 2,123頭・143%）
#  戦略Z7＝全クラス、単勝20超〜40倍、1番人気3倍超、前走より距離短縮（過去3年 1,412頭・116%）
import os, re, csv, time, json, threading, datetime, urllib.request
import jra_scrape
try:
    import nar_y5
except Exception:
    nar_y5 = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); BANK_P = os.path.join(ROOT, 'data', 'z4_bank.json'); ROI = 1.21
LOCK = threading.Lock(); CARD = {}
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36'}
LO, HI, PF = 20.0, 80.0, 10


def cfg():
    try:
        return json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8')).get('strategy_Z4', {}) or {}
    except Exception:
        return {}


def bank(delta=None, note=''):
    with LOCK:
        try:
            b = json.load(open(BANK_P, encoding='utf-8'))
        except Exception:
            b = {'bank': int(cfg().get('bank0', 100000)), 'log': []}
        if delta is not None:
            b['bank'] = int(round(b['bank'] + delta)); b.setdefault('log', []).append([time.strftime('%Y%m%d %H:%M'), note, int(round(delta)), b['bank']])
            json.dump(b, open(BANK_P, 'w', encoding='utf-8'), ensure_ascii=False)
        return b['bank']


def stake(o, bk):
    f = max((ROI - 1) / (o - 1), 0) if o > 1 else 0
    return max(int(bk * f / 2 // 100) * 100, 100)


def bsky():
    return cfg().get('bsky') == 'nar' and nar_y5 is not None and nar_y5.ID and nar_y5.PW


def card(rid):
    """(クラス名, {馬番: 前走着順})。取れなければ None"""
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


def judge67(ddir, x, tan, c, log):
    """戦略Z6・Z7（記録のみ）"""
    cls, pf, dnow, pd_ = c
    fav = min(tan.values()); nh = len(tan); rows = []
    if not dnow or not pd_: log(f"【Z6・Z7】{x['place']}{x['R']}R 距離が読めない（今回{dnow}・前走{len(pd_)}頭分）")
    if cls == '1勝クラス' and fav > 2 and nh >= 13:
        rows += [('Z6', n, od) for n, od in sorted(tan.items()) if LO <= od <= HI and (pf.get(n) or 0) >= PF]
    if fav > 3 and dnow:
        rows += [('Z7', n, od) for n, od in sorted(tan.items()) if 20 < od <= 40 and pd_.get(n) and dnow < pd_[n]]
    if not rows: return
    p = os.path.join(ddir, 'z67_bets.csv'); new = not os.path.exists(p)
    with LOCK, open(p, 'a', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        if new: w.writerow(['time', 'rule', 'id', 'place', 'R', 'post', 'cls', 'num', 'odds', 'fav', 'nh', 'pfin', 'dist', 'pdist'])
        for rl, n, od in rows: w.writerow([time.strftime('%H:%M:%S'), rl, x['id'], x['place'], x['R'], f"{x['post']:%H:%M}", cls, n, od, fav, nh, pf.get(n), dnow, pd_.get(n)])
    log(f"【Z6・Z7 記録】{x['place']}{x['R']}R " + ' / '.join(f'{rl} {n}番 {od}倍' for rl, n, od in rows))


def judge(ddir, x, o, log=print):
    try:
        tan = {int(k): float(v) for k, v in (o.get('tan') or {}).items() if v not in (None, '', '---') and float(v) > 0}
        if len(tan) < 5: return
        c = card(x['id'])
        if not c: log(f"【Z4】{x['place']}{x['R']}R 出馬表が取れない"); return
        try:
            judge67(ddir, x, tan, c, log)
        except Exception as e:
            log(f"【Z6・Z7】判定NG {e!r}")
        cls, pf = c[0], c[1]
        if cls != '1勝クラス': return
        picks = [(n, od, pf.get(n)) for n, od in sorted(tan.items()) if LO <= od <= HI and (pf.get(n) or 0) >= PF]
        if not picks: return
        bk = bank(); B = [(n, od, f_, stake(od, bk)) for n, od, f_ in picks]
        p = os.path.join(ddir, 'z4_bets.csv'); new = not os.path.exists(p)
        with LOCK, open(p, 'a', encoding='utf-8', newline='') as f:
            w = csv.writer(f)
            if new: w.writerow(['time', 'id', 'place', 'R', 'post', 'num', 'odds', 'pfin', 'stake', 'bank'])
            for n, od, f_, st in B: w.writerow([time.strftime('%H:%M:%S'), x['id'], x['place'], x['R'], f"{x['post']:%H:%M}", n, od, f_, st, bk])
        log(f"【Z4】{x['place']}{x['R']}R " + ' / '.join(f'{n}番 {od}倍（前走{f_}着）{st}円' for n, od, f_, st in B))
        if bsky():
            r = nar_y5.postn(f"{x['place']}競馬 {x['R']}R\n単勝 " + ' / '.join(f'{n}番 {st:,}円' for n, od, f_, st in B) + f"\n#中央競馬 #競馬予想")
            if r and r[0]:
                with LOCK, open(os.path.join(ddir, 'z4_bsky_ref.csv'), 'a', encoding='utf-8') as f: f.write(f"{x['id']},{r[0]},{r[1]}\n")
    except Exception as e:
        log(f"【Z4】判定NG {x.get('place')}{x.get('R')}R {e!r}")


def settle67(ddir, log=print):
    pb = os.path.join(ddir, 'z67_bets.csv'); pr = os.path.join(ddir, 'z67_result.csv')
    if not os.path.exists(pb): return True
    bets = list(csv.DictReader(open(pb, encoding='utf-8')))
    done = {(r['id']) for r in csv.DictReader(open(pr, encoding='utf-8'))} if os.path.exists(pr) else set()
    allok = True
    for rid in sorted({r['id'] for r in bets} - done):
        rs = [r for r in bets if r['id'] == rid]; hh, mm = map(int, rs[0]['post'].split(':'))
        t = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).replace(tzinfo=None)
        if t < t.replace(hour=hh, minute=mm, second=0) + datetime.timedelta(minutes=10): allok = False; continue
        h = jra_scrape.get(f'https://db.netkeiba.com/race/{rid}/', 'euc-jp')
        if 'race_table_01' not in h: allok = False; continue
        tan = jra_scrape.parse_result(h)['pays'].get('単勝'); win = {}
        if tan:
            for n, py in zip(tan[0].split(), tan[1].split()): win[n] = int(py.replace(',', ''))
        new = not os.path.exists(pr)
        with LOCK, open(pr, 'a', encoding='utf-8', newline='') as f:
            w = csv.writer(f)
            if new: w.writerow(['id', 'rule', 'place', 'R', 'num', 'odds', 'hit', 'pay'])
            for r in rs: w.writerow([rid, r['rule'], r['place'], r['R'], r['num'], r['odds'], int(r['num'] in win), win.get(r['num'], 0)])
        log(f"【Z6・Z7結果】{rs[0]['place']}{rs[0]['R']}R 単勝{list(win)} " + ' / '.join(f"{r['rule']} {r['num']}番{'◎' if r['num'] in win else '×'}" for r in rs))
    return allok


def settle(ddir, log=print):
    try:
        ok67 = settle67(ddir, log)
    except Exception as e:
        log(f"【Z6・Z7】結果NG {e!r}"); ok67 = False
    return settle4(ddir, log) and ok67


def settle4(ddir, log=print):
    """発走から10分以上たった未精算のレースを db.netkeiba の結果で照合して資金を増減。的中なら投稿"""
    pb = os.path.join(ddir, 'z4_bets.csv'); pr = os.path.join(ddir, 'z4_result.csv')
    if not os.path.exists(pb): return True
    bets = list(csv.DictReader(open(pb, encoding='utf-8')))
    done = {r['id'] for r in csv.DictReader(open(pr, encoding='utf-8'))} if os.path.exists(pr) else set()
    allok = True
    for rid in sorted({r['id'] for r in bets} - done):
        rs = [r for r in bets if r['id'] == rid]; hh, mm = map(int, rs[0]['post'].split(':'))
        t = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).replace(tzinfo=None)
        if t < t.replace(hour=hh, minute=mm, second=0) + datetime.timedelta(minutes=10): allok = False; continue
        h = jra_scrape.get(f'https://db.netkeiba.com/race/{rid}/', 'euc-jp')
        if 'race_table_01' not in h: allok = False; continue
        tan = jra_scrape.parse_result(h)['pays'].get('単勝'); win = {}
        if tan:
            for n, py in zip(tan[0].split(), tan[1].split()): win[n] = int(py.replace(',', ''))
        inv = sum(int(r['stake']) for r in rs); hits = [(r['num'], int(r['stake']), int(r['stake']) * win[r['num']] // 100) for r in rs if r['num'] in win]
        ret = sum(h_[2] for h_ in hits)
        new = not os.path.exists(pr)
        with LOCK, open(pr, 'a', encoding='utf-8', newline='') as f:
            w = csv.writer(f)
            if new: w.writerow(['id', 'place', 'R', 'n', 'win', 'pay', 'hit', 'inv', 'ret'])
            w.writerow([rid, rs[0]['place'], rs[0]['R'], len(rs), '/'.join(win), '/'.join(map(str, win.values())), len(hits), inv, ret])
        bank(ret - inv, f"{rs[0]['place']}{rs[0]['R']}R")
        log(f"【Z4結果】{rs[0]['place']}{rs[0]['R']}R 単勝{list(win)} 購入{inv}円 払戻{ret}円 資金{bank():,}円")
        if hits and bsky():
            ref = None
            pf = os.path.join(ddir, 'z4_bsky_ref.csv')
            if os.path.exists(pf):
                for l in open(pf, encoding='utf-8'):
                    a = l.strip().split(',')
                    if a[0] == rid: ref = (a[1], a[2])
            n, st, rt = hits[0]
            nar_y5.postn(f"🎯的中🎯 {rs[0]['place']}競馬 {rs[0]['R']}R\n単勝 {n}番\n💰{st:,}円 → {rt:,}円\n#中央競馬 #競馬予想", ref)
    return allok
