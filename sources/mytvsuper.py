#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mytvsuper.py — myTV SUPER 节目单源 (content-api, 已实测)
接口: https://content-api.mytvsuper.com/v1/epg
      ?network_code={code}&from={YYYYMMDD}&to={YYYYMMDD}&platform=web
带 Cookie lang=sc 试探简体 (未生效也无妨, normalize 兜底繁转简)
ch 文件: channels/mytvsuper_ch.txt  格式: tvg-id|network_code|规范名
"""
from . import base, normalize

CH_FILE = "channels/mytvsuper_ch.txt"
URL = ("https://content-api.mytvsuper.com/v1/epg"
       "?network_code={code}&from={d}&to={d}&platform=web")
HEADERS = {"Cookie": "lang=sc"}


def fetch(days):
    out = {}
    for tvgid, code, _disp in base.load_channels(CH_FILE):
        day_map = {}
        for d in days:
            j = base.http_get_json(URL.format(code=code, d=d), headers=HEADERS)
            day_map[d] = _parse(j, code, d)
        out[tvgid] = day_map
    return out


def _parse(j, code, date):
    """
    响应结构(实测): [{"network_code", "item":[{"date":"YYYY-MM-DD",
      "epg":[{"start_datetime","programme_title_tc","episode_synopsis_tc"}]}]}]
    注意: 无结束时间字段, stop 由下一条 start 推算
    """
    if not j:
        return []
    progs = []
    for ch in (j if isinstance(j, list) else []):
        if ch.get("network_code") != code:
            continue
        for day in ch.get("item") or []:
            d = str(day.get("date") or "").replace("-", "")
            if d and d != date:            # 只取请求日期
                continue
            for it in day.get("epg") or []:
                title = (it.get("programme_title_tc")
                         or it.get("programme_title_en") or "").strip()
                desc = (it.get("episode_synopsis_tc")
                        or it.get("episode_synopsis_en") or "").strip()
                start = base.parse_dt(date, it.get("start_datetime"))
                if not title or not start:
                    continue
                progs.append({
                    "start": start, "stop": None,   # 无 end 字段, 靠兜底推算
                    "title": normalize.normalize_text(title),
                    "desc": normalize.normalize_text(desc),
                    "cat": "",
                })
    for i, p in enumerate(progs):
        if not p["stop"]:
            nxt = progs[i + 1]["start"] if i + 1 < len(progs) else None
            p["stop"] = nxt or p["start"].replace(hour=23, minute=59, second=59)
    return progs

