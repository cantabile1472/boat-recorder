"""オッズから市場の見立てを出す計算（全分析で共通にする）。

3連単のオッズの並び（締切オッズ記録 t3 列, 120個）：インデックス j*6 + (1着艇-1)。
  j は（2着, 3着）の組を小さい順に並べた20通りの番号。1着艇 b の20通りは j=0..19 の t3[j*6+b-1]。
"""
import math


def num(v):
    try:
        x = float(v)
        return x if x > 0 else 0.0
    except (TypeError, ValueError):
        return 0.0


def q_from_t3(t3):
    """3連単120個 → 各艇の1着率 [q1..q6]（1/オッズの和で正規化。控除率の影響は消える）。読めなければ None。"""
    if len(t3) < 120:
        return None
    inv = [sum(1 / t3[j * 6 + b] for j in range(20) if t3[j * 6 + b] > 0) for b in range(6)]
    s = sum(inv)
    return [x / s for x in inv] if s > 0 else None


def entropy(q):
    return -sum(x * math.log(x) for x in q if x > 0)
