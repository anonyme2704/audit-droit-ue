#!/usr/bin/env python3
"""
V4.1 — Audit déterministe des corrigenda CELLAR (textes consolidés) + classification Classe A / B / C
(inspirée de la méthodologie `ValentinStrach/eu-law-lean`) sur :
  1. Les 10 défauts JOUE détectés (5 erreurs trilingues FR/EN/DE + 2 coquilles FR/EN + 3 'de de' FR)
     -> vérifie automatiquement s'ils sont TOUJOURS PRÉSENTS dans la dernière version consolidée
        et dans les rectificatifs (corrigenda) CELLAR, ou déjà corrigés !
  2. Les 27 renvois UE -> actes UE abrogés (28 textes phares)
     -> sépare Classe A (vrai lien mort sans redirection), Classe B (transitoire/historique),
        Classe C (acte abrogeant citant son prédécesseur OU redirigé par clause de correspondance).
  3. Les 435 renvois Codes FR -> actes UE abrogés (69 codes français)
     -> sépare Classe A (sans clause de correspondance UE / orphelin), Classe B (mention historique),
        Classe C-redirigé (redirigé en droit UE par clause de correspondance mais obsolète sur Légifrance).
"""
from __future__ import annotations

from collections import Counter
import html
import json
from pathlib import Path
import re
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

EU_DIR = PROJECT_ROOT / "extracted" / "opendata" / "eu_cellar"
CONS_DIR = PROJECT_ROOT / "extracted" / "opendata" / "eu_cellar_cons"
OUT_SUMMARY = PROJECT_ROOT / "data" / "eu_v41_corrigenda_abc_summary.json"
OUT_DB = PROJECT_ROOT / "db" / "eu_v41_corrigenda_abc.json"

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")

_CORRESP_CLAUSE_RE = re.compile(
    r"les\s+r[eé]f[eé]rences\s+(?:faites\s+)?(?:au|aux|[àa]\s+la|[àa]\s+l['’])[^.]{0,120}?"
    r"s['’]entendent\s+comme\s+faites\s+(?:au\s+pr[eé]sent|aux\s+pr[eé]sents|[àa]\s+la\s+pr[eé]sente)|"
    r"tableau\s+de\s+correspondance\s+figurant\s+[àa]\s+l['’]annexe",
    re.IGNORECASE,
)

# Clauses de correspondance connues sur actes abrogeants fréquents dont la clause a une formulation spécifique
# (et vérifiées textuellement) :
_NO_GENERAL_CORRESP_OVERRIDE = {
    # Art. 154(3) de 2021/2115 (PAC) ne couvre QUE les renvois internes à 2021/2115, pas les renvois externes à 1307/2013 !
    "32021R2115",
}

_HIST_SNIPPET_RE = re.compile(
    r"\b(?:ant[eé]rieur(?:e|es|ement)?|avant\s+le\s+\d|jusqu['’]au\s+\d|"
    r"p[eé]riode\s+transitoire|dispositions\s+transitoires|adopt[eé][es]?\s+(?:en\s+vertu|sur\s+la\s+base)|"
    r"conform[eé]ment\s+[àa]\s+la\s+version|pr[eé]c[eé]demment|initialement|abrog[eé][es]?)\b",
    re.IGNORECASE,
)


def _clean_text(p: Path) -> str:
    raw = p.read_text(encoding="utf-8", errors="replace")
    return _WS_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", raw))).strip()


def check_corrigenda_for_bugs(cons_info: dict[str, dict]) -> list[dict]:
    """Vérifie chaque bug JOUE contre la dernière version consolidée et tous les corrigenda CELLAR."""
    specs = [
        {
            "id": "TRI_32014L0024_ART60_FR",
            "category": "TRILINGUAL_ARTICLE_REF",
            "celex": "32014L0024",
            "act": "Directive 2014/24/UE (Marchés publics)",
            "art": "Article 60, § 3",
            "lang": "FR",
            "desc": "Renvoi erroné « article 55, paragraphes 1 et 2 » (FR) au lieu de « Article 57 / Artikel 57 » (EN & DE)",
            "bug_regex": r"article\s+55,\s+paragraphes\s+1\s+et\s+2",
            "fix_regex": r"ne\s+couvrent\s+pas\s+tous\s+les\s+cas\s+vis[eé]s\s+[àa]\s+l['’]article\s+57,\s+paragraphes\s+1\s+et\s+2",
            "art_hint": r"article\s+60|60,\s*paragraphe\s*3|55,\s*paragraphes\s*1\s*et\s*2",
        },
        {
            "id": "TRI_32024R1348_ART9_DE",
            "category": "TRILINGUAL_ARTICLE_REF",
            "celex": "32024R1348",
            "act": "Règlement (UE) 2024/1348 (Pacte Asile APR)",
            "art": "Article 9, § 1",
            "lang": "DE",
            "desc": "Double erreur DE : « [Artikel 9 Absätze 1 und 2 » (faux numéro + crochet `[` oublié) au lieu de « Article 17 » (FR & EN)",
            "bug_regex": r"\[Artikel\s+9\s+Abs[aä]tze\s+1\s+und\s+2|Artikel\s+9\s+Abs[aä]tze\s+1\s+und\s+2\s+der\s+Verordnung\s+\(EU\)\s+2024/1351",
            "fix_regex": r"gem[aä]ß\s+Artikel\s+17\s+Abs[aä]tze\s+1\s+und\s+2\s+der\s+Verordnung\s+\(EU\)\s+2024/1351",
            "art_hint": r"Artikel\s+9",
        },
        {
            "id": "TRI_32024R1348_ART23_DE",
            "category": "TRILINGUAL_ARTICLE_REF",
            "celex": "32024R1348",
            "act": "Règlement (UE) 2024/1348 (Pacte Asile APR)",
            "art": "Article 23, § 7",
            "lang": "DE",
            "desc": "Renvoi erroné « Artikel 35 » (DE) au lieu de « article 33 / Article 33 » (FR & EN)",
            "bug_regex": r"Antrag\s+gem[aä]ß\s+Artikel\s+35\s+im\s+Namen\s+des\s+Minderj[aä]hrigen",
            "fix_regex": r"Antrag\s+gem[aä]ß\s+Artikel\s+33\s+im\s+Namen\s+des\s+Minderj[aä]hrigen",
            "art_hint": r"Artikel\s+23",
        },
        {
            "id": "TRI_32016R0679_ART28_DE",
            "category": "TRILINGUAL_ARTICLE_REF",
            "celex": "32016R0679",
            "act": "Règlement (UE) 2016/679 (RGPD)",
            "art": "Article 28, § 7",
            "lang": "DE",
            "desc": "Renvoi erroné « Artikel 87 Absatz 2 » (DE) au lieu de « article 93, paragraphe 2 / Article 93(2) » (FR & EN)",
            "bug_regex": r"Pr[uü]fverfahren\s+gem[aä]ß\s+Artikel\s+87\s+Absatz\s+2",
            "fix_regex": r"Pr[uü]fverfahren\s+gem[aä]ß\s+Artikel\s+93\s+Absatz\s+2",
            "art_hint": r"Artikel\s+28",
        },
        {
            "id": "TRI_32016R0679_ART33_DE",
            "category": "TRILINGUAL_ARTICLE_REF",
            "celex": "32016R0679",
            "act": "Règlement (UE) 2016/679 (RGPD)",
            "art": "Article 33, § 1",
            "lang": "DE",
            "desc": "Renvoi erroné « gemäß Artikel 51 zuständigen Aufsichtsbehörde » (DE) au lieu de « article 55 / Article 55 » (FR & EN)",
            "bug_regex": r"der\s+gem[aä]ß\s+Artikel\s+51\s+zust[aä]ndigen\s+Aufsichtsbeh[oö]rde",
            "fix_regex": r"der\s+gem[aä]ß\s+Artikel\s+55\s+zust[aä]ndigen\s+Aufsichtsbeh[oö]rde",
            "art_hint": r"Artikel\s+33",
        },
        {
            "id": "TYPO_32024R1348_ART28_FR",
            "category": "TYPO_JOUE",
            "celex": "32024R1348",
            "act": "Règlement (UE) 2024/1348 (Pacte Asile APR)",
            "art": "Article 28, § 1",
            "lang": "FR",
            "desc": "Faute grammaticale FR : « peuvent communique une heure »",
            "bug_regex": r"peuvent\s+communique\s+une\s+heure",
            "fix_regex": r"peuvent\s+communiquer\s+une\s+heure",
            "art_hint": r"article\s+28",
        },
        {
            "id": "TYPO_32025R0040_ART58_EN",
            "category": "TYPO_JOUE",
            "celex": "32025R0040",
            "act": "Règlement (UE) 2025/40 (Emballages PPWR)",
            "art": "Article 58, § 8 & § 9",
            "lang": "EN",
            "desc": "Coquille typographique EN : « 3months » (deux occurrences)",
            "bug_regex": r"\b3months\b",
            "fix_regex": r"within\s+3\s+months\s+of\s+receipt",
            "art_hint": r"Article\s+58",
        },
        {
            "id": "TYPO_32023R2854_ART1_FR",
            "category": "TYPO_JOUE",
            "celex": "32023R2854",
            "act": "Règlement (UE) 2023/2854 (Data Act)",
            "art": "Article 1, § 1, d)",
            "lang": "FR",
            "desc": "Doublon lexical FR : « changement de de service »",
            "bug_regex": r"changement\s+de\s+de\s+service",
            "fix_regex": r"changement\s+de\s+service\s+de\s+traitement",
            "art_hint": r"article\s+1|changement\s+de",
        },
        {
            "id": "TYPO_32023R1114_ART55_FR",
            "category": "TYPO_JOUE",
            "celex": "32023R1114",
            "act": "Règlement (UE) 2023/1114 (MiCA)",
            "art": "Article 55, al. 3",
            "lang": "FR",
            "desc": "Doublon lexical FR : « ou de de la date d’admission »",
            "bug_regex": r"ou\s+de\s+de\s+la\s+date\s+d['’]admission",
            "fix_regex": r"ou\s+de\s+la\s+date\s+d['’]admission\s+[àa]\s+la\s+n[eé]gociation",
            "art_hint": r"article\s+55",
        },
        {
            "id": "TYPO_32018L2001_ART2_FR",
            "category": "TYPO_JOUE",
            "celex": "32018L2001",
            "act": "Directive (UE) 2018/2001 (RED II / III)",
            "art": "Article 2, point 15",
            "lang": "FR",
            "desc": "Doublon lexical FR : « de de la chaleur »",
            "bug_regex": r"\bde\s+de\s+la\s+chaleur",
            "fix_regex": r"r[eé]cup[eé]ration\s+de\s+la\s+chaleur\s+fatale",
            "art_hint": r"article\s+2",
        },
    ]

    results = []
    for sp in specs:
        cx = sp["celex"]
        lang = sp["lang"]
        ci = cons_info.get(cx, {})
        latest = ci.get("latest_consolidated")
        corrs = ci.get("corrigenda", [])

        in_latest_cons = None
        fixed_in_latest_cons = False
        cons_snippet = ""
        if latest:
            p_cons = CONS_DIR / f"{latest}_{lang}.xhtml"
            if p_cons.exists() and p_cons.stat().st_size > 1000:
                txt = _clean_text(p_cons)
                m_bug = re.search(sp["bug_regex"], txt, re.I)
                m_fix = re.search(sp["fix_regex"], txt, re.I)
                in_latest_cons = bool(m_bug)
                fixed_in_latest_cons = bool(m_fix) and not bool(m_bug)
                m_show = m_bug or m_fix
                if m_show:
                    cons_snippet = txt[max(0, m_show.start() - 55) : m_show.end() + 85]

        fixing_corrigenda = []
        for cor in corrs:
            p_cor = CONS_DIR / f"{cor.replace('(', '_').replace(')', '')}_{lang}.xhtml"
            if p_cor.exists() and p_cor.stat().st_size > 500:
                ctxt = _clean_text(p_cor)
                if re.search(sp["bug_regex"], ctxt, re.I) or (re.search(sp["art_hint"], ctxt, re.I) and re.search(sp["fix_regex"], ctxt, re.I)):
                    fixing_corrigenda.append(cor)

        if fixed_in_latest_cons or fixing_corrigenda:
            status = "CORRECTED_BY_CORRIGENDUM"
        elif in_latest_cons is True:
            status = "STILL_ACTIVE_IN_CONSOLIDATED"
        elif in_latest_cons is False:
            status = "CORRECTED_IN_CONSOLIDATED"
        else:
            # Pas de XHTML consolidé distinct servi par CELLAR (l'original fait foi) et aucun corrigendum ne le corrige
            status = "STILL_ACTIVE_NO_CONSOLIDATED"

        results.append({
            **sp,
            "latest_consolidated": latest,
            "corrigenda_count": len(corrs),
            "fixing_corrigenda": fixing_corrigenda,
            "in_latest_consolidated": in_latest_cons,
            "status": status,
            "consolidated_snippet": cons_snippet,
        })
    return results


def detect_correspondence_clauses(repealers: list[str]) -> dict[str, dict]:
    """Scanne le texte XHTML FR des actes abrogeants pour détecter les clauses de correspondance."""
    out: dict[str, dict] = {}
    rep_dir = CONS_DIR / "repealers"
    for rcx in repealers:
        if rcx in _NO_GENERAL_CORRESP_OVERRIDE:
            out[rcx] = {"has_correspondence_clause": False, "note": "Clause limitée aux renvois internes uniquement (Art. 154(3) 2021/2115)"}
            continue
        cands = list(EU_DIR.glob(f"{rcx}_*.xhtml"))
        p = cands[0] if cands else (rep_dir / f"{rcx}_FR.xhtml")
        if not p.exists() or p.stat().st_size < 1000:
            out[rcx] = {"has_correspondence_clause": None, "note": "Texte abrogeant non téléchargé"}
            continue
        txt = _clean_text(p)
        m = _CORRESP_CLAUSE_RE.search(txt)
        if m:
            out[rcx] = {
                "has_correspondence_clause": True,
                "snippet": txt[max(0, m.start() - 40) : m.end() + 80],
            }
        else:
            out[rcx] = {"has_correspondence_clause": False, "snippet": ""}
    return out


def classify_abrogated_refs(repealed_by: dict[str, list[dict]], corresp_map: dict[str, dict]) -> dict:
    eu_audit = json.loads((PROJECT_ROOT / "db" / "eu_law_audit.json").read_text(encoding="utf-8"))
    fr_cross = json.loads((PROJECT_ROOT / "db" / "eu_fr_cross.json").read_text(encoding="utf-8"))

    # 1. Classification des 27 renvois UE -> UE abrogés (28 grands textes)
    ue_classified = []
    ue_counts: Counter[str] = Counter()
    for x in eu_audit["micro"].get("abrogated_eu_refs", []):
        src = x["src_celex"]
        tgt = x["tgt_celex"]
        reps = repealed_by.get(tgt, [])
        rep_cxs = [r["repealer_celex"] for r in reps]
        snip = x.get("snippet", "")

        if src in rep_cxs:
            cls = "C_SELF_REPEAL"
            reason = f"L'acte citant ({src}) abroge lui-même {tgt} : disposition transitoire / grandfathering voulue."
        else:
            cor_rep = next((rc for rc in rep_cxs if corresp_map.get(rc, {}).get("has_correspondence_clause") is True), None)
            if cor_rep:
                cls = "C_CORRESPONDENCE"
                reason = f"Redirigé en droit par la clause de correspondance de l'acte abrogeant {cor_rep}."
            elif _HIST_SNIPPET_RE.search(snip):
                cls = "B_TRANSITIONAL"
                reason = "Mention transitoire ou historique dans le texte (sans vide juridique manifeste)."
            else:
                cls = "A_OPERATIVE_UNCOVERED"
                reason = (
                    f"Aucune clause de correspondance trouvée (abrogé par {', '.join(rep_cxs[:2])})"
                    if rep_cxs
                    else "Acte cible expiré/abrogé sans successeur identifié dans CELLAR."
                )
        ue_counts[cls] += 1
        ue_classified.append({**x, "abc_class": cls, "abc_reason": reason, "repealers": rep_cxs[:3]})

    # 2. Classification des 435 renvois Codes FR -> UE abrogés (69 codes français)
    fr_classified = []
    fr_counts: Counter[str] = Counter()
    for x in fr_cross.get("dead_hits", []):
        tgt = x["tgt_celex"]
        reps = repealed_by.get(tgt, [])
        rep_cxs = [r["repealer_celex"] for r in reps]
        snip = x.get("snippet", "")

        cor_rep = next((rc for rc in rep_cxs if corresp_map.get(rc, {}).get("has_correspondence_clause") is True), None)
        if _HIST_SNIPPET_RE.search(snip):
            cls = "B_HISTORICAL_FR"
            reason = "Mention historique ou transitoire dans l'article français."
        elif cor_rep:
            cls = "C_REDIRECTED_UE_OBSOLETE_FR"
            reason = f"Redirigé en droit UE par clause de correspondance ({cor_rep}), mais référence obsolète sur Légifrance."
        elif rep_cxs:
            # Vérifier si on a analysé au moins un abrogeant
            checked_false = any(corresp_map.get(rc, {}).get("has_correspondence_clause") is False for rc in rep_cxs)
            if checked_false:
                cls = "A_NO_CORRESPONDENCE"
                reason = f"Abrogé par {', '.join(rep_cxs[:2])} SANS clause de correspondance générale — lien mort réel."
            else:
                cls = "A_OR_UNCHECKED_REPEALER"
                reason = f"Abrogé par {', '.join(rep_cxs[:2])} (clause de correspondance non détectée / à vérifier)."
        else:
            cls = "A_ORPHAN_EXPIRED"
            reason = "Acte UE expiré ou abrogé sans successeur enregistré dans CELLAR — lien mort réel."

        fr_counts[cls] += 1
        fr_classified.append({**x, "abc_class": cls, "abc_reason": reason, "repealers": rep_cxs[:3]})

    return {
        "ue_to_ue_counts": dict(ue_counts),
        "ue_to_ue_classified": ue_classified,
        "fr_to_ue_counts": dict(fr_counts),
        "fr_to_ue_classified": fr_classified,
    }


def main() -> int:
    raw = json.loads((EU_DIR / "v41_corrigenda_repeals.json").read_text(encoding="utf-8"))
    cons_info = raw["corrigenda_and_consolidated"]
    repealed_by = raw["repealed_by"]
    top_repealers = raw["top_repealers_fetched"]

    bug_checks = check_corrigenda_for_bugs(cons_info)
    corresp_map = detect_correspondence_clauses(top_repealers)
    abc = classify_abrogated_refs(repealed_by, corresp_map)

    still_active = [b for b in bug_checks if b["status"].startswith("STILL_ACTIVE")]
    corrected = [b for b in bug_checks if b["status"].startswith("CORRECTED_")]

    summary = {
        "bugs_checked_total": len(bug_checks),
        "bugs_still_active_in_latest_law": len(still_active),
        "bugs_already_corrected_by_corrigendum": len(corrected),
        "bug_verdicts": [
            {
                "id": b["id"],
                "celex": b["celex"],
                "act": b["act"],
                "art": b["art"],
                "lang": b["lang"],
                "status": b["status"],
                "latest_consolidated": b["latest_consolidated"],
                "fixing_corrigenda": b["fixing_corrigenda"],
                "desc": b["desc"],
            }
            for b in bug_checks
        ],
        "repealers_checked_for_correspondence_clause": len(corresp_map),
        "repealers_with_correspondence_clause": sum(1 for v in corresp_map.values() if v.get("has_correspondence_clause") is True),
        "ue_to_ue_abc_counts": abc["ue_to_ue_counts"],
        "fr_to_ue_abc_counts": abc["fr_to_ue_counts"],
    }

    full_out = {
        "summary": summary,
        "bug_checks": bug_checks,
        "correspondence_clauses": corresp_map,
        "ue_to_ue_classified": abc["ue_to_ue_classified"],
        "fr_to_ue_classified": abc["fr_to_ue_classified"],
    }

    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_DB.write_text(json.dumps(full_out, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n================ AUDIT V4.1 — CORRIGENDA & CLASSE A/B/C ================")
    print(f"  Défauts JOUE vérifiés : {len(bug_checks)} | TOUJOURS ACTIFS : {len(still_active)} | Déjà rectifiés par corrigendum : {len(corrected)}")
    for b in bug_checks:
        print(f"    [{b['status']:28s}] {b['celex']} ({b['lang']}) {b['art']:18s} | cons={b['latest_consolidated']} | fix_corr={b['fixing_corrigenda']}")
    print(f"\n  UE -> UE abrogés (27) Classe A/B/C : {abc['ue_to_ue_counts']}")
    print(f"  Codes FR -> UE abrogés (435) Classe A/B/C : {abc['fr_to_ue_counts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
