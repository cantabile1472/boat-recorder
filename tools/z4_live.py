# 戦略Z4だけを今日の残りレースで判定する（記録係が古い版で動いている日のつなぎ用）
import os, sys, time, datetime, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jra_recorder as J, jra_z4
rs = [x for x in J.races_today() if (x['dl'] - J.now()).total_seconds() > 60]
J.log(f"Z4つなぎ：残り {len(rs)}レース")
for x in rs:
    w = (x['dl'] - J.now()).total_seconds() - 42
    if w > 0: time.sleep(w)
    o = J.odds(x['id'])
    if o: jra_z4.judge(J.DDIR, x, o, J.log)
J.log('Z4つなぎ：おわり')
