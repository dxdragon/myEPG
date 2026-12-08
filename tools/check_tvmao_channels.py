#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_tvmao_channels.py — 批量验证 tvmao_ch.txt 里每个 epgCode 是否存活
死码特征(实测): 响应以 [0, 开头 (数据库错误); 活码: [1,...且含 pro 节目"""
import urllib.request, datetime as dt

URL = ("https://lighttv.tvmao.com/qa/qachannelschedule"
       "?epgCode={c}&op=getProgramByChnid&isNew=on&day={d}")
day = dt.date.today().isoweekday()
dead, fmt = [], 0

for line in open("channels/tvmao_ch.txt", encoding="utf-8"):
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    parts = line.split("|")
    if len(parts) != 3:
        print(f"格式错误({len(parts)}列): {line}")
        fmt += 1
        continue
    tvgid, code, disp = (p.strip() for p in parts)
    try:
        raw = urllib.request.urlopen(URL.format(c=code, d=day), timeout=10
                                     ).read().decode("utf-8")
    except Exception as e:
        print(f"网络失败: {code} {e}")
        continue
    tag = "死码" if raw.startswith("[0,") else "OK  "
    if tag == "死码":
        dead.append(code)
    print(f"{tag} {tvgid}|{code}|{disp}")

print(f"\n存活统计: 死码 {len(dead)} 个, 格式错误 {fmt} 行")
