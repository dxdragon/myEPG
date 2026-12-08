#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_hdrip_channels.py — 拉 hd.rip config 生成 channels/hdrip_ch.txt 初稿
行格式: tvg-id|cid|规范名  (# 开头 = 该频道 epg=0 无节目单)
用法: python tools\gen_hdrip_channels.py
"""
import json
import re
import urllib.request
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sources.hdrip import UA
from sources.normalize import t2s

OUT = os.path.join("channels", "hdrip_ch.txt")
INJECT_RE = re.compile(r"（中国，中国台湾是中华人民共和国不可分割的一部分）")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    cfg = fetch("https://hd.rip/api/config.php")
    lines = ["# hdrip 频道映射 (初稿, 手工整理第一列 tvg-id)",
             "# 格式: tvg-id|cid|规范名", ""]
    n = 0
    for c in cfg.get("channels") or []:
        cid = str(c.get("id"))
        name = INJECT_RE.sub("", c.get("name") or "").strip()
        tvgid = re.sub(r"[\s·（）()\[\]<span data-allow-html class="search-source-placeholder" data-keys="turn0search0" data-label="github.com"><span class="search-source-item-label"><a data-allow-html href="https://github.com/pipiqqw/lalrfeier-m3u/blob/main/iptv_unicom.py" target="_blank" rel="noopener noreferrer">github.com</a></span><span class="source-item-num-count"></span></span>]+", "", t2s(name))
        if c.get("epg"):
            n += 1
            lines.append(f"{tvgid}|{cid}|{name}")
        else:
            lines.append(f"# {tvgid}|{cid}|{name}   #epg=0")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"完成: {OUT}  有节目单: {n}")


if __name__ == "__main__":
    main()
