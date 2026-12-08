#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hdrip.py — HD.Rip (hd.rip) 节目单源 (hdrip_epg.js 的 Python 版)
接口: GET /api/config.php        频道列表 (fetch 前先拉一次, 与 JS 行为一致)
      GET /api/epg.php?id={cid}  {ok, days:[{date, items:[{a,b,t}]}]}
ch 文件: channels/hdrip_ch.txt  格式: tvg-id|cid|规范名
"""
import datetime as dt
from . import base, normalize

CH_FILE = "channels/hdrip_ch.txt"
UA = ("Mozilla/5.0 (Linux; Android 16; SM-S948B) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/157.0.8103.38 Mobile Safari/537.36")
HEADERS = {"User-Agent": UA}


def fetch(days):
    out, failed, fail_streak = {}, [], 0
    # 预热 config.php (与 JS 行为一致); 失败不阻断
    base.safe_call(base.http_get_json, "https://hd.rip/api/config.php",
                   headers=HEADERS, src="hdrip", tag="config")
    for tvgid, cid, _disp in base.load_channels(CH_FILE):
        day_map = base.safe_call(_fetch_ch, cid, days,
                                 default={d: [] for d in days},
                                 src="hdrip", tag=tvgid)
        out[tvgid] = day_map
        if any(day_map.values()):
            fail_streak = 0
        else:
            failed.append(tvgid)
            fail_streak += 1
            if fail_streak >= base.MAX_FAIL_STREAK:
                print(f"[hdrip] 连续 {fail_streak} 个频道无数据, "
                      f"判定接口不可用, 提前结束")
                break
    if failed:
        print(f"[hdrip] 无数据频道 {len(failed)} 个: "
              f"{', '.join(failed[:20])}{'...' if len(failed) > 20 else ''}")
    return out


def _fetch_ch(cid, days):
    j = base.http_get_json(f"https://hd.rip/api/epg.php?id={cid}",
                           headers=HEADERS)
    day_map = {d: [] for d in days}
    if not j or not j.get("ok"):
        print(f"  [hdrip] {cid} 拉取失败: {(j or {}).get('err', '无响应')}")
        return day_map
    for day in j.get("days") or []:
        d = str(day.get("date") or "").replace("-", "")
        if d in day_map:
            day_map[d] = _parse(day.get("items") or [], d)
    return day_map


def _parse(items, date):
    progs = []
    for it in items:
        title = str(it.get("t") or "").split(":")[0].strip()   # 主标题
        start = base.parse_dt(date, it.get("a"))
        stop = base.parse_dt(date, it.get("b"))
        if not title or not start:
            continue
        if stop and stop <= start:                             # 跨天
            stop += dt.timedelta(days=1)
        progs.append({"start": start, "stop": stop,
                      "title": normalize.normalize_text(title),
                      "desc": "", "cat": ""})
    for i, p in enumerate(progs):
        if not p["stop"]:
            nxt = progs[i + 1]["start"] if i + 1 < len(progs) else None
            p["stop"] = nxt or p["start"].replace(hour=23, minute=59, second=59)
    return progs
