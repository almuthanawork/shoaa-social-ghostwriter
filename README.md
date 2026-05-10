# shoaa-social-ghostwriter

> **كاتب شعاع للمحتوى** — Arabic-only ghostwriter and editor skill for **SHOA'A (شعاع)** brand accounts on LinkedIn and Instagram. Built as a [Claude Code skill](https://docs.claude.com/en/docs/claude-code/skills).

## What it does

Transforms input into a SHOA'A-voice social post (Leader-dominant 80/20 with Magician reveal beats). Four modes:

| Mode | When | What you get |
|---|---|---|
| **rewrite** | Writer hands you their Arabic draft | Their voice fingerprint preserved at ≥70%; register and rhythm shift to SHOA'A |
| **generate** | You give a topic, peg, or angle | A post drafted from scratch in SHOA'A voice |
| **carousel** | You ask for 5-7 slide carousel | Slide-by-slide caption text + companion post (no design — that's `almuthanna-designer`) |
| **adapt** | You have one platform's post, need the other | Cross-platform conversion that flips disclosure timing, not just length |

Caption text only. Design is delegated to `almuthanna-designer`.

## Hard constraints (the 16 invariants)

The validator at `scripts/validate_post.py` enforces:

1. **Zero tashkeel** including shadda — bare Arabic letters only
2. Zero emojis, zero hashtags
3. Zero em-dashes (—, –)
4. Western digits only (0-9)
5. No first-person voice — practice-anchor verbs only
6. Every body paragraph ≥1 numeric token
7. Two-beat paragraph: Leader sentence + Magician (inversion/reveal) sentence
8. 3-7 dot-separator « · » per LinkedIn post, spaced ≥30 chars apart
9. Forbidden phrases catalog (SHOA'A bans + arabic-writer-2 anti-AI catalog)
10. Word-misuse auto-fix (اعتبر→عد, ساهم→اسهم, etc.)
11. Length bands: LinkedIn 800-1200, Instagram 60-180
12. Decision-naming closer (احم/ارفض/اختبر/...), never "agree?"
13. Active voice only (no تم / يتم / قام بـ / جرى)
14. Comma discipline: ≤1 per 100 chars; no triple-comma rhythm
15. Negation pattern «ليس X . بل Y» on LinkedIn
16. Actionability: every claim testable in 24 hours

## Install

### As a Claude Code skill (recommended)

```bash
git clone https://github.com/almuthanawork/shoaa-social-ghostwriter.git \
  ~/.claude/skills/shoaa-social-ghostwriter
```

Restart Claude Code. The skill auto-triggers on phrases like:
- «اكتب لي بوست شعاع»
- «بوست لينكدإن شعاع»
- «بوست انستغرام شعاع»
- «اعد صياغة بهوية شعاع»
- `shoaa post`, `rewrite for shoaa voice`

### Validator (standalone)

```bash
python3 scripts/validate_post.py path/to/your/post.txt --platform linkedin
# or --platform instagram
# or --platform carousel
```

Returns pass/fail per invariant with line numbers.

## Architecture

```
shoaa-social-ghostwriter/
├── SKILL.md                           # main skill (instruction sheet, <200 lines)
├── references/
│   ├── 01-shoaa-voice-and-archetype.md  # Leader 80 / Magician 20, two-beat paragraph
│   ├── 02-shoaa-lexicon.md              # signature lexicon (sections A-I)
│   ├── 03-platform-rules.md             # LinkedIn vs Instagram, see-more cliff
│   ├── 04-anti-ai-and-grammar.md        # AI fingerprints + grammar
│   └── 05-post-types.md                 # Decision Autopsy + post-type templates
├── scripts/
│   └── validate_post.py                 # 16-invariant validator
└── evals/
    └── evals.json                       # 3 test cases
```

The architecture mirrors the lesson from `arabic-writer-2/DIAGNOSIS.md`: short SKILL.md, deep references, no mixing of meaning-reference with style-reference.

## What this skill does NOT do

- Does NOT design images, carousels, or visual assets — use `almuthanna-designer`
- Does NOT do live web research — use `daily-insight-memo` or `sector-report`
- Does NOT fabricate numbers — if the writer brings none and ledgers have nothing relevant, output stays qualitative
- Does NOT add tashkeel even if asked — this is a hard rule

## Voice quality (subjective)

Test results across 3 evals:
- **Eval 1** (LinkedIn rewrite): 14/16 invariants pass; voice quality 4/5
- **Eval 2** (Instagram aphorism): **16/16 pass**; voice quality 4/5
- **Eval 3** (Carousel decision-autopsy): 13/16 pass; voice quality 4.5/5

All blocker constraints pass on first generation across all three modes.

## License

MIT — use it, fork it, adapt it.

## Built by

SHOA'A Studio — Strategy Studio for practitioners.

Author: محنك أبوديه  
Email: shoaa.co.ai@gmail.com
