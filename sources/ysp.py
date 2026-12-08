#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ysp.py — 央视频(yangshipin.cn) 节目单源
接口: https://capi.yangshipin.cn/api/yspepg/program/{pid}/{yyyymmdd}
注意: 响应是 protobuf (proto3) 而非 JSON, schema(来自社区逆向):
  Response { code=1, repeated Program dataList=2, message=3, updateTime=4 }
  Program  { programId=1, name=2, st=3, et=4, duration=7 }
  本文件内置极简 wire-format 解码器, 无需安装 protobuf 库
ch 文件: channels/ysp_ch.txt  格式: tvg-id|pid|规范名
"""
import urllib.request
import datetime as dt
from . import base, normalize

CH_FILE = "channels/ysp_ch.txt"
URL = "https://capi.yangshipin.cn/api/yspepg/program/{pid}/{d}"
HEADERS = {"User-Agent": base.UA,
           "Referer": "https://www.yangshipin.cn/tv/home"}


def fetch(days):
    out, failed, fail_streak = {}, [], 0
    for tvgid, pid, _disp in base.load_channels(CH_FILE):
        day_map, any_ok = {}, False
        for d in days:
            progs = base.safe_call(_fetch_day, pid, d,
                                   default=[], src="ysp", tag=f"{tvgid}/{d}")
            day_map[d] = progs
            any_ok = any_ok or bool(progs)
        if any_ok:
            fail_streak = 0
        else:
            failed.append(tvgid)
            fail_streak += 1
            if fail_streak >= base.MAX_FAIL_STREAK:
                print(f"[ysp] 连续 {fail_streak} 个频道无数据, "
                      f"判定接口不可用(海外 IP 被拦或接口挂), 提前结束")
                break
        out[tvgid] = day_map
    if failed:
        print(f"[ysp] 无数据频道 {len(failed)} 个: "
              f"{', '.join(failed[:20])}{'...' if len(failed) > 20 else ''}")
    return out


def _fetch_day(pid, d):
    return _parse(_get_pb(URL.format(pid=pid, d=d)), d)


def _get_pb(url):
    """拉取原始 protobuf 字节 (容错交给 base.http_get_bytes)"""
    return base.http_get_bytes(url, headers=HEADERS, timeout=15)


def _get_pb(url):
    """拉取原始 protobuf 字节"""
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.read()
    except Exception as e:
        print(f"    [ysp] {type(e).__name__}: {url[:90]}")
        return None


# ---------- protobuf wire-format 极简解码 ----------
def _varint(buf, i):
    v = shift = 0
    while True:
        b = buf[i]
        i += 1
        v |= (b & 0x7F) << shift
        if not b & 0x80:
            return v, i
        shift += 7
        if shift > 63:
            raise ValueError("varint too long")


def _fields(buf):
    """message -> {field_num: [值]}"""
    out, i = {}, 0
    while i < len(buf):
        try:
            tag, i = _varint(buf, i)
            fnum, wt = tag >> 3, tag & 7
            if fnum == 0:
                break
            if wt == 0:                       # varint
                v, i = _varint(buf, i)
            elif wt == 2:                     # string / 嵌套 message / bytes
                ln, i = _varint(buf, i)
                v = buf[i:i + ln]
                i += ln
            elif wt == 5:                     # fixed32
                v = buf[i:i + 4]; i += 4
            elif wt == 1:                     # fixed64
                v = buf[i:i + 8]; i += 8
            else:
                break
        except (IndexError, ValueError):
            break
        out.setdefault(fnum, []).append(v)
    return out


def _s(v):
    return v.decode("utf-8", errors="ignore") if isinstance(v, bytes) else str(v)


def _parse(data):
    """原始 protobuf bytes -> [progs]"""
    if not data:
        return []
    resp = _fields(data)
    if resp.get(1, [0])[0] != 200:            # code
        return []
    progs = []
    for item in resp.get(2, []):              # repeated Program
        f = _fields(item)
        title = _s(f.get(2, [b""])[0]).strip()          # name
        st = f.get(3, [None])[0]                        # 开始时间戳
        et = f.get(4, [None])[0]                        # 结束时间戳
        if not title or st is None:
            continue
        start = _ts(st)
        stop = _ts(et)
        if not start:
            continue
        progs.append({"start": start, "stop": stop,
                      "title": normalize.normalize_text(title),
                      "desc": "", "cat": ""})
    progs.sort(key=lambda p: p["start"])
    for i, p in enumerate(progs):
        if not p["stop"]:
            nxt = progs[i + 1]["start"] if i + 1 < len(progs) else None
            p["stop"] = nxt or p["start"].replace(hour=23, minute=59, second=59)
    return progs


def _ts(v):
    try:
        v = int(v)
        if v > 10 ** 12:                          # 毫秒容错
            v //= 1000
        # 时间戳是绝对时刻, 统一转成"北京时间的墙上钟"(naive),
        # 与 tvmao/mytvsuper 等按字符串解析的源保持同一时区基准
        return (dt.datetime.fromtimestamp(v, dt.timezone.utc)
                .replace(tzinfo=None) + dt.timedelta(hours=8))
    except (TypeError, ValueError, OSError):
        return None
