#!/usr/bin/env python3
"""
Audit multilingue FR vs EN des 28 grands textes UE (0 €, 100 % déterministe — CELLAR XHTML)
===========================================================================================
Aligne article par article les versions officielles française (FR) et anglaise (EN) publiées
au Journal officiel de l'Union européenne (CELLAR) pour détecter avec une précision maximale :
  1. Divergences de seuils monétaires (`EUR`) et pourcentages (`%`).
  2. Divergences de délais chiffrés (`jours/days`, `mois/months`, `ans/years`, `heures/hours`, `semaines/weeks`)
     en gérant nombres composés (`dix-huit`, `vingt-quatre`), formes composées anglaises (`six-month`,
     `two further months`, `eight-year`), et équivalences (`14 days == 2 weeks`, `12 months == 1 year`).
  3. Divergences de numéros d'articles cités (`Article X` dans FR absent de EN, ou inversement)
     en normalisant les suffixes latins FR (`bis/ter/quater...` <-> `a/b/c/d...` EN).
  4. Ratio d'expansion linguistique (mots FR / mots EN par texte UE).
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import sys
import time

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.audit_eu_law import parse_eu_xhtml_articles
from scripts.fetch_eu_opendata import FLAGSHIP_EU_ACTS, OUT_DIR as FR_DIR
from scripts.fetch_eu_v3_extras import EN_DIR

OUT_SUMMARY = PROJECT_ROOT / "data" / "eu_fr_en_diff_summary.json"
OUT_JSON = PROJECT_ROOT / "db" / "eu_fr_en_diff.json"

_WORD_RE = re.compile(r"[a-zA-ZÀ-ÿ0-9'-]+")

_FR_WORDS_NUM = {
    "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6,
    "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12,
    "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "dix-sept": 17,
    "dix-huit": 18, "dix-neuf": 19, "vingt": 20, "vingt-quatre": 24, "trente": 30,
    "trente-cinq": 35, "quarante": 40, "quarante-cinq": 45, "quarante-huit": 48,
    "cinquante": 50, "soixante": 60, "quatre-vingt-dix": 90, "cent": 100,
}
_EN_WORDS_NUM = {
    "one": 1, "a": 1, "an": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "twenty-four": 24, "thirty": 30,
    "forty": 40, "forty-five": 45, "fifty": 50, "sixty": 60, "ninety": 90, "hundred": 100,
}

# Pourcentages (SANS \b après % !)
_FR_PCT_RE = re.compile(r"\b(\d+(?:[.,]\d+)?)\s*(?:%|pour\s+cent\b)", re.I)
_EN_PCT_RE = re.compile(r"\b(\d+(?:[.,]\d+)?)\s*(?:%|per\s+cent\b|percent\b)", re.I)

# Montants EUR (ne jamais avaler un point final de phrase suivi du numéro d'alinéa suivant !)
_NUM_GRP = r"\d{1,3}(?:[\s\u00a0]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
_NUM_GRP_EN = r"\d{1,3}(?:[,\s\u00a0]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
_FR_EUR_RE = re.compile(rf"\b({_NUM_GRP})\s*(millions?|milliards?)?\s*(?:d['’])?\s*eur(?:os?)?\b", re.I)
_EN_EUR_RE = re.compile(
    rf"\b(?:eur\s*({_NUM_GRP_EN})\s*(million|billion)?|({_NUM_GRP_EN})\s*(million|billion)?\s*eur(?:os?)?)\b",
    re.I,
)

_FR_NUM_PAT = "|".join(sorted(_FR_WORDS_NUM.keys(), key=len, reverse=True))
_EN_NUM_PAT = "|".join(sorted((k for k in _EN_WORDS_NUM if k not in ("a", "an")), key=len, reverse=True))

_FR_DUR_RE = re.compile(
    rf"(?<![-\w])(\d+|{_FR_NUM_PAT})[\s-]+(?:(?:autres?|suppl[eé]mentaires?|nouveaux?|nouvelles?|derniers?|derni[eè]res?|prochains?|prochaines?)\s+)?"
    r"(heures?|jours?(?:\s+ouvrables|\s+calendaires)?|semaines?|mois|ans?|ann[eé]es?)\b",
    re.I,
)
_EN_DUR_RE = re.compile(
    rf"(?<![-\w])(\d+|{_EN_NUM_PAT})[\s-]+(?:(?:further|additional|more|consecutive|preceding|previous|following|subsequent|working|calendar|full|calendar-year)\s+){{0,2}}"
    r"(hours?|days?|weeks?|months?|years?)\b",
    re.I,
)

# Correspondance suffixes latins FR -> lettres EN
_LATIN_TO_EN = {
    "bis": "a", "ter": "b", "quater": "c", "quinquies": "d",
    "sexies": "e", "septies": "f", "octies": "g", "nonies": "h", "decies": "i",
}
_FR_ART_SINGLE_RE = re.compile(
    r"\barticle\s+(premier|\d+)(?:\s+(bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?\b",
    re.I,
)
_EN_ART_SINGLE_RE = re.compile(r"\barticle\s+(\d+)([a-i])?\b", re.I)


def _norm_num_val(raw: str, lang: str) -> float | None:
    s = raw.strip().lower().replace("\u00a0", "").replace(" ", "")
    tbl = _FR_WORDS_NUM if lang == "fr" else _EN_WORDS_NUM
    if s in tbl:
        return float(tbl[s])
    # Style JOUE : même en anglais, le JOUE utilise souvent la virgule décimale (0,05 % / 1,4 % / 0,002 %) !
    if re.match(r"^\d{1,3}(\.\d{3})+$", s):
        s = s.replace(".", "")
    elif re.match(r"^[1-9]\d{0,2}(,\d{3})+(\.\d+)?$", s):
        s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _extract_pcts(txt: str, lang: str) -> set[float]:
    pat = _FR_PCT_RE if lang == "fr" else _EN_PCT_RE
    out = set()
    for m in pat.finditer(txt):
        v = _norm_num_val(m.group(1), lang)
        if v is not None:
            out.add(round(v, 4))
    # Gérer aussi "entre 10 et 30 %" / "between 10 and 30 %"
    rng_pat = r"\bentre\s+(\d+(?:[.,]\d+)?)\s+et\s+(\d+(?:[.,]\d+)?)\s*%" if lang == "fr" else r"\bbetween\s+(\d+(?:[.,]\d+)?)\s+and\s+(\d+(?:[.,]\d+)?)\s*%"
    for m in re.finditer(rng_pat, txt, re.I):
        v1 = _norm_num_val(m.group(1), lang)
        if v1 is not None:
            out.add(round(v1, 4))
    return out


def _extract_eurs(txt: str, lang: str) -> set[float]:
    out = set()
    if lang == "fr":
        for m in _FR_EUR_RE.finditer(txt):
            v = _norm_num_val(m.group(1), "fr")
            if v is None:
                continue
            sc = (m.group(2) or "").lower()
            if "milliard" in sc:
                v *= 1e9
            elif "million" in sc:
                v *= 1e6
            if v >= 10:
                out.add(round(v, 2))
    else:
        for m in _EN_EUR_RE.finditer(txt):
            num_s = m.group(1) or m.group(3)
            sc = (m.group(2) or m.group(4) or "").lower()
            v = _norm_num_val(num_s, "en")
            if v is None:
                continue
            if "billion" in sc:
                v *= 1e9
            elif "million" in sc:
                v *= 1e6
            if v >= 10:
                out.add(round(v, 2))
    return out


def _norm_unit(u: str) -> str:
    ul = u.lower()
    if "heur" in ul or "hour" in ul:
        return "hours"
    if "jour" in ul or "day" in ul:
        return "days"
    if "semain" in ul or "week" in ul:
        return "weeks"
    if "mois" in ul or "month" in ul:
        return "months"
    return "years"


def _extract_durations(txt: str, lang: str) -> set[tuple[int, str]]:
    pat = _FR_DUR_RE if lang == "fr" else _EN_DUR_RE
    out = set()
    for m in pat.finditer(txt):
        v = _norm_num_val(m.group(1), lang)
        if v is None or v <= 0 or v > 500:
            continue
        out.add((int(v), _norm_unit(m.group(2))))
    if lang == "en":
        # EN écrit "under the age of 18" / "under the age of 12" sans le mot "years"
        for m in re.finditer(r"\bage\s+of\s+(\d+)\b", txt, re.I):
            out.add((int(m.group(1)), "years"))
    return out


def _extract_single_art_refs(txt: str, lang: str) -> set[str]:
    out = set()
    if lang == "fr":
        for m in _FR_ART_SINGLE_RE.finditer(txt):
            n = "1" if m.group(1).lower() == "premier" else m.group(1)
            suf = _LATIN_TO_EN.get((m.group(2) or "").lower(), "")
            out.add(f"{n}{suf}")
    else:
        for m in _EN_ART_SINGLE_RE.finditer(txt):
            n = m.group(1)
            suf = (m.group(2) or "").lower()
            out.add(f"{n}{suf}")
    return out


def run_fr_en_diff() -> dict:
    t0 = time.time()
    acts_compared = 0
    articles_aligned = 0
    per_act = []
    divergences: list[dict] = []

    for celex, short, pillar, label in FLAGSHIP_EU_ACTS:
        p_fr = FR_DIR / f"{celex}_{short}.xhtml"
        p_en = EN_DIR / f"{celex}_{short}_EN.xhtml"
        if not (p_fr.exists() and p_en.exists()):
            continue
        arts_fr = {a["num"]: a for a in parse_eu_xhtml_articles(p_fr)}
        arts_en = {a["num"]: a for a in parse_eu_xhtml_articles(p_en)}
        common = sorted(
            set(arts_fr.keys()) & set(arts_en.keys()),
            key=lambda x: (int(re.match(r"\d+", x).group(0)) if re.match(r"\d+", x) else 9999, x),
        )
        if not common:
            continue

        acts_compared += 1
        words_fr = sum(len(_WORD_RE.findall(arts_fr[k]["text"])) for k in common)
        words_en = sum(len(_WORD_RE.findall(arts_en[k]["text"])) for k in common)
        act_divs = 0

        for num in common:
            articles_aligned += 1
            t_fr = arts_fr[num]["text"]
            t_en = arts_en[num]["text"]

            # 1. Pourcentages (%)
            p1, p2 = _extract_pcts(t_fr, "fr"), _extract_pcts(t_en, "en")
            if p1 != p2:
                act_divs += 1
                divergences.append({
                    "kind": "PCT_MISMATCH",
                    "act": short,
                    "celex": celex,
                    "art": num,
                    "fr_only": sorted(p1 - p2),
                    "en_only": sorted(p2 - p1),
                    "snippet_fr": t_fr[:240],
                    "snippet_en": t_en[:240],
                })

            # 2. Montants EUR
            e1, e2 = _extract_eurs(t_fr, "fr"), _extract_eurs(t_en, "en")
            if e1 != e2:
                act_divs += 1
                divergences.append({
                    "kind": "EUR_MISMATCH",
                    "act": short,
                    "celex": celex,
                    "art": num,
                    "fr_only": sorted(e1 - e2),
                    "en_only": sorted(e2 - e1),
                    "snippet_fr": t_fr[:240],
                    "snippet_en": t_en[:240],
                })

            # 3. Délais (avec normalisation d'unités : 14d=2w, 24h=1d, 12m=1y)
            d1, d2 = _extract_durations(t_fr, "fr"), _extract_durations(t_en, "en")
            def _to_hours(pair: tuple[int, str]) -> int:
                v, u = pair
                return v * {"hours": 1, "days": 24, "weeks": 168, "months": 720, "years": 8640}[u]
            h1, h2 = {_to_hours(x) for x in d1}, {_to_hours(x) for x in d2}
            if h1 != h2:
                # Ignorer le seul cas "1 year/month" vs "annual/monthly" ("chaque année" / "every year")
                diff_fr = [x for x in sorted(d1) if _to_hours(x) not in h2 and x not in ((1, "years"), (1, "months"), (1, "days"))]
                diff_en = [x for x in sorted(d2) if _to_hours(x) not in h1 and x not in ((1, "years"), (1, "months"), (1, "days"))]
                if diff_fr or diff_en:
                    act_divs += 1
                    divergences.append({
                        "kind": "DURATION_MISMATCH",
                        "act": short,
                        "celex": celex,
                        "art": num,
                        "fr_only": [f"{v} {u}" for v, u in diff_fr],
                        "en_only": [f"{v} {u}" for v, u in diff_en],
                        "snippet_fr": t_fr[:240],
                        "snippet_en": t_en[:240],
                    })

            # 4. Numéros d'articles cités (uniquement articles non-modificateurs, hors listes plurielles)
            if not re.search(r"est\s+modifi[eé][e]?\s+comme\s+suit|is\s+amended\s+as\s+follows", t_fr[:300] + " " + t_en[:300], re.I):
                a1, a2 = _extract_single_art_refs(t_fr, "fr"), _extract_single_art_refs(t_en, "en")
                # Vérifier que le numéro manquant n'apparaît pas du tout dans une liste d'articles (ex. "Articles 22, 31, 32...")
                only_fr_a = [n for n in sorted(a1 - a2) if not re.search(rf"\b{re.escape(n)}\b", t_en, re.I)]
                only_en_a = [n for n in sorted(a2 - a1) if not re.search(rf"\b{re.escape(n)}\b", t_fr, re.I)]
                if only_fr_a or only_en_a:
                    act_divs += 1
                    divergences.append({
                        "kind": "ARTICLE_REF_MISMATCH",
                        "act": short,
                        "celex": celex,
                        "art": num,
                        "fr_only": only_fr_a,
                        "en_only": only_en_a,
                        "snippet_fr": t_fr[:240],
                        "snippet_en": t_en[:240],
                    })

        per_act.append({
            "celex": celex,
            "short": short,
            "pillar": pillar,
            "articles_aligned": len(common),
            "words_fr": words_fr,
            "words_en": words_en,
            "fr_en_expansion_ratio": round(words_fr / max(1, words_en), 3),
            "divergences_count": act_divs,
        })

    by_kind = Counter(d["kind"] for d in divergences)
    summary = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_s": round(time.time() - t0, 2),
        "acts_compared": acts_compared,
        "articles_aligned": articles_aligned,
        "total_words_fr": sum(r["words_fr"] for r in per_act),
        "total_words_en": sum(r["words_en"] for r in per_act),
        "global_fr_en_ratio": round(sum(r["words_fr"] for r in per_act) / max(1, sum(r["words_en"] for r in per_act)), 3),
        "divergences_total": len(divergences),
        "by_kind": dict(by_kind),
        "per_act": per_act,
    }

    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({"summary": summary, "divergences": divergences}, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n================ AUDIT MULTILINGUE FR vs EN V2 (28 TEXTES UE, 0 €) ================")
    print(f"  Textes / Articles alignés FR <-> EN : {acts_compared} / {articles_aligned:,}")
    print(f"  Mots FR / EN (ratio inflation FR)   : {summary['total_words_fr']:,} / {summary['total_words_en']:,} (×{summary['global_fr_en_ratio']})")
    print(f"  Divergences restantes               : {len(divergences)} {dict(by_kind)}")
    for d in divergences:
        print(f"    [{d['kind']}] {d['act']} Art.{d['art']} | FR_only={d['fr_only']} | EN_only={d['en_only']}")
    print(f"  Temps : {summary['elapsed_s']}s -> {OUT_SUMMARY}")
    return summary


if __name__ == "__main__":
    run_fr_en_diff()
