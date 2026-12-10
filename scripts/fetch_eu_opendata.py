#!/usr/bin/env python3
"""
Télécharge en cache local (0 €, Open Data officiel Office des publications UE — CELLAR) :
  1. Le graphe SPARQL officiel des citations entre Règlements & Directives UE en vigueur
     (cycles directs A <-> B, graphe 2014–2026, citations vers actes abrogés + titres FR).
  2. Les textes officiels XHTML en français de 30 grands règlements/directives UE
     couvrant 4 piliers : Numérique/Cyber, Pacte Vert/ESG/Énergie, Marché intérieur/Industrie,
     et Pacte Asile & Migration 2024.
  3. Le statut officiel `in-force` (et date de fin de validité + titre FR) dans CELLAR pour
     tous les règlements/directives UE référencés dans le corpus.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import time
import urllib.parse
import urllib.request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = PROJECT_ROOT / "extracted" / "opendata" / "eu_cellar"
SPARQL_URL = "https://publications.europa.eu/webapi/rdf/sparql"

# 30 grands textes UE sur 4 piliers stratégiques (celex, short, pillar, label)
FLAGSHIP_EU_ACTS: list[tuple[str, str, str, str]] = [
    # Pilier 1 : Numérique, Données & Cybersécurité (12)
    ("32016R0679", "RGPD", "Numérique & Cyber", "Règlement (UE) 2016/679 (Protection des données)"),
    ("32024R1689", "AI_Act", "Numérique & Cyber", "Règlement (UE) 2024/1689 (Intelligence artificielle)"),
    ("32022R2065", "DSA", "Numérique & Cyber", "Règlement (UE) 2022/2065 (Services numériques)"),
    ("32022R1925", "DMA", "Numérique & Cyber", "Règlement (UE) 2022/1925 (Marchés numériques)"),
    ("32023R2854", "Data_Act", "Numérique & Cyber", "Règlement (UE) 2023/2854 (Accès aux données)"),
    ("32022R0868", "DGA", "Numérique & Cyber", "Règlement (UE) 2022/868 (Gouvernance des données)"),
    ("32022L2555", "NIS2", "Numérique & Cyber", "Directive (UE) 2022/2555 (Cybersécurité NIS2)"),
    ("32024R2847", "CRA", "Numérique & Cyber", "Règlement (UE) 2024/2847 (Cyber Résilience)"),
    ("32022R2554", "DORA", "Numérique & Cyber", "Règlement (UE) 2022/2554 (Résilience opérationnelle numérique)"),
    ("32023R1114", "MiCA", "Numérique & Cyber", "Règlement (UE) 2023/1114 (Marchés de crypto-actifs)"),
    ("32014R0910", "eIDAS", "Numérique & Cyber", "Règlement (UE) n° 910/2014 (Identification électronique)"),
    ("32002L0058", "ePrivacy", "Numérique & Cyber", "Directive 2002/58/CE (Vie privée et communications électroniques)"),
    # Pilier 2 : Pacte Vert, ESG, Climat & Énergie (8)
    ("32022L2464", "CSRD", "Pacte Vert & ESG", "Directive (UE) 2022/2464 (Reporting durabilité CSRD)"),
    ("32024L1760", "CSDDD", "Pacte Vert & ESG", "Directive (UE) 2024/1760 (Devoir de vigilance CSDDD)"),
    ("32020R0852", "Taxonomie", "Pacte Vert & ESG", "Règlement (UE) 2020/852 (Taxonomie durable)"),
    ("32023R0956", "CBAM", "Pacte Vert & ESG", "Règlement (UE) 2023/956 (Ajustement carbone aux frontières MACF)"),
    ("32023R1115", "EUDR", "Pacte Vert & ESG", "Règlement (UE) 2023/1115 (Déforestation importée EUDR)"),
    ("32025R0040", "PPWR", "Pacte Vert & ESG", "Règlement (UE) 2025/40 (Emballages et déchets d'emballages)"),
    ("32006R1907", "REACH", "Pacte Vert & ESG", "Règlement (CE) n° 1907/2006 (Substances chimiques REACH)"),
    ("32018L2001", "RED_II_III", "Pacte Vert & ESG", "Directive (UE) 2018/2001 (Énergies renouvelables)"),
    # Pilier 3 : Marché intérieur, Industrie, Finance & Consommation (6)
    ("32014L0024", "Marches_Pub", "Marché intérieur", "Directive 2014/24/UE (Marchés publics)"),
    ("32011L0083", "Droits_Conso", "Marché intérieur", "Directive 2011/83/UE (Droits des consommateurs)"),
    ("32023R0988", "GPSR", "Marché intérieur", "Règlement (UE) 2023/988 (Sécurité générale des produits)"),
    ("32023R1230", "Machines", "Marché intérieur", "Règlement (UE) 2023/1230 (Machines)"),
    ("32023R1542", "Batteries", "Marché intérieur", "Règlement (UE) 2023/1542 (Batteries et déchets de batteries)"),
    ("32019R2088", "SFDR", "Marché intérieur", "Règlement (UE) 2019/2088 (Finance durable SFDR)"),
    # Pilier 4 : Pacte Asile & Migration 2024 — cœur de la boucle SCC de 10 textes (4)
    ("32024R1351", "Asile_AMMR", "Pacte Asile 2024", "Règlement (UE) 2024/1351 (Gestion asile et migration)"),
    ("32024R1348", "Asile_APR", "Pacte Asile 2024", "Règlement (UE) 2024/1348 (Procédure commune d'asile)"),
    ("32024R1356", "Asile_Filtrage", "Pacte Asile 2024", "Règlement (UE) 2024/1356 (Filtrage aux frontières)"),
    ("32024R1359", "Asile_Crise", "Pacte Asile 2024", "Règlement (UE) 2024/1359 (Situations de crise et force majeure)"),
]


def _sparql(query: str, timeout: int = 75) -> list[dict]:
    params = urllib.parse.urlencode({"query": query, "format": "application/sparql-results+json"})
    req = urllib.request.Request(
        f"{SPARQL_URL}?{params}",
        headers={"User-Agent": "LegiAuditEU/2.0", "Accept": "application/sparql-results+json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data["results"]["bindings"]


def fetch_flagship_xhtmls() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for celex, short, pillar, label in FLAGSHIP_EU_ACTS:
        dest = OUT_DIR / f"{celex}_{short}.xhtml"
        if dest.exists() and dest.stat().st_size > 10_000:
            print(f"  [CACHE] {dest.name} ({dest.stat().st_size:,} o)", flush=True)
            continue
        u = f"https://publications.europa.eu/resource/celex/{celex}"
        try:
            req = urllib.request.Request(
                u,
                headers={"User-Agent": "LegiAuditEU/2.0", "Accept": "application/xhtml+xml, text/html", "Accept-Language": "fr"},
            )
            with urllib.request.urlopen(req, timeout=35) as r:
                raw = r.read()
            dest.write_bytes(raw)
            print(f"  [DL] {dest.name} ({len(raw):,} o) — {label}", flush=True)
        except Exception as e:
            print(f"  [ERR] {celex}_{short}: {e}", flush=True)
        time.sleep(0.25)


def fetch_celex_metadata_for_cited() -> None:
    """
    Scanne rapidement tous les numéros (UE/CE) YYYY/NNNN cités dans les 30 XHTML téléchargés
    + les top CELEX des graphes SPARQL macro, et interroge CELLAR SPARQL par lots pour récupérer
    leur statut officiel (`in_force`, `end_of_validity`, `title_fr`).
    """
    celex_set: set[str] = {c for c, _, _, _ in FLAGSHIP_EU_ACTS}

    # Extraire les CELEX cités dans les 30 XHTML
    pat_ref = re.compile(
        r"(r[eè]glement|directive)\s*(?:\([^)]+\)\s*)?(?:n[°o]\s*)?(\d{2,4})/(\d{1,5})(?:/(?:ue|ce|cee|euratom))?",
        re.IGNORECASE,
    )
    for p in sorted(OUT_DIR.glob("3*.xhtml")):
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for m in pat_ref.finditer(txt):
            kind = "R" if m.group(1).lower().startswith("r") else "L"
            a, b = int(m.group(2)), int(m.group(3))
            # Format récent YYYY/NNNN (ex. 2016/679) vs ancien NNNN/YYYY (ex. 910/2014 ou 95/46)
            if 1958 <= a <= 2026:
                yr, num = a, b
            elif 1958 <= b <= 2026:
                yr, num = b, a
            elif 58 <= a <= 99:
                yr, num = 1900 + a, b
            elif 58 <= b <= 99:
                yr, num = 1900 + b, a
            else:
                continue
            if 1 <= num <= 9999:
                celex_set.add(f"3{yr}{kind}{num:04d}")

    # Ajouter aussi les CELEX des top SCC & top actes abrogés macro pour leurs titres FR
    for fn in ("sparql_edges_2014_2026.json", "sparql_dangling_2020_2026.json"):
        fp = OUT_DIR / fn
        if fp.exists():
            rows = json.loads(fp.read_text(encoding="utf-8"))
            for r in rows[:400]:
                for k in ("c1", "c2"):
                    if k in r:
                        celex_set.add(r[k]["value"])

    # Charger le cache existant (forcer refresh si le champ raw_inforce manque)
    meta_file = OUT_DIR / "celex_metadata_cache.json"
    meta: dict[str, dict] = {}
    if meta_file.exists():
        old_m = json.loads(meta_file.read_text(encoding="utf-8"))
        if any("raw_inforce" in v for v in old_m.values()):
            meta = old_m
    todo = sorted(c for c in celex_set if c not in meta)
    print(f"[EU-META] {len(celex_set):,} CELEX uniques repérés ({len(todo):,} à interroger dans CELLAR)...", flush=True)

    BATCH = 80
    for i in range(0, len(todo), BATCH):
        chunk = todo[i : i + BATCH]
        vals = " ".join(f'"{c}"^^<http://www.w3.org/2001/XMLSchema#string>' for c in chunk)
        q = f"""
        PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
        SELECT DISTINCT ?celex ?inforce ?enddate ?title WHERE {{
          VALUES ?celex {{ {vals} }}
          ?w cdm:resource_legal_id_celex ?celex .
          OPTIONAL {{ ?w cdm:resource_legal_in-force ?inforce . }}
          OPTIONAL {{ ?w cdm:resource_legal_date_end-of-validity ?enddate . }}
          OPTIONAL {{
            ?e cdm:expression_belongs_to_work ?w ;
               cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/FRA> ;
               cdm:expression_title ?title .
          }}
        }}
        """
        try:
            rows = _sparql(q, timeout=60)
            for b in rows:
                cx = b["celex"]["value"]
                inf_raw = b.get("inforce", {}).get("value")
                inf_bool = (str(inf_raw).lower() in ("true", "1")) if inf_raw is not None else None
                endd = (b.get("enddate", {}).get("value") or "")[:10]
                tit = (b.get("title", {}).get("value") or "")[:180]
                prev = meta.get(cx)
                if prev is None or (tit and not prev.get("title_fr")):
                    meta[cx] = {
                        "in_force": inf_bool,
                        "raw_inforce": str(inf_raw) if inf_raw is not None else "",
                        "end_date": endd,
                        "title_fr": tit,
                    }
            for cx in chunk:
                meta.setdefault(cx, {"in_force": None, "raw_inforce": "", "end_date": "", "title_fr": ""})
        except Exception as e:
            print(f"  [WARN] lot {i}..{i+len(chunk)}: {e}", flush=True)
        time.sleep(0.15)

    meta_file.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    n_known = sum(1 for v in meta.values() if v.get("in_force") is not None)
    n_dead = sum(1 for v in meta.values() if v.get("in_force") is False)
    print(f"[EU-META] Enregistré -> {meta_file.name} ({n_known:,} statuts officiels connus, dont {n_dead:,} officiellement ABROGÉS)", flush=True)


def main() -> int:
    fetch_flagship_xhtmls()
    fetch_celex_metadata_for_cited()
    return 0


if __name__ == "__main__":
    sys.exit(main())
