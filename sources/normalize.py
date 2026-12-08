#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
normalize.py — 文本规范化
  1. 香港繁体 -> 简体 (zhconv; 已是简体则恒等)
  2. 全大写英文 -> Title Case: 实词大写, 虚词(and/of/the...)小写,
     缩略语/罗马数字保持全大写; 英文简介原本规范则不动
"""
import re
from zhconv import convert as _zhconv


def t2s(s):
    return _zhconv(s, "zh-cn") if s else s


ACRONYMS = {
    "TVB", "CCTV", "CGTN", "NHK", "DW", "KIX", "HD", "UHD", "4K", "8K",
    "NBA", "NFL", "MLB", "NHL", "FIFA", "UEFA", "F1", "NASCAR",
    "UFC", "MMA", "WWE", "ATP", "WTA", "PGA", "LPGA", "EPL", "CSL", "WRC",
    "CNN", "BBC", "ABC", "NBC", "CBS", "HBO", "MTV", "KBS", "SBS", "MBC",
    "US", "UK", "EU", "HK", "AI", "VR", "GPS",
    "II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII",
    "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX",
    "XXIII", "XXIV", "XXV", "XXVI", "XXVII", "XXVIII", "XXIX", "XXX",
}

# Title Case 中保持小写的虚词 (首词除外)
MINOR_WORDS = {
    "a", "an", "the",
    "and", "or", "nor", "but", "for", "yet", "so",
    "of", "in", "on", "at", "to", "by", "up", "off", "out",
    "as", "with", "from", "into", "onto", "over", "under",
    "per", "via", "than", "near", "past", "down", "upon",
    "about", "after", "against", "along", "among", "around",
    "before", "behind", "below", "beneath", "beside", "between",
    "beyond", "during", "except", "inside", "outside", "through",
    "toward", "towards", "within", "without",
    "is", "am", "are", "was", "were", "be", "been",
    "vs", "vs.", "ft",
}

WORD_RE = re.compile(r"[A-Za-z][A-Za-z'\u2019\-]*")


def _title_word(m, is_first):
    w = m.group(0)
    stem = re.split("['\u2019]", w)[0]
    if not (stem.isupper() and len(stem) >= 2):
        return w                     # 非全大写词不动 (Running Man 等)
    if stem in ACRONYMS:
        return w                     # NBA / XXIII 保持
    low = w.lower()
    low = low[0].upper() + low[1:]
    if not is_first and low in MINOR_WORDS:
        return low
    return low


def en_title_case(s):
    if not s or not re.search(r"[A-Z]{2,}", s):
        return s
    out, pos, first_done = [], 0, False
    for m in WORD_RE.finditer(s):
        out.append(s[pos:m.start()])
        out.append(_title_word(m, is_first=not first_done))
        first_done = True
        pos = m.end()
    out.append(s[pos:])
    return "".join(out)


def normalize_text(s):
    """统一入口: 繁->简 + 英文 Title Case"""
    if not s:
        return s
    return en_title_case(t2s(s))
