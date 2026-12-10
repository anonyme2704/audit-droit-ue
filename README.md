# Audit déterministe du droit européen (EUR-Lex / CELLAR)

**Site interactif (GitHub Pages)** : https://anonyme2704.github.io/audit-droit-ue/

Analyse technique, **strictement apolitique**, **0 €** et **100 % déterministe** (théorie des graphes — algorithme de Tarjan, sans Lean ni LLM) de la cohérence formelle du droit de l'Union européenne à partir des API Open Data officielles de l'Office des publications de l'UE (**CELLAR SPARQL** & **CELLAR REST XHTML**).

---

## Principaux résultats (vérifiables sur EUR-Lex)

### 1. Graphe macro de tout le droit UE en vigueur (CELLAR SPARQL + Tarjan)
- **216 cycles mutuels directs (`A ↔ B`)** entre règlements et directives UE officiellement en vigueur.
- Sur le graphe **2014–2026 en vigueur** (`5 683` actes, `13 489` arêtes de citation) :
  - **116 composantes fortement connexes** (`182` 2-cycles, `1` triangle strict `32019R2016 → 32019R2024 → 32019R2018 → 32019R2016`).
  - Plus grosse boucle fermée : **10 règlements/directives interconnectés** (Pacte Asile et Migration 2024 : `32024L1346`, `32024R1347` à `32024R1359`, `32024L1712`).
- **3 151 citations** par des actes UE **2020–2026 en vigueur** vers des actes officiellement **abrogés** (`in-force = false`, hors actes qu'ils abrogent ou modifient directement).

### 2. Graphe article par article sur 11 grands textes UE (Paquet Numérique & Finance)
*(RGPD, AI Act, DSA, DMA, Data Act, DGA, NIS2, CRA, DORA, MiCA, eIDAS — `829` articles, `1 521` liens)*
- **37 composantes fortement connexes**, **97 paires circulaires d'articles (`A ↔ B`)** et **19 triangles (`A → B → C → A`)**.
- **Cycle inter-règlements direct** : **`DORA (2022/2554) ↔ NIS2 (2022/2555)`**.
- **Anomalies objectives relevées dans les textes officiels français (JOUE)** :
  - **DMA (`32022R1925`), art. 2** : définit le *« service d'informatique en nuage »* par renvoi à la directive **NIS1 (`2016/1148`)**, abrogée par NIS2 depuis le 18 octobre 2024.
  - **Data Act (`32023R2854`), Article premier** : coquille officielle `« changement de de service de traitement de données »`.
  - **MiCA (`32023R1114`), Article 55** : coquille officielle `« ou de de la date d'admission à la négociation »`.

---

## Reproduire localement (0 €, Python 3.10+)

```bash
python scripts/fetch_eu_opendata.py     # Télécharge SPARQL + 11 XHTML FR depuis publications.europa.eu
python scripts/audit_eu_law.py          # Exécute Tarjan + détection d'anomalies (< 1 seconde)
python scripts/build_eu_dashboard.py    # Régénère docs/index.html
```

## Projet frère (apolitique)
- **Compilateur du droit français (69 codes + 118 531 textes non codifiés + 308 IDCC KALI + IG 2.0)** : https://anonyme2704.github.io/compilateur-droit-fr/
