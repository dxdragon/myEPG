#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_mytvsuper_channels.py — 自动拉取 myTV SUPER 频道列表, 生成 ch 文件初稿
接口(已实测): https://content-api.mytvsuper.com/v1/channel/list?platform=web
返回 channels: [{name_tc, name_en, network_code, channel_no, ...}]

独立工具, 不依赖项目代码(可单独拷走用)。
生成的是【初稿】: 第二列 network_code 是准确可直接用的;
第一列 tvg-id 由频道名自动推导, 仅作参考 —— 规范化(改 tvg-id/显示名)需手动整理。

清理规则:
  - 显示名转简体 (zhconv, 未安装则保留繁体)
  - 去掉尾部 (免费)/(免費試睇) 标记, tvg-id 同步去掉"免费/免费试睇"后缀
  - 跳过内地国际频道 (内地用户不看也没有源), 名单见 SKIP_CODES

用法: python tools/gen_mytvsuper_channels.py
输出: channels/mytvsuper_ch.txt (已存在时写 mytvsuper_ch_new.txt 防覆盖)
"""

import json
import os
import re
import sys
import urllib.request

try:
    from zhconv import convert as t2s_impl
except ImportError:
    t2s_impl = None  # 没装 zhconv 也能跑, 只是显示名/tvg-id 保留繁体

URL = "https://content-api.mytvsuper.com/v1/channel/list?platform=web"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
OUT = os.path.join("channels", "mytvsuper_ch.txt")
OUT_NEW = os.path.join("channels", "mytvsuper_ch_new.txt")

# 内地国际频道, 不需要 (按 network_code 跳过, 想留哪个删掉对应码即可)
SKIP_CODES = {
    "CC1",   # 中央电视台综合频道 (港澳版)
    "CGD",   # CGTN 记录频道
    "CGE",   # CGTN 英语频道
    "DTV",   # 东方卫视国际
    "CC4",   # CCTV 中文国际
    "CCE",   # CCTV 娱乐
    "CCO",   # CCTV 戏曲
    "YNTV",  # 云南澜湄国际卫视
    "AHTV",  # 安徽国际
    "BJTV",  # 北京国际
    "FJTV",  # 福建海峡国际
    "HNTV",  # 湖南国际
    "JSTV",  # 江苏国际
    "GBTV",  # 广东大湾区卫视
    "ZJTV",  # 浙江国际
    "SZTV",  # 深圳国际
}

# 尾部免费标记: 繁体原文 (接口返回格式) / 简体 (转简后兜底)
MARK_RE = re.compile(r"\s*[（(](免費試睇|免费试睇|免費|免费)[)）]\s*$")
# tvg-id 里的免费后缀 (转简体后统一处理)
SUFFIX_RE = re.compile(r"(免费试睇|免费)$")


def t2s(s):
    return t2s_impl(s, "zh-cn") if t2s_impl else s


def draft_tvgid(name):
    """频道名 -> tvg-id 初稿: 转简体 + 去噪声 + 去'免费/免费试睇'后缀"""
    n = t2s(name)
    n = MARK_RE.sub("", n)                       # 先去 (免费) 类标记
    n = SUFFIX_RE.sub("", n)                     # 再去紧贴的无括号后缀
    return re.sub(r"[\s·（）()\[\]【】・]+", "", n)


def clean_display(name):
    """显示名: 转简体 + 去尾部 (免费)/(免費試睇)"""
    return MARK_RE.sub("", t2s(name)).strip()


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        j = json.loads(r.read().decode("utf-8"))
    chs = j.get("channels") or []
    if not chs:
        print("未获取到频道, 接口结构可能变化")
        sys.exit(1)

    lines = ["# mytvsuper 频道映射 (自动初稿)",
             "# 第二列 network_code 可直接用于取节目单, 不用改",
             "# 第一列 tvg-id 与第三列显示名请手动规范化",
             "# 格式: tvg-id|network_code|显示名", ""]
    n_skip = 0
    for c in chs:
        code = str(c.get("network_code") or "").strip()
        name = str(c.get("name_tc") or "").strip()
        if not code or not name:
            continue
        if code in SKIP_CODES:
            n_skip += 1
            continue
        lines.append(f"{draft_tvgid(name)}|{code}|{clean_display(name)}")

    out = OUT if not os.path.exists(OUT) else OUT_NEW
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"完成: {out} 共 {len(chs) - n_skip} 个频道 (跳过内地频道 {n_skip})")


if __name__ == "__main__":
    main()
