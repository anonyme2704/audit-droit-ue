# Audit déterministe du droit européen (EUR-Lex / CELLAR — V2.0)

**Site interactif (GitHub Pages)** : https://anonyme2704.github.io/audit-droit-ue/

Analyse technique, **strictement apolitique**, **0 €** et **100 % déterministe** (théorie des graphes Tarjan + croisement CELLAR `in-force` + compteur RegData & actes délégués — **sans Lean ni LLM**) de la cohérence formelle du droit de l'Union européenne à partir des API Open Data officielles de l'Office des publications de l'UE (**CELLAR SPARQL** & **CELLAR REST XHTML**).

---

## Principaux résultats (V2.0 — vérifiables sur EUR-Lex)

### 1. Graphe macro de tout le droit UE en vigueur (CELLAR SPARQL + Tarjan)
- **216 cycles mutuels directs (`A ↔ B`)** entre règlements et directives UE officiellement en vigueur.
- Sur le graphe **2014–2026 en vigueur** (`5 683` actes, `13 489` arêtes) : **116 composantes fortement connexes** (`182` 2-cycles, `1` triangle strict `32019R2016 → 32019R2024 → 32019R2018`). Plus grosse boucle fermée : **10 règlements/directives** (Pacte Asile & Migration 2024).
- **3 151 citations** par des actes UE **2020–2026 en vigueur** vers des actes officiellement **abrogés** (`in-force = false`, hors abrogation/modification directe) — **âge moyen : `6,98 ans` (médiane `5,64 ans`)**.

### 2. Audit multi-axes sur 28 grands textes UE (4 piliers · `1 655` articles · `710 455` mots)
*(Numérique & Cyber · Pacte Vert & ESG · Marché intérieur & Industrie · Pacte Asile 2024)*

- **1 166 délégations à la Commission européenne** dans seulement 28 textes (**`430` mentions d'actes délégués + `736` mentions d'actes d'exécution / RTS** — l'équivalent européen des décrets d'application). En tête : **MiCA**, **Batteries**, **Asile AMMR**, **DORA**, **PPWR Emballages 2025**, **Taxonomie** (`36` actes délégués pour 27 articles !), **AI Act**, **CRA**.
- **1 402 restrictions déontiques RegData UE** (densité record : **CRA** `5,89 / 1 000 mots`, **Batteries** `3,74`, **AI Act** `2,76`, **NIS2** `2,71`).
- **Cycles d'articles & inter-textes** : **`212` 2-cycles d'articles**, **`25` triangles**, **`60` SCC** (max `62` articles) ; cycles inter-textes complets sur le **Pacte Asile 2024** (`AMMR ↔ APR ↔ Filtrage ↔ Crise`) et **`DORA ↔ NIS2`**.
- **27 renvois actifs vérifiés vers des actes UE officiellement abrogés dans CELLAR** (ex. **Data Act art. 1** → `2015/847` abrogé fin 2024 ; **DMA art. 2** → `NIS1 2016/1148` abrogée oct. 2024 ; **DSA art. 43 / GPSR art. 41 / Asile AMMR art. 64** → Règlement financier `2018/1046` abrogé ; **RED II/III** → `2010/31/UE`, `2012/27/UE`, `2014/94/UE` ; **Marchés publics** → `2002/21/CE`, `2004/39/CE`, `2005/60/CE`, `1999/93/CE`).
- **3 coquilles mécaniques officielles dans le JOUE français (`de de`)** : **Data Act art. 1**, **MiCA art. 55**, **RED II/III art. 2**.

---

## Reproduire localement (0 €, Python 3.10+)

```bash
python scripts/fetch_eu_opendata.py     # Télécharge SPARQL + 29 XHTML FR + 958 statuts CELLAR
python scripts/audit_eu_law.py          # Tarjan + croisement CELLAR + RegData UE (3,1 s)
python scripts/build_eu_dashboard.py    # Régénère docs/index.html
```

## Projet frère (apolitique)
- **Compilateur du droit français (69 codes + 118 531 TNC + 308 IDCC KALI + IG 2.0)** : https://anonyme2704.github.io/compilateur-droit-fr/
