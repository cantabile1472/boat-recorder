# 戦略Z5（地方競馬・単勝。12/3開始）：締切後の最終オッズ（発走1分前、12/6〜。それまでは締切1分前）で判定して、通知・Bluesky（地方用アカウント）・資金管理
#  条件の中身は公開しない：GitHub の secret「NAR_Z5_RULES」（JSON）から読む。無ければ何もしない
#  使うもの：1分前の単勝オッズ（人気・頭数）、出馬表（レース名・前走）、当日メニュー（RaceList）の馬場状態
#  賭け金：資金×ハーフケリー（想定回収率は secret の roi、100円単位で切り捨て・最低100円）。資金は data/z5_bank.json（10万円から）
#  1頭に複数の案が当たっても買うのは1回。投稿には条件や計算は書かない
import os, re, csv, json, datetime, threading
import nar_y5
JST = datetime.timezone(datetime.timedelta(hours=9))
now = lambda: datetime.datetime.now(JST)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK = threading.Lock()
BANK_P = os.path.join(ROOT, 'data', 'z5_bank.json')
_BABA_CACHE = {}


def rules():
    try:
        return json.loads(os.environ.get('NAR_Z5_RULES', '') or 'null')
    except Exception:
        return None


def cfg():
    try:
        return json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8')).get('strategy_Z5', {}) or {}
    except Exception:
        return {}


def num(s):
    try:
        return float(str(s).replace(',', ''))
    except Exception:
        return 0.0


def grade(title):
    t = (title or '').translate(str.maketrans('ＡＢＣ', 'ABC'))
    for k in ('新馬', '２歳', '2歳', 'A', 'B', 'C'):
        if k in t:
            return k
    return '他'


def track_of(get, base, ds, bc, R, log=print):
    """当日メニューから、そのレースの馬場状態（良・稍重・重・不良）。5分ごとに取り直す"""
    c = _BABA_CACHE.get(bc)
    if not c or (now() - c[0]).total_seconds() > 300:
        h = get(f'{base}RaceList?k_raceDate={ds}&k_babaCode={bc}') or ''
        t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', h))
        m = {}
        for r in re.finditer(r'(\d{1,2})R\s+\d{1,2}:\d\d\s(.*?)オッズ', t):
            g = re.search(r'\s(良|稍重|重|不良)\s+\d+\s*$', r.group(2))
            if g:
                m[int(r.group(1))] = g.group(1)
        c = (now(), m); _BABA_CACHE[bc] = c
    return c[1].get(int(R), '')


def bank(delta=None, note=''):
    with LOCK:
        try:
            b = json.load(open(BANK_P, encoding='utf-8'))
        except Exception:
            b = {'bank': int(cfg().get('bank0', 100000)), 'log': []}
        if delta is not None:
            b['bank'] = int(round(b['bank'] + delta)); b.setdefault('log', []).append([f'{now():%Y%m%d %H:%M}', note, int(round(delta)), b['bank']])
            json.dump(b, open(BANK_P, 'w', encoding='utf-8'), ensure_ascii=False)
        return b['bank']


def stake(o, bk, roi):
    f = max((roi - 1) / (o - 1), 0) if o > 1 else 0
    return max(int(bk * f / 2 // 100) * 100, 100)


def plans(R_, tan, cards, title, track):
    """[(馬番, 今のオッズ, 当たった案の名前のリスト)]。R_＝secret の中身"""
    if not R_ or track not in R_.get('track', []) or grade(title) not in R_.get('grade', []):
        return []
    order = sorted(tan, key=lambda k: (tan[k], k)); n = len(order); out = []
    for i, hn in enumerate(order):
        rank = i + 1; pos = rank / n; hit = []
        c = cards.get(hn) or {}; p0 = next((p for p in (c.get('past') or []) if p), {}) or {}
        try:
            run = int(str(p0.get('corner', '')).split('-')[0]) / (p0.get('nh') or 12)
        except Exception:
            run = None
        for pl in R_.get('plans', []):
            ok = True
            if 'pos' in pl: ok &= pl['pos'][0] < pos <= pl['pos'][1]
            if 'rank' in pl: ok &= pl['rank'][0] <= rank <= pl['rank'][1]
            if 'run' in pl: ok &= run is not None and run <= pl['run']
            if ok: hit.append(pl['name'])
        if hit:
            out.append((hn, tan[hn], hit))
    return out


def judge(ddir, place, R, close, post_t, rec, cards, title, track, notify, log):
    R_ = rules(); c = cfg()
    if not R_ or not c.get('on', True):
        return
    tan = {int(r[0]): num(r[1]) for r in rec.get('tf') or [] if num(r[1]) > 0}
    if len(tan) < 5:
        return
    P = plans(R_, tan, cards, title, track)
    if not P:
        return
    bk = bank(); roi = float(R_.get('roi', 1.2))
    B = [(hn, stake(o, bk, roi), o, hit) for hn, o, hit in P]
    nar_y5.append(ddir, 'z5_bets.csv', 'time,place,R,close,post,num,stake,odds,plans,bank', [[f'{now():%H:%M:%S}', place, R, close, post_t, hn, st, o, '/'.join(h), bk] for hn, st, o, h in B])
    log(f"【Z5】{place}{R}R " + ' / '.join(f'{hn}番 {st}円（{"/".join(h)}）' for hn, st, o, h in B))
    if c.get('notify', True):
        notify(f"地方 {place}{R}R 単勝 " + ' / '.join(f'{hn}番 {st:,}円' for hn, st, _, _ in B),
               f"確定（戦略Z5・締切後オッズ）締切{close}\n" + '\n'.join(f"{hn}番　{st:,}円　今{o:.1f}倍（{'/'.join(h)}）" for hn, st, o, h in B) + f"\n資金 {bk:,}円")
    if c.get('bsky', True) and (nar_y5.ID and nar_y5.PW):
        r = nar_y5.post(f"{place}競馬 {R}R\n単勝 " + ' / '.join(f'{hn}番 {st:,}円' for hn, st, _, _ in B) + f"\n#地方競馬 #{place}競馬")
        if r and r[0]:
            nar_y5.append(ddir, 'z5_bsky_ref.csv', 'place,R,uri,cid', [[place, R, r[0], r[1]]])


def win_pay(html):
    """成績ページ（RaceMarkTable）の単勝の {馬番: 100円あたり払戻}。まだ無ければ None"""
    i = html.find('newRefundTable')
    if i < 0:
        return None
    seg = html[i:html.find('</section>', i) if html.find('</section>', i) > 0 else None]
    kind = ''; out = {}
    for t in re.finditer(r'<td class="title"[^>]*>\s*([^<]+?)\s*</td>|<td class="[^"]*">\s*([\d\s\-－→]+?)\s*</td>\s*<td class="refundMoney">\s*([\d,]+)円', seg):
        if t.group(1):
            kind = t.group(1).strip()
        elif kind == '単勝' and len(re.findall(r'\d+', t.group(2))) == 1:
            out[int(re.findall(r'\d+', t.group(2))[0])] = int(t.group(3).replace(',', ''))
    return out or None


def settle(ddir, get, babacode, ds, log):
    """発走から6分以上たった未精算のレースの結果を取って資金を増減。的中なら投稿。全部精算済みなら True"""
    bets = nar_y5.rows(ddir, 'z5_bets.csv'); done = {(r['place'], r['R']) for r in nar_y5.rows(ddir, 'z5_result.csv')}
    todo = {}
    for r in bets:
        if (r['place'], r['R']) not in done:
            todo.setdefault((r['place'], r['R']), []).append(r)
    for (pl, R), rs in todo.items():
        t = now(); hh, mm = map(int, rs[0]['post'].split(':'))
        post_t = t.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if t < post_t + datetime.timedelta(minutes=6):
            continue
        bc = babacode.get(pl)
        h = get(f"https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceMarkTable?k_raceDate={ds}&k_raceNo={R}&k_babaCode={bc}") if bc else ''
        wp = win_pay(h) if h else None
        if wp is None and (not h or t < post_t + datetime.timedelta(minutes=60)):
            continue
        inv = sum(int(r['stake']) for r in rs); ret = 0; hits = []
        for r in rs:
            p = (wp or {}).get(int(r['num']), 0)
            if p:
                ret += int(r['stake']) * p // 100; hits.append((r['num'], int(r['stake']), int(r['stake']) * p // 100))
        if wp is None:
            ret = inv   # 60分たっても払戻が取れない＝返還扱い
        nar_y5.append(ddir, 'z5_result.csv', 'place,R,n,win,pay,hit,inv,ret', [[pl, R, len(rs), '/'.join(map(str, wp)) if wp else '返還', '/'.join(map(str, wp.values())) if wp else 0, len(hits), inv, ret]])
        bank(ret - inv, f'{pl}{R}R')
        log(f"【Z5結果】{pl}{R}R 単勝{list(wp) if wp else '返還'} 購入{inv}円 払戻{ret}円 資金{bank():,}円")
        if hits and cfg().get('bsky', True) and (nar_y5.ID and nar_y5.PW):
            ref = [r for r in nar_y5.rows(ddir, 'z5_bsky_ref.csv') if r['place'] == pl and r['R'] == R]
            hn, st, rt = hits[0]
            nar_y5.post(f"🎯的中🎯 {pl}競馬 {R}R\n単勝 {hn}番\n💰{st:,}円 → {rt:,}円\n#地方競馬 #{pl}競馬", (ref[0]['uri'], ref[0]['cid']) if ref else None)
    return all((r['place'], r['R']) in {(x['place'], x['R']) for x in nar_y5.rows(ddir, 'z5_result.csv')} for r in nar_y5.rows(ddir, 'z5_bets.csv'))
