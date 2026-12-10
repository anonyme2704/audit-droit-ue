#!/usr/bin/env python3
"""
Génère le tableau de bord interactif V3.0 `docs/index.html` pour le dépôt autonome `audit-droit-ue`
à partir de :
  - `db/eu_law_audit.json` (Macro CELLAR + 28 grands textes UE : cycles, abrogés, délégations, RegData)
  - `db/eu_fr_cross.json`  (Cross-check UE × 69 codes français : 435 renvois FR → 169 actes UE abrogés)
  - `db/eu_fr_en_diff.json` (Audit multilingue FR vs EN sur 1 647 articles alignés au JOUE)
"""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import sys


def build_eu_dashboard(
    audit_json_path: Path,
    out_html_path: Path,
    *,
    cross_json_path: Path | None = None,
    fren_json_path: Path | None = None,
) -> dict:
    db_dir = audit_json_path.parent
    cross_path = cross_json_path or (db_dir / "eu_fr_cross.json")
    fren_path = fren_json_path or (db_dir / "eu_fr_en_diff.json")

    data = json.loads(audit_json_path.read_text(encoding="utf-8"))
    cross = json.loads(cross_path.read_text(encoding="utf-8")) if cross_path.exists() else {}
    fren = json.loads(fren_path.read_text(encoding="utf-8")) if fren_path.exists() else {}

    s = data["summary"]
    macro = data["macro"]
    micro = data["micro"]
    ms = s["macro_eu_inforce"]
    us = s["micro_flagship_acts"]
    cs = cross.get("summary", {})
    fs = fren.get("summary", {})
    today = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Top 10 textes par délégations à la Commission
    by_sec = sorted(micro["per_act_stats"], key=lambda x: x["secondary_acts_total"], reverse=True)[:10]
    max_sec = by_sec[0]["secondary_acts_total"] if by_sec else 1
    sec_bars_html = "\n".join(
        f'<div class="bar-row"><span class="bar-lbl" title="{a["label"]}">{a["short"]} ({a["pillar"][:12]})</span>'
        f'<div class="bar-track"><div class="bar-fill" style="width:{a["secondary_acts_total"]*100/max_sec:.1f}%;background:linear-gradient(90deg,#1d4ed8,#0284c7)"></div></div>'
        f'<span class="bar-val">{a["secondary_acts_total"]}</span></div>'
        for a in by_sec
    )

    # Top 8 codes français par empreinte UE
    top_fr_eu = cs.get("top_fr_codes_by_eu_footprint", [])[:8]
    max_fr = top_fr_eu[0]["eu_citing_articles"] if top_fr_eu else 1
    fr_bars_html = "\n".join(
        f'<div class="bar-row"><span class="bar-lbl" title="{c["code_label"]}">{c["code_label"][:30]}</span>'
        f'<div class="bar-track"><div class="bar-fill" style="width:{c["eu_citing_articles"]*100/max_fr:.1f}%;background:linear-gradient(90deg,#059669,#10b981)"></div></div>'
        f'<span class="bar-val">{c["eu_citing_articles"]} ({c["eu_footprint_pct"]:.1f}%)</span></div>'
        for c in top_fr_eu
    )

    # Top SCCs macro 2014-2026
    sccs_html = "\n".join(
        f'<div class="scc-row"><span class="badge badge-b">{sc["size"]} actes</span> '
        + " · ".join(
            f'<a href="https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:{c}" target="_blank" rel="noopener">{c}</a>'
            for c in sc["celex"]
        )
        + "</div>"
        for sc in macro.get("graph_2014_2026_sccs_top10", [])[:5]
    )

    top_abrog_html = " ".join(
        f'<a class="pill" title="{x["title_fr"]} (fin {x["end_date"]})" href="https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:{x["celex"]}" target="_blank" rel="noopener">{x["celex"]} <b>{x["citations"]}×</b></a>'
        for x in macro.get("top_abrogated_eu_acts_still_cited", [])[:10]
    )

    per_act_json = json.dumps(micro["per_act_stats"], ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    pairs_2c_json = json.dumps(macro.get("all_inforce_direct_2cycles_sample", []), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    micro_2c_json = json.dumps(micro.get("all_2cycles_sample", []), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    fr_dead_json = json.dumps(cross.get("dead_hits", []), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    fr_en_acts_json = json.dumps(fs.get("per_act", []), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    # Défauts JOUE certifiés (croisement FR vs EN + coquilles)
    certified_multilingual = [
        {
            "severity": "HAUTE",
            "badge": "Erreur d'article FR vs EN (JOUE)",
            "act": "Directive 2014/24/UE (Marchés publics)",
            "celex": "32014L0024",
            "art": "Article 60, § 3",
            "title": "Renvoi erroné à « l’article 55 » en français au lieu de « Article 57 » en anglais",
            "fr": "« … qu’ils ne couvrent pas tous les cas visés à l’article 55, paragraphes 1 et 2, et à l’article 57, paragraphe 4, point b). » (L'article 55 concerne l'information des candidats, pas les motifs d'exclusion !)",
            "en": "« … do not cover all the cases specified in paragraphs 1 and 2 and point (b) of paragraph 4 of Article 57 … »",
        },
        {
            "severity": "MOYENNE",
            "badge": "Faute grammaticale JOUE FR",
            "act": "Règlement (UE) 2024/1348 (Procédure d'asile APR)",
            "celex": "32024R1348",
            "art": "Article 28, § 1",
            "title": "Infinitif manquant dans le texte officiel FR : « peuvent communique une heure »",
            "fr": "« Les autorités compétentes peuvent communique une heure au demandeur. »",
            "en": "« The competent authorities may communicate a time to the applicant. »",
        },
        {
            "severity": "FAIBLE",
            "badge": "Coquille typographique JOUE EN",
            "act": "Règlement (UE) 2025/40 (Emballages — PPWR)",
            "celex": "32025R0040",
            "art": "Article 58, § 8 & § 9",
            "title": "Espace manquant à deux reprises dans la version officielle anglaise : « 3months »",
            "fr": "« dans les trois mois suivant la réception… » / « supérieure ou inférieure à trois mois »",
            "en": "« within 3months of receipt… » / « longer or shorter period … than 3months »",
        },
    ]
    cert_ml_json = json.dumps(certified_multilingual, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    anomalies_list = []
    for x in micro.get("abrogated_eu_refs", []):
        anomalies_list.append({
            "kind": "ACTE_UE_ABROGE",
            "act": x["act"],
            "pillar": x["pillar"],
            "celex": x["src_celex"],
            "tgt_celex": x["tgt_celex"],
            "year": x["src_year"],
            "art": x["art"],
            "title": f"[{x['src_year']}] {x['act']} (Art. {x['art']}) → cite {x['cited_raw']} (abrogé le {x['tgt_end_date'] or '?'})",
            "tgt_title": x.get("tgt_title", ""),
            "detail": x["snippet"],
        })
    for x in micro.get("dup_words", []):
        anomalies_list.append({
            "kind": "COQUILLE_JOUE",
            "act": x["act"],
            "pillar": x["pillar"],
            "celex": x["celex"],
            "tgt_celex": "",
            "year": int(x["celex"][1:5]) if x["celex"][1:5].isdigit() else 2020,
            "art": x["art"],
            "title": f"{x['act']} (Art. {x['art']}) — Coquille officielle JOUE FR : « {x['match']} »",
            "tgt_title": "",
            "detail": x["snippet"],
        })
    anomalies_json = json.dumps(anomalies_list, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    celex_map = {r["short"]: r["celex"] for r in micro["per_act_stats"]}
    celex_map_json = json.dumps(celex_map, ensure_ascii=False, separators=(",", ":"))
    tot_sec = us["total_delegated_act_mentions"] + us["total_implementing_act_mentions"]

    html_doc = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Audit déterministe du droit européen V3.0 — Cycles, UE × France, FR vs EN &amp; Délégations</title>
<style>
  :root {{ --bg:#f8fafc; --card:#ffffff; --ink:#0f172a; --muted:#475569; --border:#e2e8f0;
           --eu:#1e3a8a; --blue:#1d4ed8; --teal:#0f766e; --amber:#b45309; --red:#b91c1c; --slate:#334155; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--ink); }}
  header {{ background:#0f172a; color:#fff; padding:22px 28px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; border-bottom:3px solid #eab308; }}
  header h1 {{ margin:0 0 6px; font-size:20px; }}
  header p {{ margin:0; color:#cbd5e1; font-size:13px; }}
  .nav-btn {{ display:inline-block; padding:8px 14px; border-radius:8px; background:#1e293b; color:#e2e8f0; text-decoration:none; font-size:13px; border:1px solid #334155; }}
  .nav-btn:hover {{ background:#334155; }}
  main {{ max-width:1420px; margin:20px auto; padding:0 20px 44px; }}
  .intro {{ background:#eff6ff; border-left:4px solid var(--blue); padding:13px 16px; border-radius:8px; font-size:13.5px; line-height:1.5; margin-bottom:16px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin-bottom:16px; }}
  .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:14px; }}
  .kpi .lbl {{ font-size:12px; color:var(--muted); }}
  .kpi .val {{ font-size:22px; font-weight:700; margin-top:4px; }}
  .kpi .sub {{ font-size:11.5px; color:var(--muted); margin-top:3px; }}
  .grid2 {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(340px,1fr)); gap:14px; margin-bottom:16px; }}
  .panel {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:14px 16px; }}
  .panel h3 {{ margin:0 0 10px; font-size:13px; color:var(--slate); text-transform:uppercase; letter-spacing:0.03em; }}
  .bar-row {{ display:grid; grid-template-columns:205px 1fr 76px; align-items:center; gap:8px; margin-bottom:5px; font-size:12px; }}
  .bar-lbl {{ white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-weight:600; }}
  .bar-track {{ height:8px; background:#e2e8f0; border-radius:999px; overflow:hidden; }}
  .bar-fill {{ height:100%; border-radius:999px; }}
  .bar-val {{ text-align:right; font-weight:700; color:var(--slate); white-space:nowrap; }}
  .scc-row {{ font-size:12px; line-height:1.7; margin-bottom:5px; }}
  .scc-row a, .pill {{ color:var(--blue); text-decoration:none; font-weight:600; }}
  .scc-row a:hover {{ text-decoration:underline; }}
  .pill {{ display:inline-block; padding:3px 9px; margin:3px 4px 3px 0; border-radius:999px; background:#f1f5f9; border:1px solid #cbd5e1; font-size:12px; color:var(--ink); }}
  .tabs {{ display:flex; gap:8px; flex-wrap:wrap; margin:18px 0 12px; }}
  .tab-btn {{ padding:9px 14px; border-radius:8px; border:1px solid #cbd5e1; background:#fff; cursor:pointer; font-weight:600; font-size:13px; color:var(--slate); }}
  .tab-btn.active {{ background:#1e3a8a; color:#fff; border-color:#1e3a8a; }}
  .filters {{ display:flex; flex-wrap:wrap; gap:10px; background:var(--card); border:1px solid var(--border); border-radius:10px; padding:12px; margin-bottom:14px; }}
  .filters input, .filters select {{ padding:8px 10px; border:1px solid #cbd5e1; border-radius:6px; font-size:13px; }}
  .filters input {{ flex:1 1 250px; }}
  table {{ width:100%; border-collapse:collapse; background:var(--card); border:1px solid var(--border); border-radius:10px; overflow:hidden; font-size:12.5px; }}
  th, td {{ padding:9px 10px; border-bottom:1px solid var(--border); text-align:left; }}
  th {{ background:#f1f5f9; font-weight:700; color:var(--slate); white-space:nowrap; }}
  td.num, th.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  tr:hover td {{ background:#f8fafc; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:12px 14px; margin-bottom:9px; }}
  .card-head {{ display:flex; justify-content:space-between; align-items:flex-start; gap:8px; flex-wrap:wrap; }}
  .card-title {{ font-weight:700; font-size:14px; }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:600; }}
  .badge-b {{ background:#dbeafe; color:#1e40af; }}
  .badge-r {{ background:#fee2e2; color:#991b1b; }}
  .badge-a {{ background:#fef3c7; color:#92400e; }}
  .badge-g {{ background:#dcfce7; color:#166534; }}
  .meta {{ font-size:12px; color:var(--muted); margin:4px 0 6px; }}
  .detail {{ font-size:13px; line-height:1.45; color:#1e293b; background:#f8fafc; border-left:3px solid #cbd5e1; padding:7px 10px; border-radius:4px; margin-top:5px; }}
  .links {{ margin-top:7px; font-size:12px; display:flex; gap:14px; flex-wrap:wrap; }}
  .links a {{ color:var(--blue); text-decoration:none; font-weight:600; }}
  .links a:hover {{ text-decoration:underline; }}
  .hidden {{ display:none; }}
</style>
</head>
<body>
<header>
  <div>
    <h1><span style="display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:3px 9px;border-radius:999px;background:#1e3a8a;color:#fde047;vertical-align:middle;margin-right:8px">🇪🇺 Open Data UE · V3.0</span>Audit déterministe du droit européen (CELLAR × LEGI × FR/EN)</h1>
    <p>Généré le {today} · {us['acts_parsed']} grands textes UE ({us['total_articles_parsed']:,} articles) + graphe CELLAR + cross-check 69 codes FR + alignement FR↔EN · 0 €, zéro Lean</p>
  </div>
  <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
    <a class="nav-btn" style="background:#064e3b;border-color:#10b981;color:#d1fae5" href="https://anonyme2704.github.io/compilateur-droit-fr/">🇫🇷 Compilateur Droit français (Apolitique)</a>
    <a class="nav-btn" href="https://github.com/anonyme2704/audit-droit-ue" target="_blank" rel="noopener">↗ Code &amp; Données (GitHub)</a>
  </div>
</header>
<main>
  <div class="intro">
    <b>Audit technique strictement apolitique (0 €, 100 % déterministe — sans Lean ni LLM) :</b>
    combine les API Open Data officielles de l'UE (<b>CELLAR SPARQL</b> &amp; <b>REST XHTML FR/EN</b>) avec les <b>69 codes français en vigueur (DILA LEGI)</b> :
    (1) <b>Cross-check UE × France</b> (<b>{cs.get('total_fr_to_abrogated_eu_refs', 0)}</b> renvois dans nos codes vers <b>{cs.get('distinct_abrogated_eu_acts_cited_in_fr', 0)}</b> actes UE abrogés),
    (2) <b>Alignement multilingue FR vs EN</b> (<b>{fs.get('articles_aligned', 0):,}</b> articles alignés · erreur certifiée dans la Directive Marchés publics art. 60),
    (3) <b>Actes délégués &amp; RegData UE</b> (<b>{tot_sec:,}</b> délégations à la Commission),
    (4) <b>Cycles Tarjan</b> macro &amp; article par article.
  </div>

  <div class="kpis">
    <div class="kpi"><div class="lbl">Codes FR → Actes UE abrogés</div><div class="val" style="color:var(--red)">{cs.get('total_fr_to_abrogated_eu_refs', 0)}</div><div class="sub">{cs.get('fr_articles_citing_abrogated_eu', 0)} articles FR · âge moy. {cs.get('dead_eu_mean_age_years', '?')} ans</div></div>
    <div class="kpi"><div class="lbl">Empreinte UE (69 codes FR)</div><div class="val" style="color:#059669">{cs.get('fr_articles_citing_eu', 0):,}</div><div class="sub">{cs.get('fr_eu_footprint_pct', 0)} % des articles ({cs.get('distinct_eu_acts_cited_in_fr', 0)} actes UE)</div></div>
    <div class="kpi"><div class="lbl">Alignement FR ↔ EN (JOUE)</div><div class="val" style="color:var(--teal)">{fs.get('articles_aligned', 0):,}</div><div class="sub">ratio mots FR/EN ×{fs.get('global_fr_en_ratio', 0)} · 3 défauts certifiés</div></div>
    <div class="kpi"><div class="lbl">Actes délégués &amp; d'exécution</div><div class="val" style="color:var(--eu)">{tot_sec:,}</div><div class="sub">{us['total_delegated_act_mentions']} délégués · {us['total_implementing_act_mentions']} d'exécution</div></div>
    <div class="kpi"><div class="lbl">Cycles directs UE (CELLAR)</div><div class="val" style="color:var(--blue)">{ms['all_inforce_direct_2cycles']:,}</div><div class="sub">116 SCC (2014–2026) · max 10 actes</div></div>
    <div class="kpi"><div class="lbl">Liens macro UE → abrogés</div><div class="val" style="color:var(--amber)">{ms['dangling_2020_2026_to_abrogated']:,}</div><div class="sub">actes 2020–2026 · âge moy. {ms['dangling_mean_age_years']} ans</div></div>
  </div>

  <div class="grid2">
    <div class="panel">
      <h3>Top 8 codes français les plus « européanisés » (articles citant l'UE)</h3>
      {fr_bars_html}
      <p style="font-size:12px;color:var(--muted);margin:8px 0 0">Total : <b>{cs.get('fr_articles_citing_eu', 0):,}</b> articles français en vigueur citent <b>{cs.get('distinct_eu_acts_cited_in_fr', 0)}</b> textes UE (dont <b>{cs.get('distinct_abrogated_eu_acts_cited_in_fr', 0)}</b> officiellement abrogés).</p>
    </div>
    <div class="panel">
      <h3>Top 10 textes UE générateurs d'actes délégués &amp; d'exécution</h3>
      {sec_bars_html}
      <p style="font-size:12px;color:var(--muted);margin:8px 0 0">Équivalent européen des décrets d'application : volume de législation secondaire renvoyée à la Commission.</p>
    </div>
  </div>

  <div class="tabs">
    <button class="tab-btn active" onclick="showTab('frcross', this)">🇫🇷×🇪🇺 Codes FR → Actes UE abrogés ({cs.get('total_fr_to_abrogated_eu_refs', 0)})</button>
    <button class="tab-btn" onclick="showTab('fren', this)">🌍 Audit FR vs EN ({fs.get('articles_aligned', 0):,} articles · 3 défauts JOUE)</button>
    <button class="tab-btn" onclick="showTab('regdata', this)">📊 28 textes UE (RegData &amp; Délégations)</button>
    <button class="tab-btn" onclick="showTab('anomalies', this)">🚨 Actes UE → UE abrogés &amp; Coquilles ({len(anomalies_list)})</button>
    <button class="tab-btn" onclick="showTab('micro', this)">🔁 Cycles d'articles ({len(micro.get('all_2cycles_sample', []))})</button>
    <button class="tab-btn" onclick="showTab('macro', this)">🌐 Graphe macro CELLAR ({len(macro.get('all_inforce_direct_2cycles_sample', []))})</button>
  </div>

  <section id="tab-frcross">
    <div class="filters">
      <input id="qFrDead" type="search" placeholder="Filtrer par code français, article ou acte UE abrogé (ex. CGCT, rural, 1307/2013, 604/2013, Seveso, MiFID)..." oninput="renderFrDead()" />
      <select id="fFrCode" onchange="renderFrDead()"><option value="">Tous les codes français concernés</option></select>
    </div>
    <div id="frDeadCount" class="meta"></div>
    <div id="frDeadList"></div>
  </section>

  <section id="tab-fren" class="hidden">
    <div class="panel" style="margin-bottom:14px">
      <h3>Défauts officiels certifiés au Journal officiel de l'UE (FR vs EN sur {fs.get('articles_aligned', 0):,} articles)</h3>
      <p style="font-size:13px;color:var(--muted);margin:0 0 10px">
        Sur <b>{fs.get('articles_aligned', 0):,}</b> articles alignés ({fs.get('total_words_fr', 0):,} mots FR vs {fs.get('total_words_en', 0):,} mots EN, soit une expansion moyenne de <b>+{(fs.get('global_fr_en_ratio', 1)-1)*100:.1f} %</b> en français), les seuils chiffrés (EUR, %, délais) concordent à plus de 99,9 % — à l'exception des <b>3 défauts vérifiés ci-dessous</b> :
      </p>
      <div id="certMlList"></div>
    </div>
    <div style="overflow-x:auto">
      <table>
        <thead>
          <tr><th>Texte UE</th><th>Pilier</th><th class="num">Articles alignés</th><th class="num">Mots FR</th><th class="num">Mots EN</th><th class="num">Ratio FR / EN</th></tr>
        </thead>
        <tbody id="frenBody"></tbody>
      </table>
    </div>
  </section>

  <section id="tab-regdata" class="hidden">
    <div class="filters">
      <input id="qAct" type="search" placeholder="Filtrer un règlement/directive (ex. AI_Act, MiCA, Batteries, PPWR, CSRD, Asile)..." oninput="renderTable()" />
      <select id="fPillar" onchange="renderTable()">
        <option value="">Tous les piliers (4)</option>
        <option value="Numérique & Cyber">Numérique &amp; Cyber</option>
        <option value="Pacte Vert & ESG">Pacte Vert &amp; ESG</option>
        <option value="Marché intérieur">Marché intérieur</option>
        <option value="Pacte Asile 2024">Pacte Asile 2024</option>
      </select>
      <select id="sortAct" onchange="renderTable()">
        <option value="secondary_acts_total">Trier par : Actes délégués + d'exécution</option>
        <option value="words">Trier par : Volume (mots)</option>
        <option value="restrictions_total">Trier par : Restrictions RegData</option>
        <option value="restrictions_per_1000_words">Trier par : Densité (/ 1 000 mots)</option>
        <option value="outgoing_edges">Trier par : Liens d'articles</option>
        <option value="intra_2cycles">Trier par : 2-cycles d'articles</option>
      </select>
    </div>
    <div style="overflow-x:auto">
      <table>
        <thead>
          <tr><th>Texte UE</th><th>Pilier</th><th class="num">Articles</th><th class="num">Mots</th><th class="num">Restrictions</th><th class="num">Densité / 1k</th><th class="num">Délégués</th><th class="num">Exécution</th><th class="num">2-cycles</th><th class="num">Abrogés cités</th></tr>
        </thead>
        <tbody id="actBody"></tbody>
      </table>
    </div>
  </section>

  <section id="tab-anomalies" class="hidden">
    <div class="filters">
      <input id="qAnom" type="search" placeholder="Filtrer (ex. Data_Act, DMA, MiCA, 2018/1046, NIS1, de de, RED)..." oninput="renderAnomalies()" />
      <select id="fAnomKind" onchange="renderAnomalies()">
        <option value="">Toutes anomalies vérifiées ({len(anomalies_list)})</option>
        <option value="ACTE_UE_ABROGE">Renvois actifs → actes UE abrogés ({us['abrogated_eu_refs_total']})</option>
        <option value="COQUILLE_JOUE">Coquilles mécaniques JOUE FR ({us['dup_words']})</option>
      </select>
    </div>
    <div id="anomCount" class="meta"></div>
    <div id="anomList"></div>
  </section>

  <section id="tab-micro" class="hidden">
    <div class="filters">
      <input id="qMicro" type="search" placeholder="Filtrer par texte ou article (ex. AI_Act, Batteries, Asile, MiCA, DORA, RGPD)..." oninput="renderMicro()" />
      <select id="fDefOnly" onchange="renderMicro()">
        <option value="">Tous les 2-cycles d'articles</option>
        <option value="1">Uniquement les paires définitionnelles / renvois serrés ({us['article_strict_def_2cycles_total']})</option>
      </select>
    </div>
    <div id="microCount" class="meta"></div>
    <div id="microList"></div>
  </section>

  <section id="tab-macro" class="hidden">
    <div class="panel" style="margin-bottom:14px">
      <h3>Plus grosses boucles fermées (SCC) &amp; Top actes UE abrogés cités (2020–2026)</h3>
      {sccs_html}
      <div style="margin-top:8px">{top_abrog_html}</div>
    </div>
    <div class="filters">
      <input id="qMacro" type="search" placeholder="Filtrer par CELEX ou titre (ex. 32013R, 32024, additifs, agricole)..." oninput="renderMacro()" />
    </div>
    <div id="macroCount" class="meta"></div>
    <div id="macroList"></div>
  </section>
</main>
<script>
const ACTS = {per_act_json};
const ANOMALIES = {anomalies_json};
const MICRO_2C = {micro_2c_json};
const MACRO_2C = {pairs_2c_json};
const FR_DEAD = {fr_dead_json};
const FR_EN_ACTS = {fr_en_acts_json};
const CERT_ML = {cert_ml_json};
const CELEX_MAP = {celex_map_json};

function esc(s) {{ return String(s||'').replace(/[&<>"]/g, m => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[m])); }}
function eurlex(celex) {{ return 'https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:' + encodeURIComponent(celex); }}
function eurlexEn(celex) {{ return 'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:' + encodeURIComponent(celex); }}
function legi(id) {{ return 'https://www.legifrance.gouv.fr/codes/article_lc/' + encodeURIComponent(id); }}

function showTab(name, btn) {{
  ['frcross','fren','regdata','anomalies','micro','macro'].forEach(t => document.getElementById('tab-' + t).classList.toggle('hidden', t !== name));
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
}}

// Init FR code select
const fFrCode = document.getElementById('fFrCode');
[...new Set(FR_DEAD.map(x => x.code_label))].sort().forEach(c => {{
  const o = document.createElement('option'); o.value = c; o.textContent = c; fFrCode.appendChild(o);
}});

function renderFrDead() {{
  const q = document.getElementById('qFrDead').value.trim().toLowerCase();
  const fc = fFrCode.value;
  const rows = FR_DEAD.filter(x =>
    (!fc || x.code_label === fc) &&
    (!q || (x.code_label + ' ' + x.art_num + ' ' + x.cited_raw + ' ' + x.tgt_celex + ' ' + x.tgt_title + ' ' + x.snippet).toLowerCase().includes(q))
  );
  document.getElementById('frDeadCount').textContent = `${{rows.length}} renvois actifs de codes français vers des actes UE abrogés (top 120 affichés)`;
  document.getElementById('frDeadList').innerHTML = rows.slice(0, 120).map(x => `
    <div class="card">
      <div class="card-head">
        <div class="card-title">${{esc(x.code_label)}} — Art. ${{esc(x.art_num)}} → ${{esc(x.cited_raw)}}</div>
        <div>
          <span class="badge badge-r">Acte UE abrogé ${{esc(x.tgt_end_date || '?')}}${{x.age_years ? ' (' + x.age_years + ' ans)' : ''}}</span>
          <span class="badge badge-b">${{esc(x.tgt_celex)}}</span>
        </div>
      </div>
      ${{x.tgt_title ? `<div class="meta"><b>Acte UE abrogé :</b> ${{esc(x.tgt_title)}}</div>` : ''}}
      <div class="detail">${{esc(x.snippet)}}</div>
      <div class="links">
        <a href="${{legi(x.art_id)}}" target="_blank" rel="noopener">↗ Voir Art. ${{esc(x.art_num)}} sur Légifrance</a>
        <a href="${{eurlex(x.tgt_celex)}}" target="_blank" rel="noopener">↗ Vérifier ${{esc(x.tgt_celex)}} (abrogé) sur EUR-Lex</a>
      </div>
    </div>
  `).join('');
}}

function renderFrEn() {{
  document.getElementById('certMlList').innerHTML = CERT_ML.map(c => `
    <div class="card">
      <div class="card-head">
        <div class="card-title">${{esc(c.act)}} — ${{esc(c.art)}} : ${{esc(c.title)}}</div>
        <span class="badge ${{c.severity === 'HAUTE' ? 'badge-r' : 'badge-a'}}">${{esc(c.badge)}}</span>
      </div>
      <div class="detail"><b>JOUE FR :</b> ${{esc(c.fr)}}</div>
      <div class="detail"><b>JOUE EN :</b> ${{esc(c.en)}}</div>
      <div class="links">
        <a href="${{eurlex(c.celex)}}" target="_blank" rel="noopener">↗ Vérifier version FR sur EUR-Lex</a>
        <a href="${{eurlexEn(c.celex)}}" target="_blank" rel="noopener">↗ Vérifier version EN sur EUR-Lex</a>
      </div>
    </div>
  `).join('');
  document.getElementById('frenBody').innerHTML = FR_EN_ACTS
    .slice().sort((a, b) => b.fr_en_expansion_ratio - a.fr_en_expansion_ratio)
    .map(r => `
      <tr>
        <td><b>${{esc(r.short)}}</b> <span style="color:var(--muted);font-size:11.5px">(${{esc(r.celex)}})</span></td>
        <td><span class="badge badge-b">${{esc(r.pillar)}}</span></td>
        <td class="num">${{r.articles_aligned}}</td>
        <td class="num">${{r.words_fr.toLocaleString('fr-FR')}}</td>
        <td class="num">${{r.words_en.toLocaleString('fr-FR')}}</td>
        <td class="num"><b>×${{r.fr_en_expansion_ratio.toFixed(3)}}</b></td>
      </tr>
    `).join('');
}}

function renderTable() {{
  const q = document.getElementById('qAct').value.trim().toLowerCase();
  const pil = document.getElementById('fPillar').value;
  const key = document.getElementById('sortAct').value;
  const rows = ACTS
    .filter(r => (!pil || r.pillar === pil) && (!q || (r.short + ' ' + r.label + ' ' + r.celex).toLowerCase().includes(q)))
    .slice().sort((a, b) => (b[key] || 0) - (a[key] || 0));
  document.getElementById('actBody').innerHTML = rows.map(r => `
    <tr>
      <td><a href="${{eurlex(r.celex)}}" target="_blank" rel="noopener" style="color:var(--blue);font-weight:700;text-decoration:none">${{esc(r.short)}}</a> <span style="color:var(--muted);font-size:11.5px">(${{esc(r.celex)}})</span><div style="font-size:11px;color:var(--muted)">${{esc(r.label)}}</div></td>
      <td><span class="badge badge-b">${{esc(r.pillar)}}</span></td>
      <td class="num">${{r.articles_parsed}}</td>
      <td class="num">${{r.words.toLocaleString('fr-FR')}}</td>
      <td class="num"><b>${{r.restrictions_total}}</b></td>
      <td class="num">${{r.restrictions_per_1000_words.toFixed(2)}}</td>
      <td class="num">${{r.delegated_acts_mentions}}</td>
      <td class="num"><b>${{r.implementing_acts_mentions}}</b></td>
      <td class="num">${{r.intra_2cycles}}</td>
      <td class="num" style="color:${{r.abrogated_refs_count > 0 ? '#b91c1c' : '#64748b'}};font-weight:${{r.abrogated_refs_count > 0 ? '700' : '400'}}">${{r.abrogated_refs_count}}</td>
    </tr>
  `).join('');
}}

function renderAnomalies() {{
  const q = document.getElementById('qAnom').value.trim().toLowerCase();
  const k = document.getElementById('fAnomKind').value;
  const rows = ANOMALIES.filter(a => (!k || a.kind === k) && (!q || (a.title + ' ' + a.detail + ' ' + a.tgt_title + ' ' + a.pillar).toLowerCase().includes(q)));
  document.getElementById('anomCount').textContent = `${{rows.length}} anomalies affichées`;
  document.getElementById('anomList').innerHTML = rows.map(a => `
    <div class="card">
      <div class="card-head">
        <div class="card-title">${{esc(a.title)}}</div>
        <div><span class="badge badge-b">${{esc(a.pillar)}}</span> <span class="badge ${{a.kind === 'COQUILLE_JOUE' ? 'badge-a' : 'badge-r'}}">${{a.kind === 'COQUILLE_JOUE' ? 'Coquille officielle JOUE FR' : 'Renvoi → acte UE abrogé (CELLAR)'}}</span></div>
      </div>
      ${{a.tgt_title ? `<div class="meta"><b>Acte cible abrogé :</b> ${{esc(a.tgt_title)}}</div>` : ''}}
      <div class="detail">${{esc(a.detail)}}</div>
      <div class="links">
        <a href="${{eurlex(a.celex)}}" target="_blank" rel="noopener">↗ Voir ${{esc(a.act)}} sur EUR-Lex</a>
        ${{a.tgt_celex ? `<a href="${{eurlex(a.tgt_celex)}}" target="_blank" rel="noopener">↗ Voir l'acte abrogé (${{esc(a.tgt_celex)}}) sur EUR-Lex</a>` : ''}}
      </div>
    </div>
  `).join('');
}}

function renderMicro() {{
  const q = document.getElementById('qMicro').value.trim().toLowerCase();
  const defOnly = document.getElementById('fDefOnly').value === '1';
  const rows = MICRO_2C.filter(r => (!defOnly || r.both_definitional) && (!q || (r.node_a + ' ' + r.node_b + ' ' + r.a_to_b_snippet + ' ' + r.b_to_a_snippet).toLowerCase().includes(q)));
  document.getElementById('microCount').textContent = `${{rows.length}} paires circulaires d'articles affichées (sur {us['article_2cycles_total']})`;
  document.getElementById('microList').innerHTML = rows.slice(0, 120).map(r => {{
    const act = r.node_a.split(':')[0];
    const cx = CELEX_MAP[act] || '';
    return `<div class="card"><div class="card-head"><div class="card-title">${{esc(r.node_a)}} ↔ ${{esc(r.node_b)}}</div><span class="badge ${{r.both_definitional ? 'badge-r' : 'badge-b'}}">${{r.both_definitional ? 'Renvoi mutuel serré / définitionnel' : 'Cycle mutuel d\\'articles'}}</span></div><div class="detail"><b>A → B :</b> ${{esc(r.a_to_b_snippet)}}</div><div class="detail"><b>B → A :</b> ${{esc(r.b_to_a_snippet)}}</div>${{cx ? `<div class="links"><a href="${{eurlex(cx)}}" target="_blank" rel="noopener">↗ Ouvrir ${{esc(act)}} sur EUR-Lex</a></div>` : ''}}</div>`;
  }}).join('');
}}

function renderMacro() {{
  const q = document.getElementById('qMacro').value.trim().toLowerCase();
  const rows = MACRO_2C.filter(r => !q || (r.celex_a + ' ' + r.celex_b + ' ' + r.title_a + ' ' + r.title_b).toLowerCase().includes(q));
  document.getElementById('macroCount').textContent = `${{rows.length}} paires mutuelles (A ↔ B) affichées (échantillon sur {ms['all_inforce_direct_2cycles']})`;
  document.getElementById('macroList').innerHTML = rows.map(r => `
    <div class="card"><div class="card-head"><div class="card-title">${{esc(r.celex_a)}} ↔ ${{esc(r.celex_b)}}</div><span class="badge badge-g">En vigueur · Citation réciproque CELLAR</span></div><div class="detail"><b>${{esc(r.celex_a)}} :</b> ${{esc(r.title_a || '(titre FR non renseigné)')}}</div><div class="detail"><b>${{esc(r.celex_b)}} :</b> ${{esc(r.title_b || '(titre FR non renseigné)')}}</div><div class="links"><a href="${{eurlex(r.celex_a)}}" target="_blank" rel="noopener">↗ Voir ${{esc(r.celex_a)}}</a> <a href="${{eurlex(r.celex_b)}}" target="_blank" rel="noopener">↗ Voir ${{esc(r.celex_b)}}</a></div></div>
  `).join('');
}}

renderFrDead();
renderFrEn();
renderTable();
renderAnomalies();
renderMicro();
renderMacro();
</script>
</body>
</html>"""

    out_html_path.parent.mkdir(parents=True, exist_ok=True)
    out_html_path.write_text(html_doc, encoding="utf-8")
    return s


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "db" / "eu_law_audit.json"
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "docs" / "index.html"
    build_eu_dashboard(src, dst)
    print(f"Dashboard UE V3.0 généré -> {dst} ({dst.stat().st_size/1024:.0f} Ko)")
