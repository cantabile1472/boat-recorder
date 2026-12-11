"""ホールドアウト（封印期間）の定義と、うっかり使わないためのガード。

ルール
- SEALED_FROM 以降のデータは「封印」。条件やモデルを事前に宣言して experiments.csv に書くまで、どんな分析にも使わない。
  開けるときは unseal=True と理由を明示し、開けた記録を experiments.csv に残す（1つの宣言につき1回だけ）。
- SEMI_HOLDOUT は「準ホールドアウト」。2026-12-11 までの分析で集計には使ってしまった期間なので完全な未使用ではないが、
  今後は条件やしきい値を決めるのには使わず、ウォークフォワードの最後の確認にだけ使う。
"""
import pandas as pd

SEALED_FROM = '20261201'                      # 新しいAIが記録している12月以降のデータ（まだ誰も見ていない）
SEMI_HOLDOUT = ('20260601', '20260831')       # 2年分データの最後の3か月（44日分の締切オッズのうち 7/19〜8/31 も含む）


def guard(df, col='dt', unseal=False, reason=''):
    """封印期間の行を落とす。unseal=True のときは理由が必須。"""
    d = df[col].astype(str)
    if unseal:
        if not reason:
            raise ValueError('封印を開けるときは reason（宣言した実験のID）が必要')
        return df
    n = int((d >= SEALED_FROM).sum())
    if n:
        print(f'[holdout] 封印期間（{SEALED_FROM}〜）の {n} 行を除外した')
    return df[d < SEALED_FROM]


def is_semi(dt):
    return SEMI_HOLDOUT[0] <= str(dt) <= SEMI_HOLDOUT[1]


def split_semi(df, col='dt'):
    """（開発用, 準ホールドアウト）に分ける。開発用だけでしきい値を決めること。"""
    d = df[col].astype(str)
    m = (d >= SEMI_HOLDOUT[0]) & (d <= SEMI_HOLDOUT[1])
    return df[~m], df[m]
