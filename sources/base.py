#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""base.py — 公共工具: HTTP / 频道映射文件 / 时间解析"""
import re
import json
import time
import gzip
import urllib.request
import urllib.error
import datetime as dt

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/158.0.8127.108 Safari/537.36")
TZ = " +0800"


def http_get_json(url, headers=None, retries=3, timeout=15):
    """GET 并解析 JSON; 失败返回 None"""
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            print(f"    HTTP {e.code}: {url[:80]}")
            if e.code in (403, 404):
                return None                # 无重试意义
        except Exception as e:
            print(f"    重试{i+1}/{retries}: {type(e).__name__}")
        time.sleep(1 + i)
    return None


def load_channels(path):
    """频道映射文件 -> [(tvg-id, id, 规范名)]; 格式: tvg-id|id|规范名"""
    chs = []
    try:
        f = open(path, encoding="utf-8")
    except FileNotFoundError:
        print(f"[warn] {path} 不存在")
        return chs
    with f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            p = [x.strip() for x in line.split("|")]
            if len(p) >= 3 and p[0] and p[1]:
                chs.append((p[0], p[1], p[2]))
    return chs


def parse_dt(date, t):
    """date=YYYYMMDD + t('HHMM'/'HH:MM'/'YYYYMMDDHHMMSS') -> datetime"""
    d = re.sub(r"\D", "", str(t or ""))
    if len(d) >= 12:
        return dt.datetime.strptime(d[:14].ljust(14, "0"), "%Y%m%d%H%M%S")
    if len(d) >= 4:
        return dt.datetime.strptime(f"{date}{d[:4]}", "%Y%m%d%H%M")
    return None


def fmt_xmltv(d):
    """datetime -> 'YYYYMMDDHHMMSS +0800'"""
    return d.strftime("%Y%m%d%H%M%S") + TZ
