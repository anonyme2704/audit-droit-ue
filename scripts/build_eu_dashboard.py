#!/usr/bin/env python3
"""
Génère le tableau de bord interactif V2.0 `docs/index.html` pour le dépôt autonome `audit-droit-ue`
à partir de `db/eu_law_audit.json` (0 €, 100 % déterministe, zéro Lean, Open Data officiel CELLAR).
"""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import sys


def build_eu_dashboard(audit_json_path: Path, out_html_path: Path) -> dict:
    data = json.loads(audit_json_path.read_text(encoding="utf-8"))
    s = data["summary"]
    macro = data["macro"]
    micro = data["micro"]
    ms = s["macro_eu_inforce"]
    us = s["micro_flagship_acts"]
    today = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Top 10 textes par délégations à la Commission (actes délégués + actes d'exécution)
    by_sec = sorted(micro["per_act_stats"], key=lambda x: x["secondary_acts_total"], reverse=True)[:10]
    max_sec = by_sec[0]["secondary_acts_total"] if by_sec else 1
    sec_bars_html = "\n".join(
        f'<div class="bar-row"><span class="bar-lbl" title="{a["label"]}">{a["short"]} ({a["pillar"][:12]})</span>'
        f'<div class="bar-track"><div class="bar-fill" style="width:{a["secondary_acts_total"]*100/max_sec:.1f}%;background:linear-gradient(90deg,#1d4ed8,#0284c7)"></div></div>'
        f'<span class="bar-val">{a["secondary_acts_total"]}</span></div>'
        for a in by_sec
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

    # Top actes abrogés encore cités (macro 2020-2026) avec titre FR en tooltip
    top_abrog_html = " ".join(
        f'<a class="pill" title="{x["title_fr"]} (fin {x["end_date"]})" href="https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:{x["celex"]}" target="_blank" rel="noopener">{x["celex"]} <b>{x["citations"]}×</b></a>'
        for x in macro.get("top_abrogated_eu_acts_still_cited", [])[:10]
    )

    per_act_json = json.dumps(micro["per_act_stats"], ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    pairs_2c_json = json.dumps(macro.get("all_inforce_direct_2cycles_sample", []), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    micro_2c_json = json.dumps(micro.get("all_2cycles_sample", []), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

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
<title>Audit déterministe du droit européen V2.0 — Cycles, Actes abrogés, Délégations &amp; RegData UE</title>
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
  main {{ max-width:1400px; margin:20px auto; padding:0 20px 44px; }}
  .intro {{ background:#eff6ff; border-left:4px solid var(--blue); padding:13px 16px; border-radius:8px; font-size:13.5px; line-height:1.5; margin-bottom:16px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(175px,1fr)); gap:12px; margin-bottom:16px; }}
  .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:14px; }}
  .kpi .lbl {{ font-size:12px; color:var(--muted); }}
  .kpi .val {{ font-size:22px; font-weight:700; margin-top:4px; }}
  .kpi .sub {{ font-size:11.5px; color:var(--muted); margin-top:3px; }}
  .grid2 {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(340px,1fr)); gap:14px; margin-bottom:16px; }}
  .panel {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:14px 16px; }}
  .panel h3 {{ margin:0 0 10px; font-size:13px; color:var(--slate); text-transform:uppercase; letter-spacing:0.03em; }}
  .bar-row {{ display:grid; grid-template-columns:195px 1fr 48px; align-items:center; gap:8px; margin-bottom:5px; font-size:12px; }}
  .bar-lbl {{ white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-weight:600; }}
  .bar-track {{ height:8px; background:#e2e8f0; border-radius:999px; overflow:hidden; }}
  .bar-fill {{ height:100%; border-radius:999px; }}
  .bar-val {{ text-align:right; font-weight:700; color:var(--slate); }}
  .scc-row {{ font-size:12px; line-height:1.7; margin-bottom:5px; }}
  .scc-row a, .pill {{ color:var(--blue); text-decoration:none; font-weight:600; }}
  .scc-row a:hover {{ text-decoration:underline; }}
  .pill {{ display:inline-block; padding:3px 9px; margin:3px 4px 3px 0; border-radius:999px; background:#f1f5f9; border:1px solid #cbd5e1; font-size:12px; color:var(--ink); }}
  .tabs {{ display:flex; gap:8px; flex-wrap:wrap; margin:18px 0 12px; }}
  .tab-btn {{ padding:9px 15px; border-radius:8px; border:1px solid #cbd5e1; background:#fff; cursor:pointer; font-weight:600; font-size:13px; color:var(--slate); }}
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
    <h1><span style="display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:3px 9px;border-radius:999px;background:#1e3a8a;color:#fde047;vertical-align:middle;margin-right:8px">🇪🇺 Open Data UE · V2.0</span>Audit déterministe du droit européen (CELLAR / EUR-Lex)</h1>
    <p>Généré le {today} · {us['acts_parsed']} grands règlements/directives ({us['total_articles_parsed']:,} articles · {us['total_words']:,} mots) + graphe global CELLAR · 0 €, zéro Lean, 3,1 s</p>
  </div>
  <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
    <a class="nav-btn" style="background:#064e3b;border-color:#10b981;color:#d1fae5" href="https://anonyme2704.github.io/compilateur-droit-fr/">🇫🇷 Compilateur Droit français (Apolitique)</a>
    <a class="nav-btn" href="https://github.com/anonyme2704/audit-droit-ue" target="_blank" rel="noopener">↗ Code &amp; Données (GitHub)</a>
  </div>
</header>
<main>
  <div class="intro">
    <b>Audit strictement technique et neutre (0 €, 100 % déterministe — sans Lean ni LLM) :</b>
    branche l'algorithme de <b>Tarjan</b>, un croisement automatique contre les statuts officiels <b>CELLAR <code>in-force</code></b> et un compteur <b>RegData / actes délégués</b> sur les API Open Data de l'Office des publications de l'UE (<b>CELLAR SPARQL</b> &amp; <b>REST XHTML</b>).
    Couvre à la fois le graphe macro de tout le droit UE en vigueur et <b>{us['acts_parsed']} textes majeurs sur 4 piliers</b> (Numérique/Cyber, Pacte Vert/ESG, Marché intérieur/Industrie, Pacte Asile 2024).
    Export ouvert : <code>data/eu_law_audit_summary.json</code>.
  </div>

  <div class="kpis">
    <div class="kpi"><div class="lbl">Cycles directs UE (tout en vigueur)</div><div class="val" style="color:var(--blue)">{ms['all_inforce_direct_2cycles']:,}</div><div class="sub">paires A ↔ B · 116 SCC (2014–2026)</div></div>
    <div class="kpi"><div class="lbl">Liens macro → actes UE abrogés</div><div class="val" style="color:var(--red)">{ms['dangling_2020_2026_to_abrogated']:,}</div><div class="sub">âge moy. {ms['dangling_mean_age_years']} ans (méd. {ms['dangling_median_age_years']} ans)</div></div>
    <div class="kpi"><div class="lbl">Actes délégués &amp; d'exécution</div><div class="val" style="color:var(--eu)">{tot_sec:,}</div><div class="sub">{us['total_delegated_act_mentions']} délégués · {us['total_implementing_act_mentions']} d'exécution (28 textes)</div></div>
    <div class="kpi"><div class="lbl">Restrictions RegData (28 textes)</div><div class="val" style="color:var(--teal)">{us['total_restrictions_regdata']:,}</div><div class="sub">{us['total_words']:,} mots · {us['total_articles_parsed']:,} articles</div></div>
    <div class="kpi"><div class="lbl">Cycles d'articles (28 textes)</div><div class="val" style="color:var(--amber)">{us['article_2cycles_total']}</div><div class="sub">+ {us['article_strict_3cycles_total']} triangles · Asile 4-boucle &amp; DORA↔NIS2</div></div>
    <div class="kpi"><div class="lbl">Renvois abrogés &amp; coquilles FR</div><div class="val" style="color:#991b1b">{len(anomalies_list)}</div><div class="sub">{us['abrogated_eu_refs_total']} renvois abrogés CELLAR · {us['dup_words']} coquilles « de de »</div></div>
  </div>

  <div class="grid2">
    <div class="panel">
      <h3>Top 10 textes UE les plus générateurs d'actes délégués &amp; d'exécution</h3>
      {sec_bars_html}
      <p style="font-size:12px;color:var(--muted);margin:8px 0 0">Équivalent européen des renvois à décrets d'application : mesure le volume de législation secondaire déléguée à la Commission.</p>
    </div>
    <div class="panel">
      <h3>Boucles fermées (SCC) &amp; Top actes UE abrogés encore cités (2020–2026)</h3>
      {sccs_html}
      <p style="font-size:12px;color:var(--muted);margin:8px 0 6px"><b>Cycles inter-textes dans nos 4 piliers :</b> <b>Pacte Asile 2024</b> (4 règlements en boucle complète : AMMR ↔ APR ↔ Filtrage ↔ Crise) &amp; <b>DORA ↔ NIS2</b>.</p>
      <div style="margin-top:6px"><span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Actes abrogés les plus cités (survoler pour titre FR) :</span>{top_abrog_html}</div>
    </div>
  </div>

  <div class="tabs">
    <button class="tab-btn active" onclick="showTab('regdata', this)">📊 Classement des {us['acts_parsed']} grands textes UE (RegData &amp; Délégations)</button>
    <button class="tab-btn" onclick="showTab('anomalies', this)">🚨 Renvois actes abrogés &amp; Coquilles JOUE FR ({len(anomalies_list)})</button>
    <button class="tab-btn" onclick="showTab('micro', this)">🔁 Cycles d'articles ({len(micro.get('all_2cycles_sample', []))})</button>
    <button class="tab-btn" onclick="showTab('macro', this)">🌐 Cycles directs entre actes UE — CELLAR ({len(macro.get('all_inforce_direct_2cycles_sample', []))})</button>
  </div>

  <section id="tab-regdata">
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
          <tr>
            <th>Texte UE</th>
            <th>Pilier</th>
            <th class="num">Articles</th>
            <th class="num">Mots</th>
            <th class="num">Restrictions</th>
            <th class="num">Densité / 1k</th>
            <th class="num">Délégués</th>
            <th class="num">Exécution</th>
            <th class="num">2-cycles</th>
            <th class="num">Abrogés cités</th>
          </tr>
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
const CELEX_MAP = {celex_map_json};

function esc(s) {{ return String(s||'').replace(/[&<>"]/g, m => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[m])); }}
function eurlex(celex) {{ return 'https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:' + encodeURIComponent(celex); }}

function showTab(name, btn) {{
  ['regdata','anomalies','micro','macro'].forEach(t => document.getElementById('tab-' + t).classList.toggle('hidden', t !== name));
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
}}

function renderTable() {{
  const q = document.getElementById('qAct').value.trim().toLowerCase();
  const pil = document.getElementById('fPillar').value;
  const key = document.getElementById('sortAct').value;
  const rows = ACTS
    .filter(r => (!pil || r.pillar === pil) && (!q || (r.short + ' ' + r.label + ' ' + r.celex).toLowerCase().includes(q)))
    .slice()
    .sort((a, b) => (b[key] || 0) - (a[key] || 0));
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
  const rows = ANOMALIES.filter(a =>
    (!k || a.kind === k) &&
    (!q || (a.title + ' ' + a.detail + ' ' + a.tgt_title + ' ' + a.pillar).toLowerCase().includes(q))
  );
  document.getElementById('anomCount').textContent = `${{rows.length}} anomalies affichées`;
  document.getElementById('anomList').innerHTML = rows.map(a => `
    <div class="card">
      <div class="card-head">
        <div class="card-title">${{esc(a.title)}}</div>
        <div>
          <span class="badge badge-b">${{esc(a.pillar)}}</span>
          <span class="badge ${{a.kind === 'COQUILLE_JOUE' ? 'badge-a' : 'badge-r'}}">${{a.kind === 'COQUILLE_JOUE' ? 'Coquille officielle JOUE FR' : 'Renvoi → acte UE abrogé (CELLAR)'}}</span>
        </div>
      </div>
      ${{a.tgt_title ? `<div class="meta"><b>Acte cible abrogé :</b> ${{esc(a.tgt_title)}}</div>` : ''}}
      <div class="detail">${{esc(a.detail)}}</div>
      <div class="links">
        <a href="${{eurlex(a.celex)}}" target="_blank" rel="noopener">↗ Voir ${{esc(a.act)}} (${{esc(a.celex)}}) sur EUR-Lex</a>
        ${{a.tgt_celex ? `<a href="${{eurlex(a.tgt_celex)}}" target="_blank" rel="noopener">↗ Voir l'acte abrogé (${{esc(a.tgt_celex)}}) sur EUR-Lex</a>` : ''}}
      </div>
    </div>
  `).join('');
}}

function renderMicro() {{
  const q = document.getElementById('qMicro').value.trim().toLowerCase();
  const defOnly = document.getElementById('fDefOnly').value === '1';
  const rows = MICRO_2C.filter(r =>
    (!defOnly || r.both_definitional) &&
    (!q || (r.node_a + ' ' + r.node_b + ' ' + r.a_to_b_snippet + ' ' + r.b_to_a_snippet).toLowerCase().includes(q))
  );
  document.getElementById('microCount').textContent = `${{rows.length}} paires circulaires d'articles affichées (sur {us['article_2cycles_total']})`;
  document.getElementById('microList').innerHTML = rows.slice(0, 120).map(r => {{
    const act = r.node_a.split(':')[0];
    const cx = CELEX_MAP[act] || '';
    return `
    <div class="card">
      <div class="card-head">
        <div class="card-title">${{esc(r.node_a)}} ↔ ${{esc(r.node_b)}}</div>
        <span class="badge ${{r.both_definitional ? 'badge-r' : 'badge-b'}}">${{r.both_definitional ? 'Renvoi mutuel serré / définitionnel' : 'Cycle mutuel d\\'articles'}}</span>
      </div>
      <div class="detail"><b>A → B :</b> ${{esc(r.a_to_b_snippet)}}</div>
      <div class="detail"><b>B → A :</b> ${{esc(r.b_to_a_snippet)}}</div>
      ${{cx ? `<div class="links"><a href="${{eurlex(cx)}}" target="_blank" rel="noopener">↗ Ouvrir ${{esc(act)}} (${{esc(cx)}}) sur EUR-Lex</a></div>` : ''}}
    </div>`;
  }}).join('');
}}

function renderMacro() {{
  const q = document.getElementById('qMacro').value.trim().toLowerCase();
  const rows = MACRO_2C.filter(r =>
    !q || (r.celex_a + ' ' + r.celex_b + ' ' + r.title_a + ' ' + r.title_b).toLowerCase().includes(q)
  );
  document.getElementById('macroCount').textContent = `${{rows.length}} paires mutuelles (A ↔ B) affichées (échantillon sur {ms['all_inforce_direct_2cycles']})`;
  document.getElementById('macroList').innerHTML = rows.map(r => `
    <div class="card">
      <div class="card-head">
        <div class="card-title">${{esc(r.celex_a)}} ↔ ${{esc(r.celex_b)}}</div>
        <span class="badge badge-g">En vigueur · Citation réciproque CELLAR</span>
      </div>
      <div class="detail"><b>${{esc(r.celex_a)}} :</b> ${{esc(r.title_a || '(titre FR non renseigné)')}}</div>
      <div class="detail"><b>${{esc(r.celex_b)}} :</b> ${{esc(r.title_b || '(titre FR non renseigné)')}}</div>
      <div class="links">
        <a href="${{eurlex(r.celex_a)}}" target="_blank" rel="noopener">↗ Voir ${{esc(r.celex_a)}} sur EUR-Lex</a>
        <a href="${{eurlex(r.celex_b)}}" target="_blank" rel="noopener">↗ Voir ${{esc(r.celex_b)}} sur EUR-Lex</a>
      </div>
    </div>
  `).join('');
}}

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
    print(f"Dashboard UE V2.0 généré -> {dst} ({dst.stat().st_size/1024:.0f} Ko)")
