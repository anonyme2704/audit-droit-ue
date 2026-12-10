#!/usr/bin/env python3
"""
Audit Cross-check UE × France (0 €, 100 % déterministe — CELLAR × 69 codes français LEGI)
=========================================================================================
  1. Détecte TOUS les articles de codes français en vigueur (`VIGUEUR`) qui renvoient encore
     à une directive ou un règlement européen officiellement ABROGÉ (`in-force = false` dans CELLAR),
     hors contextes historiques, transitoires ou de conversion automatique (`95/46/CE` pré-2018).
  2. Mesure l'empreinte européenne explicite de chacun des 69 codes français (% d'articles citant
     explicitement un acte UE, top codes les plus « européanisés »).
  3. Mesure le volume d'articles/mots des codes français citant explicitement les grandes directives UE
     (Marchés publics 2014/24, RED II 2018/2001, Droits conso 2011/83, ePrivacy 2002/58, CSRD, NIS2…).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime
import json
from pathlib import Path
import re
import statistics
import sys
import time

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pipeline.codes import CODES
from scripts.fetch_eu_opendata import FLAGSHIP_EU_ACTS, OUT_DIR as EU_DIR

VIGUEUR_CACHE = PROJECT_ROOT / "db" / "legi_vigueur_cache.json"
OUT_SUMMARY = PROJECT_ROOT / "data" / "eu_fr_cross_summary.json"
OUT_JSON = PROJECT_ROOT / "db" / "eu_fr_cross.json"

_GENERIC_EU_ACT_RE = re.compile(
    r"(r[eè]glement|directive)\s*(?:\([^)]+\)\s*)?(?:n[°o]\s*)?(\d{2,4})/(\d{1,5})(?:/(?:ue|ce|cee|euratom))?",
    re.IGNORECASE,
)

_HIST_CTX_RE = re.compile(
    r"\b(?:abrog[eé][es]?|abrogeant|remplac[eé][es]?|modifi[eé][es]?|modifiant|supprim[eé][es]?|"
    r"ancien(?:ne)?|ant[eé]rieur(?:ement)?|avant\s+le|jusqu['’]au|transitoire|"
    r"dans\s+sa\s+r[eé]daction\s+(?:ant[eé]rieure|issue)|demeurent?\s+valables?|"
    r"ag[ée]es?\s+avant|en\s+vigueur\s+avant|au\s+titre\s+de\s+la\s+directive\s+abrog|"
    r"r[eé]put[eé][es]?\s+avoir\s+[eé]t[eé]|adopt[eé][es]?\s+en\s+application\s+de\s+l'ancien)\b",
    re.IGNORECASE,
)

_WORD_RE = re.compile(r"[a-zàâéèêëîïôùûüç0-9'-]+", re.IGNORECASE)


def _match_to_celex(kind_str: str, a_str: str, b_str: str) -> str | None:
    kind = "R" if kind_str.lower().startswith("r") else "L"
    a, b = int(a_str), int(b_str)
    if 1958 <= a <= 2026:
        yr, num = a, b
    elif 1958 <= b <= 2026:
        yr, num = b, a
    elif 58 <= a <= 99:
        yr, num = 1900 + a, b
    elif 58 <= b <= 99:
        yr, num = 1900 + b, a
    else:
        return None
    if not (1 <= num <= 9999):
        return None
    return f"3{yr}{kind}{num:04d}"


def run_eu_fr_cross() -> dict:
    t0 = time.time()
    meta = json.loads((EU_DIR / "celex_metadata_cache.json").read_text(encoding="utf-8"))
    arts = json.loads(VIGUEUR_CACHE.read_text(encoding="utf-8"))
    flagship_map = {c: (s, p, l) for c, s, p, l in FLAGSHIP_EU_ACTS}

    code_total_arts: Counter[str] = Counter()
    code_eu_arts: Counter[str] = Counter()
    code_dead_eu_arts: Counter[str] = Counter()
    dead_by_celex: Counter[str] = Counter()
    all_by_celex: Counter[str] = Counter()

    flagship_fr_footprint: dict[str, dict] = {
        c: {"celex": c, "short": s, "pillar": p, "label": l, "fr_articles": 0, "fr_words": 0, "codes": Counter()}
        for c, s, p, l in FLAGSHIP_EU_ACTS
    }

    dead_hits: list[dict] = []
    seen_dead: set[tuple[str, str]] = set()
    dead_ages: list[float] = []
    today_d = date(2026, 12, 10)

    for a in arts:
        slug = a.get("code_slug") or ""
        txt = a.get("text") or ""
        if not slug or len(txt) < 20:
            continue
        code_total_arts[slug] += 1
        low = txt.lower()
        if "directive" not in low and "glement" not in low:
            continue

        art_id = a.get("art_id") or ""
        art_num = a.get("num") or ""
        date_deb = (a.get("date_debut") or "")[:10]
        art_has_eu = False
        art_has_dead = False
        art_words = len(_WORD_RE.findall(txt))
        seen_flag_in_art: set[str] = set()

        for m in _GENERIC_EU_ACT_RE.finditer(txt):
            cx = _match_to_celex(m.group(1), m.group(2), m.group(3))
            if not cx:
                continue
            cm = meta.get(cx)
            if not cm or cm.get("in_force") is None:
                continue
            art_has_eu = True
            all_by_celex[cx] += 1

            if cx in flagship_fr_footprint and cx not in seen_flag_in_art:
                seen_flag_in_art.add(cx)
                fp = flagship_fr_footprint[cx]
                fp["fr_articles"] += 1
                fp["fr_words"] += art_words
                fp["codes"][slug] += 1

            if cm.get("in_force") is False:
                ctx = txt[max(0, m.start() - 80) : min(len(txt), m.end() + 100)]
                if _HIST_CTX_RE.search(ctx):
                    continue
                if (art_id, cx) in seen_dead:
                    continue
                seen_dead.add((art_id, cx))
                art_has_dead = True
                dead_by_celex[cx] += 1

                endd = cm.get("end_date") or ""
                age_y = None
                if len(endd) == 10 and endd[:4].isdigit() and not endd.startswith("9999"):
                    try:
                        dt_e = date.fromisoformat(endd)
                        if dt_e <= today_d:
                            age_y = round((today_d - dt_e).days / 365.25, 2)
                            dead_ages.append(age_y)
                    except ValueError:
                        pass

                dead_hits.append({
                    "code_slug": slug,
                    "code_label": CODES.get(slug, {}).get("titre", slug),
                    "art_id": art_id,
                    "art_num": art_num,
                    "art_date_debut": date_deb,
                    "cited_raw": m.group(0),
                    "tgt_celex": cx,
                    "tgt_end_date": endd,
                    "age_years": age_y,
                    "tgt_title": cm.get("title_fr", "")[:140],
                    "snippet": ctx.strip(),
                })

        if art_has_eu:
            code_eu_arts[slug] += 1
        if art_has_dead:
            code_dead_eu_arts[slug] += 1

    # Classement par empreinte UE dans les 69 codes français
    footprint_by_code = []
    for sl, tot in code_total_arts.items():
        eu_n = code_eu_arts[sl]
        dead_n = code_dead_eu_arts[sl]
        if eu_n == 0:
            continue
        footprint_by_code.append({
            "code_slug": sl,
            "code_label": CODES.get(sl, {}).get("titre", sl),
            "total_articles": tot,
            "eu_citing_articles": eu_n,
            "eu_footprint_pct": round(eu_n * 100.0 / tot, 2),
            "dead_eu_articles": dead_n,
        })
    footprint_by_code.sort(key=lambda x: x["eu_citing_articles"], reverse=True)

    # Empreinte en France des 28 textes phares UE
    flagship_rows = []
    for cx, fp in flagship_fr_footprint.items():
        if fp["fr_articles"] > 0:
            flagship_rows.append({
                "celex": cx,
                "short": fp["short"],
                "pillar": fp["pillar"],
                "label": fp["label"],
                "fr_articles_citing": fp["fr_articles"],
                "fr_words_in_citing_articles": fp["fr_words"],
                "top_fr_codes": fp["codes"].most_common(4),
            })
    flagship_rows.sort(key=lambda x: x["fr_articles_citing"], reverse=True)

    top_dead_celex = [
        {
            "celex": cx,
            "fr_hits": cnt,
            "end_date": meta.get(cx, {}).get("end_date", ""),
            "title_fr": meta.get(cx, {}).get("title_fr", "")[:140],
        }
        for cx, cnt in dead_by_celex.most_common(20)
    ]

    # Trier les hits : articles récents ou codes économiques phares en premier
    dead_hits.sort(key=lambda x: (-(x["age_years"] or 0), x["code_slug"], x["art_num"]))

    summary = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_s": round(time.time() - t0, 2),
        "fr_articles_scanned": sum(code_total_arts.values()),
        "fr_articles_citing_eu": sum(code_eu_arts.values()),
        "fr_eu_footprint_pct": round(sum(code_eu_arts.values()) * 100.0 / max(1, sum(code_total_arts.values())), 2),
        "distinct_eu_acts_cited_in_fr": len(all_by_celex),
        "distinct_abrogated_eu_acts_cited_in_fr": len(dead_by_celex),
        "total_fr_to_abrogated_eu_refs": len(dead_hits),
        "fr_articles_citing_abrogated_eu": sum(code_dead_eu_arts.values()),
        "dead_eu_mean_age_years": round(statistics.mean(dead_ages), 2) if dead_ages else None,
        "dead_eu_median_age_years": round(statistics.median(dead_ages), 2) if dead_ages else None,
        "top_fr_codes_by_eu_footprint": footprint_by_code[:20],
        "top_fr_codes_by_eu_pct": sorted([x for x in footprint_by_code if x["total_articles"] >= 100], key=lambda x: x["eu_footprint_pct"], reverse=True)[:15],
        "top_abrogated_eu_acts_in_fr_codes": top_dead_celex,
        "flagship_eu_footprint_in_fr_codes": flagship_rows,
    }

    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(
        json.dumps({"summary": summary, "dead_hits": dead_hits, "footprint_by_code": footprint_by_code}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("\n================ CROSS-CHECK UE x FRANCE (69 CODES FR x CELLAR, 0 €) ================")
    print(f"  Articles FR VIGUEUR citant explicitement un acte UE : {summary['fr_articles_citing_eu']:,} / {summary['fr_articles_scanned']:,} ({summary['fr_eu_footprint_pct']} %)")
    print(f"  Actes UE distincts cités (dont ABROGÉS)             : {summary['distinct_eu_acts_cited_in_fr']:,} (dont {summary['distinct_abrogated_eu_acts_cited_in_fr']:,} ABROGÉS)")
    print(f"  Renvois actifs Codes FR -> Actes UE ABROGÉS         : {summary['total_fr_to_abrogated_eu_refs']:,} sur {summary['fr_articles_citing_abrogated_eu']:,} articles FR")
    print(f"  Âge moyen des actes UE abrogés cités en France      : {summary['dead_eu_mean_age_years']} ans (médiane {summary['dead_eu_median_age_years']} ans)")
    print(f"  Temps : {summary['elapsed_s']}s -> {OUT_SUMMARY}")
    return summary


if __name__ == "__main__":
    run_eu_fr_cross()
