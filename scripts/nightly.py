#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nightly.py — الفحص الليلي للوحة.

بيقرا المصدر الحقيقي وبيعيد بناء data/state.json منه:

  - عدّاد المكتبة الرسمي من ريبو Content-Creation-Infrastructure
    (Library/counts.md: بنود البوابة · القرارات · الأخطاء + وقت تحديثه)
  - فيد قناة يوتيوب (RSS) — الفيديوهات المنشورة فعلاً على القناة

وبيفحص حسابات المنصات نفسها (القناة/الحساب)، مش فيديو واحد:
  يوتيوب = فيد القناة · تيك توك = oEmbed البروفايل · فيسبوك وإنستجرام = محاولة
  فتح الصفحة. اللي مش مقدر نتحقق منه بيتسجّل "unknown" صريح مع السبب — مفيش
  "unchecked" سايبة الفراغ.

قواعد:
  - مفيش رقم بيتكتب من غير مصدره: لو المصدر مش مقروء السكربت بيفشل (exit 1)
    ومبيكتبش حالة وهمية.
  - updated_at = وقت آخر تحديث حقيقي في المصدر، مش وقت تشغيل السكربت.
  - الأقسام اللي بيكتبها الخط بإيده (employees · current · checklist · queue · log)
    بتتسيب زي ما هي — السكربت مش بيألّفها.
"""

import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "data", "state.json")
HEALTH = os.path.join(ROOT, "data", "health.json")
CAIRO = dt.timezone(dt.timedelta(hours=2), "Africa/Cairo")

STALE_AFTER_HOURS = 30
HISTORY_DAYS = 14
UA = "Mozilla/5.0 (compatible; zad-nightly/2.0; +https://github.com/islamweal012/zad-mission-control)"

# ---------- المصادر ----------

CCI_REPO = "islamweal012/Content-Creation-Infrastructure"
CCI_PATH = "Library/counts.md"
CCI_RAW = "https://raw.githubusercontent.com/%s/main/%s" % (CCI_REPO, CCI_PATH)
CCI_COMMITS_API = "https://api.github.com/repos/%s/commits?path=%s&per_page=1" % (CCI_REPO, CCI_PATH)
CCI_HTML = "https://github.com/%s/blob/main/%s" % (CCI_REPO, CCI_PATH)

YT_CHANNEL_ID = "UCCCqVRkFmuMlJjIGqpQGr_A"
YT_HANDLE = "@zad_fi_daqqa"
YT_RSS = "https://www.youtube.com/feeds/videos.xml?channel_id=" + YT_CHANNEL_ID
YT_CHANNEL_URL = "https://www.youtube.com/" + YT_HANDLE

TT_HANDLE = "@zad_fi_daqqa"
TT_PROFILE_URL = "https://www.tiktok.com/" + TT_HANDLE
TT_OEMBED = "https://www.tiktok.com/oembed?url=" + urllib.parse.quote(TT_PROFILE_URL, safe="")

FB_PAGE_URL = "https://www.facebook.com/zadfidaqiqa"
IG_PROFILE_URL = "https://www.instagram.com/zadfi_daqqa/"

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
AR_MONTHS = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "ابريل": 4, "مايو": 5,
    "يونيو": 6, "يوليو": 7, "أغسطس": 8, "اغسطس": 8, "سبتمبر": 9,
    "أكتوبر": 10, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12,
}

OK, GONE, UNKNOWN = "ok", "gone", "unknown"


class SourceError(Exception):
    pass


def fetch(url, timeout=20):
    """(كود HTTP أو None لو الشبكة فشلت، البايتات، اللينك النهائي بعد التحويل)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), resp.geturl()
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, exc.read(), getattr(exc, "url", url)
        except Exception:  # noqa: BLE001
            return exc.code, b"", getattr(exc, "url", url)
    except Exception as exc:  # noqa: BLE001 — أي فشل شبكة = مصدر مش مقروء
        return None, str(exc).encode("utf-8", "replace"), url


def ar(text):
    return text.translate(AR_DIGITS)


def parse_ar_datetime(text):
    """«٢١ ديسمبر ٢٠٢٦، ١٣:٥٥» → datetime بتوقيت القاهرة."""
    flat = ar(text)
    m = re.search(r"(\d{1,2})\s+([^\s،,]+)\s+(\d{4})(?:\s*[،,]?\s*(\d{1,2}):(\d{2}))?", flat)
    if not m:
        return None
    month = AR_MONTHS.get(m.group(2))
    if not month:
        return None
    try:
        return dt.datetime(
            int(m.group(3)), month, int(m.group(1)),
            int(m.group(4) or 0), int(m.group(5) or 0), tzinfo=CAIRO,
        )
    except ValueError:
        return None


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


# ---------- المصدر الأول: عدّاد المكتبة ----------

def read_counts():
    status, body, _ = fetch(CCI_RAW)
    if status != 200 or not body:
        raise SourceError("%s مش مقروء (HTTP %s)" % (CCI_PATH, status))
    text = ar(body.decode("utf-8", "replace"))
    lines = text.splitlines()

    def number_after(label):
        for line in lines:
            if label in line:
                nums = re.findall(r"\d+", line.replace("|", " "))
                if nums:
                    return int(nums[0])
        return None

    items = number_after("بنود البوابة السارية")
    decisions = number_after("القرارات المسجلة")
    errors = number_after("الأخطاء المسجلة")
    if None in (items, decisions, errors):
        raise SourceError("%s مقروء بس الأرقام مش مفهومة — الشكل اتغيّر" % CCI_PATH)

    updated = None
    for line in lines:
        if "آخر تحديث" in line:
            updated = parse_ar_datetime(line.split("آخر تحديث", 1)[1])
            if updated:
                break

    sha, committed_at = None, None
    status, body, _ = fetch(CCI_COMMITS_API)
    if status == 200:
        try:
            row = json.loads(body.decode("utf-8", "replace"))[0]
            sha = row.get("sha")
            committed_at = ((row.get("commit") or {}).get("committer") or {}).get("date")
        except Exception:  # noqa: BLE001 — الـsha تحسين، مش شرط
            sha, committed_at = None, None

    return {
        "items": items,
        "decisions": decisions,
        "errors": errors,
        "updated_at": updated or parse_time(committed_at),
        "updated_at_source": "Library/counts.md" if updated else "آخر كوميت على الملف",
        "sha": sha,
        "committed_at": committed_at,
    }


# ---------- المصدر التاني: قناة يوتيوب ----------

def read_youtube():
    status, body, _ = fetch(YT_RSS)
    if status in (404, 410):
        return {"exists": False, "entries": [], "http": status}
    if status != 200 or not body:
        return {"exists": None, "entries": [], "http": status}
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return {"exists": None, "entries": [], "http": status}
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    entries = []
    for node in root.findall("a:entry", ns):
        vid = node.findtext("yt:videoId", default="", namespaces=ns)
        entries.append({
            "id": vid,
            "title": node.findtext("a:title", default="", namespaces=ns),
            "published": node.findtext("a:published", default="", namespaces=ns),
            "url": "https://www.youtube.com/watch?v=" + vid if vid else "",
        })
    return {
        "exists": True,
        "channel_title": root.findtext("a:title", default="", namespaces=ns),
        "entries": entries,
        "http": status,
    }


# ---------- فحص الحسابات نفسها ----------

def row(platform, handle, url, status, detail):
    return {
        "platform": platform,
        "handle": handle,
        "url": url,
        "status": status,
        "detail": detail,
        "checked_at": dt.datetime.now(CAIRO).isoformat(),
    }


def check_youtube(yt):
    if yt["exists"] is False:
        return row("youtube", YT_HANDLE, YT_CHANNEL_URL, GONE,
                   "فيد القناة رجّع %s — القناة نفسها مش موجودة" % yt["http"])
    if yt["exists"] is None:
        return row("youtube", YT_HANDLE, YT_CHANNEL_URL, UNKNOWN,
                   "فيد القناة مش مقروء دلوقتي (HTTP %s) — مش دليل إن القناة اتشالت" % yt["http"])
    entries = yt["entries"]
    if not entries:
        return row("youtube", YT_HANDLE, YT_CHANNEL_URL, UNKNOWN,
                   "فيد القناة مفتوح بس فاضي — مش دليل على حاجة")
    latest = entries[0]
    when = parse_time(latest["published"])
    when_text = when.astimezone(CAIRO).strftime("%Y-%m-%d") if when else "؟"
    return row("youtube", YT_HANDLE, YT_CHANNEL_URL, OK,
               "القناة شغالة · %d فيديو في الفيد · آخر فيديو «%s» %s"
               % (len(entries), latest["title"][:60], when_text))


def check_tiktok():
    status, body, _ = fetch(TT_OEMBED)
    if status == 200 and b"author_name" in body:
        try:
            name = json.loads(body.decode("utf-8", "replace")).get("author_name", "")
        except Exception:  # noqa: BLE001
            name = ""
        return row("tiktok", TT_HANDLE, TT_PROFILE_URL, OK,
                   "الحساب موجود · الاسم اللي راجع من تيك توك: %s" % (name or "؟"))
    if status in (400, 404, 410):
        return row("tiktok", TT_HANDLE, TT_PROFILE_URL, GONE,
                   "تيك توك رجّع %s على الحساب نفسه" % status)
    return row("tiktok", TT_HANDLE, TT_PROFILE_URL, UNKNOWN,
               "تيك توك مردّش على فحص الحساب (HTTP %s) — مش دليل إن الحساب اتشال" % status)


def check_social(platform, url, handle, name):
    """بيفتح صفحة الحساب نفسه. تسجيل دخول أو حجب = unknown صريح، مش ok ومش فاضي."""
    status, body, final_url = fetch(url)
    text = body.decode("utf-8", "replace") if body else ""
    lowered = final_url.lower()
    if status in (404, 410):
        return row(platform, handle, url, GONE, "صفحة الحساب رجّعت %s" % status)
    if status is None:
        return row(platform, handle, url, UNKNOWN,
                   "الشبكة فشلت في فتح الصفحة — مش دليل إن الحساب اتشال")
    if "login" in lowered or "checkpoint" in lowered or "/accounts/" in lowered:
        return row(platform, handle, url, UNKNOWN,
                   "المنصة حوّلت لصفحة تسجيل دخول (HTTP %s) — الفحص الآلي مش قادر "
                   "يشوف الحساب من غير جلسة" % status)
    if status == 200 and name in text:
        return row(platform, handle, url, OK, "الصفحة فتحت وفيها اسم الحساب «%s»" % name)
    return row(platform, handle, url, UNKNOWN,
               "الصفحة فتحت (HTTP %s) بس مش باين فيها اسم الحساب — مش دليل على حاجة" % status)


def check_accounts(yt):
    return [
        check_youtube(yt),
        check_tiktok(),
        check_social("facebook", FB_PAGE_URL, "zadfidaqiqa", "زاد في دقيقة"),
        check_social("instagram", IG_PROFILE_URL, "zadfi_daqqa", "زاد في دقيقة"),
    ]


# ---------- الملفات ----------

def load_state():
    if not os.path.exists(STATE):
        return {}
    try:
        with open(STATE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001 — ملف مكسور = حالة فاضية، مش وقف
        return {}


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def build_state(old, counts, yt, accounts, now):
    state = dict(old)
    state["schema_version"] = 2
    # updated_at = آخر تحديث للمحتوى المكتوب بإيد الخط (الموظفين/الفيديو/الطابور).
    # مش بنلمسه عشان اللوحة تفضل تقول الحقيقة عن عمر المحتوى اللي بتعرضه.
    # اللي بيتحدّث من المصدر كل ليلة هو الأرقام + مصدرها + فحص الحسابات.
    if not isinstance(state.get("updated_at"), str) or not state["updated_at"].strip():
        state["updated_at"] = counts["updated_at"].isoformat() if counts["updated_at"] else now.isoformat()
    state["counts"] = {
        "items": counts["items"],
        "decisions": counts["decisions"],
        "errors": counts["errors"],
        "as_of": counts["updated_at"].isoformat() if counts["updated_at"] else now.isoformat(),
        "source": "%s/%s" % (CCI_REPO, CCI_PATH),
    }

    latest = yt["entries"][0] if yt.get("entries") else None
    state["source"] = {
        "counts": {
            "repo": CCI_REPO,
            "path": CCI_PATH,
            "url": CCI_HTML,
            "sha": counts["sha"],
            "committed_at": counts["committed_at"],
            "updated_at": counts["updated_at"].isoformat() if counts["updated_at"] else None,
            "updated_at_source": counts["updated_at_source"],
        },
        "youtube": {
            "channel_id": YT_CHANNEL_ID,
            "url": YT_CHANNEL_URL,
            "videos_in_feed": len(yt.get("entries") or []),
            "latest_video": None if not latest else {
                "id": latest["id"],
                "title": latest["title"],
                "published": latest["published"],
                "url": latest["url"],
            },
        },
        "fetched_at": now.isoformat(),
    }
    return state


def main():
    now = dt.datetime.now(CAIRO)
    day = now.strftime("%Y-%m-%d")

    try:
        counts = read_counts()
    except SourceError as exc:
        print("فشل الفحص الليلي: %s" % exc)
        print("مفيش كتابة — الحالة القديمة سايبينها زي ما هي بدل ما نكتب حالة وهمية.")
        return 1

    yt = read_youtube()
    accounts = check_accounts(yt)

    old = load_state()
    state = build_state(old, counts, yt, accounts, now)

    updated = parse_time(state["updated_at"])
    age = round((now - updated).total_seconds() / 3600.0, 1) if updated else None
    stale = age is not None and age > STALE_AFTER_HOURS
    unknown = [a for a in accounts if a["status"] == UNKNOWN]
    gone = [a for a in accounts if a["status"] == GONE]

    note = ""
    if not state.get("employees") and not state.get("current"):
        note = "الملف اتكتب من المصدر، بس مفيش حالة خط مكتوبة (موظفين/فيديو حالي)."

    meta = state.get("meta") if isinstance(state.get("meta"), dict) else {}
    history = meta.get("history") if isinstance(meta.get("history"), list) else []
    history = [h for h in history if isinstance(h, dict) and h.get("date") != day]
    history.append({
        "date": day,
        "at": now.isoformat(),
        "state_updated_at": state["updated_at"],
        "state_age_hours": age,
        "stale": stale,
        "counts": [counts["items"], counts["decisions"], counts["errors"]],
        "accounts_ok": sum(1 for a in accounts if a["status"] == OK),
        "accounts_gone": len(gone),
        "accounts_unknown": len(unknown),
    })
    history = sorted(history, key=lambda h: h.get("date", ""))[-HISTORY_DAYS:]

    meta["nightly"] = {
        "at": now.isoformat(),
        "state_updated_at": state["updated_at"],
        "state_age_hours": age,
        "stale": stale,
        "links": accounts,  # الصفحة بتعدّ منها "لينكات شغالة: ok من الإجمالي"
        "note": note,
    }
    meta["history"] = history
    state["meta"] = meta

    health = {
        "schema_version": 2,
        "generated_at": now.isoformat(),
        "state_exists": True,
        "state_updated_at": state["updated_at"],
        "state_age_hours": age,
        "stale": stale,
        "counts": state["counts"],
        "accounts": accounts,
        "links": accounts,
        "note": note,
    }

    write_json(STATE, state)
    write_json(HEALTH, health)

    print("فحص ليلي %s: عدّاد %d/%d/%d · وقت المصدر %s · عمر المحتوى %s ساعة · قديم=%s"
          % (day, counts["items"], counts["decisions"], counts["errors"],
             counts["updated_at"].isoformat() if counts["updated_at"] else "؟", age, stale))
    for account in accounts:
        print("  %-9s %-7s %s" % (account["platform"], account["status"], account["detail"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
