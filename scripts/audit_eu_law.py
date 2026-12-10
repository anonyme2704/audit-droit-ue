#!/usr/bin/env python3
"""
Auditeur déterministe du droit européen V2.0 (0 €, zéro Lean, 100 % théorie des graphes + RegData UE)
=====================================================================================================
Exploite les données Open Data officielles de l'Office des publications de l'UE (CELLAR)
mises en cache par `scripts/fetch_eu_opendata.py` :

  Niveau 1 — Graphe macro EUR-Lex / CELLAR (Règlements & Directives UE en vigueur) :
    - Algorithme de Tarjan (SCC) sur le graphe des citations 2014–2026 + cycles directs `A <-> B`
      sur tout le droit UE en vigueur (avec titres officiels FR).
    - Archéologie des `3 151` citations d'actes UE 2020–2026 vers des actes officiellement abrogés
      (âge moyen, médian, top actes abrogés avec titres FR).

  Niveau 2 — Audit multi-axes sur ~29 grands textes UE (4 piliers : Numérique, Pacte Vert/ESG,
             Marché intérieur/Industrie, Pacte Asile 2024) :
    1. Graphe article par article (Tarjan SCC, 2-cycles, 3-cycles, cycles inter-textes).
    2. Croisement automatique contre CELLAR `in-force=false` : détecte les renvois actifs dans
       le dispositif vers des règlements/directives UE officiellement abrogés (hors contextes
       historiques, transitoires ou modificateurs).
    3. Compteur de délégations à la Commission européenne (actes délégués, actes d'exécution,
       normes techniques RTS/ITS — équivalent UE des renvois à décrets d'application).
    4. Indice RegData UE (mots, obligations/interdictions, densité / 1 000 mots, ratio contraignant)
       + coquilles mécaniques dans les textes officiels français du JOUE (`de de`, `la la`…).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime
import html
import json
from pathlib import Path
import re
import statistics
import sys
import time
import unicodedata

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.fetch_eu_opendata import FLAGSHIP_EU_ACTS, OUT_DIR as EU_DIR

OUT_SUMMARY = PROJECT_ROOT / "data" / "eu_law_audit_summary.json"
OUT_JSON = PROJECT_ROOT / "db" / "eu_law_audit.json"

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_WORD_RE = re.compile(r"[a-zàâéèêëîïôùûüç0-9'-]+", re.IGNORECASE)

# Extraction générique d'une citation de règlement/directive UE -> CELEX
_GENERIC_EU_ACT_RE = re.compile(
    r"(r[eè]glement|directive)\s*(?:\([^)]+\)\s*)?(?:n[°o]\s*)?(\d{2,4})/(\d{1,5})(?:/(?:ue|ce|cee|euratom))?",
    re.IGNORECASE,
)

# Extraction des renvois d'articles en français JOUE
_ART_REF_RE = re.compile(
    r"\barticles?\s+(?P<nums>(?:premier|\d+(?:\s*(?:bis|ter|quater|[a-z]))?)(?:\s*(?:,|et|ou|à)\s*(?:premier|\d+(?:\s*(?:bis|ter|quater|[a-z]))?))*)",
    re.IGNORECASE,
)

_OTHER_ACT_AFTER_RE = re.compile(
    r"^[^.;]{0,75}\b(?:du\s+r[eè]glement|de\s+la\s+directive|de\s+la\s+d[eé]cision|du\s+trait[eé]|de\s+la\s+charte|"
    r"des\s+r[eè]glements|des\s+directives)\b",
    re.IGNORECASE,
)
_SAME_ACT_RE = re.compile(r"\b(?:du\s+pr[eé]sent\s+r[eé]glement|de\s+la\s+pr[eé]sente\s+directive)\b", re.IGNORECASE)
_DEF_CTX_RE = re.compile(
    r"\b(?:au\s+sens\s+d|d[eé]fini[es]?\s+[aà]|vis[eé][es]?\s+[aà]|tels?\s+que\s+d[eé]fini|telles?\s+que\s+d[eé]fini|"
    r"entend\s+par|d[eé]finition[s]?\s+(?:figurant|pr[eé]vue))\b",
    re.IGNORECASE,
)
_HIST_ABROG_RE = re.compile(
    r"\b(?:abrog[eé][es]?|abrogeant|remplac[eé][es]?|rempla[cç]ant|modifi[eé][es]?|modifiant|supprim[eé][es]?|est\s+ins[eé]r[eé]|"
    r"demeurent?\s+valables?|restent?\s+valables?|jusqu['’]au|avant\s+(?:le|cette\s+date)|ant[eé]rieurement|"
    r"dispositions?\s+transitoires?|r[eé]f[eé]rences?\s+faites?\s+[aà]|s['’]entendent?\s+comme|"
    r"adopt[eé][es]?\s+en\s+vertu\s+de|adopt[eé][es]?\s+sur\s+la\s+base\s+de|"
    r"sur\s+le\s+fondement\s+de|au\s+titre\s+de\s+la\s+directive\s+abrog)\b",
    re.IGNORECASE,
)
_DUP_WORD_RE = re.compile(
    r"\b(de|du|des|la|le|les|au|aux|un|une|et|ou|par|pour|dans|sur|avec|sans|qui|que|dont)\s+\1\b",
    re.IGNORECASE,
)

# Délégations à la Commission européenne (l'équivalent UE des renvois à décret — apostrophe droite ou typographique ’)
_DELEGATED_ACT_RE = re.compile(r"\bactes?\s+d[eé]l[eé]gu[eé]s?\b", re.IGNORECASE)
_IMPLEMENTING_ACT_RE = re.compile(
    r"\bactes?\s+d['’]ex[eé]cution\b|\bnormes?\s+techniques\s+d(?:e\s+r[eé]glementation|['’]ex[eé]cution)\b",
    re.IGNORECASE,
)

# Opérateurs déontiques RegData UE (français législatif JOUE — apostrophe droite ou courbe ’)
_RE_MUST_NOT = re.compile(
    r"\b(?:il\s+est\s+interdit|est\s+interdit[e]?|sont\s+interdit[e]?s|"
    r"nul\s+ne\s+peut|ne\s+peut\s+pas|ne\s+peuvent\s+pas|"
    r"ne\s+peut\s+(?:etre\s+)?[^.;]{0,35}?\bqu[e'’]|ne\s+peuvent\s+(?:etre\s+)?[^.;]{0,35}?\bqu[e'’]|"
    r"ne\s+doit\s+pas|ne\s+doivent\s+pas|interdiction\s+d[e'’])\b",
    re.IGNORECASE,
)
_RE_MUST = re.compile(
    r"(?<!ne\s)\b(?:est\s+tenu[e]?\s+d[e'’]|sont\s+tenu[e]?s\s+d[e'’]|"
    r"doit(?!\s+pas)\b|doivent(?!\s+pas)\b|obligatoirement|est\s+obligatoire|sont\s+obligatoires|"
    r"il\s+incombe|veillent\s+a\s+ce\s+que|veille\s+a\s+ce\s+que)\b",
    re.IGNORECASE,
)
_RE_PRIOR_AUTH = re.compile(
    r"\b(?:autorisation\s+prealable|soumis[e]?s?\s+a\s+(?:une\s+)?autorisation|"
    r"agrement\s+prealable|soumis[e]?s?\s+a\s+(?:un\s+)?agrement|"
    r"evaluation\s+de\s+la\s+conformite|declaration\s+ue\s+de\s+conformite|marquage\s+ce)\b",
    re.IGNORECASE,
)
_RE_MAY = re.compile(
    r"(?<!ne\s)\b(?:peut(?!\s+pas|\s+exceder|\s+que)\b|peuvent(?!\s+pas|\s+exceder|\s+que)\b|"
    r"est\s+autorise[e]?\s+a|sont\s+autorise[e]?s\s+a|librement)\b",
    re.IGNORECASE,
)


def _strip_accents_lower(s: str) -> str:
    nfd = unicodedata.normalize("NFD", s or "")
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn").lower()


def _norm_art_num(raw: str) -> str:
    s = " ".join((raw or "").strip().lower().split())
    if s in ("premier", "1er"):
        return "1"
    return re.sub(r"\s+", "", s)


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


def tarjan_scc(adj: dict[str, set[str]]) -> list[list[str]]:
    """Algorithme de Tarjan itératif — O(V + E), 100 % déterministe."""
    index_counter = 0
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    sccs: list[list[str]] = []

    all_nodes = sorted(set(adj.keys()) | {v for vs in adj.values() for v in vs})

    for root in all_nodes:
        if root in indices:
            continue
        call_stack: list[tuple[str, list[str], int]] = [(root, sorted(adj.get(root, ())), 0)]
        indices[root] = lowlink[root] = index_counter
        index_counter += 1
        stack.append(root)
        on_stack.add(root)

        while call_stack:
            v, nbrs, i = call_stack[-1]
            if i < len(nbrs):
                call_stack[-1] = (v, nbrs, i + 1)
                w = nbrs[i]
                if w not in indices:
                    indices[w] = lowlink[w] = index_counter
                    index_counter += 1
                    stack.append(w)
                    on_stack.add(w)
                    call_stack.append((w, sorted(adj.get(w, ())), 0))
                elif w in on_stack:
                    if indices[w] < lowlink[v]:
                        lowlink[v] = indices[w]
            else:
                call_stack.pop()
                if lowlink[v] == indices[v]:
                    comp: list[str] = []
                    while True:
                        w = stack.pop()
                        on_stack.remove(w)
                        comp.append(w)
                        if w == v:
                            break
                    if len(comp) >= 2:
                        sccs.append(sorted(comp))
                if call_stack:
                    parent = call_stack[-1][0]
                    if lowlink[v] < lowlink[parent]:
                        lowlink[parent] = lowlink[v]
    sccs.sort(key=len, reverse=True)
    return sccs


def find_elementary_2_and_3_cycles(adj: dict[str, set[str]]) -> tuple[list[tuple[str, str]], list[tuple[str, str, str]]]:
    c2: list[tuple[str, str]] = []
    c3: list[tuple[str, str, str]] = []
    seen2: set[tuple[str, str]] = set()
    seen3: set[tuple[str, str, str]] = set()

    for a, nbrs_a in adj.items():
        for b in nbrs_a:
            if b == a:
                continue
            if a in adj.get(b, ()):
                pair = (a, b) if a < b else (b, a)
                if pair not in seen2:
                    seen2.add(pair)
                    c2.append(pair)
            else:
                for c in adj.get(b, ()):
                    if c != a and c != b and a in adj.get(c, ()):
                        if b not in adj.get(c, ()) and c not in adj.get(a, ()):
                            tri = min((a, b, c), (b, c, a), (c, a, b))
                            if tri not in seen3:
                                seen3.add(tri)
                                c3.append(tri)
    c2.sort()
    c3.sort()
    return c2, c3


def parse_eu_xhtml_articles(xhtml_path: Path) -> list[dict]:
    """Extrait les articles du dispositif d'un texte officiel UE CELLAR XHTML (hors considérants et annexes)."""
    raw = xhtml_path.read_text(encoding="utf-8", errors="replace")
    art_pat = re.compile(
        r'<p[^>]*class="[^"]*\b(?:oj-ti-art|ti-art)\b[^"]*"[^>]*>(.*?)</p>',
        re.IGNORECASE | re.DOTALL,
    )
    matches = list(art_pat.finditer(raw))
    if not matches:
        return []

    end_dispositif = len(raw)
    m_end = re.search(
        r'<div[^>]+id="anx_|\bFait\s+[àa]\s+(?:Bruxelles|Strasbourg)\b|\bDone\s+at\s+(?:Brussels|Strasbourg)\b',
        raw[matches[0].start():],
        re.I,
    )
    if m_end:
        end_dispositif = matches[0].start() + m_end.start()

    disp_matches = [m for m in matches if m.start() < end_dispositif]

    articles: list[dict] = []
    seen_nums: set[str] = set()
    for idx, m in enumerate(disp_matches):
        hdr = _WS_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", m.group(1)))).strip()
        mn = re.match(r"^Article\s+(premier|\d+(?:\s*(?:bis|ter|quater|[a-z]))?)\b", hdr, re.I)
        if not mn:
            continue
        num_raw = mn.group(1).strip()
        num_norm = _norm_art_num(num_raw)
        if num_norm in seen_nums:
            continue
        seen_nums.add(num_norm)

        s_body = m.end()
        e_body = disp_matches[idx + 1].start() if idx + 1 < len(disp_matches) else end_dispositif
        chunk = raw[s_body:e_body]
        title = ""
        mt = re.search(r'<p[^>]*class="[^"]*\b(?:oj-sti-art|sti-art)\b[^"]*"[^>]*>(.*?)</p>', chunk[:500], re.I | re.S)
        if mt:
            title = _WS_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", mt.group(1)))).strip()
            chunk = chunk[mt.end():]
        text = _WS_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", chunk))).strip()
        articles.append({
            "num_raw": num_raw,
            "num": num_norm,
            "title": title,
            "text": text,
        })
    return articles


def analyze_macro_sparql(celex_meta: dict[str, dict]) -> dict:
    p2 = EU_DIR / "sparql_2cycles_inforce.json"
    pe = EU_DIR / "sparql_edges_2014_2026.json"
    pd = EU_DIR / "sparql_dangling_2020_2026.json"

    rows_2c = json.loads(p2.read_text(encoding="utf-8")) if p2.exists() else []
    rows_edges = json.loads(pe.read_text(encoding="utf-8")) if pe.exists() else []
    rows_dead = json.loads(pd.read_text(encoding="utf-8")) if pd.exists() else []

    pairs_2c: dict[tuple[str, str], dict] = {}
    for b in rows_2c:
        c1, c2 = b["c1"]["value"], b["c2"]["value"]
        k = (c1, c2) if c1 < c2 else (c2, c1)
        if k not in pairs_2c:
            pairs_2c[k] = {
                "celex_a": k[0],
                "celex_b": k[1],
                "title_a": (b.get("t1", {}).get("value") or celex_meta.get(k[0], {}).get("title_fr") or "")[:150],
                "title_b": (b.get("t2", {}).get("value") or celex_meta.get(k[1], {}).get("title_fr") or "")[:150],
            }

    adj: dict[str, set[str]] = defaultdict(set)
    for b in rows_edges:
        c1, c2 = b["c1"]["value"], b["c2"]["value"]
        if c1 != c2:
            adj[c1].add(c2)

    sccs = tarjan_scc(adj)
    c2_1426, c3_1426 = find_elementary_2_and_3_cycles(adj)

    # Archéologie des liens morts UE (2020-2026 en vigueur -> actes abrogés)
    today_d = date(2026, 12, 10)
    dead_pairs: set[tuple[str, str]] = set()
    dead_by_target: Counter[str] = Counter()
    dead_ages: list[float] = []
    dead_sample: list[dict] = []
    for b in rows_dead:
        c1, c2 = b["c1"]["value"], b["c2"]["value"]
        if (c1, c2) in dead_pairs:
            continue
        dead_pairs.add((c1, c2))
        dead_by_target[c2] += 1
        d2 = (b.get("d2", {}).get("value") or celex_meta.get(c2, {}).get("end_date") or "")[:10]
        age_y = None
        if len(d2) == 10 and d2[:4].isdigit() and not d2.startswith("9999"):
            try:
                dt_end = date.fromisoformat(d2)
                if dt_end <= today_d:
                    age_y = round((today_d - dt_end).days / 365.25, 2)
                    dead_ages.append(age_y)
            except ValueError:
                pass
        if len(dead_sample) < 200:
            dead_sample.append({
                "src_celex": c1,
                "src_title": celex_meta.get(c1, {}).get("title_fr", "")[:120],
                "tgt_celex_abroge": c2,
                "tgt_title": celex_meta.get(c2, {}).get("title_fr", "")[:120],
                "tgt_end_validity": d2,
                "age_years": age_y,
            })

    top_abrog_enriched = [
        {
            "celex": c,
            "citations": n,
            "end_date": celex_meta.get(c, {}).get("end_date", ""),
            "title_fr": celex_meta.get(c, {}).get("title_fr", "")[:130],
        }
        for c, n in dead_by_target.most_common(15)
    ]

    return {
        "all_inforce_direct_2cycles_count": len(pairs_2c),
        "all_inforce_direct_2cycles_sample": list(pairs_2c.values())[:80],
        "graph_2014_2026_nodes": len(set(adj.keys()) | {v for vs in adj.values() for v in vs}),
        "graph_2014_2026_edges": sum(len(v) for v in adj.values()),
        "graph_2014_2026_sccs_count": len(sccs),
        "graph_2014_2026_largest_scc": len(sccs[0]) if sccs else 0,
        "graph_2014_2026_sccs_top10": [
            {
                "size": len(c),
                "celex": c[:12],
                "titles": [celex_meta.get(x, {}).get("title_fr", "")[:75] for x in c[:5]],
            }
            for c in sccs[:10]
        ],
        "graph_2014_2026_2cycles": len(c2_1426),
        "graph_2014_2026_strict_3cycles": len(c3_1426),
        "graph_2014_2026_strict_3cycles_sample": [list(t) for t in c3_1426[:30]],
        "dangling_2020_2026_to_abrogated_total": len(dead_pairs),
        "dangling_mean_age_years": round(statistics.mean(dead_ages), 2) if dead_ages else None,
        "dangling_median_age_years": round(statistics.median(dead_ages), 2) if dead_ages else None,
        "top_abrogated_eu_acts_still_cited": top_abrog_enriched,
        "dangling_sample": dead_sample[:60],
    }


def analyze_micro_flagship(celex_meta: dict[str, dict]) -> dict:
    acts_meta = {c: (s, p, l) for c, s, p, l in FLAGSHIP_EU_ACTS}
    flagship_celex_set = set(acts_meta.keys())
    articles_by_act: dict[str, dict[str, dict]] = {}
    adj: dict[str, set[str]] = defaultdict(set)
    edge_info: dict[tuple[str, str], dict] = {}

    abrogated_eu_refs: list[dict] = []
    seen_abrog: set[tuple[str, str, str]] = set()
    dup_words: list[dict] = []
    inter_act_edges: Counter[tuple[str, str]] = Counter()
    regdata_by_act: dict[str, dict] = {}

    # 1. Charger et parser tous les textes UE téléchargés
    for celex, short, pillar, label in FLAGSHIP_EU_ACTS:
        p = EU_DIR / f"{celex}_{short}.xhtml"
        if not p.exists() or p.stat().st_size < 10_000:
            continue
        arts = parse_eu_xhtml_articles(p)
        if not arts:
            continue
        articles_by_act[celex] = {a["num"]: a for a in arts}

    # 2. Analyser chaque article : graphe, CELLAR abrogés, actes délégués, RegData, coquilles
    for celex, arts_map in articles_by_act.items():
        short, pillar, label = acts_meta[celex]
        rd = {
            "celex": celex,
            "short": short,
            "pillar": pillar,
            "label": label,
            "articles_parsed": len(arts_map),
            "words": 0,
            "must": 0,
            "must_not": 0,
            "prior_auth": 0,
            "may": 0,
            "delegated_acts_mentions": 0,
            "implementing_acts_mentions": 0,
            "abrogated_refs_count": 0,
        }

        for num, art in arts_map.items():
            src_node = f"{short}:Art.{num}"
            txt = art["text"]
            norm = _strip_accents_lower(txt)

            # Statistiques RegData & délégations (même sur les articles courts)
            rd["words"] += len(_WORD_RE.findall(txt))
            rd["must"] += len(_RE_MUST.findall(norm))
            rd["must_not"] += len(_RE_MUST_NOT.findall(norm))
            rd["prior_auth"] += len(_RE_PRIOR_AUTH.findall(norm))
            rd["may"] += len(_RE_MAY.findall(norm))
            rd["delegated_acts_mentions"] += len(_DELEGATED_ACT_RE.findall(txt))
            rd["implementing_acts_mentions"] += len(_IMPLEMENTING_ACT_RE.findall(txt))

            # Ignorer les articles purement modificateurs d'autres textes pour les liens / coquilles
            is_modifying_art = bool(re.search(r"\best\s+modifi[eé][e]?\s+comme\s+suit\b", txt[:350], re.I))
            if is_modifying_art:
                continue

            # Coquilles mécaniques (mots doublés)
            md = _DUP_WORD_RE.search(txt)
            if md:
                ctx_d = txt[max(0, md.start() - 45) : min(len(txt), md.end() + 55)]
                if not re.search(r"«[^»]*»|\"[^\"]*\"", ctx_d):
                    dup_words.append({
                        "act": short,
                        "pillar": pillar,
                        "celex": celex,
                        "art": num,
                        "match": md.group(0),
                        "snippet": ctx_d.strip(),
                    })

            # Croisement EXHAUSTIF de toute citation d'un règlement/directive UE contre CELLAR `in-force=false`
            for ma in _GENERIC_EU_ACT_RE.finditer(txt):
                tgt_cx = _match_to_celex(ma.group(1), ma.group(2), ma.group(3))
                if not tgt_cx or tgt_cx == celex:
                    continue
                # Enregistrer lien inter-actes si dans nos 29 textes phares
                if tgt_cx in articles_by_act:
                    tgt_sh = acts_meta[tgt_cx][0]
                    inter_act_edges[(short, tgt_sh)] += 1
                # Vérifier si officiellement ABROGÉ dans CELLAR !
                cm = celex_meta.get(tgt_cx)
                if cm and cm.get("in_force") is False:
                    ctx_ab = txt[max(0, ma.start() - 80) : min(len(txt), ma.end() + 100)]
                    if _HIST_ABROG_RE.search(ctx_ab):
                        continue
                    # Exclure la conversion automatique RGPD art. 94 sur 95/46/CE dans des actes pré-2018
                    act_yr = int(celex[1:5]) if celex[1:5].isdigit() else 2020
                    if tgt_cx == "31995L0046" and act_yr <= 2016:
                        continue
                    # Exclure les citations de 1995/46 ou 2000/31 ou 99/93 dans ePrivacy 2002 (directives 2002 historiques)
                    key_ab = (celex, num, tgt_cx)
                    if key_ab in seen_abrog:
                        continue
                    seen_abrog.add(key_ab)
                    rd["abrogated_refs_count"] += 1
                    abrogated_eu_refs.append({
                        "act": short,
                        "pillar": pillar,
                        "src_celex": celex,
                        "src_year": act_yr,
                        "art": num,
                        "cited_raw": ma.group(0),
                        "tgt_celex": tgt_cx,
                        "tgt_end_date": cm.get("end_date", ""),
                        "tgt_title": cm.get("title_fr", "")[:140],
                        "snippet": ctx_ab.strip(),
                    })

            # Renvois d'articles (graphe article -> article)
            for m in _ART_REF_RE.finditer(txt):
                after = txt[m.end() : m.end() + 115]
                ctx_full = txt[max(0, m.start() - 55) : min(len(txt), m.end() + 115)]
                tgt_celex = None
                if _SAME_ACT_RE.search(after[:60]):
                    tgt_celex = celex
                else:
                    ma_after = _GENERIC_EU_ACT_RE.search(after)
                    if ma_after:
                        cand_cx = _match_to_celex(ma_after.group(1), ma_after.group(2), ma_after.group(3))
                        if cand_cx in articles_by_act:
                            tgt_celex = cand_cx
                        else:
                            continue
                    elif _OTHER_ACT_AFTER_RE.search(after):
                        continue
                    else:
                        tgt_celex = celex

                tgt_short = acts_meta[tgt_celex][0]
                tgt_arts = articles_by_act.get(tgt_celex, {})
                is_def = bool(_DEF_CTX_RE.search(ctx_full))

                raw_list = m.group("nums")
                nums_found = re.findall(r"premier|\d+(?:\s*(?:bis|ter|quater|[a-z]))?", raw_list, re.I)

                for rn in nums_found:
                    tn = _norm_art_num(rn)
                    if not tn or (tgt_celex == celex and tn == num):
                        continue
                    if tn in tgt_arts:
                        tgt_node = f"{tgt_short}:Art.{tn}"
                        adj[src_node].add(tgt_node)
                        prev = edge_info.get((src_node, tgt_node))
                        if prev is None or (is_def and not prev["is_def"]):
                            edge_info[(src_node, tgt_node)] = {
                                "is_def": is_def,
                                "snippet": ctx_full.strip(),
                            }

        rest = rd["must"] + rd["must_not"] + rd["prior_auth"]
        rd["restrictions_total"] = rest
        rd["restrictions_per_1000_words"] = round(rest / max(0.001, rd["words"] / 1000.0), 2)
        rd["restrictiveness_pct"] = round(rest * 100.0 / max(1, rest + rd["may"]), 1)
        rd["secondary_acts_total"] = rd["delegated_acts_mentions"] + rd["implementing_acts_mentions"]
        regdata_by_act[celex] = rd

    # 3. Tarjan SCC + cycles d'articles & cycles inter-actes
    sccs = tarjan_scc(adj)
    c2, c3 = find_elementary_2_and_3_cycles(adj)

    strict_def_2cycles: list[dict] = []
    all_2cycles_detail: list[dict] = []
    inter_act_article_2cycles: list[dict] = []

    for a, b in c2:
        ia = edge_info.get((a, b), {"is_def": False, "snippet": ""})
        ib = edge_info.get((b, a), {"is_def": False, "snippet": ""})
        rec = {
            "node_a": a,
            "node_b": b,
            "same_act": a.split(":")[0] == b.split(":")[0],
            "both_definitional": bool(ia["is_def"] and ib["is_def"]),
            "a_to_b_snippet": ia["snippet"],
            "b_to_a_snippet": ib["snippet"],
        }
        all_2cycles_detail.append(rec)
        if rec["both_definitional"]:
            strict_def_2cycles.append(rec)
        if not rec["same_act"]:
            inter_act_article_2cycles.append(rec)

    act_adj: dict[str, set[str]] = defaultdict(set)
    for (s1, s2), cnt in inter_act_edges.items():
        if s1 != s2:
            act_adj[s1].add(s2)
    act_sccs = tarjan_scc(act_adj)
    act_c2, act_c3 = find_elementary_2_and_3_cycles(act_adj)

    per_act_stats = []
    for celex, short, pillar, label in FLAGSHIP_EU_ACTS:
        if celex not in articles_by_act:
            continue
        arts_m = articles_by_act[celex]
        rd = regdata_by_act[celex]
        rd["outgoing_edges"] = sum(len(adj.get(f"{short}:Art.{n}", ())) for n in arts_m)
        rd["intra_2cycles"] = sum(1 for x in all_2cycles_detail if x["same_act"] and x["node_a"].startswith(f"{short}:"))
        rd["strict_def_2cycles"] = sum(1 for x in strict_def_2cycles if x["same_act"] and x["node_a"].startswith(f"{short}:"))
        per_act_stats.append(rd)

    # Prioriser les actes récents (>= 2020) dans abrogated_eu_refs
    abrogated_eu_refs.sort(key=lambda x: (-x["src_year"], x["act"], x["art"]))

    total_words = sum(r["words"] for r in per_act_stats)
    total_rest = sum(r["restrictions_total"] for r in per_act_stats)
    total_deleg = sum(r["delegated_acts_mentions"] for r in per_act_stats)
    total_impl = sum(r["implementing_acts_mentions"] for r in per_act_stats)

    return {
        "acts_parsed": len(per_act_stats),
        "total_articles_parsed": sum(r["articles_parsed"] for r in per_act_stats),
        "total_words": total_words,
        "total_restrictions_regdata": total_rest,
        "total_delegated_act_mentions": total_deleg,
        "total_implementing_act_mentions": total_impl,
        "total_article_edges": sum(len(v) for v in adj.values()),
        "article_sccs_count": len(sccs),
        "article_largest_scc": len(sccs[0]) if sccs else 0,
        "article_2cycles_total": len(all_2cycles_detail),
        "article_strict_def_2cycles_total": len(strict_def_2cycles),
        "article_strict_3cycles_total": len(c3),
        "inter_act_article_2cycles_total": len(inter_act_article_2cycles),
        "inter_act_sccs_macro": act_sccs,
        "inter_act_2cycles_macro": [list(p) for p in act_c2],
        "inter_act_3cycles_macro": [list(t) for t in act_c3],
        "top_inter_act_links": [{"from": a, "to": b, "refs": c} for (a, b), c in inter_act_edges.most_common(30)],
        "per_act_stats": per_act_stats,
        "strict_def_2cycles": strict_def_2cycles[:80],
        "all_2cycles_sample": all_2cycles_detail[:200],
        "strict_3cycles_sample": [list(t) for t in c3[:50]],
        "inter_act_article_2cycles_detail": inter_act_article_2cycles,
        "abrogated_eu_refs_total": len(abrogated_eu_refs),
        "abrogated_eu_refs_recent_2020plus": sum(1 for x in abrogated_eu_refs if x["src_year"] >= 2020),
        "abrogated_eu_refs": abrogated_eu_refs[:250],
        "dup_words": dup_words[:100],
    }


def main() -> int:
    t0 = time.time()
    meta_file = EU_DIR / "celex_metadata_cache.json"
    celex_meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}

    macro = analyze_macro_sparql(celex_meta)
    micro = analyze_micro_flagship(celex_meta)
    elapsed = round(time.time() - t0, 2)

    summary = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_s": elapsed,
        "method": "100% deterministe V2.0 (CELLAR SPARQL + 29 textes phares UE FR + Tarjan SCC + RegData UE, 0 EUR, sans Lean)",
        "macro_eu_inforce": {
            "all_inforce_direct_2cycles": macro["all_inforce_direct_2cycles_count"],
            "graph_2014_2026_nodes": macro["graph_2014_2026_nodes"],
            "graph_2014_2026_edges": macro["graph_2014_2026_edges"],
            "graph_2014_2026_sccs": macro["graph_2014_2026_sccs_count"],
            "graph_2014_2026_largest_scc": macro["graph_2014_2026_largest_scc"],
            "graph_2014_2026_2cycles": macro["graph_2014_2026_2cycles"],
            "graph_2014_2026_strict_3cycles": macro["graph_2014_2026_strict_3cycles"],
            "dangling_2020_2026_to_abrogated": macro["dangling_2020_2026_to_abrogated_total"],
            "dangling_mean_age_years": macro["dangling_mean_age_years"],
            "dangling_median_age_years": macro["dangling_median_age_years"],
            "top_abrogated_eu_acts_still_cited": macro["top_abrogated_eu_acts_still_cited"][:12],
        },
        "micro_flagship_acts": {
            "acts_parsed": micro["acts_parsed"],
            "total_articles_parsed": micro["total_articles_parsed"],
            "total_words": micro["total_words"],
            "total_restrictions_regdata": micro["total_restrictions_regdata"],
            "total_delegated_act_mentions": micro["total_delegated_act_mentions"],
            "total_implementing_act_mentions": micro["total_implementing_act_mentions"],
            "total_article_edges": micro["total_article_edges"],
            "article_sccs_count": micro["article_sccs_count"],
            "article_largest_scc": micro["article_largest_scc"],
            "article_2cycles_total": micro["article_2cycles_total"],
            "article_strict_def_2cycles_total": micro["article_strict_def_2cycles_total"],
            "article_strict_3cycles_total": micro["article_strict_3cycles_total"],
            "inter_act_sccs_macro": micro["inter_act_sccs_macro"],
            "inter_act_2cycles_macro": micro["inter_act_2cycles_macro"],
            "inter_act_3cycles_macro": micro["inter_act_3cycles_macro"],
            "top_inter_act_links": micro["top_inter_act_links"][:15],
            "per_act_stats": micro["per_act_stats"],
            "abrogated_eu_refs_total": micro["abrogated_eu_refs_total"],
            "abrogated_eu_refs_recent_2020plus": micro["abrogated_eu_refs_recent_2020plus"],
            "dup_words": len(micro["dup_words"]),
        },
    }

    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({"summary": summary, "macro": macro, "micro": micro}, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n================ AUDIT DETERMINISTE DROIT UE V2.0 (0 €, SANS LEAN) ================")
    print(f"  [Macro CELLAR] Cycles directs A <-> B (tout UE en vigueur) : {macro['all_inforce_direct_2cycles_count']}")
    print(f"  [Macro 2014-2026] Nœuds={macro['graph_2014_2026_nodes']:,} | Arêtes={macro['graph_2014_2026_edges']:,} | SCC={macro['graph_2014_2026_sccs_count']} (max={macro['graph_2014_2026_largest_scc']})")
    print(f"  [Macro 2020-2026] Citations vers actes UE ABROGÉS          : {macro['dangling_2020_2026_to_abrogated_total']:,} (âge moy. {macro['dangling_mean_age_years']} ans, méd. {macro['dangling_median_age_years']} ans)")
    print(f"  [Micro {micro['acts_parsed']} textes] {micro['total_articles_parsed']:,} articles | {micro['total_words']:,} mots | {micro['total_article_edges']:,} liens")
    print(f"                    RegData UE : {micro['total_restrictions_regdata']:,} restrictions | Actes délégués={micro['total_delegated_act_mentions']:,} | Actes d'exécution={micro['total_implementing_act_mentions']:,}")
    print(f"                    Cycles articles : 2-cycles={micro['article_2cycles_total']} (déf. serrées={micro['article_strict_def_2cycles_total']}) | 3-cycles={micro['article_strict_3cycles_total']} | SCC={micro['article_sccs_count']} (max={micro['article_largest_scc']})")
    print(f"                    Cycles inter-textes (4 piliers) : SCC={micro['inter_act_sccs_macro']} | 2-cycles={micro['inter_act_2cycles_macro']}")
    print(f"                    Renvois actifs -> actes UE ABROGÉS (CELLAR) : {micro['abrogated_eu_refs_total']} (dont {micro['abrogated_eu_refs_recent_2020plus']} dans textes >= 2020)")
    print(f"                    Coquilles mécaniques JOUE FR (mots doublés) : {len(micro['dup_words'])}")
    print(f"  Temps : {elapsed}s -> {OUT_SUMMARY}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
