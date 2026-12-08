#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gitv.py — 银河 GITV 节目单源
接口(实测): http://live.epg.gitv.tv:29010/chnDayEpg/{区域}/{base64(频道码)}/{yyyymmdd}.json
  code=A000000 成功; data=[{startTime(ms),endTime(ms),title,tag,...}]
ch 文件: channels/gitv_ch.txt  格式: tvg-id|频道码|规范名
  频道码如 G_CCTV-1-HD-265-8M (与直播流 id 一致, 可带可不带 '区域:' 前缀)
  不带前缀时统一用 REGION 出请求
"""
import base64
import json
import traceback
import urllib.request
import datetime as dt
from . import base, normalize

CH_FILE = "channels/gitv_ch.txt"
REGION = "JS_CMCC_CP"          # 你的区域码
URL = ("http://live.epg.gitv.tv:29010"
       "/chnDayEpg/{region}/{b64}/{d}.json")
HEADERS = {"User-Agent": base.UA}


def fetch(days):
    out, failed, fail_streak = {}, [], 0
    working = {}          # tvgid -> 生效的 (区域, 码)
    for tvgid, code_field, _disp in base.load_channels(CH_FILE):
        cands = _cands(code_field)
        if not cands:
            continue
        day_map, any_ok = {}, False
        for d in days:
            progs = base.safe_call(_fetch_day, cands, d, working, tvgid,
                                   default=[], src="gitv",
                                   tag=f"{tvgid}/{d}")
            day_map[d] = progs
            any_ok = any_ok or bool(progs)
        if any_ok:
            fail_streak = 0
        else:
            failed.append(tvgid)
            fail_streak += 1
            if fail_streak >= base.MAX_FAIL_STREAK:
                print(f"[gitv] 连续 {fail_streak} 个频道无数据, "
                      f"判定接口不可用, 提前结束")
                break
        out[tvgid] = day_map
    if failed:
        print(f"[gitv] 无数据频道 {len(failed)} 个: "
              f"{', '.join(failed[:20])}{'...' if len(failed) > 20 else ''}")
    return out


def _cands(code_field):
    """第二列多候选码: / 或 , 分隔; 可带 '区域:' 前缀"""
    cands = []
    for c in code_field.replace("，", ",").replace(",", "/").split("/"):
        c = c.strip()
        if not c:
            continue
        if ":" in c:
            r, chn = c.split(":", 1)
        else:
            r, chn = REGION, c
        cands.append((r, chn))
    return cands


def _fetch_day(cands, d, working, tvgid):
    order = ([working[tvgid]] if working.get(tvgid) else []) + \
            [c for c in cands if c != working.get(tvgid)]
    for r, chn in order:
        j = _get(r, chn, d)
        p = _parse(j, d)
        if p:                       # 有数据 -> 定案, 不再试下一个候选
            if working.get(tvgid) != (r, chn):
                print(f"  [gitv] {tvgid} 命中码: {chn}")
                working[tvgid] = (r, chn)
            return p
    return []                       # A000004/空 data/网络失败 -> 空收场

def _get(region, chn, date):
    url = URL.format(region=region,
                     b64=base64.b64encode(str(chn).encode()).decode(),
                     d=date)
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8", errors="ignore"))
    except Exception:
        print(f"    [gitv] {chn} {date} 请求/解析失败:")
        traceback.print_exc()
        return None

def _parse(j, date):
    if not j or j.get("code") != "A000000":
        return []
    progs = []
    for it in j.get("data") or []:
        title = str(it.get("title") or "").strip()
        start = _ms(it.get("startTime"))
        stop = _ms(it.get("endTime"))
        if not title or not start:
            continue
        progs.append({"start": start, "stop": stop,
                      "title": normalize.normalize_text(title),
                      "desc": "", "cat": str(it.get("tag") or "").strip()})
    progs.sort(key=lambda p: p["start"])
    for i, p in enumerate(progs):            # 个别条目缺 endTime 时兜底
        if not p["stop"]:
            nxt = progs[i + 1]["start"] if i + 1 < len(progs) else None
            p["stop"] = nxt or p["start"].replace(hour=23, minute=59, second=59)
    return progs


def _ms(v):
    """毫秒时间戳 -> 北京时间墙上钟(naive), 与 cztv 同基准"""
    try:
        v = int(str(v))
        if v < 10 ** 12:                     # 秒级容错
            v *= 1000
        return (dt.datetime.fromtimestamp(v // 1000, dt.timezone.utc)
                .replace(tzinfo=None) + dt.timedelta(hours=8))
    except (TypeError, ValueError):
        return None