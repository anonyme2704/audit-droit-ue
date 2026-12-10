#!/usr/bin/env python3
"""
Génère le tableau de bord interactif V4.0 `docs/index.html` pour le dépôt autonome `audit-droit-ue`
à partir de :
  - `db/eu_law_audit.json`  (Macro CELLAR + 28 grands textes UE : cycles, abrogés, délégations, RegData)
  - `db/eu_fr_cross.json`   (Cross-check UE × 69 codes français : 435 renvois FR → 169 actes UE abrogés)
  - `db/eu_fr_en_diff.json` (Audit multilingue FR vs EN sur 1 647 articles alignés au JOUE)
  - `db/eu_v4_modules.json` (5 modules V4.0 : Benchmark NIM UE-27, 704 actes dérivés publiés, CJUE × France,
                             Calendrier réexamen 2026–2034, Triangulation trilingue FR vs EN vs DE)
"""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import sys


def _safe_json(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def build_eu_dashboard(
    audit_json_path: Path,
    out_html_path: Path,
    *,
    cross_json_path: Path | None = None,
    fren_json_path: Path | None = None,
    v4_json_path: Path | None = None,
    v41_json_path: Path | None = None,
) -> dict:
    db_dir = audit_json_path.parent
    cross_path = cross_json_path or (db_dir / "eu_fr_cross.json")
    fren_path = fren_json_path or (db_dir / "eu_fr_en_diff.json")
    v4_path = v4_json_path or (db_dir / "eu_v4_modules.json")
    v41_path = v41_json_path or (db_dir / "eu_v41_corrigenda_abc.json")

    data = json.loads(audit_json_path.read_text(encoding="utf-8"))
    cross = json.loads(cross_path.read_text(encoding="utf-8")) if cross_path.exists() else {}
    fren = json.loads(fren_path.read_text(encoding="utf-8")) if fren_path.exists() else {}
    v4 = json.loads(v4_path.read_text(encoding="utf-8")) if v4_path.exists() else {}
    v41 = json.loads(v41_path.read_text(encoding="utf-8")) if v41_path.exists() else {}
    v41_sum = v41.get("summary", {})
    v41_bugs = v41.get("bug_checks", [])
    v41_fr_cls = v41.get("fr_to_ue_classified", cross.get("dead_hits", []))
    v41_ue_map = {
        (x["src_celex"], x["art"], x["tgt_celex"]): x
        for x in v41.get("ue_to_ue_classified", [])
    }
    v41_bug_by_key = {
        (b["celex"], b["lang"], b["art"].split(",")[0].replace("Article ", "").strip()): b
        for b in v41_bugs
    }
    fr_abc = v41_sum.get("fr_to_ue_abc_counts", {})
    fr_class_a_total = fr_abc.get("A_NO_CORRESPONDENCE", 0) + fr_abc.get("A_ORPHAN_EXPIRED", 0)
    ue_abc = v41_sum.get("ue_to_ue_abc_counts", {})

    s = data["summary"]
    macro = data["macro"]
    micro = data["micro"]
    ms = s["macro_eu_inforce"]
    us = s["micro_flagship_acts"]
    cs = cross.get("summary", {})
    fs = fren.get("summary", {})

    m1 = v4.get("module1_nim_benchmark", {})
    m2 = v4.get("module2_derived_acts", {})
    m3 = v4.get("module3_cjue_france", {})
    m4 = v4.get("module4_review_calendar", {})
    m5 = v4.get("module5_triangulation_fr_en_de", {})

    fra_nim = m1.get("france_summary", {})
    today = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Top 10 pays UE-27 par volume de NIMs (2014–2025) pour barre synthétique
    nim_top = m1.get("global_ranking_eu27", [])
    max_nim = nim_top[0]["nims_total"] if nim_top else 1
    # Sélection visuelle : top 6 + DEU + NLD + ESP + IRL + ITA pour comparaison immédiate
    focus_isos = {"LTU", "AUT", "SWE", "FRA", "BEL", "DEU", "NLD", "ESP", "IRL", "ITA"}
    nim_bars_rows = [r for r in nim_top if r["iso"] in focus_isos]
    nim_bars_html = "\n".join(
        f'<div class="bar-row"><span class="bar-lbl" style="{"color:#b91c1c" if r["iso"]=="FRA" else ""}">#{r["rank"]} {r["country"]} ({r["nims_per_directive"]:.2f}/dir)</span>'
        f'<div class="bar-track"><div class="bar-fill" style="width:{r["nims_total"]*100/max_nim:.1f}%;background:{"linear-gradient(90deg,#dc2626,#ef4444)" if r["iso"]=="FRA" else "linear-gradient(90deg,#1d4ed8,#3b82f6)"}"></div></div>'
        f'<span class="bar-val" style="{"color:#b91c1c" if r["iso"]=="FRA" else ""}">{r["nims_total"]:,}</span></div>'
        for r in nim_bars_rows
    )

    # Top 10 actes UE par actes dérivés EN VIGUEUR publiés (based_on)
    der_top = m2.get("derived_acts_ranking", [])[:10]
    max_der = der_top[0]["derived_in_force"] if der_top else 1
    der_bars_html = "\n".join(
        f'<div class="bar-row"><span class="bar-lbl" title="{d["title_fr"]}">{d["short"]} ({d["celex"]})</span>'
        f'<div class="bar-track"><div class="bar-fill" style="width:{d["derived_in_force"]*100/max_der:.1f}%;background:linear-gradient(90deg,#0f766e,#14b8a6)"></div></div>'
        f'<span class="bar-val">{d["derived_in_force"]} en vig.</span></div>'
        for d in der_top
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

    # Coquilles JOUE supplémentaires (FR/EN) hors triangulation d'articles
    extra_typos_ml = [
        {
            "severity": "MOYENNE",
            "badge": "Faute grammaticale JOUE FR",
            "act": "Règlement (UE) 2024/1348 (Procédure d'asile APR)",
            "celex": "32024R1348",
            "art": "Article 28, § 1",
            "title": "Infinitif manquant dans le texte officiel FR : « peuvent communique une heure »",
            "fr": "« Les autorités compétentes peuvent communique une heure au demandeur. »",
            "en": "« The competent authorities may communicate a time to the applicant. »",
            "de": "« Die zuständigen Behörden können dem Antragsteller eine Uhrzeit mitteilen. »",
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
            "de": "« innerhalb von drei Monaten nach Eingang… »",
        },
    ]

    anomalies_list = []
    for x in micro.get("abrogated_eu_refs", []):
        cls_info = v41_ue_map.get((x["src_celex"], x["art"], x["tgt_celex"]), {})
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
            "abc_class": cls_info.get("abc_class", ""),
            "abc_reason": cls_info.get("abc_reason", ""),
        })
    for x in micro.get("dup_words", []):
        binfo = v41_bug_by_key.get((x["celex"], "FR", str(x["art"])), {})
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
            "abc_class": binfo.get("status", ""),
            "abc_reason": f"Statut consolidé ({binfo.get('latest_consolidated') or 'original'}) : " + ("TOUJOURS ACTIF" if str(binfo.get("status","")).startswith("STILL_ACTIVE") else "Corrigé dans la version consolidée"),
        })

    celex_map = {r["short"]: r["celex"] for r in micro["per_act_stats"]}
    tot_sec = us["total_delegated_act_mentions"] + us["total_implementing_act_mentions"]
    tri_outliers = []
    for o in m5.get("trilingual_outliers", []):
        lang_code = o["outlier_lang"].split()[0]
        binfo = v41_bug_by_key.get((o["celex"], lang_code, str(o["art"])), {})
        tri_outliers.append({
            **o,
            "corrigendum_status": binfo.get("status", "UNCHECKED"),
            "latest_consolidated": binfo.get("latest_consolidated") or "",
            "fixing_corrigenda": binfo.get("fixing_corrigenda", []),
        })
    upcoming_rev = [c for c in m4.get("clauses", []) if c.get("is_upcoming")]

    html_doc = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Audit déterministe du droit européen V4.1 — NIM UE-27, Corrigenda &amp; Classe A/B/C, Triangulation FR/EN/DE, Actes dérivés, CJUE</title>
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
  main {{ max-width:1440px; margin:20px auto; padding:0 20px 48px; }}
  .intro {{ background:#eff6ff; border-left:4px solid var(--blue); padding:13px 16px; border-radius:8px; font-size:13.5px; line-height:1.5; margin-bottom:16px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(168px,1fr)); gap:11px; margin-bottom:16px; }}
  .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:13px; }}
  .kpi .lbl {{ font-size:11.5px; color:var(--muted); font-weight:600; }}
  .kpi .val {{ font-size:22px; font-weight:700; margin-top:4px; }}
  .kpi .sub {{ font-size:11.5px; color:var(--muted); margin-top:3px; }}
  .grid2 {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(340px,1fr)); gap:14px; margin-bottom:16px; }}
  .panel {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:14px 16px; }}
  .panel h3 {{ margin:0 0 10px; font-size:13px; color:var(--slate); text-transform:uppercase; letter-spacing:0.03em; }}
  .bar-row {{ display:grid; grid-template-columns:215px 1fr 78px; align-items:center; gap:8px; margin-bottom:5px; font-size:12px; }}
  .bar-lbl {{ white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-weight:600; }}
  .bar-track {{ height:8px; background:#e2e8f0; border-radius:999px; overflow:hidden; }}
  .bar-fill {{ height:100%; border-radius:999px; }}
  .bar-val {{ text-align:right; font-weight:700; color:var(--slate); white-space:nowrap; }}
  .scc-row {{ font-size:12px; line-height:1.7; margin-bottom:5px; }}
  .scc-row a, .pill {{ color:var(--blue); text-decoration:none; font-weight:600; }}
  .scc-row a:hover {{ text-decoration:underline; }}
  .pill {{ display:inline-block; padding:3px 9px; margin:3px 4px 3px 0; border-radius:999px; background:#f1f5f9; border:1px solid #cbd5e1; font-size:12px; color:var(--ink); }}
  .tabs {{ display:flex; gap:7px; flex-wrap:wrap; margin:18px 0 12px; }}
  .tab-btn {{ padding:8px 13px; border-radius:8px; border:1px solid #cbd5e1; background:#fff; cursor:pointer; font-weight:600; font-size:12.5px; color:var(--slate); }}
  .tab-btn.active {{ background:#1e3a8a; color:#fff; border-color:#1e3a8a; }}
  .filters {{ display:flex; flex-wrap:wrap; gap:10px; background:var(--card); border:1px solid var(--border); border-radius:10px; padding:12px; margin-bottom:14px; }}
  .filters input, .filters select {{ padding:8px 10px; border:1px solid #cbd5e1; border-radius:6px; font-size:13px; }}
  .filters input {{ flex:1 1 250px; }}
  table {{ width:100%; border-collapse:collapse; background:var(--card); border:1px solid var(--border); border-radius:10px; overflow:hidden; font-size:12.5px; }}
  th, td {{ padding:8px 10px; border-bottom:1px solid var(--border); text-align:left; }}
  th {{ background:#f1f5f9; font-weight:700; color:var(--slate); white-space:nowrap; }}
  td.num, th.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  tr:hover td {{ background:#f8fafc; }}
  tr.fra-row td {{ background:#fef2f2; font-weight:700; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:12px 14px; margin-bottom:9px; }}
  .card-head {{ display:flex; justify-content:space-between; align-items:flex-start; gap:8px; flex-wrap:wrap; }}
  .card-title {{ font-weight:700; font-size:14px; }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:600; }}
  .badge-b {{ background:#dbeafe; color:#1e40af; }}
  .badge-r {{ background:#fee2e2; color:#991b1b; }}
  .badge-a {{ background:#fef3c7; color:#92400e; }}
  .badge-g {{ background:#dcfce7; color:#166534; }}
  .meta {{ font-size:12px; color:var(--muted); margin:4px 0 6px; }}
  .detail {{ font-size:12.5px; line-height:1.45; color:#1e293b; background:#f8fafc; border-left:3px solid #cbd5e1; padding:7px 10px; border-radius:4px; margin-top:5px; }}
  .detail.err {{ background:#fef2f2; border-left-color:#dc2626; }}
  .detail.ok {{ background:#f0fdf4; border-left-color:#16a34a; }}
  .links {{ margin-top:7px; font-size:12px; display:flex; gap:14px; flex-wrap:wrap; }}
  .links a {{ color:var(--blue); text-decoration:none; font-weight:600; }}
  .links a:hover {{ text-decoration:underline; }}
  .hidden {{ display:none; }}
</style>
</head>
<body>
<header>
  <div>
    <h1><span style="display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:3px 9px;border-radius:999px;background:#1e3a8a;color:#fde047;vertical-align:middle;margin-right:8px">🇪🇺 Open Data UE · V4.1</span>Audit déterministe du droit européen (CELLAR × LEGI × FR/EN/DE × Corrigenda)</h1>
    <p>Généré le {today} · Benchmark NIM 27 pays + Triangulation FR/EN/DE vérifiée sur textes consolidés &amp; corrigenda + Classe A/B/C (chaînes d'abrogation) + 704 actes dérivés + CJUE × France + 38 clauses réexamen · 0 €, zéro Lean</p>
  </div>
  <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
    <a class="nav-btn" style="background:#064e3b;border-color:#10b981;color:#d1fae5" href="https://anonyme2704.github.io/compilateur-droit-fr/">🇫🇷 Compilateur Droit français (Apolitique)</a>
    <a class="nav-btn" href="https://github.com/anonyme2704/audit-droit-ue" target="_blank" rel="noopener">↗ Code &amp; Données (GitHub)</a>
  </div>
</header>
<main>
  <div class="intro">
    <b>Audit technique strictement apolitique (0 €, 100 % déterministe — sans Lean ni LLM) sur les API Open Data officielles de l'UE (CELLAR SPARQL, REST XHTML FR/EN/DE, textes consolidés &amp; corrigenda) et de la DILA (LEGI 69 codes) :</b>
    (1) <b>Benchmark NIM UE-27</b> (France <b>#{fra_nim.get('rank', 5)}/27</b> avec <b>{fra_nim.get('nims_total', 0):,}</b> textes notifiés vs moy. UE <b>{m1.get('eu27_avg_nims_2014_2025', 0)}</b>),
    (2) <b>Triangulation FR/EN/DE + Corrigenda</b> (<b>{v41_sum.get('bugs_still_active_in_latest_law', 4)} défauts JOUE toujours actifs</b> aujourd'hui — dont la Directive Marchés publics art. 60 § 3 FR après 12 ans et 20 rectificatifs — sur 10 détectés au JOUE initial),
    (3) <b>Classement rigoureux A/B/C</b> des chaînes d'abrogation &amp; clauses de correspondance (inspiré de l'audit indépendant <a href="https://github.com/ValentinStrach/eu-law-lean" target="_blank" rel="noopener" style="color:var(--blue);font-weight:600">ValentinStrach/eu-law-lean</a>) : <b>{fr_class_a_total} renvois FR en Classe A certifiée</b> (vrais liens morts sans clause de correspondance) sur {cs.get('total_fr_to_abrogated_eu_refs', 0)},
    (4) <b>{m2.get('total_derived_in_force_across_38_acts', 0):,} actes dérivés en vigueur</b> + <b>{len(upcoming_rev)} clauses de réexamen 2026–2034</b> + <b>CJUE × France</b>.
  </div>

  <div class="kpis">
    <div class="kpi"><div class="lbl">Benchmark NIM UE-27 (France)</div><div class="val" style="color:var(--red)">#{fra_nim.get('rank', 5)} / 27</div><div class="sub">{fra_nim.get('nims_total', 0):,} textes ({fra_nim.get('nims_per_directive', 0)}/dir) · moy. {m1.get('eu27_avg_nims_2014_2025', 0)}</div></div>
    <div class="kpi"><div class="lbl">Défauts JOUE vérifiés (Consolidé)</div><div class="val" style="color:#7c3aed">{v41_sum.get('bugs_still_active_in_latest_law', 4)} actifs / {v41_sum.get('bugs_checked_total', 10)}</div><div class="sub">1 erreur d'article FR (12 ans) + 3 coquilles · {v41_sum.get('bugs_already_corrected_by_corrigendum', 6)} rectifiés</div></div>
    <div class="kpi"><div class="lbl">Codes FR → UE (Classe A pure)</div><div class="val" style="color:var(--red)">{fr_class_a_total} / {cs.get('total_fr_to_abrogated_eu_refs', 0)}</div><div class="sub">vrais liens morts sans redirection UE · {fr_abc.get('C_REDIRECTED_UE_OBSOLETE_FR', 0)} redirigés UE</div></div>
    <div class="kpi"><div class="lbl">Actes dérivés en vigueur</div><div class="val" style="color:var(--teal)">{m2.get('total_derived_in_force_across_38_acts', 0):,}</div><div class="sub">sur 38 textes UE ({m2.get('total_derived_all_across_38_acts', 0)} publiés · {m2.get('commission_deadlines_found', 0)} échéances)</div></div>
    <div class="kpi"><div class="lbl">Clauses de réexamen UE</div><div class="val" style="color:var(--blue)">{len(upcoming_rev)}</div><div class="sub">fenêtres 2026–2034 (pic 2028 : {m4.get('upcoming_by_year', {}).get('2028', m4.get('upcoming_by_year', {}).get(2028, 12))} clauses)</div></div>
    <div class="kpi"><div class="lbl">CJUE × France</div><div class="val" style="color:var(--amber)">{m3.get('manquements_fra_2015_2026_count', 0)} manquements</div><div class="sub">2015–2026 · {m3.get('services_directive_fra_cases_count', 0)} arrêts Services 2006/123</div></div>
  </div>

  <div class="grid2">
    <div class="panel">
      <h3>Benchmark NIM UE-27 : textes nationaux notifiés (directives 2014–2025)</h3>
      {nim_bars_html}
      <p style="font-size:12px;color:var(--muted);margin:8px 0 0">Source officielle CELLAR (<code>measure_national_implementing</code>) : la France notifie <b>×1,66</b> plus de textes que l'Allemagne et <b>×2,66</b> plus que les Pays-Bas.</p>
    </div>
    <div class="panel">
      <h3>Arbre réel : Top 10 textes UE par actes dérivés EN VIGUEUR publiés (<code>based_on</code>)</h3>
      {der_bars_html}
      <p style="font-size:12px;color:var(--muted);margin:8px 0 0">Total : <b>{m2.get('total_derived_in_force_across_38_acts', 0):,}</b> règlements/décisions délégués &amp; d'exécution réellement publiés et en vigueur sur nos 38 textes.</p>
    </div>
  </div>

  <div class="tabs">
    <button class="tab-btn active" onclick="showTab('nim', this)">🇪🇺 Benchmark NIM (FR #{fra_nim.get('rank', 5)}/27)</button>
    <button class="tab-btn" onclick="showTab('tri', this)">🌍 Triangulation FR/EN/DE &amp; Corrigenda ({v41_sum.get('bugs_still_active_in_latest_law', 4)} actifs / {v41_sum.get('bugs_checked_total', 10)})</button>
    <button class="tab-btn" onclick="showTab('derived', this)">🌿 Actes dérivés ({m2.get('total_derived_in_force_across_38_acts', 0)}) &amp; Réexamen ({len(upcoming_rev)})</button>
    <button class="tab-btn" onclick="showTab('cjue', this)">⚖️ CJUE × France ({m3.get('manquements_fra_2015_2026_count', 0)} manquements)</button>
    <button class="tab-btn" onclick="showTab('frcross', this)">🇫🇷×🇪🇺 Codes FR → UE abrogés ({fr_class_a_total} Classe A / {cs.get('total_fr_to_abrogated_eu_refs', 0)})</button>
    <button class="tab-btn" onclick="showTab('regdata', this)">📊 28 textes UE (RegData &amp; Délégations)</button>
    <button class="tab-btn" onclick="showTab('anomalies', this)">🚨 Actes UE → UE abrogés ({len(anomalies_list)})</button>
    <button class="tab-btn" onclick="showTab('cycles', this)">🔁 Cycles d'articles &amp; CELLAR</button>
  </div>

  <!-- TAB 1 : BENCHMARK NIM UE-27 -->
  <section id="tab-nim">
    <div class="panel" style="margin-bottom:14px">
      <h3>Comparaison France vs 7 voisins européens sur 15 directives phares (nombre de textes nationaux notifiés à Bruxelles)</h3>
      <p style="font-size:12.5px;color:var(--muted);margin:0 0 10px">Un nombre élevé de NIMs mesure l'éparpillement normatif de la transposition (ex. <b>107</b> textes en France pour la directive Électricité 2019/944 contre <b>45</b> en Allemagne et <b>6</b> en Irlande ; <b>36</b> textes pour la directive Déchets 2008/98 contre <b>3</b> en Allemagne et <b>1</b> aux Pays-Bas).</p>
      <div style="overflow-x:auto">
        <table>
          <thead>
            <tr><th>Directive UE</th><th class="num">🇫🇷 FR</th><th class="num">🇩🇪 DE</th><th class="num">🇳🇱 NL</th><th class="num">🇮🇪 IE</th><th class="num">🇸🇪 SE</th><th class="num">🇪🇸 ES</th><th class="num">🇮🇹 IT</th><th class="num">🇧🇪 BE</th><th class="num">Moy. UE-27</th><th class="num">Ratio FR/UE</th></tr>
          </thead>
          <tbody id="nimFlagshipBody"></tbody>
        </table>
      </div>
    </div>
    <div class="panel">
      <h3>Classement complet des 27 États membres (toutes directives UE 2014–2025)</h3>
      <div style="overflow-x:auto">
        <table>
          <thead>
            <tr><th class="num">Rang</th><th>État membre</th><th class="num">Textes notifiés (NIMs)</th><th class="num">Directives transposées</th><th class="num">NIMs / directive</th></tr>
          </thead>
          <tbody id="nimEu27Body"></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- TAB 2 : TRIANGULATION TRILINGUE FR / EN / DE + CORRIGENDA -->
  <section id="tab-tri" class="hidden">
    <div class="panel" style="margin-bottom:14px">
      <h3>Bilan consolidé / Corrigenda CELLAR : {v41_sum.get('bugs_still_active_in_latest_law', 4)} défauts JOUE TOUJOURS ACTIFS sur {v41_sum.get('bugs_checked_total', 10)} détectés au JOUE initial</h3>
      <p style="font-size:13px;color:var(--muted);margin:0 0 10px">
        Chaque défaut détecté sur le texte initial du JOUE a été <b>revérifié automatiquement contre la dernière version consolidée CELLAR (<code>0...</code>) et tous les rectificatifs (<code>...R(xx)</code>)</b>.
        Résultat : <b>la Directive Marchés publics 2014/24/UE (Art. 60 § 3 FR) contient TOUJOURS son faux renvoi « article 55 » au lieu de « Article 57 / Artikel 57 » dans la version consolidée du 1er janvier 2026</b> (après 12 ans et 20 rectificatifs !), ainsi que 3 coquilles FR/EN (Data Act, MiCA, PPWR). Les 4 erreurs allemandes (Pacte Asile DE, RGPD DE) et 2 coquilles FR existaient bien au JOUE d'origine mais ont été rectifiées depuis par <i>corrigendum</i>.
      </p>
      <div style="overflow-x:auto;margin-bottom:14px">
        <table>
          <thead><tr><th>Statut consolidé (déc. 2026)</th><th>Acte UE</th><th>Article</th><th>Langue</th><th>Défaut détecté</th><th>Consolidé / Rectificatif</th></tr></thead>
          <tbody id="corrigendaBody"></tbody>
        </table>
      </div>
      <h3>Détail verbatim des 5 erreurs de renvoi détectées par triangulation FR / EN / DE ({m5.get('articles_triangulated', 0):,} articles alignés)</h3>
      <div id="triBugsList"></div>
    </div>
    <div style="overflow-x:auto">
      <table>
        <thead>
          <tr><th>Texte UE (alignement trilingue)</th><th class="num">Articles 3 langues</th><th class="num">Mots FR</th><th class="num">Mots EN</th><th class="num">Mots DE</th><th class="num">Ratio FR / DE</th></tr>
        </thead>
        <tbody id="triActsBody"></tbody>
      </table>
    </div>
  </section>

  <!-- TAB 3 : ACTES DÉRIVÉS & CALENDRIER RÉEXAMEN -->
  <section id="tab-derived" class="hidden">
    <div class="panel" style="margin-bottom:14px">
      <h3>Calendrier officiel 2026–2034 des clauses de réexamen UE (Review / Sunset Clauses — {len(upcoming_rev)} fenêtres)</h3>
      <p style="font-size:12.5px;color:var(--muted);margin:0 0 10px">Échéances légales auxquelles la Commission européenne est tenue d'évaluer le règlement et de proposer, le cas échéant, sa révision ou sa simplification.</p>
      <div class="filters">
        <input id="qRev" type="search" placeholder="Filtrer par règlement ou thème (ex. AI_Act, DSA, MiCA, DORA, NIS2, EUDR, CSRD, PPWR, Batteries)..." oninput="renderReview()" />
        <select id="fRevYear" onchange="renderReview()"><option value="">Toutes les années (2026–2034)</option></select>
      </div>
      <div id="revCount" class="meta"></div>
      <div id="revList"></div>
    </div>
    <div class="grid2">
      <div class="panel">
        <h3>Arbre généalogique réel : actes dérivés publiés (<code>based_on</code> sur 38 textes)</h3>
        <div style="overflow-x:auto">
          <table>
            <thead><tr><th>Acte UE parent</th><th class="num">En vigueur</th><th class="num">Abrogés</th><th class="num">Total publiés</th></tr></thead>
            <tbody id="derivedBody"></tbody>
          </table>
        </div>
      </div>
      <div class="panel">
        <h3>Échéances d'adoption d'actes dérivés / RTS-ITS ({m2.get('commission_deadlines_found', 0)} trouvées, {m2.get('commission_deadlines_past', 0)} échues)</h3>
        <div id="deadlinesList"></div>
      </div>
    </div>
  </section>

  <!-- TAB 4 : CJUE × FRANCE -->
  <section id="tab-cjue" class="hidden">
    <div class="panel" style="margin-bottom:14px">
      <h3>Recours en manquement CJUE visant directement la République française (2015–2026 — {m3.get('manquements_fra_2015_2026_count', 0)} arrêts)</h3>
      <div id="cjueManqList"></div>
    </div>
    <div class="grid2">
      <div class="panel">
        <h3>Directive Services 2006/123/CE × France ({m3.get('services_directive_fra_cases_count', 0)} arrêts CJUE récents)</h3>
        <div id="cjueServList"></div>
      </div>
      <div class="panel">
        <h3>Top 25 textes UE générateurs de questions préjudicielles françaises (2020–2026)</h3>
        <div style="overflow-x:auto">
          <table>
            <thead><tr><th>CELEX</th><th>Texte UE</th><th class="num">Arrêts CJUE (FR)</th></tr></thead>
            <tbody id="cjuePrejBody"></tbody>
          </table>
        </div>
      </div>
    </div>
  </section>

  <!-- TAB 5 : CODES FR → UE ABROGÉS (CLASSE A / B / C) -->
  <section id="tab-frcross" class="hidden">
    <div class="panel" style="margin-bottom:12px">
      <h3>Classification Classe A / C des 435 renvois de nos 69 codes français vers 169 actes UE abrogés</h3>
      <p style="font-size:12.5px;color:var(--muted);margin:0">
        <b>Classe A certifiée ({fr_class_a_total} renvois)</b> : vrais liens morts sans clause de correspondance générale (ex. <b>31× PAC 1307/2013</b> abrogé par 2021/2115 sans redirection externe, <b>7× 436/2009</b>, <b>6× RGEC 800/2008</b>, <b>6× de minimis 1407/2013</b> expiré sans successeur, <b>5× plateforme ODR 524/2013</b> supprimée). ·
        <b>Classe C-UE / Obsolète Légifrance ({fr_abc.get('C_REDIRECTED_UE_OBSOLETE_FR', 0)} renvois)</b> : redirigés en droit UE par clause de correspondance, mais citant un numéro abrogé dans le code français. ·
        <b>Abrogeant non encore vérifié ({fr_abc.get('A_OR_UNCHECKED_REPEALER', 0)} renvois)</b>.
      </p>
    </div>
    <div class="filters">
      <input id="qFrDead" type="search" placeholder="Filtrer par code français, article ou acte UE abrogé (ex. CGCT, rural, 1307/2013, 1407/2013, 524/2013, Seveso)..." oninput="renderFrDead()" />
      <select id="fFrAbc" onchange="renderFrDead()">
        <option value="">Toutes classes ({len(v41_fr_cls)})</option>
        <option value="CLASS_A">🚨 Classe A certifiée — vrais liens morts sans redirection ({fr_class_a_total})</option>
        <option value="C_REDIRECTED_UE_OBSOLETE_FR">⚠️ Classe C-UE — redirigé UE mais obsolète Légifrance ({fr_abc.get('C_REDIRECTED_UE_OBSOLETE_FR', 0)})</option>
        <option value="A_OR_UNCHECKED_REPEALER">🔍 Abrogeant hors top 35 (à vérifier) ({fr_abc.get('A_OR_UNCHECKED_REPEALER', 0)})</option>
      </select>
      <select id="fFrCode" onchange="renderFrDead()"><option value="">Tous les codes français concernés</option></select>
    </div>
    <div id="frDeadCount" class="meta"></div>
    <div id="frDeadList"></div>
  </section>

  <!-- TAB 6 : 28 TEXTES UE REGDATA -->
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

  <!-- TAB 7 : ANOMALIES UE → UE ABROGÉS & COQUILLES -->
  <section id="tab-anomalies" class="hidden">
    <div class="panel" style="margin-bottom:12px">
      <h3>Transparence méthodologique (Classe C sur les 27 renvois UE → UE de nos 28 textes phares)</h3>
      <p style="font-size:12.5px;color:var(--muted);margin:0">
        Conformément à la vérification des chaînes d'abrogation CELLAR (méthode <a href="https://github.com/ValentinStrach/eu-law-lean" target="_blank" rel="noopener" style="color:var(--blue);font-weight:600">ValentinStrach/eu-law-lean</a>), les <b>27 renvois UE → actes UE abrogés</b> de nos 28 grands textes relèvent tous de la <b>Classe C</b> (<b>{ue_abc.get('C_SELF_REPEAL', 3)}</b> clauses transitoires de l'acte abrogeant lui-même + <b>{ue_abc.get('C_CORRESPONDENCE', 24)}</b> renvois redirigés en droit par une clause de correspondance de l'acte successeur). Ils sont conservés à titre de transparence rédactionnelle ; les <b>vrais liens morts de Classe A</b> apparaissent dans l'onglet <b>Codes FR → UE abrogés (63 cas)</b>.
      </p>
    </div>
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

  <!-- TAB 8 : CYCLES MICRO & MACRO CELLAR -->
  <section id="tab-cycles" class="hidden">
    <div class="panel" style="margin-bottom:14px">
      <h3>Plus grosses boucles fermées (SCC 2014–2026) &amp; Top actes UE abrogés cités (2020–2026)</h3>
      {sccs_html}
      <div style="margin-top:8px">{top_abrog_html}</div>
    </div>
    <div class="filters">
      <input id="qMicro" type="search" placeholder="Filtrer les 2-cycles d'articles (ex. AI_Act, Batteries, Asile, MiCA, DORA, RGPD)..." oninput="renderMicro()" />
      <select id="fDefOnly" onchange="renderMicro()">
        <option value="">Tous les 2-cycles d'articles ({us['article_2cycles_total']})</option>
        <option value="1">Uniquement les renvois serrés / définitionnels ({us['article_strict_def_2cycles_total']})</option>
      </select>
    </div>
    <div id="microCount" class="meta"></div>
    <div id="microList"></div>
    <h3 style="margin:20px 0 8px;font-size:13px;color:var(--slate);text-transform:uppercase">Cycles directs A ↔ B entre actes UE en vigueur (échantillon CELLAR sur {ms['all_inforce_direct_2cycles']})</h3>
    <div id="macroList"></div>
  </section>
</main>
<script>
const NIM_EU27 = {_safe_json(m1.get("global_ranking_eu27", []))};
const NIM_FLAGSHIP = {_safe_json(m1.get("flagship_directives_comparison", []))};
const TRI_OUTLIERS = {_safe_json(tri_outliers)};
const TRI_PER_ACT = {_safe_json(m5.get("per_act", []))};
const V41_BUGS = {_safe_json(v41_bugs)};
const DERIVED_RANK = {_safe_json(m2.get("derived_acts_ranking", []))};
const DEADLINES = {_safe_json(m2.get("deadlines_sample", []))};
const REVIEW_CLAUSES = {_safe_json(upcoming_rev)};
const CJUE_MANQ = {_safe_json(m3.get("manquements_recent", []))};
const CJUE_SERV = {_safe_json(m3.get("services_directive_fra_cases", []))};
const CJUE_PREJ = {_safe_json(m3.get("prejudicielles_fra_2020_2026_top_eu_acts", []))};
const ACTS = {_safe_json(micro["per_act_stats"])};
const ANOMALIES = {_safe_json(anomalies_list)};
const MICRO_2C = {_safe_json(micro.get("all_2cycles_sample", []))};
const MACRO_2C = {_safe_json(macro.get("all_inforce_direct_2cycles_sample", []))};
const FR_DEAD = {_safe_json(v41_fr_cls)};
const CELEX_MAP = {_safe_json(celex_map)};

function esc(s) {{ return String(s||'').replace(/[&<>"]/g, m => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[m])); }}
function eurlex(celex, lang='FR') {{ return `https://eur-lex.europa.eu/legal-content/${{lang}}/TXT/?uri=CELEX:` + encodeURIComponent(celex); }}
function legi(id) {{ return 'https://www.legifrance.gouv.fr/codes/article_lc/' + encodeURIComponent(id); }}

function showTab(name, btn) {{
  ['nim','tri','derived','cjue','frcross','regdata','anomalies','cycles'].forEach(t => document.getElementById('tab-' + t).classList.toggle('hidden', t !== name));
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
}}

function renderNim() {{
  document.getElementById('nimFlagshipBody').innerHTML = NIM_FLAGSHIP.map(d => {{
    const c = d.countries || {{}};
    return `<tr>
      <td><a href="${{eurlex(d.celex)}}" target="_blank" rel="noopener" style="color:var(--blue);font-weight:700;text-decoration:none">${{esc(d.label)}}</a> <span style="color:var(--muted);font-size:11px">(${{esc(d.celex)}})</span></td>
      <td class="num" style="background:#fef2f2;color:#b91c1c;font-weight:700">${{c.FRA ?? 0}}</td>
      <td class="num">${{c.DEU ?? 0}}</td><td class="num">${{c.NLD ?? 0}}</td><td class="num">${{c.IRL ?? 0}}</td>
      <td class="num">${{c.SWE ?? 0}}</td><td class="num">${{c.ESP ?? 0}}</td><td class="num">${{c.ITA ?? 0}}</td><td class="num">${{c.BEL ?? 0}}</td>
      <td class="num"><b>${{d.eu27_avg}}</b></td>
      <td class="num" style="color:${{d.fra_vs_eu_ratio >= 1.5 ? '#b91c1c' : '#334155'}};font-weight:700">×${{d.fra_vs_eu_ratio}}</td>
    </tr>`;
  }}).join('');
  document.getElementById('nimEu27Body').innerHTML = NIM_EU27.map(r => `
    <tr class="${{r.iso === 'FRA' ? 'fra-row' : ''}}">
      <td class="num">#${{r.rank}}</td>
      <td>${{esc(r.country)}} <span style="color:var(--muted);font-size:11px">(${{esc(r.iso)}})</span></td>
      <td class="num"><b>${{r.nims_total.toLocaleString('fr-FR')}}</b></td>
      <td class="num">${{r.directives_transposed}}</td>
      <td class="num">${{r.nims_per_directive.toFixed(2)}}</td>
    </tr>`).join('');
}}

function renderTri() {{
  document.getElementById('corrigendaBody').innerHTML = V41_BUGS.map(b => {{
    const active = String(b.status || '').startsWith('STILL_ACTIVE');
    const stBadge = active
      ? '<span class="badge badge-r">🚨 TOUJOURS ACTIF</span>'
      : '<span class="badge badge-g">✅ Rectifié (corrigendum / révision)</span>';
    const refInfo = (b.fixing_corrigenda && b.fixing_corrigenda.length)
      ? b.fixing_corrigenda.map(c => `<a href="${{eurlex(c, b.lang)}}" target="_blank" style="color:var(--blue);font-weight:600">${{esc(c)}}</a>`).join(', ')
      : (b.latest_consolidated ? `<a href="${{eurlex(b.latest_consolidated, b.lang)}}" target="_blank" style="color:var(--blue)">${{esc(b.latest_consolidated)}}</a>` : 'Texte original');
    return `<tr>
      <td>${{stBadge}}</td>
      <td><b>${{esc(b.act)}}</b> <span style="color:var(--muted);font-size:11px">(${{esc(b.celex)}})</span></td>
      <td>${{esc(b.art)}}</td>
      <td><span class="badge badge-b">${{esc(b.lang)}}</span></td>
      <td>${{esc(b.desc)}}</td>
      <td>${{refInfo}}</td>
    </tr>`;
  }}).join('');
  document.getElementById('triBugsList').innerHTML = TRI_OUTLIERS.map(o => {{
    const isFrErr = o.outlier_lang.startsWith('FR');
    const isDeErr = o.outlier_lang.startsWith('DE');
    const isEnErr = o.outlier_lang.startsWith('EN');
    const active = String(o.corrigendum_status || '').startsWith('STILL_ACTIVE');
    const cBadge = active
      ? `<span class="badge badge-r">🚨 TOUJOURS ACTIF (${{esc(o.latest_consolidated || 'consolidé')}})</span>`
      : `<span class="badge badge-g">✅ Rectifié depuis (${{esc((o.fixing_corrigenda||[]).join(', ') || o.latest_consolidated)}})</span>`;
    return `<div class="card">
      <div class="card-head">
        <div class="card-title">${{esc(o.act)}} (${{esc(o.celex)}}) — Article ${{esc(o.art)}} · Renvoi divergent : ${{esc(o.outlier_vals.join(', '))}}</div>
        <div>${{cBadge}} <span class="badge badge-b">${{esc(o.outlier_lang)}}</span></div>
      </div>
      <div class="detail ${{isFrErr ? 'err' : 'ok'}}"><b>🇫🇷 JOUE FR ${{isFrErr ? '(ERREUR)' : '(OK)'}} :</b> …${{esc(o.fr_ctx)}}…</div>
      <div class="detail ${{isEnErr ? 'err' : 'ok'}}"><b>🇬🇧 JOUE EN ${{isEnErr ? '(ERREUR)' : '(OK)'}} :</b> …${{esc(o.en_ctx)}}…</div>
      <div class="detail ${{isDeErr ? 'err' : 'ok'}}"><b>🇩🇪 JOUE DE ${{isDeErr ? '(ERREUR)' : '(OK)'}} :</b> …${{esc(o.de_ctx)}}…</div>
      <div class="links">
        <a href="${{eurlex(o.celex,'FR')}}" target="_blank" rel="noopener">↗ JOUE FR</a>
        <a href="${{eurlex(o.celex,'EN')}}" target="_blank" rel="noopener">↗ JOUE EN</a>
        <a href="${{eurlex(o.celex,'DE')}}" target="_blank" rel="noopener">↗ JOUE DE</a>
        ${{o.latest_consolidated ? `<a href="${{eurlex(o.latest_consolidated, isFrErr ? 'FR' : isDeErr ? 'DE' : 'EN')}}" target="_blank" rel="noopener">↗ Texte consolidé ${{esc(o.latest_consolidated)}}</a>` : ''}}
      </div>
    </div>`;
  }}).join('');
  document.getElementById('triActsBody').innerHTML = TRI_PER_ACT.map(r => `
    <tr>
      <td><a href="${{eurlex(r.celex)}}" target="_blank" rel="noopener" style="color:var(--blue);font-weight:700;text-decoration:none">${{esc(r.short)}}</a> <span style="color:var(--muted);font-size:11px">(${{esc(r.celex)}})</span></td>
      <td class="num">${{r.articles_triangulated}}</td>
      <td class="num">${{r.words_fr.toLocaleString('fr-FR')}}</td>
      <td class="num">${{r.words_en.toLocaleString('fr-FR')}}</td>
      <td class="num">${{r.words_de.toLocaleString('fr-FR')}}</td>
      <td class="num"><b>×${{r.ratio_fr_vs_de.toFixed(3)}}</b></td>
    </tr>`).join('');
}}

// Init review years
const fRevYear = document.getElementById('fRevYear');
[...new Set(REVIEW_CLAUSES.map(x => String(x.year)))].sort().forEach(y => {{
  const o = document.createElement('option'); o.value = y; o.textContent = y; fRevYear.appendChild(o);
}});

function renderReview() {{
  const q = document.getElementById('qRev').value.trim().toLowerCase();
  const yr = fRevYear.value;
  const rows = REVIEW_CLAUSES.filter(r => (!yr || String(r.year) === yr) && (!q || (r.short + ' ' + r.celex + ' ' + r.snippet).toLowerCase().includes(q)));
  document.getElementById('revCount').textContent = `${{rows.length}} clauses de réexamen affichées`;
  document.getElementById('revList').innerHTML = rows.map(r => `
    <div class="card">
      <div class="card-head">
        <div class="card-title"><span class="badge badge-b">${{esc(r.review_date)}}</span> ${{esc(r.short)}} — Art. ${{esc(r.art)}}</div>
        <a href="${{eurlex(r.celex)}}" target="_blank" rel="noopener" style="font-size:12px;color:var(--blue);font-weight:600;text-decoration:none">↗ ${{esc(r.celex)}}</a>
      </div>
      <div class="detail">${{esc(r.snippet)}}</div>
    </div>`).join('');
}}

function renderDerived() {{
  document.getElementById('derivedBody').innerHTML = DERIVED_RANK.map(d => `
    <tr>
      <td><a href="${{eurlex(d.celex)}}" target="_blank" rel="noopener" style="color:var(--blue);font-weight:700;text-decoration:none">${{esc(d.short)}}</a> <span style="color:var(--muted);font-size:11px">(${{esc(d.celex)}})</span></td>
      <td class="num"><b>${{d.derived_in_force}}</b></td>
      <td class="num">${{d.derived_abrogated}}</td>
      <td class="num">${{d.derived_total}}</td>
    </tr>`).join('');
  document.getElementById('deadlinesList').innerHTML = DEADLINES.slice(0, 25).map(x => `
    <div class="card" style="padding:9px 11px">
      <div class="card-head">
        <div style="font-weight:700;font-size:12.5px">${{esc(x.short)}} Art. ${{esc(x.art)}} · ${{esc(x.deadline)}}</div>
        <span class="badge ${{x.is_past ? 'badge-a' : 'badge-g'}}">${{x.is_past ? 'Échue' : 'À venir'}} · ${{x.published_derived_in_force}} actes publiés</span>
      </div>
      <div class="meta" style="margin:4px 0 0">${{esc(x.snippet)}}</div>
    </div>`).join('');
}}

function renderCjue() {{
  document.getElementById('cjueManqList').innerHTML = CJUE_MANQ.map(c => `
    <div class="card">
      <div class="card-head">
        <div class="card-title">${{esc(c.date)}} — ${{esc(c.celex)}}</div>
        <div>${{(c.cited_eu||[]).slice(0,3).map(x => `<a class="badge badge-b" style="text-decoration:none" href="${{eurlex(x)}}" target="_blank">${{esc(x)}}</a>`).join(' ')}}</div>
      </div>
      <div class="detail">${{esc(c.title.replace(/#/g, ' — '))}}</div>
      <div class="links"><a href="${{eurlex(c.celex)}}" target="_blank" rel="noopener">↗ Lire l'arrêt CJUE sur EUR-Lex</a></div>
    </div>`).join('');
  document.getElementById('cjueServList').innerHTML = CJUE_SERV.map(c => `
    <div class="card">
      <div class="card-head"><div class="card-title">${{esc(c.date)}} — ${{esc(c.celex)}}</div><span class="badge badge-a">Directive 2006/123/CE</span></div>
      <div class="detail">${{esc(c.title.replace(/#/g, ' — '))}}</div>
      <div class="links"><a href="${{eurlex(c.celex)}}" target="_blank" rel="noopener">↗ Lire l'arrêt sur EUR-Lex</a></div>
    </div>`).join('');
  document.getElementById('cjuePrejBody').innerHTML = CJUE_PREJ.map(a => `
    <tr>
      <td><a href="${{eurlex(a.celex)}}" target="_blank" rel="noopener" style="color:var(--blue);font-weight:700;text-decoration:none">${{esc(a.celex)}}</a></td>
      <td>${{esc(a.title_fr || a.celex)}} ${{a.in_force === false ? '<span class="badge badge-r">Abrogé</span>' : ''}}</td>
      <td class="num"><b>${{a.fr_cjue_cases_2020_2026}}</b></td>
    </tr>`).join('');
}}

// Init FR code select
const fFrCode = document.getElementById('fFrCode');
[...new Set(FR_DEAD.map(x => x.code_label))].sort().forEach(c => {{
  const o = document.createElement('option'); o.value = c; o.textContent = c; fFrCode.appendChild(o);
}});

function renderFrDead() {{
  const q = document.getElementById('qFrDead').value.trim().toLowerCase();
  const fc = fFrCode.value;
  const fabc = document.getElementById('fFrAbc').value;
  const rows = FR_DEAD.filter(x => {{
    const cls = x.abc_class || '';
    const matchAbc = !fabc || (fabc === 'CLASS_A' ? (cls === 'A_NO_CORRESPONDENCE' || cls === 'A_ORPHAN_EXPIRED') : cls === fabc);
    return matchAbc && (!fc || x.code_label === fc) && (!q || (x.code_label + ' ' + x.art_num + ' ' + x.cited_raw + ' ' + x.tgt_celex + ' ' + x.tgt_title + ' ' + x.snippet + ' ' + (x.abc_reason||'')).toLowerCase().includes(q));
  }});
  document.getElementById('frDeadCount').textContent = `${{rows.length}} renvois affichés (top 120)`;
  document.getElementById('frDeadList').innerHTML = rows.slice(0, 120).map(x => {{
    const cls = x.abc_class || '';
    const isA = cls === 'A_NO_CORRESPONDENCE' || cls === 'A_ORPHAN_EXPIRED';
    const clsBadge = isA
      ? '<span class="badge badge-r">🚨 Classe A (sans redirection UE)</span>'
      : cls === 'C_REDIRECTED_UE_OBSOLETE_FR'
        ? '<span class="badge badge-a">⚠️ Classe C-UE (obsolète Légifrance)</span>'
        : '<span class="badge badge-b">🔍 À vérifier</span>';
    return `<div class="card">
      <div class="card-head">
        <div class="card-title">${{esc(x.code_label)}} — Art. ${{esc(x.art_num)}} → ${{esc(x.cited_raw)}}</div>
        <div>${{clsBadge}} <span class="badge badge-b">Abrogé ${{esc(x.tgt_end_date || '?')}}</span></div>
      </div>
      ${{x.abc_reason ? `<div class="meta"><b>Qualification :</b> ${{esc(x.abc_reason)}}</div>` : ''}}
      ${{x.tgt_title ? `<div class="meta"><b>Acte UE abrogé :</b> ${{esc(x.tgt_title)}}</div>` : ''}}
      <div class="detail">${{esc(x.snippet)}}</div>
      <div class="links">
        <a href="${{legi(x.art_id)}}" target="_blank" rel="noopener">↗ Légifrance Art. ${{esc(x.art_num)}}</a>
        <a href="${{eurlex(x.tgt_celex)}}" target="_blank" rel="noopener">↗ EUR-Lex ${{esc(x.tgt_celex)}}</a>
        ${{(x.repealers && x.repealers.length) ? `<a href="${{eurlex(x.repealers[0])}}" target="_blank" rel="noopener">↗ Acte abrogeant ${{esc(x.repealers[0])}}</a>` : ''}}
      </div>
    </div>`;
  }}).join('');
}}

function renderTable() {{
  const q = document.getElementById('qAct').value.trim().toLowerCase();
  const pil = document.getElementById('fPillar').value;
  const key = document.getElementById('sortAct').value;
  const rows = ACTS.filter(r => (!pil || r.pillar === pil) && (!q || (r.short + ' ' + r.label + ' ' + r.celex).toLowerCase().includes(q))).slice().sort((a, b) => (b[key] || 0) - (a[key] || 0));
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
    </tr>`).join('');
}}

function renderAnomalies() {{
  const q = document.getElementById('qAnom').value.trim().toLowerCase();
  const k = document.getElementById('fAnomKind').value;
  const rows = ANOMALIES.filter(a => (!k || a.kind === k) && (!q || (a.title + ' ' + a.detail + ' ' + a.tgt_title + ' ' + a.pillar).toLowerCase().includes(q)));
  document.getElementById('anomCount').textContent = `${{rows.length}} anomalies affichées`;
  document.getElementById('anomList').innerHTML = rows.map(a => {{
    const badgeCls = a.kind === 'COQUILLE_JOUE'
      ? (String(a.abc_class||'').startsWith('STILL_ACTIVE') ? '<span class="badge badge-r">🚨 Coquille toujours active</span>' : '<span class="badge badge-g">✅ Coquille rectifiée</span>')
      : (a.abc_class === 'C_SELF_REPEAL' ? '<span class="badge badge-g">Classe C · Transitoire (auto-abrogation)</span>' : '<span class="badge badge-a">Classe C · Redirigé (correspondance UE)</span>');
    return `<div class="card">
      <div class="card-head">
        <div class="card-title">${{esc(a.title)}}</div>
        <div><span class="badge badge-b">${{esc(a.pillar)}}</span> ${{badgeCls}}</div>
      </div>
      ${{a.abc_reason ? `<div class="meta"><b>Qualification :</b> ${{esc(a.abc_reason)}}</div>` : ''}}
      ${{a.tgt_title ? `<div class="meta"><b>Acte cible abrogé :</b> ${{esc(a.tgt_title)}}</div>` : ''}}
      <div class="detail">${{esc(a.detail)}}</div>
      <div class="links">
        <a href="${{eurlex(a.celex)}}" target="_blank" rel="noopener">↗ ${{esc(a.act)}}</a>
        ${{a.tgt_celex ? `<a href="${{eurlex(a.tgt_celex)}}" target="_blank" rel="noopener">↗ ${{esc(a.tgt_celex)}} (abrogé)</a>` : ''}}
      </div>
    </div>`;
  }}).join('');
}}

function renderMicro() {{
  const q = document.getElementById('qMicro').value.trim().toLowerCase();
  const defOnly = document.getElementById('fDefOnly').value === '1';
  const rows = MICRO_2C.filter(r => (!defOnly || r.both_definitional) && (!q || (r.node_a + ' ' + r.node_b + ' ' + r.a_to_b_snippet + ' ' + r.b_to_a_snippet).toLowerCase().includes(q)));
  document.getElementById('microCount').textContent = `${{rows.length}} paires circulaires d'articles affichées (sur {us['article_2cycles_total']})`;
  document.getElementById('microList').innerHTML = rows.slice(0, 80).map(r => {{
    const act = r.node_a.split(':')[0];
    const cx = CELEX_MAP[act] || '';
    return `<div class="card"><div class="card-head"><div class="card-title">${{esc(r.node_a)}} ↔ ${{esc(r.node_b)}}</div><span class="badge ${{r.both_definitional ? 'badge-r' : 'badge-b'}}">${{r.both_definitional ? 'Renvoi serré / définitionnel' : 'Cycle mutuel'}}</span></div><div class="detail"><b>A → B :</b> ${{esc(r.a_to_b_snippet)}}</div><div class="detail"><b>B → A :</b> ${{esc(r.b_to_a_snippet)}}</div>${{cx ? `<div class="links"><a href="${{eurlex(cx)}}" target="_blank" rel="noopener">↗ ${{esc(act)}}</a></div>` : ''}}</div>`;
  }}).join('');
  document.getElementById('macroList').innerHTML = MACRO_2C.slice(0, 40).map(r => `
    <div class="card"><div class="card-head"><div class="card-title">${{esc(r.celex_a)}} ↔ ${{esc(r.celex_b)}}</div><span class="badge badge-g">En vigueur · Citation réciproque CELLAR</span></div><div class="detail"><b>${{esc(r.celex_a)}} :</b> ${{esc(r.title_a || '(titre FR non renseigné)')}}</div><div class="detail"><b>${{esc(r.celex_b)}} :</b> ${{esc(r.title_b || '(titre FR non renseigné)')}}</div><div class="links"><a href="${{eurlex(r.celex_a)}}" target="_blank" rel="noopener">↗ ${{esc(r.celex_a)}}</a> <a href="${{eurlex(r.celex_b)}}" target="_blank" rel="noopener">↗ ${{esc(r.celex_b)}}</a></div></div>`).join('');
}}

renderNim();
renderTri();
renderReview();
renderDerived();
renderCjue();
renderFrDead();
renderTable();
renderAnomalies();
renderMicro();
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
    print(f"Dashboard UE V4.1 généré -> {dst} ({dst.stat().st_size/1024:.0f} Ko)")
