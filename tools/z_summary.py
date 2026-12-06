# 夜のまとめ投稿（地方用Bluesky）：戦略Z5（地方・単勝）と戦略Z4（中央・単勝）の本日と投稿開始からの成績。画像つき・1日1回
#  累計はZ1の投稿成績を引き継ぐ：投稿開始日＝strategy_Y5.bsky_start（11/18）、Z1（y5_result.csv）は Z1_END（12/5）まで数える
#  データは data/日付/{y5,z5,z4}_result.csv（inv・ret・hit・n）
import os, csv, json
import nar_y5
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z1_END = '20261205'   # Z1のBluesky投稿の最終日


def kinds_of(d):
    return (('y5',) if d <= Z1_END else ()) + ('z5', 'z4')


def _rows(p):
    try:
        return list(csv.DictReader(open(p, encoding='utf-8')))
    except Exception:
        return []


def stat(base, days, kinds=None):
    n = h = inv = ret = 0
    for d in days:
        for k in (kinds or kinds_of(d)):
            for r in _rows(os.path.join(base, d, f'{k}_result.csv')):
                n += int(r['n']); h += int(r['hit']); inv += int(r['inv']); ret += int(r['ret'])
    return n, h, inv, ret


def summary(ddir, today, log=print):
    flag = os.path.join(ddir, 'z_summary_posted')
    if os.path.exists(flag) or not (nar_y5.ID and nar_y5.PW):
        return
    try:
        start = str(json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))['strategy_Y5'].get('bsky_start', '20261118'))
    except Exception:
        start = '20261118'
    base = os.path.dirname(ddir)
    alld = sorted(d for d in os.listdir(base) if d.isdigit() and start <= d <= today and any(os.path.exists(os.path.join(base, d, f'{k}_result.csv')) for k in kinds_of(d)))
    n1, h1, i1, r1 = stat(base, [today])
    if n1 == 0 or not alld:
        open(flag, 'w').write('0'); return
    n2, h2, i2, r2 = stat(base, alld)
    lab = f"{int(today[4:6])}/{int(today[6:])}"
    parts = []
    for ks, nm in ((('z4',), '中央'), (tuple(k for k in kinds_of(today) if k != 'z4'), '地方')):
        a = stat(base, [today], ks)
        if a[0]: parts.append(f"{nm} {a[0]}点・的中{a[1]}本・回収率 {a[3] / a[2] * 100:.0f}%")
    txt = (f"{lab} の結果\n" + '\n'.join(parts) + f"\n合計 購入{i1:,}円 → 払戻{r1:,}円（回収率 {r1 / i1 * 100:.0f}%）\n"
           f"投稿開始（{int(alld[0][4:6])}/{int(alld[0][6:])}）から\n{n2}点・的中{h2}本・回収率 {r2 / i2 * 100:.0f}%\n#競馬予想 #地方競馬 #中央競馬")
    img = None
    try:
        import bsky_images
        days = [(f"{int(d[4:6])}/{int(d[6:])}",) + (lambda t: (t[2] / 100, t[3]))(stat(base, [d])) for d in alld[-14:]]
        _, _, ib, rb = stat(base, alld[:-14]) if len(alld) > 14 else (0, 0, 0, 0)
        os.makedirs(os.path.join(ddir, 'bsky_img'), exist_ok=True)
        img = os.path.join(ddir, 'bsky_img', 'z_summary.png')
        bsky_images.summary_card(lab, days, (n1, h1, round(r1 / i1 * 100)), (n2, h2, round(r2 / i2 * 100)), img, base=(ib / 100, rb), foot='@' + nar_y5.ID)
    except Exception as e:
        log('まとめ画像NG ' + repr(e)); img = None
    nar_y5.postn(txt, image=img, alt=txt.replace('\n', ' ')); open(flag, 'w').write(txt)
    log('夜のまとめを投稿: ' + txt.replace('\n', ' / '))
