#!/usr/bin/env python3
"""
V4.1 — Vérification CELLAR des versions consolidées (`0...`), rectificatifs (`...R(...)`)
et chaînes d'abrogation (`repeals`) pour classer nos anomalies en Classe A / B / C.

100 % API officielles CELLAR (`publications.europa.eu`), 0 €.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import urllib.parse
import urllib.request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EU_DIR = PROJECT_ROOT / "extracted" / "opendata" / "eu_cellar"
CONS_DIR = PROJECT_ROOT / "extracted" / "opendata" / "eu_cellar_cons"
SPARQL_URL = "https://publications.europa.eu/webapi/rdf/sparql"
UA = "audit-droit-ue/4.1"

BUG_ACTS = [
    ("32014L0024", "fr"),
    ("32024R1348", "de"),
    ("32024R1348", "fr"),
    ("32016R0679", "de"),
    ("32025R0040", "en"),
    ("32023R2854", "fr"),
    ("32023R1114", "fr"),
    ("32018L2001", "fr"),
]


def sparql(q: str) -> list[dict]:
    data = urllib.parse.urlencode({"query": q, "format": "application/sparql-results+json"}).encode("utf-8")
    req = urllib.request.Request(SPARQL_URL, data=data, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))["results"]["bindings"]


def fetch_xhtml(celex: str, lang: str, out_path: Path) -> int:
    if out_path.exists() and out_path.stat().st_size > 1000:
        return out_path.stat().st_size
    url = f"https://publications.europa.eu/resource/celex/{urllib.parse.quote(celex)}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept": "application/xhtml+xml, text/html;q=0.9",
            "Accept-Language": lang,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            body = r.read()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(body)
        return len(body)
    except Exception as exc:
        print(f"  [WARN] fetch_xhtml {celex} ({lang}): {exc}")
        return 0


def main() -> int:
    CONS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Versions consolidées et rectificatifs pour les textes contenant nos bugs JOUE
    print("[V4.1-1] Interrogation CELLAR : versions consolidées (0...) et corrigenda (R...)...")
    unique_bug_celex = sorted({cx for cx, _ in BUG_ACTS})
    cons_info: dict[str, dict] = {}
    for cx in unique_bug_celex:
        base_cons = "0" + cx[1:]
        q = f"""
        PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
        SELECT DISTINCT ?c ?dt WHERE {{
          ?w cdm:resource_legal_id_celex ?c .
          OPTIONAL {{ ?w cdm:work_date_document ?dt }}
          FILTER(STRSTARTS(STR(?c), "{cx}R") || STRSTARTS(STR(?c), "{base_cons}"))
        }} ORDER BY DESC(?c)
        """
        rows = sparql(q)
        corrigenda = sorted({r["c"]["value"] for r in rows if "R(" in r["c"]["value"]})
        consolidated = sorted({r["c"]["value"] for r in rows if r["c"]["value"].startswith("0")})
        latest_cons = consolidated[-1] if consolidated else None
        cons_info[cx] = {
            "corrigenda": corrigenda,
            "consolidated_versions": consolidated,
            "latest_consolidated": latest_cons,
        }
        print(f"  {cx}: {len(corrigenda)} corrigenda, latest_cons={latest_cons}")

    # Télécharger la dernière version consolidée (ou corrigenda) dans la langue du bug
    for cx, lang in BUG_ACTS:
        latest = cons_info[cx]["latest_consolidated"]
        if latest:
            p = CONS_DIR / f"{latest}_{lang.upper()}.xhtml"
            sz = fetch_xhtml(latest, lang, p)
            print(f"    [DL-CONS] {p.name} ({sz:,} o)")
        # Aussi télécharger les corrigenda dans la langue cible si pas de version consolidée plus récente
        for cor in cons_info[cx]["corrigenda"]:
            p = CONS_DIR / f"{cor.replace('(', '_').replace(')', '')}_{lang.upper()}.xhtml"
            sz = fetch_xhtml(cor, lang, p)
            if sz:
                print(f"    [DL-CORR] {p.name} ({sz:,} o)")

    # 2. Chaînes d'abrogation (repeals / implicitly_repeals) pour :
    #    - tous les actes abrogés cités par nos 28 textes UE (eu_law_audit.json)
    #    - tous les 169 actes abrogés cités par nos 69 codes FR (eu_fr_cross.json)
    print("\n[V4.1-2] Interrogation CELLAR : chaînes d'abrogation (repeals / implicitly_repeals)...")
    eu_audit = json.loads((PROJECT_ROOT / "db" / "eu_law_audit.json").read_text(encoding="utf-8"))
    fr_cross = json.loads((PROJECT_ROOT / "db" / "eu_fr_cross.json").read_text(encoding="utf-8"))

    target_abrog: set[str] = set()
    for x in eu_audit["micro"].get("abrogated_eu_refs", []):
        if x.get("tgt_celex"):
            target_abrog.add(x["tgt_celex"])
    for x in fr_cross.get("dead_hits", []):
        if x.get("tgt_celex"):
            target_abrog.add(x["tgt_celex"])
    print(f"  {len(target_abrog)} actes UE abrogés uniques à tracer dans CELLAR.")

    repealed_by: dict[str, list[dict]] = {}
    tlist = sorted(target_abrog)
    for i in range(0, len(tlist), 40):
        chunk = tlist[i : i + 40]
        vals = " ".join(f'"{c}"^^<http://www.w3.org/2001/XMLSchema#string>' for c in chunk)
        q = f"""
        PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
        SELECT DISTINCT ?abrog_cx ?rep_cx ?rel ?rep_inforce ?rep_dt WHERE {{
          VALUES ?abrog_cx {{ {vals} }}
          ?abrog cdm:resource_legal_id_celex ?abrog_cx .
          {{
            ?rep cdm:resource_legal_repeals_resource_legal ?abrog .
            BIND("repeals" AS ?rel)
          }} UNION {{
            ?rep cdm:resource_legal_implicitly_repeals_resource_legal ?abrog .
            BIND("implicitly_repeals" AS ?rel)
          }}
          ?rep cdm:resource_legal_id_celex ?rep_cx .
          OPTIONAL {{ ?rep cdm:resource_legal_in-force ?rep_inforce }}
          OPTIONAL {{ ?rep cdm:work_date_document ?rep_dt }}
        }}
        """
        for r in sparql(q):
            acx = r["abrog_cx"]["value"]
            rcx = r["rep_cx"]["value"]
            inf_raw = str(r.get("rep_inforce", {}).get("value") or "").lower()
            repealed_by.setdefault(acx, []).append({
                "repealer_celex": rcx,
                "relation": r["rel"]["value"],
                "repealer_in_force": inf_raw in ("true", "1"),
                "repealer_date": (r.get("rep_dt", {}).get("value") or "")[:10],
            })
    print(f"  -> {len(repealed_by)} / {len(target_abrog)} actes abrogés ont au moins un acte abrogeant identifié dans CELLAR.")

    # 3. Récupérer aussi les titres FR des actes abrogeants les plus fréquents + télécharger le texte des
    #    actes abrogeants pour les 27 renvois UE->UE afin de détecter automatiquement les clauses de correspondance !
    ue_repealers: set[str] = set()
    for x in eu_audit["micro"].get("abrogated_eu_refs", []):
        for rep in repealed_by.get(x["tgt_celex"], []):
            if rep["repealer_celex"].startswith("3"):
                ue_repealers.add(rep["repealer_celex"])
    # + Top 25 actes abrogeants des 169 actes UE cités dans les codes FR
    from collections import Counter
    fr_rep_cnt: Counter[str] = Counter()
    for x in fr_cross.get("dead_hits", []):
        for rep in repealed_by.get(x["tgt_celex"], []):
            if rep["repealer_celex"].startswith("3"):
                fr_rep_cnt[rep["repealer_celex"]] += 1
    top_repealers = sorted(ue_repealers | {c for c, _ in fr_rep_cnt.most_common(35)})
    print(f"\n[V4.1-3] Téléchargement XHTML FR de {len(top_repealers)} actes abrogeants pour détection des clauses de correspondance...")
    rep_dir = CONS_DIR / "repealers"
    rep_dir.mkdir(parents=True, exist_ok=True)
    for rcx in top_repealers:
        # Si déjà présent dans eu_cellar/, pas besoin de re-télécharger
        existing = list(EU_DIR.glob(f"{rcx}_*.xhtml"))
        if existing:
            continue
        fetch_xhtml(rcx, "fr", rep_dir / f"{rcx}_FR.xhtml")

    out_path = EU_DIR / "v41_corrigenda_repeals.json"
    out_path.write_text(
        json.dumps(
            {
                "corrigenda_and_consolidated": cons_info,
                "repealed_by": repealed_by,
                "top_repealers_fetched": top_repealers,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[V4.1-FETCH] Sauvegardé -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
