#!/usr/bin/env python3
"""
Auditeur déterministe du droit européen (0 €, zéro Lean, 100 % théorie des graphes)
===================================================================================
Exploite les données Open Data officielles de l'Office des publications de l'UE (CELLAR)
mises en cache par `scripts/fetch_eu_opendata.py` :

  Niveau 1 — Graphe macro EUR-Lex / CELLAR (Règlements & Directives UE en vigueur) :
    - Algorithme de Tarjan (composantes fortement connexes — SCC) sur le graphe des citations
      2014–2026 (`13 489` arêtes) + cycles directs `A <-> B` sur tout le droit UE en vigueur.
    - Extraction des triangles (`A -> B -> C -> A`) et chaînes circulaires entre actes UE.
    - Recensement des actes UE 2020–2026 en vigueur citant un acte officiellement abrogé (`in-force=false`).

  Niveau 2 — Graphe article par article (11 textes phares UE : RGPD, AI Act, DSA, DMA,
             Data Act, DGA, NIS2, CRA, DORA, MiCA, eIDAS) :
    - Parsing déterministe de chaque article (hors considérants / annexes).
    - Graphe intra-acte (`article X du présent règlement`) ET inter-actes
      (`article Y du règlement (UE) 2016/679`, `directive (UE) 2022/2555`…).
    - Tarjan SCC + détection des cycles stricts `A <-> B` et `A -> B -> C -> A`
      (avec isolation des **définitions circulaires** : `au sens de`, `défini à`).
    - Détection des renvois vers des **numéros d'articles inexistants** dans les 11 textes
      et des **coquilles mécaniques** (`de de`, `la la`, `le le`…) dans les textes officiels FR du JOUE.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
import html
import json
from pathlib import Path
import re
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

# Numéros de règlements / directives UE pour les liens inter-actes (ex. "2016/679", "910/2014")
ACT_REF_PATTERNS: dict[str, re.Pattern] = {
    "32016R0679": re.compile(r"r[eè]glement\s*\(ue\)\s*(?:n°\s*)?2016/679", re.I),
    "32024R1689": re.compile(r"r[eè]glement\s*\(ue\)\s*(?:n°\s*)?2024/1689", re.I),
    "32022R2065": re.compile(r"r[eè]glement\s*\(ue\)\s*(?:n°\s*)?2022/2065", re.I),
    "32022R1925": re.compile(r"r[eè]glement\s*\(ue\)\s*(?:n°\s*)?2022/1925", re.I),
    "32023R2854": re.compile(r"r[eè]glement\s*\(ue\)\s*(?:n°\s*)?2023/2854", re.I),
    "32022R0868": re.compile(r"r[eè]glement\s*\(ue\)\s*(?:n°\s*)?2022/868", re.I),
    "32022L2555": re.compile(r"directive\s*\(ue\)\s*(?:n°\s*)?2022/2555", re.I),
    "32024R2847": re.compile(r"r[eè]glement\s*\(ue\)\s*(?:n°\s*)?2024/2847", re.I),
    "32022R2554": re.compile(r"r[eè]glement\s*\(ue\)\s*(?:n°\s*)?2022/2554", re.I),
    "32023R1114": re.compile(r"r[eè]glement\s*\(ue\)\s*(?:n°\s*)?2023/1114", re.I),
    "32014R0910": re.compile(r"r[eè]glement\s*\(ue\)\s*(?:n°\s*)?910/2014", re.I),
}

# Anciennes directives UE abrogées célèbres
ABROGATED_EU_DIRECTIVES: list[tuple[str, str, re.Pattern]] = [
    ("95/46/CE (abrogée par RGPD 2018)", "31995L0046", re.compile(r"directive\s+95/46/ce", re.I)),
    ("2016/1148 NIS1 (abrogée par NIS2 2024)", "32016L1148", re.compile(r"directive\s*\(ue\)\s*2016/1148", re.I)),
    ("1999/93/CE (abrogée par eIDAS 2016)", "31999L0093", re.compile(r"directive\s+1999/93/ce", re.I)),
]

# Extraction des renvois d'articles en français JOUE :
#   "article 6", "articles 12 et 13", "article 5, paragraphe 1, du règlement (UE) 2016/679"
_ART_REF_RE = re.compile(
    r"\barticles?\s+(?P<nums>(?:premier|\d+(?:\s*(?:bis|ter|quater|[a-z]))?)(?:\s*(?:,|et|ou|à)\s*(?:premier|\d+(?:\s*(?:bis|ter|quater|[a-z]))?))*)",
    re.IGNORECASE,
)

# Fenêtre après un renvoi d'article pour savoir s'il vise un autre texte UE (sinon intra-acte)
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
_HIST_RE = re.compile(r"\b(?:abrog[eé][es]?|remplac[eé][es]?|modifi[eé][es]?|supprim[eé][es]?|est\s+ins[eé]r[eé])\b", re.IGNORECASE)
_DUP_WORD_RE = re.compile(
    r"\b(de|du|des|la|le|les|au|aux|un|une|et|ou|par|pour|dans|sur|avec|sans|qui|que|dont)\s+\1\b",
    re.IGNORECASE,
)


def _norm_art_num(raw: str) -> str:
    s = " ".join((raw or "").strip().lower().split())
    if s in ("premier", "1er"):
        return "1"
    s = re.sub(r"\s+", "", s)
    return s


def tarjan_scc(adj: dict[str, set[str]]) -> list[list[str]]:
    """Algorithme de Tarjan itératif — O(V + E), 100 % déterministe, sans limite de récursion."""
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
                        # Exclure les triangles dont une paire est déjà un 2-cycle
                        if b not in adj.get(c, ()) and c not in adj.get(a, ()):
                            # Forme canonique (rotation commençant par le plus petit nœud)
                            tri = min((a, b, c), (b, c, a), (c, a, b))
                            if tri not in seen3:
                                seen3.add(tri)
                                c3.append(tri)
    c2.sort()
    c3.sort()
    return c2, c3


def parse_eu_xhtml_articles(xhtml_path: Path) -> list[dict]:
    """
    Extrait les articles du dispositif d'un texte officiel UE CELLAR XHTML
    (s'arrête proprement avant `Fait à Bruxelles / Strasbourg` et les Annexes).
    """
    raw = xhtml_path.read_text(encoding="utf-8", errors="replace")
    # Couper avant les annexes ou la formule finale ("Fait à Bruxelles," / "ANNEXE I")
    # Repérer le premier <p class="...ti-art...">
    art_pat = re.compile(
        r'<p[^>]*class="[^"]*\b(?:oj-ti-art|ti-art)\b[^"]*"[^>]*>(.*?)</p>',
        re.IGNORECASE | re.DOTALL,
    )
    matches = list(art_pat.finditer(raw))
    if not matches:
        return []

    # Chercher la fin du dispositif (clause "Fait à Bruxelles" / "Fait à Strasbourg" / <div class="eli-container" id="anx_)
    end_dispositif = len(raw)
    m_end = re.search(r'<div[^>]+id="anx_|\bFait\s+[àa]\s+(?:Bruxelles|Strasbourg)\b', raw[matches[0].start():], re.I)
    if m_end:
        end_dispositif = matches[0].start() + m_end.start()

    # Filtrer les matches d'articles qui tombent dans le dispositif (pas dans des annexes ou des citations imbriquées)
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
            # Ignorer les citations d'articles modifiés qui portent aussi la classe ti-art
            continue
        seen_nums.add(num_norm)

        s_body = m.end()
        e_body = disp_matches[idx + 1].start() if idx + 1 < len(disp_matches) else end_dispositif
        chunk = raw[s_body:e_body]
        # Titre d'article optionnel (<p class="...sti-art...">)
        title = ""
        mt = re.search(r'<p[^>]*class="[^"]*(?:oj-sti-art|sti-art)[^"]*"[^>]*>(.*?)</p>', chunk[:500], re.I | re.S)
        if mt:
            title = _WS_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", mt.group(1)))).strip()
            chunk = chunk[mt.end():]
        # Nettoyer le texte de l'article (exclure les blocs cités de modification d'autres textes entre « ... » si article modificateur)
        text = _WS_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", chunk))).strip()
        articles.append({
            "num_raw": num_raw,
            "num": num_norm,
            "title": title,
            "text": text,
        })
    return articles


def analyze_macro_sparql() -> dict:
    p2 = EU_DIR / "sparql_2cycles_inforce.json"
    pe = EU_DIR / "sparql_edges_2014_2026.json"
    pd = EU_DIR / "sparql_dangling_2020_2026.json"

    rows_2c = json.loads(p2.read_text(encoding="utf-8")) if p2.exists() else []
    rows_edges = json.loads(pe.read_text(encoding="utf-8")) if pe.exists() else []
    rows_dead = json.loads(pd.read_text(encoding="utf-8")) if pd.exists() else []

    # 1. Paires mutuelles directes A <-> B (toutes années en vigueur)
    pairs_2c: dict[tuple[str, str], dict] = {}
    for b in rows_2c:
        c1, c2 = b["c1"]["value"], b["c2"]["value"]
        k = (c1, c2) if c1 < c2 else (c2, c1)
        if k not in pairs_2c:
            pairs_2c[k] = {
                "celex_a": k[0],
                "celex_b": k[1],
                "title_a": (b.get("t1", {}).get("value") or "")[:140],
                "title_b": (b.get("t2", {}).get("value") or "")[:140],
            }

    # 2. Graphe 2014–2026 en vigueur -> Tarjan SCC + 3-cycles
    adj: dict[str, set[str]] = defaultdict(set)
    for b in rows_edges:
        c1, c2 = b["c1"]["value"], b["c2"]["value"]
        if c1 != c2:
            adj[c1].add(c2)

    sccs = tarjan_scc(adj)
    c2_1426, c3_1426 = find_elementary_2_and_3_cycles(adj)

    # 3. Actes 2020–2026 en vigueur citant un acte UE abrogé
    dead_pairs: set[tuple[str, str]] = set()
    dead_by_target: Counter[str] = Counter()
    dead_sample: list[dict] = []
    for b in rows_dead:
        c1, c2 = b["c1"]["value"], b["c2"]["value"]
        if (c1, c2) in dead_pairs:
            continue
        dead_pairs.add((c1, c2))
        dead_by_target[c2] += 1
        if len(dead_sample) < 200:
            dead_sample.append({
                "src_celex": c1,
                "tgt_celex_abroge": c2,
                "tgt_end_validity": (b.get("d2", {}).get("value") or "")[:10],
            })

    return {
        "all_inforce_direct_2cycles_count": len(pairs_2c),
        "all_inforce_direct_2cycles_sample": list(pairs_2c.values())[:60],
        "graph_2014_2026_nodes": len(set(adj.keys()) | {v for vs in adj.values() for v in vs}),
        "graph_2014_2026_edges": sum(len(v) for v in adj.values()),
        "graph_2014_2026_sccs_count": len(sccs),
        "graph_2014_2026_largest_scc": len(sccs[0]) if sccs else 0,
        "graph_2014_2026_sccs_top10": [{"size": len(c), "celex": c[:12]} for c in sccs[:10]],
        "graph_2014_2026_2cycles": len(c2_1426),
        "graph_2014_2026_strict_3cycles": len(c3_1426),
        "graph_2014_2026_strict_3cycles_sample": [list(t) for t in c3_1426[:30]],
        "dangling_2020_2026_to_abrogated_total": len(dead_pairs),
        "top_abrogated_eu_acts_still_cited": dead_by_target.most_common(15),
        "dangling_sample": dead_sample[:50],
    }


def analyze_micro_flagship() -> dict:
    acts_meta = {c: (s, l) for c, s, l in FLAGSHIP_EU_ACTS}
    articles_by_act: dict[str, dict[str, dict]] = {}
    adj: dict[str, set[str]] = defaultdict(set)
    edge_info: dict[tuple[str, str], dict] = {}

    broken_art_refs: list[dict] = []
    abrogated_dir_refs: list[dict] = []
    dup_words: list[dict] = []
    inter_act_edges: Counter[tuple[str, str]] = Counter()

    # 1. Charger et parser les 11 textes UE
    for celex, short, label in FLAGSHIP_EU_ACTS:
        p = EU_DIR / f"{celex}_{short}.xhtml"
        if not p.exists():
            continue
        arts = parse_eu_xhtml_articles(p)
        articles_by_act[celex] = {a["num"]: a for a in arts}

    # 2. Extraire tous les liens intra-acte & inter-actes
    for celex, arts_map in articles_by_act.items():
        short, label = acts_meta[celex]
        for num, art in arts_map.items():
            src_node = f"{short}:Art.{num}"
            txt = art["text"]

            # Ignorer les articles purement modificateurs d'autres règlements/directives ("est modifié comme suit")
            is_modifying_art = bool(re.search(r"\best\s+modifi[eé][e]?\s+comme\s+suit\b", txt[:350], re.I))
            if is_modifying_art:
                continue

            # Coquilles mécaniques (mots doublés)
            md = _DUP_WORD_RE.search(txt)
            if md:
                ctx_d = txt[max(0, md.start() - 40) : min(len(txt), md.end() + 55)]
                if not re.search(r"«[^»]*»|\"[^\"]*\"", ctx_d):
                    dup_words.append({
                        "act": short,
                        "celex": celex,
                        "art": num,
                        "match": md.group(0),
                        "snippet": ctx_d.strip(),
                    })

            # Mentions d'anciennes directives UE abrogées (hors contexte historique)
            for d_lbl, d_celex, d_pat in ABROGATED_EU_DIRECTIVES:
                md_ab = d_pat.search(txt)
                if md_ab:
                    ctx_ab = txt[max(0, md_ab.start() - 70) : min(len(txt), md_ab.end() + 90)]
                    if not _HIST_RE.search(ctx_ab):
                        abrogated_dir_refs.append({
                            "act": short,
                            "celex": celex,
                            "art": num,
                            "abrogated_directive": d_lbl,
                            "tgt_celex": d_celex,
                            "snippet": ctx_ab.strip(),
                        })

            # Renvois d'articles
            for m in _ART_REF_RE.finditer(txt):
                after = txt[m.end() : m.end() + 110]
                ctx_full = txt[max(0, m.start() - 55) : min(len(txt), m.end() + 110)]
                # Déterminer l'acte cible
                tgt_celex = None
                if _SAME_ACT_RE.search(after[:60]):
                    tgt_celex = celex
                else:
                    # Chercher si un des 11 actes phares est nommé juste après
                    for c_key, c_pat in ACT_REF_PATTERNS.items():
                        if c_pat.search(after):
                            tgt_celex = c_key
                            break
                    if tgt_celex is None:
                        if _OTHER_ACT_AFTER_RE.search(after):
                            # Renvoi vers un autre texte UE hors nos 11 textes -> ignorer
                            continue
                        tgt_celex = celex

                tgt_short = acts_meta[tgt_celex][0]
                tgt_arts = articles_by_act.get(tgt_celex, {})
                is_def = bool(_DEF_CTX_RE.search(ctx_full))

                # Extraire les numéros individuels (ex. "12 et 13", "6", pas les plages ambiguës)
                raw_list = m.group("nums")
                if re.search(r"\b[àa]\b", raw_list):
                    # Pour une plage "articles 5 à 8", garder les bornes seulement pour éviter l'explosion
                    nums_found = re.findall(r"premier|\d+(?:\s*(?:bis|ter|quater|[a-z]))?", raw_list, re.I)
                else:
                    nums_found = re.findall(r"premier|\d+(?:\s*(?:bis|ter|quater|[a-z]))?", raw_list, re.I)

                for rn in nums_found:
                    tn = _norm_art_num(rn)
                    if not tn or (tgt_celex == celex and tn == num):
                        continue
                    if tn in tgt_arts:
                        tgt_node = f"{tgt_short}:Art.{tn}"
                        adj[src_node].add(tgt_node)
                        if tgt_celex != celex:
                            inter_act_edges[(short, tgt_short)] += 1
                        prev = edge_info.get((src_node, tgt_node))
                        if prev is None or (is_def and not prev["is_def"]):
                            edge_info[(src_node, tgt_node)] = {
                                "is_def": is_def,
                                "snippet": ctx_full.strip(),
                            }
                    else:
                        # Vérifier que ce n'est pas un numéro d'article modifié / inséré (ex. "5 bis" inexistant vs vrai lien mort)
                        # Ne signaler que si numéro purement numérique > max_art du texte ou absent du dispositif
                        if tn.isdigit() and int(tn) > 0 and not _HIST_RE.search(ctx_full):
                            # Vérifier aussi que le texte ne dit pas "du règlement (UE) n°..." un peu plus loin
                            if not re.search(r"r[eè]glement|directive|d[eé]cision|trait[eé]|charte", after[:110], re.I) or tgt_celex != celex:
                                broken_art_refs.append({
                                    "src_act": short,
                                    "src_celex": celex,
                                    "src_art": num,
                                    "tgt_act": tgt_short,
                                    "tgt_celex": tgt_celex,
                                    "missing_art": tn,
                                    "snippet": ctx_full.strip(),
                                })

    # 3. Tarjan SCC + 2-cycles & 3-cycles au grain article !
    sccs = tarjan_scc(adj)
    c2, c3 = find_elementary_2_and_3_cycles(adj)

    strict_def_2cycles: list[dict] = []
    all_2cycles_detail: list[dict] = []
    inter_act_2cycles: list[dict] = []

    for a, b in c2:
        ia = edge_info.get((a, b), {"is_def": False, "snippet": ""})
        ib = edge_info.get((b, a), {"is_def": False, "snippet": ""})
        rec = {
            "node_a": a,
            "node_b": b,
            "same_act": a.split(":")[0] == b.split(":")[0],
            "both_definitional": bool(ia["is_def"] and ib["is_def"]),
            "one_definitional": bool(ia["is_def"] or ib["is_def"]),
            "a_to_b_snippet": ia["snippet"],
            "b_to_a_snippet": ib["snippet"],
        }
        all_2cycles_detail.append(rec)
        if rec["both_definitional"]:
            strict_def_2cycles.append(rec)
        if not rec["same_act"]:
            inter_act_2cycles.append(rec)

    # Graphe agrégé entre les 11 actes
    act_adj: dict[str, set[str]] = defaultdict(set)
    for (s1, s2), cnt in inter_act_edges.items():
        if s1 != s2:
            act_adj[s1].add(s2)
    act_c2, act_c3 = find_elementary_2_and_3_cycles(act_adj)

    per_act_stats = []
    for celex, short, label in FLAGSHIP_EU_ACTS:
        arts_m = articles_by_act.get(celex, {})
        c2_in = sum(1 for x in all_2cycles_detail if x["same_act"] and x["node_a"].startswith(f"{short}:"))
        def_in = sum(1 for x in strict_def_2cycles if x["same_act"] and x["node_a"].startswith(f"{short}:"))
        out_e = sum(len(adj.get(f"{short}:Art.{n}", ())) for n in arts_m)
        per_act_stats.append({
            "celex": celex,
            "short": short,
            "label": label,
            "articles_parsed": len(arts_m),
            "outgoing_edges": out_e,
            "intra_2cycles": c2_in,
            "strict_def_2cycles": def_in,
        })

    return {
        "acts_parsed": len(articles_by_act),
        "total_articles_parsed": sum(len(m) for m in articles_by_act.values()),
        "total_article_edges": sum(len(v) for v in adj.values()),
        "article_sccs_count": len(sccs),
        "article_largest_scc": len(sccs[0]) if sccs else 0,
        "article_2cycles_total": len(all_2cycles_detail),
        "article_strict_def_2cycles_total": len(strict_def_2cycles),
        "article_strict_3cycles_total": len(c3),
        "inter_act_article_2cycles_total": len(inter_act_2cycles),
        "inter_act_2cycles_macro": [list(p) for p in act_c2],
        "inter_act_3cycles_macro": [list(t) for t in act_c3],
        "top_inter_act_links": [{"from": a, "to": b, "refs": c} for (a, b), c in inter_act_edges.most_common(20)],
        "per_act_stats": per_act_stats,
        "strict_def_2cycles": strict_def_2cycles[:60],
        "all_2cycles_sample": all_2cycles_detail[:100],
        "strict_3cycles_sample": [list(t) for t in c3[:40]],
        "inter_act_2cycles_detail": inter_act_2cycles,
        "broken_art_refs_candidates": broken_art_refs[:60],
        "abrogated_directive_refs": abrogated_dir_refs[:40],
        "dup_words": dup_words[:50],
    }


def main() -> int:
    t0 = time.time()
    macro = analyze_macro_sparql()
    micro = analyze_micro_flagship()
    elapsed = round(time.time() - t0, 2)

    summary = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_s": elapsed,
        "method": "100% deterministe (CELLAR SPARQL + parseur XHTML FR + Tarjan SCC, 0 EUR, sans Lean)",
        "macro_eu_inforce": {
            "all_inforce_direct_2cycles": macro["all_inforce_direct_2cycles_count"],
            "graph_2014_2026_nodes": macro["graph_2014_2026_nodes"],
            "graph_2014_2026_edges": macro["graph_2014_2026_edges"],
            "graph_2014_2026_sccs": macro["graph_2014_2026_sccs_count"],
            "graph_2014_2026_largest_scc": macro["graph_2014_2026_largest_scc"],
            "graph_2014_2026_2cycles": macro["graph_2014_2026_2cycles"],
            "graph_2014_2026_strict_3cycles": macro["graph_2014_2026_strict_3cycles"],
            "dangling_2020_2026_to_abrogated": macro["dangling_2020_2026_to_abrogated_total"],
            "top_abrogated_eu_acts_still_cited": macro["top_abrogated_eu_acts_still_cited"][:10],
        },
        "micro_11_flagship_acts": {
            "acts_parsed": micro["acts_parsed"],
            "total_articles_parsed": micro["total_articles_parsed"],
            "total_article_edges": micro["total_article_edges"],
            "article_sccs_count": micro["article_sccs_count"],
            "article_largest_scc": micro["article_largest_scc"],
            "article_2cycles_total": micro["article_2cycles_total"],
            "article_strict_def_2cycles_total": micro["article_strict_def_2cycles_total"],
            "article_strict_3cycles_total": micro["article_strict_3cycles_total"],
            "inter_act_2cycles_macro": micro["inter_act_2cycles_macro"],
            "top_inter_act_links": micro["top_inter_act_links"][:12],
            "per_act_stats": micro["per_act_stats"],
            "broken_art_refs_candidates": len(micro["broken_art_refs_candidates"]),
            "abrogated_directive_refs": len(micro["abrogated_directive_refs"]),
            "dup_words": len(micro["dup_words"]),
        },
    }

    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({"summary": summary, "macro": macro, "micro": micro}, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n================ AUDIT DETERMINISTE DROIT UE (0 €, SANS LEAN) ================")
    print(f"  [Macro CELLAR] Cycles directs A <-> B (tout le droit UE en vigueur) : {macro['all_inforce_direct_2cycles_count']}")
    print(f"  [Macro 2014-2026] Nœuds={macro['graph_2014_2026_nodes']:,} | Arêtes={macro['graph_2014_2026_edges']:,} | SCC={macro['graph_2014_2026_sccs_count']} (max={macro['graph_2014_2026_largest_scc']}) | 2-cycles={macro['graph_2014_2026_2cycles']} | 3-cycles={macro['graph_2014_2026_strict_3cycles']}")
    print(f"  [Macro 2020-2026] Citations vers des actes UE ABROGÉS               : {macro['dangling_2020_2026_to_abrogated_total']:,}")
    print(f"  [Micro 11 textes] {micro['total_articles_parsed']} articles | {micro['total_article_edges']:,} liens | SCC={micro['article_sccs_count']} (max={micro['article_largest_scc']})")
    print(f"                    2-cycles articles={micro['article_2cycles_total']} (dont {micro['article_strict_def_2cycles_total']} définitions circulaires strictes) | 3-cycles={micro['article_strict_3cycles_total']}")
    print(f"                    Cycles inter-actes (paquet numérique) : {micro['inter_act_2cycles_macro']}")
    print(f"                    Candidats liens morts={len(micro['broken_art_refs_candidates'])} | Directives abrogées={len(micro['abrogated_directive_refs'])} | Mots doublés={len(micro['dup_words'])}")
    print(f"  Temps : {elapsed}s -> {OUT_SUMMARY}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
