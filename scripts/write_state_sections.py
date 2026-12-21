#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""write_state_sections.py — مسار الكتابة الوحيد للأقسام السردية في اللوحة.

الأقسام الأربعة دي ملك اللي بيمسك الحدث (حارس السجل):
  employees · current · queue · checklist

الأرقام والمصدر والفحص الليلي ملك الفحص الليلي:
  counts · source · meta.nightly   ← السكربت ده بيرفض يلمسهم

الاستخدام:
  python3 scripts/write_state_sections.py --input payload.json
  python3 scripts/write_state_sections.py --input - < payload.json
  python3 scripts/write_state_sections.py --input payload.json --dry-run

شكل الـpayload:

  {
    "writer": "agent-... (حارس السجل)",
    "reason": "ليه بنكتب دلوقتي — جملة واحدة",
    "sections": {
      "current": {
        "updated_at": "2026-12-21T15:00:00+02:00",
        "note": "الحارس: الفيديو اتغيّر بعد قرار ٣٧٣",
        "value": { ... محتوى القسم زي ما الصفحة بتقراه ... }
      },
      "queue": { "updated_at": "...", "note": "...", "value": [ ... ] }
    }
  }

قواعد صارمة:
  - كل قسم لازم معاه updated_at صالح و note مكتوب فيها مين كتب وليه.
  - قسم ناقص واحد منهم = الكتابة كلها تترفض (مفيش كتابة نص-نص).
  - أي مفتاح محجوز (counts · source · meta.nightly · updated_at · schema_version)
    جوه الـpayload = رفض.
  - updated_at بتاع الملف بيتحرك لقدام بس، لأحدث updated_at بين الأقسام المكتوبة.
    عشان الشريط «الحالة قديمة» يختفي لوحده أول ما يتحصل كتابة حقيقية.
"""

import argparse
import datetime as dt
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "data", "state.json")
CAIRO = dt.timezone(dt.timedelta(hours=2), "Africa/Cairo")

SECTIONS = ("employees", "current", "queue", "checklist")
LIST_SECTIONS = ("employees", "queue", "checklist")
RESERVED = ("counts", "source", "updated_at", "schema_version", "meta")
MIN_NOTE = 10


class Refused(Exception):
    pass


def parse_time(value, where):
    if not isinstance(value, str) or not value.strip():
        raise Refused("%s: updated_at مطلوب." % where)
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        raise Refused("%s: updated_at مش تاريخ ISO صالح (%r)." % (where, value))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=CAIRO)
    return parsed


def validate(payload):
    if not isinstance(payload, dict):
        raise Refused("الـpayload لازم يكون JSON object.")

    for key in RESERVED:
        if key in payload:
            raise Refused(
                "المفتاح %r محجوز — الأرقام والمصدر والفحص الليلي ملك الفحص الليلي، "
                "مش مسار الكتابة ده." % key
            )

    writer = payload.get("writer")
    if not isinstance(writer, str) or not writer.strip():
        raise Refused("writer مطلوب: مين اللي بيكتب (اسم الوكيل أو الشخص).")

    reason = payload.get("reason")
    if not isinstance(reason, str) or len(reason.strip()) < MIN_NOTE:
        raise Refused("reason مطلوب: جملة تقول ليه بنكتب دلوقتي.")

    sections = payload.get("sections")
    if not isinstance(sections, dict) or not sections:
        raise Refused("sections مطلوب وفيه قسم واحد على الأقل من: %s." % " · ".join(SECTIONS))

    clean = {}
    for name, block in sections.items():
        if name not in SECTIONS:
            raise Refused(
                "قسم %r مش من الأقسام المسموحة (%s)." % (name, " · ".join(SECTIONS))
            )
        if not isinstance(block, dict):
            raise Refused("%s: لازم {updated_at, note, value}." % name)

        when = parse_time(block.get("updated_at"), name)

        note = block.get("note")
        if not isinstance(note, str) or len(note.strip()) < MIN_NOTE:
            raise Refused(
                "%s: note مطلوب — مين كتب القسم ده وليه (جملة، مش كلمة)." % name
            )

        if "value" not in block:
            raise Refused("%s: value مطلوب (محتوى القسم نفسه)." % name)
        value = block["value"]
        if name in LIST_SECTIONS and not isinstance(value, list):
            raise Refused("%s: لازم يكون list." % name)
        if name == "current" and not isinstance(value, dict):
            raise Refused("current: لازم يكون object.")

        clean[name] = {
            "updated_at": when.isoformat(),
            "note": note.strip(),
            "writer": writer.strip(),
            "value": value,
        }

    return writer.strip(), reason.strip(), clean


def main():
    ap = argparse.ArgumentParser(description="كتابة الأقسام السردية في data/state.json")
    ap.add_argument("--input", required=True, help="ملف الـpayload أو - للقراءة من stdin")
    ap.add_argument("--state", default=STATE, help="مسار state.json (افتراضي: data/state.json)")
    ap.add_argument("--dry-run", action="store_true", help="تحقق من غير كتابة")
    args = ap.parse_args()

    raw = sys.stdin.read() if args.input == "-" else open(args.input, encoding="utf-8").read()
    try:
        payload = json.loads(raw)
    except Exception as exc:  # noqa: BLE001
        print("مرفوض: الـpayload مش JSON صالح — %s" % exc)
        return 2

    try:
        writer, reason, clean = validate(payload)
    except Refused as exc:
        print("مرفوض: %s" % exc)
        print("مفيش كتابة — الملف زي ما هو.")
        return 1

    if not os.path.exists(args.state):
        print("مرفوض: %s مش موجود." % args.state)
        return 1
    try:
        with open(args.state, encoding="utf-8") as fh:
            state = json.load(fh)
    except Exception as exc:  # noqa: BLE001
        print("مرفوض: %s مش JSON مقروء — %s" % (args.state, exc))
        return 1
    if not isinstance(state, dict):
        print("مرفوض: %s مش object." % args.state)
        return 1

    now = dt.datetime.now(CAIRO)
    meta = state.get("meta") if isinstance(state.get("meta"), dict) else {}
    written = meta.get("sections") if isinstance(meta.get("sections"), dict) else {}

    newest = None
    for name, block in clean.items():
        state[name] = block["value"]
        written[name] = {
            "updated_at": block["updated_at"],
            "note": block["note"],
            "writer": block["writer"],
            "reason": reason,
            "written_at": now.isoformat(),
        }
        when = dt.datetime.fromisoformat(block["updated_at"])
        if newest is None or when > newest:
            newest = when

    meta["sections"] = written
    state["meta"] = meta

    # updated_at بيتحرك لقدام بس: أحدث حاجة مكتوبة فعلاً.
    current = None
    value = state.get("updated_at")
    if isinstance(value, str) and value.strip():
        try:
            current = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            current = None
    if current is not None and current.tzinfo is None:
        current = current.replace(tzinfo=CAIRO)
    if newest is not None and (current is None or newest > current):
        state["updated_at"] = newest.isoformat()

    if args.dry_run:
        print("تحقق سليم — dry-run، مفيش كتابة.")
        for name, block in clean.items():
            print("  %-9s %s · %s" % (name, block["updated_at"], block["note"]))
        print("  updated_at هيكون: %s" % state.get("updated_at"))
        return 0

    directory = os.path.dirname(os.path.abspath(args.state))
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".state-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(state, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        os.replace(tmp, args.state)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise

    print("اتكتب: %s · %s" % (", ".join(clean), writer))
    print("updated_at بقى: %s" % state.get("updated_at"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
