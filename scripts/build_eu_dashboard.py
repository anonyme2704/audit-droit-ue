#!/usr/bin/env python3
"""
Génère le tableau de bord interactif `docs/index.html` pour le dépôt autonome `audit-droit-ue`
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
    us = s["micro_11_flagship_acts"]
    today = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Barres Top 11 textes du paquet numérique par nombre de liens / 2-cycles
    acts_sorted = sorted(micro["per_act_stats"], key=lambda x: x["outgoing_edges"], reverse=True)
    max_e = acts_sorted[0]["outgoing_edges"] if acts_sorted else 1
    act_bars_html = "\n".join(
        f'<div class="bar-row"><span class="bar-lbl" title="{a["label"]}">{a["short"]} ({a["articles_parsed"]} art.)</span>'
        f'<div class="bar-track"><div class="bar-fill" style="width:{a["outgoing_edges"]*100/max_e:.1f}%;background:linear-gradient(90deg,#1d4ed8,#0284c7)"></div></div>'
        f'<span class="bar-val">{a["outgoing_edges"]}</span></div>'
        for a in acts_sorted
    )

    # Top SCCs macro 2014-2026
    sccs_html = "\n".join(
        f'<div class="scc-row"><span class="badge badge-b">{sc["size"]} actes</span> '
        + " · ".join(
            f'<a href="https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:{c}" target="_blank" rel="noopener">{c}</a>'
            for c in sc["celex"]
        )
        + "</div>"
        for sc in macro.get("graph_2014_2026_sccs_top10", [])[:6]
    )

    # Top actes abrogés encore cités
    top_abrog_html = " ".join(
        f'<a class="pill" href="https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:{c}" target="_blank" rel="noopener">{c} <b>{n}×</b></a>'
        for c, n in macro.get("top_abrogated_eu_acts_still_cited", [])[:12]
    )

    # JSON embarqué léger
    pairs_2c_json = json.dumps(macro.get("all_inforce_direct_2cycles_sample", []), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    micro_2c_json = json.dumps(micro.get("all_2cycles_sample", []), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    micro_def_json = json.dumps(micro.get("strict_def_2cycles", []), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    inter_links_json = json.dumps(micro.get("top_inter_act_links", []), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    anomalies_list = []
    for x in micro.get("abrogated_directive_refs", []):
        if x["act"] == "eIDAS" and "95/46/CE" in x["abrogated_directive"]:
            continue
        anomalies_list.append({
            "kind": "DIRECTIVE_ABROGEE",
            "act": x["act"],
            "celex": x["celex"],
            "art": x["art"],
            "title": f"{x['act']} (Art. {x['art']}) → cite {x['abrogated_directive']}",
            "detail": x["snippet"],
        })
    for x in micro.get("dup_words", []):
        anomalies_list.append({
            "kind": "COQUILLE_JOUE",
            "act": x["act"],
            "celex": x["celex"],
            "art": x["art"],
            "title": f"{x['act']} (Art. {x['art']}) — Mot doublé officiel JOUE FR : « {x['match']} »",
            "detail": x["snippet"],
        })
    anomalies_json = json.dumps(anomalies_list, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    html_doc = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Audit déterministe du droit européen — Références circulaires &amp; liens cassés (EUR-Lex / CELLAR)</title>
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
  main {{ max-width:1380px; margin:20px auto; padding:0 20px 44px; }}
  .intro {{ background:#eff6ff; border-left:4px solid var(--blue); padding:13px 16px; border-radius:8px; font-size:13.5px; line-height:1.5; margin-bottom:16px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(185px,1fr)); gap:12px; margin-bottom:16px; }}
  .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:14px; }}
  .kpi .lbl {{ font-size:12px; color:var(--muted); }}
  .kpi .val {{ font-size:23px; font-weight:700; margin-top:4px; }}
  .kpi .sub {{ font-size:11.5px; color:var(--muted); margin-top:3px; }}
  .grid2 {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(340px,1fr)); gap:14px; margin-bottom:16px; }}
  .panel {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:14px 16px; }}
  .panel h3 {{ margin:0 0 10px; font-size:13px; color:var(--slate); text-transform:uppercase; letter-spacing:0.03em; }}
  .bar-row {{ display:grid; grid-template-columns:165px 1fr 48px; align-items:center; gap:8px; margin-bottom:5px; font-size:12px; }}
  .bar-lbl {{ white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-weight:600; }}
  .bar-track {{ height:8px; background:#e2e8f0; border-radius:999px; overflow:hidden; }}
  .bar-fill {{ height:100%; border-radius:999px; }}
  .bar-val {{ text-align:right; font-weight:700; color:var(--slate); }}
  .scc-row {{ font-size:12px; line-height:1.7; margin-bottom:6px; }}
  .scc-row a, .pill {{ color:var(--blue); text-decoration:none; font-weight:600; }}
  .scc-row a:hover {{ text-decoration:underline; }}
  .pill {{ display:inline-block; padding:3px 9px; margin:3px 4px 3px 0; border-radius:999px; background:#f1f5f9; border:1px solid #cbd5e1; font-size:12px; color:var(--ink); }}
  .tabs {{ display:flex; gap:8px; flex-wrap:wrap; margin:18px 0 12px; }}
  .tab-btn {{ padding:9px 15px; border-radius:8px; border:1px solid #cbd5e1; background:#fff; cursor:pointer; font-weight:600; font-size:13px; color:var(--slate); }}
  .tab-btn.active {{ background:#1e3a8a; color:#fff; border-color:#1e3a8a; }}
  .filters {{ display:flex; flex-wrap:wrap; gap:10px; background:var(--card); border:1px solid var(--border); border-radius:10px; padding:12px; margin-bottom:14px; }}
  .filters input, .filters select {{ padding:8px 10px; border:1px solid #cbd5e1; border-radius:6px; font-size:13px; }}
  .filters input {{ flex:1 1 260px; }}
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
    <h1><span style="display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:3px 9px;border-radius:999px;background:#1e3a8a;color:#fde047;vertical-align:middle;margin-right:8px">🇪🇺 Open Data UE · Apolitique</span>Audit déterministe du droit européen (CELLAR / EUR-Lex)</h1>
    <p>Généré le {today} · Algorithme de Tarjan (0 €, zéro Lean, 0,75 s) · 100 % vérifiable sur EUR-Lex</p>
  </div>
  <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
    <a class="nav-btn" style="background:#064e3b;border-color:#10b981;color:#d1fae5" href="https://anonyme2704.github.io/compilateur-droit-fr/">🇫🇷 Compilateur Droit français (Apolitique)</a>
    <a class="nav-btn" href="https://github.com/anonyme2704/audit-droit-ue" target="_blank" rel="noopener">↗ Code &amp; Données (GitHub)</a>
  </div>
</header>
<main>
  <div class="intro">
    <b>Objectif strictement technique et neutre :</b> démontrer que la détection de <b>références circulaires</b>, de <b>boucles normatives</b> et de <b>liens vers des actes abrogés</b> dans le droit de l'Union européenne ne nécessite ni Lean ni LLM coûteux — un graphe déterministe (<b>algorithme de Tarjan</b>) branché sur les API Open Data officielles de l'Office des publications de l'UE (<b>CELLAR SPARQL</b> &amp; <b>CELLAR REST XHTML</b>) y parvient en moins d'une seconde.
    Export ouvert : <code>data/eu_law_audit_summary.json</code>.
  </div>

  <div class="kpis">
    <div class="kpi"><div class="lbl">Cycles directs UE (tout en vigueur)</div><div class="val" style="color:var(--blue)">{ms['all_inforce_direct_2cycles']:,}</div><div class="sub">paires A ↔ B (Règlements / Directives)</div></div>
    <div class="kpi"><div class="lbl">Boucles SCC (UE 2014–2026)</div><div class="val" style="color:var(--eu)">{ms['graph_2014_2026_sccs']}</div><div class="sub">sur {ms['graph_2014_2026_nodes']:,} actes · max {ms['graph_2014_2026_largest_scc']} actes liés</div></div>
    <div class="kpi"><div class="lbl">Citations vers actes UE abrogés</div><div class="val" style="color:var(--red)">{ms['dangling_2020_2026_to_abrogated']:,}</div><div class="sub">actes 2020–2026 → in-force=false</div></div>
    <div class="kpi"><div class="lbl">11 textes numériques (articles)</div><div class="val">{us['total_articles_parsed']:,}</div><div class="sub">{us['total_article_edges']:,} liens intra &amp; inter-actes</div></div>
    <div class="kpi"><div class="lbl">Cycles d'articles (11 textes)</div><div class="val" style="color:var(--amber)">{us['article_2cycles_total']}</div><div class="sub">+ {us['article_strict_3cycles_total']} triangles · DORA ↔ NIS2</div></div>
    <div class="kpi"><div class="lbl">Anomalies JOUE FR vérifiées</div><div class="val" style="color:var(--teal)">{len(anomalies_list)}</div><div class="sub">DMA → NIS1 abrogée · Data Act / MiCA « de de »</div></div>
  </div>

  <div class="grid2">
    <div class="panel">
      <h3>Paquet Numérique &amp; Finance UE (11 textes · liens d'articles)</h3>
      {act_bars_html}
      <p style="font-size:12px;color:var(--muted);margin:8px 0 0">Cycle inter-règlements direct détecté : <b>DORA (2022/2554) ↔ NIS2 (2022/2555)</b> · Pivot central : <b>RGPD</b> (cité par 7 textes).</p>
    </div>
    <div class="panel">
      <h3>Plus grosses boucles fermées (SCC) — Actes UE en vigueur 2014–2026</h3>
      {sccs_html}
      <p style="font-size:12px;color:var(--muted);margin:10px 0 6px"><b>Triangle strict (A → B → C → A, sans 2-cycle interne) :</b>
        <a href="https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:32019R2016" target="_blank" rel="noopener">32019R2016</a> →
        <a href="https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:32019R2024" target="_blank" rel="noopener">32019R2024</a> →
        <a href="https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:32019R2018" target="_blank" rel="noopener">32019R2018</a>
      </p>
      <div style="margin-top:8px"><span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Actes abrogés les plus cités par des actes 2020–2026 en vigueur :</span>{top_abrog_html}</div>
    </div>
  </div>

  <div class="tabs">
    <button class="tab-btn active" onclick="showTab('anomalies', this)">🚨 Anomalies JOUE FR &amp; Directives abrogées ({len(anomalies_list)})</button>
    <button class="tab-btn" onclick="showTab('micro', this)">🔁 Cycles d'articles — 11 textes UE ({len(micro.get('all_2cycles_sample', []))})</button>
    <button class="tab-btn" onclick="showTab('macro', this)">🌐 Cycles directs entre actes UE — CELLAR ({len(macro.get('all_inforce_direct_2cycles_sample', []))})</button>
  </div>

  <section id="tab-anomalies">
    <div id="anomList"></div>
  </section>

  <section id="tab-micro" class="hidden">
    <div class="filters">
      <input id="qMicro" type="search" placeholder="Filtrer par texte ou article (ex. AI_Act, RGPD, MiCA, DORA, DSA, Art.49)..." oninput="renderMicro()" />
      <select id="fDefOnly" onchange="renderMicro()">
        <option value="">Tous les 2-cycles d'articles</option>
        <option value="1">Uniquement les 10 paires définitionnelles / renvois serrés</option>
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
const ANOMALIES = {anomalies_json};
const MICRO_2C = {micro_2c_json};
const MACRO_2C = {pairs_2c_json};
const CELEX_MAP = {{
  RGPD:'32016R0679', AI_Act:'32024R1689', DSA:'32022R2065', DMA:'32022R1925',
  Data_Act:'32023R2854', DGA:'32022R0868', NIS2:'32022L2555', CRA:'32024R2847',
  DORA:'32022R2554', MiCA:'32023R1114', eIDAS:'32014R0910'
}};

function esc(s) {{ return String(s||'').replace(/[&<>"]/g, m => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[m])); }}
function eurlex(celex) {{ return 'https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:' + encodeURIComponent(celex); }}

function showTab(name, btn) {{
  ['anomalies','micro','macro'].forEach(t => document.getElementById('tab-' + t).classList.toggle('hidden', t !== name));
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
}}

function renderAnomalies() {{
  document.getElementById('anomList').innerHTML = ANOMALIES.map(a => `
    <div class="card">
      <div class="card-head">
        <div class="card-title">${{esc(a.title)}}</div>
        <span class="badge ${{a.kind === 'COQUILLE_JOUE' ? 'badge-a' : 'badge-r'}}">${{a.kind === 'COQUILLE_JOUE' ? 'Coquille officielle JOUE FR' : 'Renvoi vers directive abrogée'}}</span>
      </div>
      <div class="detail">${{esc(a.detail)}}</div>
      <div class="links"><a href="${{eurlex(a.celex)}}" target="_blank" rel="noopener">↗ Vérifier ${{esc(a.celex)}} sur EUR-Lex</a></div>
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
  document.getElementById('microCount').textContent = `${{rows.length}} paires circulaires d'articles affichées`;
  document.getElementById('microList').innerHTML = rows.map(r => {{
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
  document.getElementById('macroCount').textContent = `${{rows.length}} paires mutuelles (A ↔ B) entre actes UE en vigueur (échantillon sur {ms['all_inforce_direct_2cycles']})`;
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
    print(f"Dashboard UE généré -> {dst} ({dst.stat().st_size/1024:.0f} Ko)")
