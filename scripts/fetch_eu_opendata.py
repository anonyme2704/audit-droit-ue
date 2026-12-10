#!/usr/bin/env python3
"""
Télécharge en cache local (0 €, Open Data officiel Office des publications UE — CELLAR) :
  1. Le graphe SPARQL officiel des citations entre Règlements & Directives UE en vigueur
     (cycles directs A <-> B, triangles A -> B -> C -> A, et renvois vers actes UE abrogés).
  2. Les textes officiels XHTML en français de 11 grands textes UE (Paquet Numérique & Finance)
     via l'API REST officielle CELLAR (`https://publications.europa.eu/resource/celex/...`).
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import time
import urllib.parse
import urllib.request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = PROJECT_ROOT / "extracted" / "opendata" / "eu_cellar"
SPARQL_URL = "https://publications.europa.eu/webapi/rdf/sparql"

FLAGSHIP_EU_ACTS: list[tuple[str, str, str]] = [
    ("32016R0679", "RGPD", "Règlement (UE) 2016/679 (Protection des données)"),
    ("32024R1689", "AI_Act", "Règlement (UE) 2024/1689 (Intelligence artificielle)"),
    ("32022R2065", "DSA", "Règlement (UE) 2022/2065 (Services numériques)"),
    ("32022R1925", "DMA", "Règlement (UE) 2022/1925 (Marchés numériques)"),
    ("32023R2854", "Data_Act", "Règlement (UE) 2023/2854 (Accès aux données)"),
    ("32022R0868", "DGA", "Règlement (UE) 2022/868 (Gouvernance des données)"),
    ("32022L2555", "NIS2", "Directive (UE) 2022/2555 (Cybersécurité NIS2)"),
    ("32024R2847", "CRA", "Règlement (UE) 2024/2847 (Cyber Résilience)"),
    ("32022R2554", "DORA", "Règlement (UE) 2022/2554 (Résilience opérationnelle numérique)"),
    ("32023R1114", "MiCA", "Règlement (UE) 2023/1114 (Marchés de crypto-actifs)"),
    ("32014R0910", "eIDAS", "Règlement (UE) n° 910/2014 (Identification électronique)"),
]


def _sparql(query: str, timeout: int = 60) -> list[dict]:
    params = urllib.parse.urlencode({"query": query, "format": "application/sparql-results+json"})
    req = urllib.request.Request(
        f"{SPARQL_URL}?{params}",
        headers={"User-Agent": "LegiAuditEU/1.0", "Accept": "application/sparql-results+json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data["results"]["bindings"]


def fetch_sparql_graphs() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # 1. Tous les cycles directs A <-> B entre Règlements/Directives UE officiellement en vigueur
    print("[EU-SPARQL] Requête 1 : Cycles mutuels directs (A <-> B) entre actes UE en vigueur...", flush=True)
    q_2cycles = """
    PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
    SELECT DISTINCT ?c1 ?c2 ?t1 ?t2 WHERE {
      ?w1 cdm:resource_legal_id_celex ?c1 ;
          cdm:resource_legal_in-force "true"^^<http://www.w3.org/2001/XMLSchema#boolean> ;
          cdm:work_cites_work ?w2 .
      ?w2 cdm:resource_legal_id_celex ?c2 ;
          cdm:resource_legal_in-force "true"^^<http://www.w3.org/2001/XMLSchema#boolean> ;
          cdm:work_cites_work ?w1 .
      FILTER(REGEX(STR(?c1), "^3(19|20)[0-9]{2}[RL][0-9]+$"))
      FILTER(REGEX(STR(?c2), "^3(19|20)[0-9]{2}[RL][0-9]+$"))
      FILTER(STR(?c1) < STR(?c2))
      OPTIONAL {
        ?e1 cdm:expression_belongs_to_work ?w1 ;
            cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/FRA> ;
            cdm:expression_title ?t1 .
      }
      OPTIONAL {
        ?e2 cdm:expression_belongs_to_work ?w2 ;
            cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/FRA> ;
            cdm:expression_title ?t2 .
      }
    } LIMIT 2000
    """
    rows_2c = _sparql(q_2cycles, timeout=90)
    print(f"  -> {len(rows_2c)} paires mutuelles (A <-> B) trouvées dans CELLAR !", flush=True)
    (OUT_DIR / "sparql_2cycles_inforce.json").write_text(json.dumps(rows_2c, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Graphe de citations des Règlements & Directives en vigueur (2014-2026) pour Tarjan SCC complet
    print("[EU-SPARQL] Requête 2 : Graphe des citations entre actes UE en vigueur (2014-2026)...", flush=True)
    q_edges = """
    PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
    SELECT DISTINCT ?c1 ?c2 WHERE {
      ?w1 cdm:resource_legal_id_celex ?c1 ;
          cdm:resource_legal_in-force "true"^^<http://www.w3.org/2001/XMLSchema#boolean> ;
          cdm:work_cites_work ?w2 .
      ?w2 cdm:resource_legal_id_celex ?c2 ;
          cdm:resource_legal_in-force "true"^^<http://www.w3.org/2001/XMLSchema#boolean> .
      FILTER(REGEX(STR(?c1), "^320(1[4-9]|2[0-6])[RL][0-9]+$"))
      FILTER(REGEX(STR(?c2), "^320(1[4-9]|2[0-6])[RL][0-9]+$"))
      FILTER(?c1 != ?c2)
    } LIMIT 50000
    """
    rows_edges = _sparql(q_edges, timeout=90)
    print(f"  -> {len(rows_edges):,} arêtes (2014-2026 en vigueur) téléchargées !", flush=True)
    (OUT_DIR / "sparql_edges_2014_2026.json").write_text(json.dumps(rows_edges, ensure_ascii=False), encoding="utf-8")

    # 3. Actes UE récents en vigueur (2020-2026) citant un règlement/directive officiellement ABROGÉ (in-force=false)
    #    hors actes qu'ils abrogent ou modifient eux-mêmes
    print("[EU-SPARQL] Requête 3 : Actes UE en vigueur (2020-2026) citant un acte UE abrogé...", flush=True)
    q_dead = """
    PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
    SELECT DISTINCT ?c1 ?c2 ?d2 WHERE {
      ?w1 cdm:resource_legal_id_celex ?c1 ;
          cdm:resource_legal_in-force "true"^^<http://www.w3.org/2001/XMLSchema#boolean> ;
          cdm:work_cites_work ?w2 .
      ?w2 cdm:resource_legal_id_celex ?c2 ;
          cdm:resource_legal_in-force "false"^^<http://www.w3.org/2001/XMLSchema#boolean> .
      OPTIONAL { ?w2 cdm:resource_legal_date_end-of-validity ?d2 . }
      FILTER(REGEX(STR(?c1), "^3202[0-6][RL][0-9]+$"))
      FILTER(REGEX(STR(?c2), "^3(19|20)[0-9]{2}[RL][0-9]+$"))
      FILTER NOT EXISTS { ?w1 cdm:resource_legal_repeals ?w2 . }
      FILTER NOT EXISTS { ?w1 cdm:resource_legal_implicitly_repeals ?w2 . }
      FILTER NOT EXISTS { ?w1 cdm:resource_legal_amends ?w2 . }
    } LIMIT 5000
    """
    rows_dead = _sparql(q_dead, timeout=90)
    print(f"  -> {len(rows_dead):,} citations vers des actes UE abrogés (hors abrogation/modification directe) !", flush=True)
    (OUT_DIR / "sparql_dangling_2020_2026.json").write_text(json.dumps(rows_dead, ensure_ascii=False), encoding="utf-8")


def fetch_flagship_xhtmls() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for celex, short, label in FLAGSHIP_EU_ACTS:
        dest = OUT_DIR / f"{celex}_{short}.xhtml"
        if dest.exists() and dest.stat().st_size > 10_000:
            print(f"  [CACHE] {dest.name} ({dest.stat().st_size:,} o)", flush=True)
            continue
        u = f"https://publications.europa.eu/resource/celex/{celex}"
        req = urllib.request.Request(
            u,
            headers={"User-Agent": "LegiAuditEU/1.0", "Accept": "application/xhtml+xml, text/html", "Accept-Language": "fr"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
        dest.write_bytes(raw)
        print(f"  [DL] {dest.name} ({len(raw):,} o) — {label}", flush=True)
        time.sleep(0.3)


def main() -> int:
    fetch_sparql_graphs()
    fetch_flagship_xhtmls()
    print("[EU-FETCH] Terminé ->", OUT_DIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
