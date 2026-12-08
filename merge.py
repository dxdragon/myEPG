#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
merge.py — 多源合并
规则: 源顺序即优先级。同一 tvg-id 同一日期, 前面源有非空节目单则不覆盖;
      前面为空(或该 tvg-id 该源没有)由后面源替补。
"""
from sources import SOURCES


def merge(prog_by_src):
    """prog_by_src: {源名: {tvg-id: {date: [progs]}}} -> {tvg-id: {date: [progs]}}"""
    merged = {}
    for src in SOURCES:
        for tvgid, days in (prog_by_src.get(src) or {}).items():
            cur = merged.setdefault(tvgid, {})
            for date, progs in days.items():
                if not cur.get(date):          # 空/缺失 -> 替补
                    cur[date] = progs
    return merged


def merge_channels(ch_by_src):
    """
    频道元信息合并: 先到先得
    ch_by_src: {源名: [(tvg-id, id, 规范名), ...]} (load_channels 的原始输出)
    返回: {tvg-id: 规范名}
    """
    merged = {}
    for src in SOURCES:
        for row in (ch_by_src.get(src) or []):
            tvgid, disp = row[0], row[2]       # 取第1、3列, 忽略中间的源id
            merged.setdefault(tvgid, disp)
    return merged
