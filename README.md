# Audit déterministe du droit européen (EUR-Lex / CELLAR — V4.0)

**Site interactif (GitHub Pages)** : https://anonyme2704.github.io/audit-droit-ue/

Analyse technique, **strictement apolitique**, **0 €** et **100 % déterministe** (**sans Lean ni LLM**) de la cohérence formelle du droit de l'Union européenne et de son articulation avec les 69 codes français en vigueur, à partir des API Open Data officielles (**CELLAR SPARQL**, **CELLAR REST XHTML FR/EN/DE** et **DILA LEGI**).

---

## Nouveautés V4.0 (5 modules déterministes sur CELLAR Open Data)

### 1. Benchmark européen NIM (France vs 26 États membres, directives 2014–2025)
- Source officielle CELLAR (`measure_national_implementing`) : la **France se classe #5 sur 27** avec **`2 803` textes nationaux notifiés** (**`5,88` textes / directive**) contre une moyenne UE-27 de **`1 817,4`** — soit **`×1,66`** plus de textes que l'Allemagne (`1 684`) et **`×2,66`** plus que les Pays-Bas (`1 053`).
- Sur les directives phares :
  - **Marché de l'électricité (`2019/944`)** : **FR `107`** textes vs DE `45`, NL `52`, IE `6`, IT `2` (moy. UE `39,4` → **`×2,72`**).
  - **Énergies renouvelables RED II (`2018/2001`)** : **FR `98`** vs DE `29`, NL `48`, IE `5`, IT `1` (moy. UE `48,9` → **`×2,00`**).
  - **Directive-cadre Déchets (`2008/98/CE`)** : **FR `36`** vs DE `3`, NL `1`, IT `1` (moy. UE `15,2` → **`×2,37`**).
  - **Marchés publics (`2014/24/UE`)** : **FR `19`** vs DE `3`, NL `3`, IE `2`, IT `2` (moy. UE `9,8` → **`×1,94`**).

### 2. Triangulation trilingue FR vs EN vs DE (`12` textes majeurs · `976` articles · 0 faux positif)
Comparer 3 langues officielles prouve mathématiquement par vote **2 contre 1** quelle version officielle du JOUE comporte l'erreur. **5 erreurs de renvoi certifiées au JOUE** :
1. **Directive Marchés publics (`2014/24/UE`), Art. 60 § 3** — **Erreur FR (`EN == DE ≠ FR`)** : FR cite `« l’article 55, paragraphes 1 et 2 »` (information des candidats) alors que EN (`Article 57`) et DE (`Artikel 57`) renvoient correctement aux motifs d'exclusion.
2. **Règlement Pacte Asile APR (`2024/1348`), Art. 9 § 1** — **Double erreur DE (`FR == EN ≠ DE`)** : DE cite **`« gemäß [Artikel 9 Absätze 1 und 2 »`** (faux numéro d'article `9` au lieu de `17`, **et crochet de brouillon `[` non fermé publié tel quel au JOUE 2024 !**).
3. **Règlement Pacte Asile APR (`2024/1348`), Art. 23 § 7** — **Erreur DE (`FR == EN ≠ DE`)** : DE cite `Artikel 35` au lieu de `article 33` (FR & EN).
4. **RGPD (`2016/679`, texte JOUE 2016), Art. 28 § 7** — **Erreur DE (`FR == EN ≠ DE`)** : DE cite `Artikel 87 Absatz 2` (numéro national d'identification !) au lieu de `article 93, paragraphe 2` (procédure de comité — FR & EN).
5. **RGPD (`2016/679`, texte JOUE 2016), Art. 33 § 1** — **Erreur DE (`FR == EN ≠ DE`)** : DE cite `Artikel 51` au lieu de `article 55` (compétence de l'autorité de contrôle — FR & EN).

### 3. Arbre généalogique réel des actes dérivés publiés (`based_on`) & échéances Commission
- **`704` actes secondaires EN VIGUEUR** (sur `815` publiés) greffés sur nos 38 grands textes UE : **Code des douanes de l'Union (`283`)**, **Directive TVA (`128`)**, **RED II/III (`52`)**, **eIDAS (`41`)**, **IED (`38`)**, **MiCA (`37`)**, **CBAM (`16`)**, **Déchets (`14`)**, **RGPD (`12`)**, **DORA (`12`)**.
- **`58` échéances explicites** d'adoption d'actes délégués/d'exécution/RTS-ITS extraites du texte des règlements (dont `52` échues).

### 4. Calendrier 2026–2034 des clauses de réexamen UE (*Review / Sunset Clauses*)
- **`38` fenêtres légales de réexamen à venir** (pic en **2028 : `12` clauses**, **2027 : `8` clauses** : DSA fév. & nov. 2027, MiCA juin 2027, NIS2 oct. 2027, DORA janv. 2028, EUDR juin 2028, AI Act août 2028, CRA & Data Act sept. 2028, CSRD déc. 2028…).

### 5. Jurisprudence CJUE × France (CELLAR)
- **`7` arrêts en manquement** visant directement la République française (`2015–2026`, qualité de l'air `2008/50/CE`, eaux résiduaires `91/271/CEE`, etc.).
- **Top `25` textes UE** les plus générateurs de questions préjudicielles françaises (`2020–2026` : Bruxelles I bis `1215/2012`, CLP `1272/2008`, CDU `952/2013`, OCM `1308/2013`, Directive Services `2006/123/CE`, TVA `2006/112/CE`).
- **`5` arrêts CJUE récents sur la Directive Services `2006/123/CE` × France** (dont `Amazon EU` déc. 2025, `H3C` sept. 2024, `Cali Apartments` sept. 2020).

---

## Modules V1–V3 inclus
- **Cross-check UE × 69 codes français `VIGUEUR`** : **`4 005` articles FR** (`2,52 %`) citent `799` actes UE ; **`435` renvois actifs** dans **`359` articles FR** pointent vers **`169` actes UE officiellement abrogés** (âge moyen `8,38 ans`, record : `CGCT L.2213-5 → Seveso I 82/501/CEE`, abrogée depuis 27,8 ans).
- **Graphe Tarjan CELLAR & 28 textes (4 piliers)** : **`216` cycles directs `A ↔ B`**, **`116` SCC** (2014–2026, max `10` actes), **`3 151` liens macro** vers actes abrogés, **`1 166` délégations** à la Commission, **`1 402` restrictions RegData UE**, **`212` 2-cycles d'articles**, **`27` renvois UE → UE abrogés**, et **5 coquilles mécaniques JOUE FR/EN**.

---

## Projet frère (apolitique)
- **Compilateur du droit français (69 codes + 118 531 TNC + 308 IDCC KALI + IG 2.0)** : https://anonyme2704.github.io/compilateur-droit-fr/
