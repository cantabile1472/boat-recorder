"""公式の番組表（b*.lzh）と競走成績（k*.lzh）の読み取り。

列の意味（ここを間違えないこと。過去に取り違えて事故を起こしている）
  番組表の行：艇番, 登番, 名前(全角4字), 年齢, 支部, 体重, 級別,
             全国(勝率, 2連率), 当地(勝率, 2連率), モーター(No, 2連率), ボート(No, 2連率), 今節成績…
  ここでは nat=全国勝率, nat2=全国2連率, loc=当地勝率, loc2=当地2連率, mot2=モーター2連率, boat2=ボート2連率。
  ※ recorder.py の kyotei_info.csv の 'loc' 列は全国2連率（名前と中身が違う）。こちらの loc とは別物。
  成績の行：着順, 艇番, 登番, 名前, モーターNo, ボートNo, 展示タイム, 進入コース, スタートタイミング, レースタイム
"""
import re, os, unicodedata
from . import lzh

Z = lambda s: unicodedata.normalize('NFKC', s)
KIMARITE = ('逃げ', 'まくり', '差し', 'まくり差し', '抜き', '恵まれ')


def _text(path):
    return lzh.unlzh(open(path, 'rb').read()).decode('cp932', 'replace')


def parse_k(path):
    """競走成績 → {(jcd, R): {rows, win, pay, wind=(向き, 風速m, 波高cm), name, kimarite}}"""
    d = _text(path); out = {}
    for m in re.finditer(r'(\d\d)KBGN(.*?)(?=\d\dKEND)', d, re.S):
        jcd, body = m.group(1), m.group(2)
        km = {int(x.group(1)): Z(x.group(2)).strip()
              for x in re.finditer(r'\n\s+(\d{1,2})R\s+.*?\n.*?ﾚｰｽﾀｲﾑ\s+(\S+)', body)}
        blocks = re.split(r'\n\s+(\d{1,2})R\s+', body)
        for i in range(1, len(blocks), 2):
            R = int(blocks[i]); txt = blocks[i + 1]; head = txt.split('\n')[0]
            w = re.search(r'風\s+(\S+)\s+(\d+)m\s+波\s+(\d+)cm', head)
            rows = []
            for ln in txt.split('\n'):
                mm = re.match(r'\s+(\S\S)\s+(\d)\s+(\d{4})\s+.{8,12}?\s+(\d+)\s+(\d+)\s+([\d.]+)\s+(\d)\s+([F L\d.]+?)\s{2,}', ln)
                if mm:
                    rows.append(dict(fin=mm.group(1), boat=int(mm.group(2)), toban=mm.group(3),
                                     mot_no=int(mm.group(4)), boat_no=int(mm.group(5)),
                                     tenji=float(mm.group(6)) if mm.group(6) != '.' else None,
                                     course=int(mm.group(7)), st=mm.group(8).strip()))
            t = re.search(r'単勝\s+(\d)\s+(\d+)', txt)
            if rows and t:
                out[(jcd, R)] = dict(rows=rows, win=int(t.group(1)), pay=int(t.group(2)),
                                     wind=(w.group(1), int(w.group(2)), int(w.group(3))) if w else None,
                                     name=Z(head[:20]).strip(), kimarite=km.get(R))
    return out


def parse_b(path):
    """番組表 → {(jcd, R): {rows, head, deadline}}"""
    d = _text(path); out = {}
    for m in re.finditer(r'(\d\d)BBGN(.*?)(?=\d\dBEND)', d, re.S):
        jcd, body = m.group(1), m.group(2)
        cur = None
        for line in body.split('\n'):
            n = Z(line)
            h = re.match(r'\s*(\d{1,2})R\s+(.*?)\s+H?(\d+)m.*?締切予定\s*(\d+:\d+)', n)
            if h:
                cur = int(h.group(1)); out[(jcd, cur)] = dict(rows=[], head=h.group(2).strip(), dist=int(h.group(3)), deadline=h.group(4)); continue
            mm = re.match(r'([1-6]) (\d{4})(.{4})(\d\d)(.{2})(\d\d)([AB][12])(.{5})(.{6})(.{5})(.{6})(.{3})(.{6})(.{3})(.{6})(.*)$', line)
            if mm and cur:
                f = lambda k: float(Z(mm.group(k)))
                try:
                    out[(jcd, cur)]['rows'].append(dict(
                        boat=int(mm.group(1)), toban=mm.group(2), name=mm.group(3).replace('　', ''), age=int(mm.group(4)),
                        branch=mm.group(5), wt=int(mm.group(6)), cls=mm.group(7), nat=f(8), nat2=f(9), loc=f(10), loc2=f(11),
                        mot_no=int(f(12)), mot2=f(13), boat_no=int(f(14)), boat2=f(15)))
                except ValueError:
                    pass
    return {k: v for k, v in out.items() if len(v['rows']) == 6}


def parse_day(kpath):
    """1日分（k と同じ日の b）を読んで {(yyyymmdd, jcd, R): {K, B}} を返す。"""
    dt = '20' + os.path.basename(kpath)[1:7]
    K = parse_k(kpath)
    bp = os.path.join(os.path.dirname(kpath), 'b' + os.path.basename(kpath)[1:])
    B = parse_b(bp) if os.path.exists(bp) else {}
    return {(dt,) + k: dict(K=v, B=B[k]) for k, v in K.items() if k in B}
