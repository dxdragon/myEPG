#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
main.py — myEPG 入口
用法:
  python main.py --days 7
  python main.py --days 3 --only tvmao,mytvsuper
输出: epg.xml / epg.xml.gz
"""
import argparse
import gzip
import os
import datetime as dt

from sources import SOURCES
from sources import gitv, tvmao, mytvsuper, hdrip, ysp, cztv
from sources import base, normalize
import merge as merger

MODS = {"ysp": ysp, "gitv": gitv, "mytvsuper": mytvsuper}
SOURCES = list(MODS.keys())     # 要跑的源 = MODS 的 keys, 永远同步


def build_days(n):
    today = dt.date.today()
    return [(today + dt.timedelta(days=i)).strftime("%Y%m%d") for i in range(n)]


def _esc(s):
    """XML 文本转义: & < > """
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
            print(f"    [xml] 空频道, 跳过: {tvgid}")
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
    ap.add_argument("--only", default="")            # 逗号分隔源名, 调试用
    args = ap.parse_args()

    days = build_days(args.days)
    only = [s for s in args.only.split(",") if s] or SOURCES
    print(f"日期范围: {days[0]} ~ {days[-1]}  源: {only}")

    prog_by_src, ch_by_src = {}, {}
    for src in only:
        mod = MODS[src]
        try:
            print(f"[{src}] 开始...")
            prog_by_src[src] = mod.fetch(days)
            ch_by_src[src] = base.load_channels(mod.CH_FILE)
            n = sum(len(v) for d in prog_by_src[src].values() for v in d.values())
            print(f"[{src}] 完成: {len(prog_by_src[src])} 频道, {n} 条节目")
        except Exception as e:
            print(f"[{src}] 失败跳过: {type(e).__name__}: {e}")
            prog_by_src[src] = {}
            ch_by_src[src] = []

    channels = merger.merge_channels(ch_by_src)
    epg = merger.merge(prog_by_src)
    n_ch, n_prog, n_skip = write_xmltv(channels, epg)
    print(f"输出: epg.xml / epg.xml.gz 频道 {n_ch} (跳过空频道 {n_skip}) 节目 {n_prog}")


if __name__ == "__main__":
    main()
