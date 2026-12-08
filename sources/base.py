#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""base.py — 公共工具: HTTP / 频道映射 / 时间解析 / 容错"""

import re
import json
import time
import urllib.request
import urllib.error
import datetime as dt

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/157.0.8103.38 Safari/537.36")
TZ = " +0800"

# 连续 N 个频道全无数据 -> 判定整个接口不可用, 提前放弃该源
MAX_FAIL_STREAK = 10


# ---------- HTTP ----------

def http_get_json(url, headers=None, retries=2, timeout=10):
    """GET 并解析 JSON; 失败返回 None。

    - 403/404: 稳态失败(id 变更/地域拦截), 立即返回 None 不重试
    - 超时/连接错误: 短重试, 最坏 ~22s 放弃, 避免网络抖动拖垮整源
    """
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            print(f"  HTTP {e.code}: {url[:80]}")
            if e.code in (403, 404):
                return None
        except Exception as e:
            print(f"  重试{i+1}/{retries}: {type(e).__name__}")
            time.sleep(1)
    return None


def http_get_bytes(url, headers=None, retries=2, timeout=10):
    """GET 原始字节(protobuf 等非 JSON 响应); 失败返回 None。容错策略同上。"""
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            print(f"  HTTP {e.code}: {url[:80]}")
            if e.code in (403, 404):
                return None
        except Exception as e:
            print(f"  重试{i+1}/{retries}: {type(e).__name__}")
            time.sleep(1)
    return None


def safe_call(fn, *args, default=None, src="", tag=""):
    """调用 fn, 任何异常打印并返回 default, 不向上抛。
    保证单频道/单日失败不影响整个源的循环。"""
    try:
        return fn(*args)
    except Exception as e:
        print(f"  [{src}] {tag} 失败跳过: {type(e).__name__}: {e}")
        return default


# ---------- 频道映射文件 ----------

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


# ---------- 时间 ----------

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
