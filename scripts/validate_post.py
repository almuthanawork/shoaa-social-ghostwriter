#!/usr/bin/env python3
"""
shoaa-social-ghostwriter validator
Enforces the 16 hard invariants on a generated SHOA'A post.

Usage:
    python validate_post.py path/to/post.txt --platform linkedin
    python validate_post.py path/to/post.txt --platform instagram
    python validate_post.py path/to/post.txt --platform carousel

Exit codes:
    0 = all invariants pass
    1 = one or more invariants failed
    2 = invocation error
"""

import argparse
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Tashkeel characters (Inv-1)
TASHKEEL_CHARS = set("\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0670\u0653\u0654\u0655\u0656\u0657\u0658\u0659\u065a\u065b\u065c\u065d\u065e\u065f")

# Arabic-Indic digits (Inv-4 forbidden)
ARABIC_INDIC_DIGITS = set("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")

# First-person Arabic markers (Inv-5)
FIRST_PERSON_PATTERNS = [
    r"\bانا\b",
    r"\bأنا\b",
    r"في تجربتي",
    r"\bارى\b",
    r"\bأرى\b",
    r"من وجهة نظري",
    r"\bاعتقد\b",
    r"\bأعتقد\b",
    r"\bتعلمت\b",
    r"\bاكتشفت\b",
]

# Passive-voice / dummy-verb patterns (Inv-13)
PASSIVE_PATTERNS = [
    r"\bتم\s+\w",
    r"\bيتم\s+\w",
    r"\bقام\s+بـ",
    r"\bقامت\s+بـ",
    r"\bجرى\s+\w",
    r"\bتمت\s+\w",
]

# SHOA'A-specific banned phrases (lexicon §H)
SHOAA_BANS = [
    "العلامة هي وعد",
    "اعرف نفسك ثم اعرف عميلك",
    "التواصل الفعال",
    "بناء جسور",
    "احدث ثورة في",
    "العائلة الواحدة",
    "نلهم الاجيال",
    "شغف الرواد",
    "نحن نؤمن بـ",
    "نقدم خدمة استثنائية",
    "العميل اولا",
    "دع الارقام تتحدث",
    "اطلاق العنان للابداع",
    "نصنع الفارق",
    "معا نحقق الانجازات",
]

# arabic-writer-2 catalog (subset most relevant)
AW2_BANS = [
    "في عالمنا المعاصر",
    "في ظل التطورات",
    "منذ فجر التاريخ",
    "اصبح من الضروري",
    "بات من المهم",
    "من الجدير بالذكر",
    "تجدر الاشارة",
    "علاوة على ذلك",
    "فضلا عن ذلك",
    "بالاضافة الى ذلك",
    "في خضم",
    "مما لا شك فيه",
    "لا يخفى على احد",
    "من نافلة القول",
    "يلعب دورا محوريا",
    "يعد من ابرز",
    "يشهد تحولا جذريا",
    "في واقع الامر",
    "ثمة حقيقة لا مراء فيها",
    "في نهاية المطاف",
    "خلاصة القول",
    "وبناء على ما سبق",
    "قد يكون من المفيد",
    "يمكن القول ان",
    "من المهم ان نلاحظ",
    "ليس من المستغرب ان",
]

# Word-misuse table (auto-fixable; here we only flag)
MISUSE_FLAGS = {
    "اعتبر": "use «عد» / «حسب»",
    "تواجد": "use «وجد» / «حضر»",
    "ساهم": "use «اسهم»",
    "حوالي": "use «نحو»",
    "سائر": "use «جميع» / «كل»",
    "بسيط": "use «سهل» / «يسير»",
    "مبروك": "use «مبارك»",
    "يلعب دورا": "use «يؤدي دورا»",
    "ياخذ مكانا": "use «يقع» / «يحدث»",
    "عبارة عن": "remove",
}

# Engagement-bait closers (Inv-12)
BAIT_CLOSERS = [
    "هل تتفقون",
    "شو رايكم",
    "شاركوني الراي",
    "تعليقاتكم تثري",
    "agree",
    "thoughts",
    "لكم المشاركة",
]

# Length bands (Inv-11)
LENGTH_BANDS = {
    "linkedin": (800, 1200),
    "instagram": (60, 180),
    "carousel": (25, 80),  # per slide caption
}

# Decision-naming closing verbs (Inv-12 positive list)
DECISION_VERBS = [
    "احم", "ارفض", "اختبر", "اقس", "احسم", "ميز",
    "استبعد", "راجع", "اوقف", "سم", "اكتب", "احصر",
    "حدد", "اختر", "اقفل",
]

# Negation-then-affirm pattern (Inv-15)
NEGATION_AFFIRM_RE = re.compile(
    r"(\bليس|\bليست|\bلم|\bلا)\s+[\w\s]{2,80}?[\.\،\،]\s*\bبل\b",
    flags=re.UNICODE,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def arabic_chars(text: str) -> int:
    """Count Arabic letter characters (excludes spaces, punctuation, digits)."""
    return sum(1 for c in text if "\u0621" <= c <= "\u064a" or "\u0671" <= c <= "\u06d3")


def all_chars_no_space(text: str) -> int:
    """Count non-whitespace characters."""
    return sum(1 for c in text if not c.isspace())


def split_paragraphs(text: str) -> list[str]:
    """Split on blank lines."""
    paragraphs = re.split(r"\n\s*\n+", text.strip())
    return [p.strip() for p in paragraphs if p.strip()]


def is_body_paragraph(p: str) -> bool:
    """Body paragraphs are >= 30 Arabic chars and not a single-line opener/closer."""
    return arabic_chars(p) >= 30 and len(p.split()) >= 6


# ---------------------------------------------------------------------------
# Invariant checks
# ---------------------------------------------------------------------------

def check_inv_01_no_tashkeel(text: str) -> tuple[bool, str]:
    found = [c for c in text if c in TASHKEEL_CHARS]
    if found:
        unique = sorted(set(found))
        return False, f"FAIL Inv-1: found {len(found)} tashkeel marks ({len(unique)} unique). Strip all diacritics including shadda."
    return True, "PASS Inv-1: zero tashkeel"


def check_inv_02_no_emoji_no_hashtag(text: str) -> tuple[bool, str]:
    emoji_re = re.compile(
        "["
        "\U0001F300-\U0001F9FF"  # symbols & pictographs
        "\U0001F600-\U0001F64F"  # emoticons
        "\U0001F680-\U0001F6FF"  # transport
        "\U00002600-\U000027BF"  # misc symbols
        "\U0001F1E0-\U0001F1FF"  # flags
        "]"
    )
    emojis = emoji_re.findall(text)
    hashtags = re.findall(r"#\w+", text)
    issues = []
    if emojis:
        issues.append(f"emojis: {emojis[:5]}")
    if hashtags:
        issues.append(f"hashtags: {hashtags[:5]}")
    if issues:
        return False, "FAIL Inv-2: " + " | ".join(issues)
    return True, "PASS Inv-2: zero emojis, zero hashtags"


def check_inv_03_no_em_dash(text: str) -> tuple[bool, str]:
    em = text.count("—")
    en = text.count("–")
    total = em + en
    if total > 0:
        return False, f"FAIL Inv-3: {em} em-dashes (—) and {en} en-dashes (–) found. Use «.», «\\n», or « · »."
    return True, "PASS Inv-3: zero em-dashes"


def check_inv_04_western_digits(text: str) -> tuple[bool, str]:
    found = [c for c in text if c in ARABIC_INDIC_DIGITS]
    if found:
        return False, f"FAIL Inv-4: found {len(found)} Arabic-Indic digits. Use Western 0-9 only."
    return True, "PASS Inv-4: Western digits only"


def check_inv_05_no_first_person(text: str) -> tuple[bool, str]:
    hits = []
    for pat in FIRST_PERSON_PATTERNS:
        m = re.findall(pat, text)
        hits.extend(m)
    if hits:
        return False, f"FAIL Inv-5: first-person markers found: {hits[:5]}. Use practice-anchor verbs."
    return True, "PASS Inv-5: no first-person voice"


def _interior_body_paragraphs(text: str) -> list[str]:
    """Body paragraphs excluding the opener (first) and closer (last)."""
    paragraphs = split_paragraphs(text)
    body = [p for p in paragraphs if is_body_paragraph(p)]
    # The opener and closer are exempt from Inv-6 and Inv-7 (they can be single-sentence)
    if len(body) <= 2:
        return []
    return body[1:-1]


def check_inv_06_numeric_density(text: str) -> tuple[bool, str]:
    interior = _interior_body_paragraphs(text)
    if not interior:
        return True, "PASS Inv-6: post too short for interior-body check"
    failed = []
    for i, p in enumerate(interior, 2):  # numbered as paragraph index in body
        if not re.search(r"\d", p):
            failed.append(i)
    if failed:
        return False, f"FAIL Inv-6: interior body paragraphs without numbers: {failed}. Every interior paragraph needs ≥1 number."
    return True, f"PASS Inv-6: all {len(interior)} interior body paragraphs contain ≥1 number"


def check_inv_07_two_beat(text: str) -> tuple[bool, str]:
    """Heuristic: every INTERIOR body paragraph should have ≥2 sentences (Leader + Magician).
    Opener and closer paragraphs are exempt — they can be single-sentence by design."""
    interior = _interior_body_paragraphs(text)
    if not interior:
        return True, "PASS Inv-7: post too short for two-beat check"
    failed = []
    for i, p in enumerate(interior, 2):
        sentences = [s.strip() for s in re.split(r"[\.؟!]+", p) if s.strip() and len(s.strip()) > 6]
        if len(sentences) < 2:
            failed.append((i, len(sentences)))
    if failed:
        return False, f"FAIL Inv-7: interior paragraphs with <2 sentences: {failed}. Add Magician beat after Leader beat."
    return True, f"PASS Inv-7: all {len(interior)} interior paragraphs have ≥2 sentences"


def check_inv_08_dot_separator(text: str, platform: str = "linkedin") -> tuple[bool, str]:
    # Instagram captions are 60-180 chars; 3-7 separators are infeasible. Skip.
    if platform == "instagram":
        return True, "SKIP Inv-8: separator-density rule applies to LinkedIn only"
    positions = [m.start() for m in re.finditer(r"\s·\s", text)]
    count = len(positions)
    if count < 3:
        return False, f"FAIL Inv-8: {count} « · » occurrences (need 3-7). Add separators between clauses."
    if count > 7:
        return False, f"FAIL Inv-8: {count} « · » occurrences (cap is 7). Reduce."
    # spacing
    for a, b in zip(positions, positions[1:]):
        if b - a < 30:
            return False, f"FAIL Inv-8: « · » too clustered (positions {a} and {b}, gap {b - a} chars). Need ≥30 chars between."
    return True, f"PASS Inv-8: {count} « · » occurrences, well-distributed"


def check_inv_09_forbidden_phrases(text: str) -> tuple[bool, str]:
    hits = []
    for phrase in SHOAA_BANS + AW2_BANS:
        if phrase in text:
            hits.append(phrase)
    if hits:
        return False, f"FAIL Inv-9: forbidden phrases found ({len(hits)}): {hits[:3]}..."
    return True, "PASS Inv-9: no forbidden phrases"


def check_inv_10_word_misuse(text: str) -> tuple[bool, str]:
    hits = []
    for word, fix in MISUSE_FLAGS.items():
        if re.search(rf"\b{re.escape(word)}\b", text):
            hits.append(f"«{word}» → {fix}")
    if hits:
        return False, f"FAIL Inv-10: word-misuse: {hits[:5]}"
    return True, "PASS Inv-10: no word-misuse"


def check_inv_11_length(text: str, platform: str) -> tuple[bool, str]:
    chars = arabic_chars(text)
    band = LENGTH_BANDS.get(platform)
    if not band:
        return True, f"SKIP Inv-11: no length band for platform={platform}"
    lo, hi = band
    if chars < lo:
        return False, f"FAIL Inv-11: {chars} Arabic chars (need {lo}-{hi} for {platform})"
    if chars > hi:
        return False, f"FAIL Inv-11: {chars} Arabic chars (cap {hi} for {platform})"
    return True, f"PASS Inv-11: {chars} chars within {lo}-{hi} band for {platform}"


DESIGN_HANDOFF_MARKER = "almuthanna-designer"


def check_inv_12_decision_closer(text: str) -> tuple[bool, str]:
    # Bait check
    for bait in BAIT_CLOSERS:
        if bait in text.lower() if "agree" in bait or "thoughts" in bait else bait in text:
            return False, f"FAIL Inv-12: bait closer found: «{bait}». Use a decision-naming verb."
    # Find the meaningful closer: last paragraph that is not a design-handoff note
    paragraphs = split_paragraphs(text)
    if not paragraphs:
        return False, "FAIL Inv-12: empty post"
    closer = None
    for p in reversed(paragraphs):
        if DESIGN_HANDOFF_MARKER not in p:
            closer = p
            break
    if closer is None:
        return False, "FAIL Inv-12: only design-handoff note found, no decision-naming closer"
    found = [v for v in DECISION_VERBS if re.search(rf"\b{v}\b", closer)]
    if not found:
        return False, f"FAIL Inv-12: no decision-naming verb in closer. Try one of: {DECISION_VERBS[:6]}..."
    return True, f"PASS Inv-12: decision verb in closer: {found[0]}"


def check_inv_13_active_voice(text: str) -> tuple[bool, str]:
    hits = []
    for pat in PASSIVE_PATTERNS:
        m = re.findall(pat, text)
        hits.extend(m)
    if hits:
        return False, f"FAIL Inv-13: passive/dummy-verb patterns: {hits[:5]}. Use active voice with named actor."
    return True, "PASS Inv-13: active voice throughout"


def check_inv_14_comma_discipline(text: str) -> tuple[bool, str]:
    arabic_commas = text.count("،") + text.count(",")
    chars = arabic_chars(text)
    if chars == 0:
        return True, "SKIP Inv-14: no Arabic chars"
    rate = arabic_commas / chars * 100
    issues = []
    if rate > 1.0:
        issues.append(f"{arabic_commas} commas / {chars} chars = {rate:.2f}/100 (cap 1.0/100)")
    # Triple-comma rhythm: «X , Y , Z» where X/Y/Z are 1-3 short tokens
    triples = re.findall(r"\b\w+(?:\s+\w+)?\s*[،,]\s*\w+(?:\s+\w+)?\s*[،,]\s*\w+", text)
    if triples:
        issues.append(f"triple-comma rhythm: {triples[:2]}")
    if issues:
        return False, "FAIL Inv-14: " + " | ".join(issues)
    return True, f"PASS Inv-14: comma rate {rate:.2f}/100, no triple-comma rhythm"


def check_inv_15_negation_pattern(text: str, platform: str = "linkedin") -> tuple[bool, str]:
    # Negation pattern is required only on LinkedIn (per SKILL.md Inv-15 spec)
    if platform != "linkedin":
        return True, f"SKIP Inv-15: negation-pattern rule applies to LinkedIn only (platform={platform})"
    matches = NEGATION_AFFIRM_RE.findall(text)
    count = len(matches)
    if count < 1:
        return False, "FAIL Inv-15: no «ليس X . بل Y» negation-affirm pattern. Add ≥1 to LinkedIn posts."
    if count > 2:
        return False, f"FAIL Inv-15: {count} negation patterns (cap 2). Reduce."
    return True, f"PASS Inv-15: {count} negation-affirm pattern(s)"


def check_inv_16_actionability(text: str) -> tuple[bool, str]:
    """Heuristic: closer should contain an imperative verb (Inv-12 already checks decision-naming).
    Additionally, flag philosophical-only paragraphs."""
    body = [p for p in split_paragraphs(text) if is_body_paragraph(p)]
    philosophical_markers = ["يفهم", "يدرك", "يشعر", "ينبغي", "يجب علينا", "علينا ان"]
    flagged = []
    for i, p in enumerate(body, 1):
        # If paragraph contains ONLY philosophical markers and no concrete verb/number, flag
        has_phil = any(m in p for m in philosophical_markers)
        has_action = bool(re.search(r"\d", p)) or any(v in p for v in DECISION_VERBS)
        if has_phil and not has_action:
            flagged.append(i)
    if flagged:
        return False, f"FAIL Inv-16: philosophical-only paragraphs without action: {flagged}"
    return True, "PASS Inv-16: every paragraph passes actionability"


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def _split_carousel_sections(text: str) -> list[tuple[str, str]]:
    """Split a carousel output into (label, content) sections.
    Recognizes «السلايد N», «الكابشن المرافق», «التصميم» markers.
    Returns list of tuples; if no markers, returns [("post", text)]."""
    pattern = re.compile(r"^(السلايد\s*\d+|الكابشن\s*المرافق|كابشن\s*مرافق|التصميم[^\n]*)", re.MULTILINE)
    matches = list(pattern.finditer(text))
    if not matches:
        return [("post", text)]
    sections = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        label = m.group(1).strip()
        content = text[start:end].strip()
        # Strip the label line itself from content
        lines = content.split("\n", 1)
        body = lines[1].strip() if len(lines) > 1 else ""
        sections.append((label, body))
    return sections


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a SHOA'A social-media post.")
    parser.add_argument("path", type=Path, help="Path to the post text file")
    parser.add_argument("--platform", choices=["linkedin", "instagram", "carousel"], default="linkedin")
    args = parser.parse_args()

    if not args.path.exists():
        print(f"ERROR: file not found: {args.path}", file=sys.stderr)
        return 2

    text = args.path.read_text(encoding="utf-8")
    platform = args.platform
    print(f"Validating: {args.path} (platform={platform})")
    print("=" * 60)

    # Build the runtime list with platform-aware dispatching
    checks = [
        ("Inv-01 zero-tashkeel", lambda t: check_inv_01_no_tashkeel(t)),
        ("Inv-02 zero-emoji-hashtag", lambda t: check_inv_02_no_emoji_no_hashtag(t)),
        ("Inv-03 zero-em-dash", lambda t: check_inv_03_no_em_dash(t)),
        ("Inv-04 western-digits", lambda t: check_inv_04_western_digits(t)),
        ("Inv-05 no-first-person", lambda t: check_inv_05_no_first_person(t)),
        ("Inv-06 numeric-density", lambda t: check_inv_06_numeric_density(t)),
        ("Inv-07 two-beat-paragraph", lambda t: check_inv_07_two_beat(t)),
        ("Inv-08 dot-separator", lambda t: check_inv_08_dot_separator(t, platform)),
        ("Inv-09 forbidden-phrases", lambda t: check_inv_09_forbidden_phrases(t)),
        ("Inv-10 word-misuse", lambda t: check_inv_10_word_misuse(t)),
        ("Inv-11 length-band", lambda t: check_inv_11_length(t, platform)),
        ("Inv-12 decision-closer", lambda t: check_inv_12_decision_closer(t)),
        ("Inv-13 active-voice", lambda t: check_inv_13_active_voice(t)),
        ("Inv-14 comma-discipline", lambda t: check_inv_14_comma_discipline(t)),
        ("Inv-15 negation-pattern", lambda t: check_inv_15_negation_pattern(t, platform)),
        ("Inv-16 actionability", lambda t: check_inv_16_actionability(t)),
    ]

    # Carousel mode: validate per-slide for length, then run text-level checks on whole doc
    if platform == "carousel":
        sections = _split_carousel_sections(text)
        print(f"Detected {len(sections)} carousel section(s)")
        # Per-slide length check
        slide_sections = [(label, body) for label, body in sections if "السلايد" in label]
        print(f"Per-slide length check ({len(slide_sections)} slides):")
        slide_failures = 0
        for label, body in slide_sections:
            chars = arabic_chars(body)
            if 25 <= chars <= 80:
                print(f"  ✓ {label}: {chars} chars")
            else:
                print(f"  ✗ {label}: {chars} chars (need 25-80)")
                slide_failures += 1
        # For other checks, use the whole text (slide labels stripped where it matters)
        # Re-purpose the length check to skip (already done above)
        checks = [c for c in checks if not c[0].startswith("Inv-11")]
        checks.insert(10, ("Inv-11 length-band", lambda t: (slide_failures == 0,
            f"PASS Inv-11: all {len(slide_sections)} slides within 25-80 band"
            if slide_failures == 0
            else f"FAIL Inv-11: {slide_failures} slide(s) outside 25-80 band")))

    failures = 0
    for name, fn in checks:
        ok, msg = fn(text)
        marker = "✓" if ok else "✗"
        print(f"{marker} {name}: {msg}")
        if not ok:
            failures += 1

    print("=" * 60)
    if failures == 0:
        print(f"RESULT: all {len(checks)} invariants PASSED")
        return 0
    else:
        print(f"RESULT: {failures}/{len(checks)} invariants FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
