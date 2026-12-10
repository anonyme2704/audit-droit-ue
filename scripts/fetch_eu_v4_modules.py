#!/usr/bin/env python3
"""
Télécharge en cache local (0 €, Open Data officiel CELLAR) les données des 5 modules V4.0 :
  1. Benchmark NIM (National Implementation Measures) :
       - Agrégé par pays sur TOUTES les directives UE 2014–2025 (27 États membres)
       - Détaillé par pays sur nos 15 grandes directives phares
  2. Arbre réel des actes délégués & d'exécution publiés (`resource_legal_based_on_resource_legal`)
     sur nos 38 grands textes UE (total + en vigueur + dates).
  3. Arrêts CJUE visant la France (2015–2026) :
       - Manquements où la France est partie défenderesse (`case-law_defended_by_agent = FRA`)
       - Questions préjudicielles issues de France (`case-law_originates_in_country = FRA`)
       + actes UE interprétés / cités par chaque arrêt + titre FR.
  4. 12 versions officielles ALLEMANDES (`Accept-Language: de`) CELLAR XHTML pour triangulation FR / EN / DE.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import time
import urllib.parse
import urllib.request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EU_DIR = PROJECT_ROOT / "extracted" / "opendata" / "eu_cellar"
DE_DIR = PROJECT_ROOT / "extracted" / "opendata" / "eu_cellar_de"
SPARQL = "https://publications.europa.eu/webapi/rdf/sparql"

FLAGSHIP_DIRECTIVES = [
    ("32014L0024", "Marchés publics (2014/24/UE)"),
    ("32011L0083", "Droits des consommateurs (2011/83/UE)"),
    ("32018L2001", "Énergies renouvelables RED II (2018/2001)"),
    ("32022L2555", "Cybersécurité NIS2 (2022/2555)"),
    ("32022L2464", "Reporting durabilité CSRD (2022/2464)"),
    ("32024L1760", "Devoir de vigilance CSDDD (2024/1760)"),
    ("32019L0944", "Marché électricité (2019/944)"),
    ("32023L1791", "Efficacité énergétique (2023/1791)"),
    ("32008L0098", "Directive-cadre Déchets (2008/98/CE)"),
    ("32010L0075", "Émissions industrielles IED (2010/75/UE)"),
    ("32003L0088", "Temps de travail (2003/88/CE)"),
    ("32006L0112", "Système commun TVA (2006/112/CE)"),
    ("32002L0058", "ePrivacy (2002/58/CE)"),
    ("31998L0059", "Licenciements collectifs (98/59/CE)"),
    ("32001L0023", "Transfert d'entreprises (2001/23/CE)"),
]

DE_TRIANGULATION_ACTS = [
    ("32014L0024", "Marches_Pub"),
    ("32023R2854", "Data_Act"),
    ("32023R1114", "MiCA"),
    ("32025R0040", "PPWR"),
    ("32024R1348", "Asile_APR"),
    ("32024R1689", "AI_Act"),
    ("32022R2065", "DSA"),
    ("32022R1925", "DMA"),
    ("32016R0679", "RGPD"),
    ("32024L1760", "CSDDD"),
    ("32023R1542", "Batteries"),
    ("32018L2001", "RED_II_III"),
]


def _sparql(query: str, timeout: int = 90) -> list[dict]:
    u = SPARQL + "?" + urllib.parse.urlencode({"query": query, "format": "application/sparql-results+json"})
    req = urllib.request.Request(u, headers={"User-Agent": "LegiAuditEU/4.0", "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))["results"]["bindings"]


def fetch_nims() -> None:
    print("[V4-NIM] 1A. Benchmark global 27 pays sur TOUTES les directives UE 2014–2025...", flush=True)
    q_all = """
    PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
    SELECT ?country (COUNT(DISTINCT ?nim) AS ?nims) (COUNT(DISTINCT ?dir) AS ?dirs) WHERE {
      ?dir cdm:resource_legal_id_celex ?cx .
      FILTER(REGEX(STR(?cx), "^320(1[4-9]|2[0-5])L[0-9]+$"))
      ?nim cdm:measure_national_implementing_implements_resource_legal ?dir ;
           cdm:measure_national_implementing_implemented_by_country ?country .
    } GROUP BY ?country ORDER BY DESC(?nims)
    """
    r_all = _sparql(q_all, timeout=90)
    print(f"  -> {len(r_all)} pays récupérés sur les directives 2014–2025.", flush=True)

    print("[V4-NIM] 1B. Détail par pays sur nos 15 directives phares...", flush=True)
    vals = " ".join(f'"{c}"^^<http://www.w3.org/2001/XMLSchema#string>' for c, _ in FLAGSHIP_DIRECTIVES)
    q_det = f"""
    PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
    SELECT ?cx ?country (COUNT(DISTINCT ?nim) AS ?nims) WHERE {{
      VALUES ?cx {{ {vals} }}
      ?dir cdm:resource_legal_id_celex ?cx .
      ?nim cdm:measure_national_implementing_implements_resource_legal ?dir ;
           cdm:measure_national_implementing_implemented_by_country ?country .
    }} GROUP BY ?cx ?country
    """
    r_det = _sparql(q_det, timeout=90)
    print(f"  -> {len(r_det)} couples (directive, pays) récupérés.", flush=True)

    (EU_DIR / "v4_nim_benchmark.json").write_text(
        json.dumps({"global_2014_2025": r_all, "flagship_detail": r_det}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def fetch_derived_acts() -> None:
    print("[V4-DERIVED] 2. Arbre réel des actes délégués / d'exécution publiés (`based_on`) sur nos 38 textes...", flush=True)
    celex_list = sorted({p.name.split("_")[0] for p in EU_DIR.glob("3*.xhtml") if p.stat().st_size > 100})
    vals = " ".join(f'"{c}"^^<http://www.w3.org/2001/XMLSchema#string>' for c in celex_list)
    q_der = f"""
    PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
    SELECT ?parent_cx ?inforce (COUNT(DISTINCT ?child) AS ?n) WHERE {{
      VALUES ?parent_cx {{ {vals} }}
      ?parent cdm:resource_legal_id_celex ?parent_cx .
      ?child cdm:resource_legal_based_on_resource_legal ?parent ;
             cdm:resource_legal_id_celex ?child_cx .
      FILTER(REGEX(STR(?child_cx), "^3(19|20)[0-9]{{2}}[RLD][0-9]+$"))
      OPTIONAL {{ ?child cdm:resource_legal_in-force ?inforce . }}
    }} GROUP BY ?parent_cx ?inforce
    """
    r_der = _sparql(q_der, timeout=90)
    print(f"  -> {len(r_der)} lignes d'agrégats `based_on` récupérées.", flush=True)
    (EU_DIR / "v4_derived_acts.json").write_text(json.dumps(r_der, ensure_ascii=False, indent=2), encoding="utf-8")


def fetch_cjue_france() -> None:
    print("[V4-CJUE] 3A. Recours en manquement CJUE où la France est défenderesse (2015–2026)...", flush=True)
    q_def = """
    PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
    SELECT DISTINCT ?cx ?date ?title ?cited_cx WHERE {
      ?w cdm:resource_legal_id_celex ?cx ;
         cdm:case-law_defended_by_agent <http://publications.europa.eu/resource/authority/country/FRA> .
      FILTER(REGEX(STR(?cx), "^620(1[5-9]|2[0-6])CJ"))
      OPTIONAL { ?w cdm:work_date_document ?date . }
      OPTIONAL {
        ?e cdm:expression_belongs_to_work ?w ;
           cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/FRA> ;
           cdm:expression_title ?title .
      }
      OPTIONAL {
        ?w cdm:work_cites_work ?tgt .
        ?tgt cdm:resource_legal_id_celex ?cited_cx .
        FILTER(REGEX(STR(?cited_cx), "^3(19|20)[0-9]{2}[RL][0-9]+$"))
      }
    } LIMIT 2000
    """
    r_def = _sparql(q_def, timeout=90)
    print(f"  -> {len(r_def)} lignes manquements CJUE (FRA défenderesse).", flush=True)

    print("[V4-CJUE] 3B. Questions préjudicielles CJUE issues de juridictions françaises (2020–2026)...", flush=True)
    q_orig = """
    PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
    SELECT ?cited_cx (COUNT(DISTINCT ?w) AS ?cases) WHERE {
      ?w cdm:resource_legal_id_celex ?cx ;
         cdm:case-law_originates_in_country <http://publications.europa.eu/resource/authority/country/FRA> ;
         cdm:work_cites_work ?tgt .
      FILTER(REGEX(STR(?cx), "^6202[0-6]CJ"))
      ?tgt cdm:resource_legal_id_celex ?cited_cx .
      FILTER(REGEX(STR(?cited_cx), "^3(19|20)[0-9]{2}[RL][0-9]+$"))
    } GROUP BY ?cited_cx ORDER BY DESC(?cases) LIMIT 40
    """
    r_orig = _sparql(q_orig, timeout=90)
    print(f"  -> Top {len(r_orig)} textes UE les plus générateurs de questions préjudicielles françaises (2020–2026).", flush=True)

    print("[V4-CJUE] 3C. Arrêts CJUE (2018–2026) sur la directive Services 2006/123/CE & libertés (origine FRA)...", flush=True)
    q_serv = """
    PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
    SELECT DISTINCT ?cx ?date ?title WHERE {
      ?w cdm:resource_legal_id_celex ?cx ;
         cdm:case-law_originates_in_country <http://publications.europa.eu/resource/authority/country/FRA> ;
         cdm:work_cites_work ?tgt .
      FILTER(REGEX(STR(?cx), "^620(1[8-9]|2[0-6])CJ"))
      ?tgt cdm:resource_legal_id_celex "32006L0123"^^<http://www.w3.org/2001/XMLSchema#string> .
      OPTIONAL { ?w cdm:work_date_document ?date . }
      OPTIONAL {
        ?e cdm:expression_belongs_to_work ?w ;
           cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/FRA> ;
           cdm:expression_title ?title .
      }
    } ORDER BY DESC(?date) LIMIT 40
    """
    r_serv = _sparql(q_serv, timeout=90)
    print(f"  -> {len(r_serv)} arrêts CJUE France sur la directive Services 2006/123/CE.", flush=True)

    (EU_DIR / "v4_cjue_france.json").write_text(
        json.dumps({"manquements_fra": r_def, "prejudicielles_top_eu_acts": r_orig, "services_directive_fra": r_serv}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def fetch_de_xhtmls() -> None:
    DE_DIR.mkdir(parents=True, exist_ok=True)
    print("[V4-DE] 4. Téléchargement des 12 versions officielles ALLEMANDES (DE) CELLAR...", flush=True)
    for celex, short in DE_TRIANGULATION_ACTS:
        dest = DE_DIR / f"{celex}_{short}_DE.xhtml"
        if dest.exists() and dest.stat().st_size > 10_000:
            print(f"  [CACHE-DE] {dest.name}", flush=True)
            continue
        u = f"https://publications.europa.eu/resource/celex/{celex}"
        try:
            req = urllib.request.Request(
                u,
                headers={"User-Agent": "LegiAuditEU/4.0", "Accept": "application/xhtml+xml, text/html", "Accept-Language": "de"},
            )
            with urllib.request.urlopen(req, timeout=35) as r:
                raw = r.read()
            dest.write_bytes(raw)
            print(f"  [DL-DE] {dest.name} ({len(raw):,} o)", flush=True)
        except Exception as e:
            print(f"  [ERR-DE] {celex}_{short}: {e}", flush=True)
        time.sleep(0.2)


def main() -> int:
    EU_DIR.mkdir(parents=True, exist_ok=True)
    fetch_nims()
    fetch_derived_acts()
    fetch_cjue_france()
    fetch_de_xhtmls()
    print("[V4-FETCH] Tous les jeux V4.0 téléchargés !", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
