#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tvmao.py — 电视猫节目单源 (接口已实测可用)

接口: https://lighttv.tvmao.com/qa/qachannelschedule
      ?epgCode={id}&op=getProgramByChnid&epgName=&isNew=on&day={n}
  day 为 ISO 星期数(周一=1 .. 周日=7), 只能取本周内日期;
  返回顶层数组 [1, "", {week:[{num,date}], pro:[{name,time}], day:n}]
  epgCode 为单段码(如 BTV7), 从网页地址栏 slug 第二段提取;
  注意: www.tvmao.com/api/pg 那套用的是两段码, 两接口码格式不通用!

ch 文件: channels/tvmao_ch.txt   格式: tvg-id|epgCode|规范名
  epgCode 支持多候选: 码1/码2 — 按顺序试, 命中即停
"""

import time
import datetime as dt
from . import base, normalize

CH_FILE = "channels/tvmao_ch.txt"
URL = ("https://lighttv.tvmao.com/qa/qachannelschedule"
       "?epgCode={code}&op=getProgramByChnid&epgName=&isNew=on&day={day}")


def fetch(days):
    out, failed, fail_streak = {}, [], 0
    working = {}          # tvgid -> 生效码 (多候选缓存)
    today = dt.date.today()
    this_sunday = today + dt.timedelta(days=7 - today.isoweekday())
    for tvgid, code, _disp in base.load_channels(CH_FILE):
        day_map, any_ok = {}, False
        fetchable = False
        for d in days:
            date = dt.datetime.strptime(d, "%Y%m%d").date()
            if date > this_sunday:
                day_map[d] = []   # 下周的日期, 接口取不到, 不算失败
                continue
            fetchable = True
            progs = base.safe_call(_fetch_day, code, d, working, tvgid,
                                   default=[], src="tvmao",
                                   tag=f"{tvgid}/{d}")
            day_map[d] = progs
            any_ok = any_ok or bool(progs)
        if not fetchable:          # 全部日期都超出本周, 直接收下不判失败
            out[tvgid] = day_map
            continue
        if any_ok:
            fail_streak = 0
        else:
            failed.append(tvgid)
            fail_streak += 1
            if fail_streak >= base.MAX_FAIL_STREAK:
                print(f"[tvmao] 连续 {fail_streak} 个频道无数据, "
                      f"判定接口不可用, 提前结束")
                break
        out[tvgid] = day_map
    if failed:
        print(f"[tvmao] 无数据频道 {len(failed)} 个: "
              f"{', '.join(failed[:20])}{'...' if len(failed) > 20 else ''}")
    return out


def _fetch_day(code, d, working, tvgid):
    progs = []
    cands = code.split("/")
    order = ([working[tvgid]] if working.get(tvgid) else []) + cands
    for c in dict.fromkeys(order):
        time.sleep(1)
        j = _get_json(c, dt.datetime.strptime(d, "%Y%m%d").isoweekday())
        p = _parse(j, d)
        if p:                       # 有数据 -> 定案, 不再试下一个候选
            working[tvgid] = c
            return p
    return []                       # 全部候选无数据/失败


def _get_json(code, week):
    """单次请求, 带一次重试 (偶发'数据库错误,请重试'是服务端抖动)"""
    url = URL.format(code=code, day=week)
    for attempt in range(2):
        try:
            return base.http_get_json(url)
        except Exception:
            if attempt:
                raise
            time.sleep(2)


def _parse(j, date):
    """
    响应结构(实测):
      [1, "", {week:[{date,num,day}], pro:[{name,time}], day:n}]
    day 参数 = ISO 星期数(周一=1); week 数组用于反查 num 对应的真实日期
    """
    # 顶层数组 -> 取出含 pro/week 的那个 dict
    if isinstance(j, list):
        j = next((x for x in j
                  if isinstance(x, dict) and ("pro" in x or "week" in x)), None)
    if not isinstance(j, dict):
        return []

    # 校验: 返回的 day 数字对应的日期必须等于请求日期, 否则丢弃
    # (请求已过去的星期数时接口会返回别的数据)
    wanted = dt.datetime.strptime(date, "%Y%m%d").strftime("%m.%d")
    ret_day = str(j.get("day") or "")
    ok = False
    for w in j.get("week") or []:
        if str(w.get("num")) == ret_day:
            ok = (str(w.get("date") or "") == wanted)
            break
    if ret_day and not ok:
        return []

    progs = []
    for it in j.get("pro") or []:
        title = normalize.normalize_text(str(it.get("name") or "").strip())
        start = base.parse_dt(date, it.get("time"))
        if title and start:
            progs.append({"start": start, "stop": None,
                          "title": title, "desc": "", "cat": ""})
    for i, p in enumerate(progs):
        # stop = 下一条 start
        nxt = progs[i + 1]["start"] if i + 1 < len(progs) else None
        p["stop"] = nxt or p["start"].replace(hour=23, minute=59, second=59)
    return progs
