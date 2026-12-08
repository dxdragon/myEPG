#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cztv.py — 浙江广电(cztv.com) 节目单源 (接口已实测)
接口: https://p.cztv.com/api/paas/program/{cid}/{yyyymmdd}
返回: {content: {list: [{station_name, station_date, list: [
        {program_title, play_time(毫秒), duration(毫秒)}]}]}}
ch 文件: channels/cztv_ch.txt  格式: tvg-id|cid|规范名
"""
import datetime as dt
from . import base, normalize

CH_FILE = "channels/cztv_ch.txt"
URL = "https://p.cztv.com/api/paas/program/{cid}/{d}"


def fetch(days):
    out, failed, fail_streak = {}, [], 0
    for tvgid, cid, _disp in base.load_channels(CH_FILE):
        day_map, any_ok = {}, False
        for d in days:
            progs = base.safe_call(_fetch_day, cid, d,
                                   default=[], src="cztv", tag=f"{tvgid}/{d}")
            day_map[d] = progs
            any_ok = any_ok or bool(progs)
        if any_ok:
            fail_streak = 0
        else:
            failed.append(tvgid)
            fail_streak += 1
            if fail_streak >= base.MAX_FAIL_STREAK:
                print(f"[cztv] 连续 {fail_streak} 个频道无数据, "
                      f"判定接口不可用, 提前结束")
                break
        out[tvgid] = day_map
    if failed:
        print(f"[cztv] 无数据频道 {len(failed)} 个: "
              f"{', '.join(failed[:20])}{'...' if len(failed) > 20 else ''}")
    return out


def _fetch_day(cid, d):
    j = base.http_get_json(URL.format(cid=cid, d=d))
    return _parse(j, d)


def _parse(j, date):
    if not j or not isinstance(j, dict):
        return []
    stations = ((j.get("content") or {}).get("list")) or []
    progs = []
    for st in stations:
        # 取与请求日期一致的 station; 接口可能返回相邻日数据
        if str(st.get("station_date") or "").replace("-", "") != date:
            continue
        for it in st.get("list") or []:
            title = normalize.normalize_text(
                str(it.get("program_title") or "").strip())
            start = _ms(it.get("play_time"))
            if not title or not start:
                continue
            stop = start + dt.timedelta(milliseconds=int(it.get("duration") or 0)) \
                if it.get("duration") else None
            progs.append({"start": start, "stop": stop, "title": title,
                          "desc": "", "cat": ""})
    progs.sort(key=lambda p: p["start"])
    for i, p in enumerate(progs):
        if not p["stop"]:
            nxt = progs[i + 1]["start"] if i + 1 < len(progs) else None
            p["stop"] = nxt or p["start"].replace(hour=23, minute=59, second=59)
    return progs


def _ms(v):
    """毫秒时间戳 -> 北京时间墙上钟(naive)"""
    try:
        v = int(str(v)) // 1000
        return (dt.datetime.fromtimestamp(v, dt.timezone.utc)
                .replace(tzinfo=None) + dt.timedelta(hours=8))
    except (TypeError, ValueError):
        return None
