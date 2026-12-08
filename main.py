#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
main.py — myEPG 入口

用法:
    python main.py --days 7
    python main.py --days 3 --only gitv,mytvsuper

输出: epg.xml / epg.xml.gz
"""

import argparse
import gzip
import datetime as dt

from sources import base, normalize, SOURCES
from sources import gitv, tvmao, mytvsuper, hdrip, ysp, cztv
import merge as merger

MODS = {"gitv": gitv, "tvmao": tvmao, "mytvsuper": mytvsuper,
        "hdrip": hdrip, "ysp": ysp, "cztv": cztv}
        
OFF = {"ysp", "hdrip", "cztv"}   # ← 暂时停用的源写这里, 注释掉即恢复; MODS 和 SOURCES 都不动

# 防脱节: MODS 与 SOURCES 必须一致, 否则启动即报错
assert set(MODS) == set(SOURCES), \
    f"MODS 与 SOURCES 不同步: {set(MODS) ^ set(SOURCES)}"


def build_days(n):
    today = dt.date.today()
    return [(today + dt.timedelta(days=i)).strftime("%Y%m%d")
            for i in range(n)]


def _esc(s):
    return (s or "").replace("&", "&amp;") \
                    .replace("<", "&lt;").replace(">", "&gt;")


def write_xmltv(channels, epg, out="epg.xml"):
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<tv generator-info-name="myEPG">']
    n_ch, n_prog, n_skip = 0, 0, 0
    for tvgid in sorted(channels):
        seen, merged = set(), []
        for date in sorted(epg.get(tvgid, {})):
            for p in epg[tvgid][date] or []:
                key = (p["start"], p["title"])
                if key not in seen:
                    seen.add(key)
                    merged.append(p)
        merged.sort(key=lambda p: p["start"])
        if not merged:
            print(f"  [xml] 空频道, 跳过: {tvgid}")
            n_skip += 1
            continue
        disp = normalize.t2s(channels[tvgid])
        lines.append(f'  <channel id="{tvgid}">')
        lines.append(f'    <display-name>{_esc(disp)}</display-name>')
        lines.append('  </channel>')
        n_ch += 1
        for p in merged:
            stop = p.get("stop") or p["start"].replace(hour=23, minute=59, second=59)
            lines.append(f'  <programme start="{base.fmt_xmltv(p["start"])}" '
                         f'stop="{base.fmt_xmltv(stop)}" channel="{tvgid}">')
            lines.append(f'    <title lang="zh">{_esc(p["title"])}</title>')
            if p.get("desc"):
                lines.append(f'    <desc lang="zh">{_esc(p["desc"])}</desc>')
            if p.get("cat"):
                lines.append(f'    <category lang="zh">{_esc(p["cat"])}</category>')
            lines.append('  </programme>')
            n_prog += 1
    lines.append('</tv>')
    xml = "\n".join(lines) + "\n"
    with open(out, "w", encoding="utf-8") as f:
        f.write(xml)
    with gzip.open(out + ".gz", "wb") as f:
        f.write(xml.encode("utf-8"))
    return n_ch, n_prog, n_skip


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--only", default="")   # 逗号分隔源名, 调试用
    ap.add_argument("--skip", default="")   # 逗号分隔, 临时跳过
    args = ap.parse_args()

    days = build_days(args.days)
    only = [s.strip() for s in args.only.split(",") if s.strip()] or list(MODS)
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    only = [s for s in only if s not in skip | OFF]
    disabled = OFF & set(list(MODS)) - set(only)
    if disabled:
        print(f"[info] 已停用源: {', '.join(sorted(disabled))}")

    print(f"日期范围: {days[0]} ~ {days[-1]}  源: {only}")

    prog_by_src, ch_by_src = {}, {}
    src_ok, src_fail = [], []

    for src in only:
        if src not in MODS:
            print(f"[warn] 未知源 '{src}', 跳过 (可用: {', '.join(MODS)})")
            src_fail.append(src)
            continue
        mod = MODS[src]
        try:
            print(f"[{src}] 开始...")
            data = mod.fetch(days)
            if not data:
                raise RuntimeError("fetch 返回空, 判定源不可用")
            prog_by_src[src] = data
            ch_by_src[src] = base.load_channels(mod.CH_FILE)
            n = sum(len(v) for dmap in prog_by_src[src].values()
                    for v in dmap.values())
            n_ch = sum(1 for dmap in prog_by_src[src].values() if any(dmap.values()))
            print(f"[{src}] 完成: {n_ch} 频道有数据, {n} 条节目")
            src_ok.append(src)
        except Exception as e:
            print(f"[{src}] 失败跳过: {type(e).__name__}: {e}")
            prog_by_src[src] = {}
            ch_by_src[src] = []
            src_fail.append(src)

    channels = merger.merge_channels(ch_by_src)
    epg = merger.merge(prog_by_src)
    n_ch, n_prog, n_skip = write_xmltv(channels, epg)

    print(f"输出: epg.xml / epg.xml.gz  频道 {n_ch} (跳过空频道 {n_skip})  节目 {n_prog}")
    print(f"汇总: 成功源 [{', '.join(src_ok) or '无'}]  "
          f"失败源 [{', '.join(src_fail) or '无'}]")


if __name__ == "__main__":
    main()
