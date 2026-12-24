#!/usr/bin/env python3
"""data/proverbs.json 검증기 (표준 라이브러리만 사용, 의존성 0).

하는 일:
  1. data/proverbs.schema.json 으로 data/proverbs.json 의 모든 항목을 검증
  2. 스키마로 표현하기 어려운 데이터 무결성 규칙을 추가 점검
     (id/slug/원문/직역 중복, 오답 선택지, 국기 이모지, 출처 URL 형식 등)
  3. --preview 로 KST 날짜 시드 기반 '오늘의 3문제' 선택 결과를 미리 볼 수 있음
     (docs/SPEC.md 의 참조 알고리즘. 나중에 앱을 만들 때 이 결과와 같아야 한다.)

사용법:
  python3 scripts/validate.py
  python3 scripts/validate.py --preview 7

종료 코드: 통과 0, 실패 1
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "data" / "proverbs.schema.json"
DATA_PATH = ROOT / "data" / "proverbs.json"

MASK32 = 0xFFFFFFFF
DAILY_COUNT = 3

# AGENTS.md 의 '추천 태그 어휘'. 목록에 없는 태그는 오류가 아니라 안내만 한다.
RECOMMENDED_TAGS = {
    "animals", "food", "body", "luck", "boundaries", "responsibility",
    "pretense", "impossibility", "talk", "empty-promises", "privilege",
    "music", "greeting", "insult", "worry", "reassurance", "mistakes",
    "personality", "mind-your-business", "circus",
}


# ---------------------------------------------------------------------------
# 미니 JSON Schema 검증기 (이 저장소의 스키마가 쓰는 키워드만 지원)
# ---------------------------------------------------------------------------
def _is_type(value, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    return False


def _check_format(value: str, fmt: str) -> bool:
    if fmt == "uri":
        parsed = urlparse(value)
        return bool(parsed.scheme and parsed.netloc)
    if fmt == "date":
        try:
            dt.date.fromisoformat(value)
            return True
        except ValueError:
            return False
    return True


def validate_against_schema(value, schema: dict, path: str, errors: list[str]) -> None:
    expected_type = schema.get("type")
    if expected_type and not _is_type(value, expected_type):
        errors.append(f"{path}: 타입이 {expected_type} 이어야 합니다 (실제: {type(value).__name__})")
        return

    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: {schema['const']!r} 이어야 합니다")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {schema['enum']!r} 중 하나여야 합니다 (실제: {value!r})")

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: 길이가 {schema['minLength']} 이상이어야 합니다 (실제: {len(value)})")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{path}: 길이가 {schema['maxLength']} 이하여야 합니다 (실제: {len(value)})")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: 패턴 {schema['pattern']!r} 과 맞지 않습니다: {value!r}")
        if "format" in schema and not _check_format(value, schema["format"]):
            errors.append(f"{path}: {schema['format']} 형식이 아닙니다: {value!r}")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {schema['minimum']} 이상이어야 합니다 (실제: {value})")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {schema['maximum']} 이하여야 합니다 (실제: {value})")

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: 항목이 {schema['minItems']}개 이상이어야 합니다 (실제: {len(value)})")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: 항목이 {schema['maxItems']}개 이하여야 합니다 (실제: {len(value)})")
        if schema.get("uniqueItems"):
            seen = [json.dumps(v, ensure_ascii=False, sort_keys=True) for v in value]
            if len(seen) != len(set(seen)):
                errors.append(f"{path}: 중복 항목이 있습니다")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for i, item in enumerate(value):
                validate_against_schema(item, item_schema, f"{path}[{i}]", errors)

    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: 필수 필드 '{key}' 가 없습니다")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}: 스키마에 없는 필드 '{key}'")
        for key, subschema in props.items():
            if key in value:
                validate_against_schema(value[key], subschema, f"{path}.{key}", errors)


# ---------------------------------------------------------------------------
# 데이터 무결성 점검 (스키마 밖의 규칙)
# ---------------------------------------------------------------------------
def _is_flag_emoji(text: str) -> bool:
    return len(text) == 2 and all(0x1F1E6 <= ord(ch) <= 0x1F1FF for ch in text)


def check_integrity(entries: list) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    notes: list[str] = []

    def dup_check(field: str) -> None:
        counts = Counter(e.get(field) for e in entries if isinstance(e, dict))
        for value, n in counts.items():
            if n > 1:
                errors.append(f"중복된 {field}: {value!r} ({n}개 항목)")

    dup_check("id")
    dup_check("slug")
    dup_check("original")
    dup_check("literalKo")

    for i, entry in enumerate(entries):
        label = f"entries[{i}] ({entry.get('id', '?')})"

        if entry.get("id", "").split("-")[0] != entry.get("language"):
            errors.append(f"{label}: id 접두사가 language({entry.get('language')!r})와 다릅니다")

        if not _is_flag_emoji(entry.get("countryEmoji", "")):
            errors.append(f"{label}: countryEmoji 가 국기 이모지(지역 표시 문자 2개)가 아닙니다")

        meaning = entry.get("meaningKo", "")
        for d in entry.get("distractors", []):
            if d == meaning:
                errors.append(f"{label}: 오답 선택지가 meaningKo 와 같습니다")
        hint = entry.get("hintKo", "")
        if meaning and meaning in hint:
            errors.append(f"{label}: hintKo 에 정답 문구(meaningKo)가 그대로 들어 있습니다")

        url = entry.get("sourceUrl", "")
        if not url.startswith("https://"):
            errors.append(f"{label}: sourceUrl 은 https 여야 합니다")
        if urlparse(url).netloc.endswith("example.com") or urlparse(url).netloc.endswith("example.org"):
            errors.append(f"{label}: sourceUrl 이 예시 도메인입니다: {url}")

        for tag in entry.get("tags", []):
            if tag not in RECOMMENDED_TAGS:
                notes.append(f"{label}: 추천 태그 어휘에 없는 태그 '{tag}' (허용되지만 AGENTS.md 어휘에 추가를 권장)")

    return errors, notes


# ---------------------------------------------------------------------------
# KST 날짜 시드 '오늘의 3문제' 참조 구현 (docs/SPEC.md 와 동일해야 함)
# ---------------------------------------------------------------------------
def fnv1a32(text: str) -> int:
    h = 0x811C9DC5
    for byte in text.encode("utf-8"):
        h ^= byte
        h = (h * 0x01000193) & MASK32
    return h


def mulberry32(seed: int):
    a = seed & MASK32

    def next_float() -> float:
        nonlocal a
        a = (a + 0x6D2B79F5) & MASK32
        t = ((a ^ (a >> 15)) * (1 | a)) & MASK32
        t = (((t + ((t ^ (t >> 7)) * (61 | t))) & MASK32) ^ t) & MASK32
        return ((t ^ (t >> 14)) & MASK32) / 4294967296.0

    return next_float


def seeded_shuffle(items: list, rand) -> list:
    out = list(items)
    for i in range(len(out) - 1, 0, -1):
        j = int(rand() * (i + 1))
        out[i], out[j] = out[j], out[i]
    return out


def option_seed(date_key: str, proverb_id: str) -> int:
    return fnv1a32(f"{date_key}|{proverb_id}|options")


def daily_picks(entries: list, date_key: str, count: int = DAILY_COUNT) -> list:
    rand = mulberry32(fnv1a32(date_key))
    order = seeded_shuffle(list(range(len(entries))), rand)
    return [entries[i] for i in order[:count]]


def kst_today() -> dt.date:
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date()


def preview(entries: list, days: int) -> None:
    today = kst_today()
    print(f"\n오늘의 3문제 미리보기 (KST, {days}일):")
    for offset in range(days):
        date_key = (today + dt.timedelta(days=offset)).isoformat()
        picks = daily_picks(entries, date_key)
        print(f"  {date_key}  " + " | ".join(
            f"{p['countryEmoji']} {p['literalKo']}" for p in picks
        ))


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description="data/proverbs.json 검증")
    parser.add_argument("--preview", type=int, default=0, metavar="N",
                        help="오늘부터 N일간의 데일리 3문제 선택 결과를 출력")
    args = parser.parse_args()

    try:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        entries = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"❌ 파일을 읽지 못했습니다: {exc}")
        return 1

    errors: list[str] = []
    if not isinstance(entries, list):
        print("❌ data/proverbs.json 최상위는 배열이어야 합니다")
        return 1

    for i, entry in enumerate(entries):
        validate_against_schema(entry, schema, f"entries[{i}]", errors)

    integrity_errors, notes = check_integrity(entries)
    errors.extend(integrity_errors)

    if errors:
        print(f"❌ 검증 실패 — 오류 {len(errors)}건")
        for err in errors:
            print(f"   - {err}")
        return 1

    countries = Counter(e["country"] for e in entries)
    difficulties = Counter(e["difficulty"] for e in entries)
    urls = {e["sourceUrl"] for e in entries}

    print(f"✅ data/proverbs.json 검증 통과 — 속담 {len(entries)}개 (스키마: data/proverbs.schema.json)")
    print("   국가: " + ", ".join(f"{name} {n}" for name, n in countries.most_common()))
    print("   난이도: " + ", ".join(f"{level} {difficulties.get(level, 0)}" for level in (1, 2, 3)))
    print(f"   고유 출처 URL: {len(urls)}개")
    for note in notes:
        print(f"   ℹ {note}")

    if args.preview > 0:
        preview(entries, args.preview)

    return 0


if __name__ == "__main__":
    sys.exit(main())
