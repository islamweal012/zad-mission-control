#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nightly.py — الفحص الليلي للوحة.

بيقرا data/state.json، وبيحسب:
  - عمر الحالة (آخر تحديث حقيقي كتبه الخط)
  - هل الحالة قديمة (أكتر من ٣٠ ساعة من غير تحديث)
  - هل لينكات الفيديوهات المنشورة لسه شغالة

وبيكتب النتيجة في meta.nightly و meta.history جوه state.json،
وفي data/health.json.

قاعدة: السكربت ده مش بيلمس updated_at ومش بيغيّر أي محتوى من الخط.
لو الحالة قديمة بيقول إنها قديمة — مبيجمّلهاش ولا بيزوّق تاريخ.
"""

import datetime as dt
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "data", "state.json")
HEALTH = os.path.join(ROOT, "data", "health.json")
CAIRO = dt.timezone(dt.timedelta(hours=2), "Africa/Cairo")

STALE_AFTER_HOURS = 30
HISTORY_DAYS = 14
MAX_LINKS = 8
UA = "Mozilla/5.0 (compatible; zad-nightly/1.0)"

URL_RE = re.compile(r"https?://[^\s\)\]\"'،]+")


def parse_time(value):
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=CAIRO)
    return parsed


def platform_of(url):
    host = urllib.parse.urlparse(url).netloc.lower()
    if "youtube.com" in host or "youtu.be" in host:
        return "youtube"
    if "tiktok.com" in host:
        return "tiktok"
    if "facebook.com" in host or "fb.watch" in host:
        return "facebook"
    if "instagram.com" in host:
        return "instagram"
    return host or "?"


def check_link(url):
    platform = platform_of(url)
    endpoint = None
    if platform == "youtube":
        endpoint = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url, safe="")
    elif platform == "tiktok":
        endpoint = "https://www.tiktok.com/oembed?url=" + urllib.parse.quote(url, safe="")
    if endpoint is None:
        return {"url": url, "platform": platform, "status": "unchecked"}
    try:
        req = urllib.request.Request(endpoint, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=12) as resp:
            ok = 200 <= resp.status < 300
            return {"url": url, "platform": platform, "status": "ok" if ok else "unknown"}
    except urllib.error.HTTPError as exc:
        # ٤٠٤/٤١٠ بس معناهم إن الفيديو اتشال. ٤٠٣ أو ٤٢٩ غالبًا حجب مؤقت
        # مش دليل إن اللينك مات، فبنسجّلها "مش معروف" بدل ما نطلّع إنذار كاذب.
        if exc.code in (404, 410):
            return {"url": url, "platform": platform, "status": "gone"}
        return {"url": url, "platform": platform, "status": "unknown"}
    except Exception:
        return {"url": url, "platform": platform, "status": "unknown"}


def collect_urls(state):
    urls = []
    for item in state.get("queue") or []:
        if not isinstance(item, dict):
            continue
        blob = " ".join(str(item.get(k, "")) for k in ("title", "note", "link", "url"))
        urls.extend(URL_RE.findall(blob))
    for item in state.get("log") or []:
        if isinstance(item, dict):
            urls.extend(URL_RE.findall(str(item.get("text", ""))))
    seen, out = set(), []
    for u in urls:
        u = u.rstrip(".,؛")
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out[:MAX_LINKS]


def load_state():
    if not os.path.exists(STATE):
        return None
    try:
        with open(STATE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def main():
    now = dt.datetime.now(CAIRO)
    day = now.strftime("%Y-%m-%d")
    state = load_state()

    health = {
        "schema_version": 1,
        "generated_at": now.isoformat(),
        "state_exists": state is not None,
        "state_updated_at": None,
        "state_age_hours": None,
        "stale": None,
        "links": [],
        "note": "",
    }

    if state is None:
        health["note"] = "data/state.json مش موجود — مفيش حالة حقيقية تتحسب."
    else:
        updated = parse_time(state.get("updated_at"))
        if updated is None:
            health["note"] = "updated_at مش مقروء في data/state.json."
        else:
            age = round((now - updated).total_seconds() / 3600.0, 1)
            health["state_updated_at"] = updated.isoformat()
            health["state_age_hours"] = age
            health["stale"] = age > STALE_AFTER_HOURS

        health["links"] = [check_link(u) for u in collect_urls(state)]

        meta = state.get("meta") if isinstance(state.get("meta"), dict) else {}
        history = meta.get("history") if isinstance(meta.get("history"), list) else []
        history = [h for h in history if isinstance(h, dict) and h.get("date") != day]
        history.append({
            "date": day,
            "at": now.isoformat(),
            "state_updated_at": health["state_updated_at"],
            "state_age_hours": health["state_age_hours"],
            "stale": health["stale"],
            "links_ok": sum(1 for l in health["links"] if l["status"] == "ok"),
            "links_gone": sum(1 for l in health["links"] if l["status"] == "gone"),
        })
        history = sorted(history, key=lambda h: h.get("date", ""))[-HISTORY_DAYS:]

        meta["nightly"] = {
            "at": now.isoformat(),
            "state_updated_at": health["state_updated_at"],
            "state_age_hours": health["state_age_hours"],
            "stale": health["stale"],
            "links": health["links"],
            "note": health["note"],
        }
        meta["history"] = history
        state["meta"] = meta

        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
            f.write("\n")

    with open(HEALTH, "w", encoding="utf-8") as f:
        json.dump(health, f, ensure_ascii=False, indent=1)
        f.write("\n")

    print("فحص ليلي %s: الحالة موجودة=%s · عمرها=%s ساعة · قديمة=%s · لينكات=%d"
          % (day, state is not None, health["state_age_hours"], health["stale"], len(health["links"])))


if __name__ == "__main__":
    main()
