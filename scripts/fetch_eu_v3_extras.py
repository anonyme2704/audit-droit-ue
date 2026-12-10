#!/usr/bin/env python3
"""
Étape 1 (locale) : extrait tous les CELEX de règlements/directives UE cités dans les 69 codes français
(`db/legi_vigueur_cache.json`), puis (réseau) télécharge :
  - les statuts officiels CELLAR (`in_force`, `end_date`, `title_fr`) pour tous les CELEX manquants
  - les versions officielles ANGLAISES (`Accept-Language: en`) CELLAR XHTML des 28 grands textes UE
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
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.fetch_eu_opendata import FLAGSHIP_EU_ACTS, OUT_DIR as EU_DIR, SPARQL_URL

VIGUEUR_CACHE = PROJECT_ROOT / "db" / "legi_vigueur_cache.json"
EN_DIR = PROJECT_ROOT / "extracted" / "opendata" / "eu_cellar_en"
FR_CITED_LIST = EU_DIR / "fr_codes_cited_celex.json"

_GENERIC_EU_ACT_RE = re.compile(
    r"(r[eè]glement|directive)\s*(?:\([^)]+\)\s*)?(?:n[°o]\s*)?(\d{2,4})/(\d{1,5})(?:/(?:ue|ce|cee|euratom))?",
    re.IGNORECASE,
)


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


def extract_fr_cited_celex() -> list[str]:
    print("[EU-FR] Extraction des règlements/directives UE cités dans les 69 codes français VIGUEUR...", flush=True)
    arts = json.loads(VIGUEUR_CACHE.read_text(encoding="utf-8"))
    found: set[str] = set()
    for a in arts:
        txt = a.get("text") or ""
        if "directive" not in txt.lower() and "glement" not in txt.lower():
            continue
        for m in _GENERIC_EU_ACT_RE.finditer(txt):
            cx = _match_to_celex(m.group(1), m.group(2), m.group(3))
            if cx:
                found.add(cx)
    res = sorted(found)
    EU_DIR.mkdir(parents=True, exist_ok=True)
    FR_CITED_LIST.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(f"[EU-FR] {len(res):,} CELEX UE distincts cités dans les 69 codes français -> {FR_CITED_LIST.name}", flush=True)
    return res


def _sparql(query: str, timeout: int = 60) -> list[dict]:
    params = urllib.parse.urlencode({"query": query, "format": "application/sparql-results+json"})
    req = urllib.request.Request(
        f"{SPARQL_URL}?{params}",
        headers={"User-Agent": "LegiAuditEU/3.0", "Accept": "application/sparql-results+json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))["results"]["bindings"]


def fetch_missing_cellar_meta() -> None:
    celex_list = json.loads(FR_CITED_LIST.read_text(encoding="utf-8"))
    meta_file = EU_DIR / "celex_metadata_cache.json"
    meta: dict[str, dict] = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
    todo = sorted(c for c in celex_list if c not in meta)
    print(f"[EU-META] {len(todo):,} nouveaux CELEX (cités par les codes FR) à interroger dans CELLAR...", flush=True)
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
        time.sleep(0.12)
    meta_file.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    n_known = sum(1 for v in meta.values() if v.get("in_force") is not None)
    n_dead = sum(1 for v in meta.values() if v.get("in_force") is False)
    print(f"[EU-META] Cache mis à jour : {len(meta):,} CELEX ({n_known:,} statuts officiels, dont {n_dead:,} ABROGÉS)", flush=True)


def fetch_en_flagship_xhtmls() -> None:
    EN_DIR.mkdir(parents=True, exist_ok=True)
    for celex, short, pillar, label in FLAGSHIP_EU_ACTS:
        fr_path = EU_DIR / f"{celex}_{short}.xhtml"
        if not fr_path.exists() or fr_path.stat().st_size < 10_000:
            continue
        dest = EN_DIR / f"{celex}_{short}_EN.xhtml"
        if dest.exists() and dest.stat().st_size > 10_000:
            print(f"  [CACHE-EN] {dest.name} ({dest.stat().st_size:,} o)", flush=True)
            continue
        u = f"https://publications.europa.eu/resource/celex/{celex}"
        try:
            req = urllib.request.Request(
                u,
                headers={"User-Agent": "LegiAuditEU/3.0", "Accept": "application/xhtml+xml, text/html", "Accept-Language": "en"},
            )
            with urllib.request.urlopen(req, timeout=35) as r:
                raw = r.read()
            dest.write_bytes(raw)
            print(f"  [DL-EN] {dest.name} ({len(raw):,} o)", flush=True)
        except Exception as e:
            print(f"  [ERR-EN] {celex}_{short}: {e}", flush=True)
        time.sleep(0.2)


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("extract", "all"):
        extract_fr_cited_celex()
    if mode in ("fetch", "all"):
        fetch_missing_cellar_meta()
        fetch_en_flagship_xhtmls()
    return 0


if __name__ == "__main__":
    sys.exit(main())
