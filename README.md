# Audit déterministe du droit européen (EUR-Lex / CELLAR — V3.0)

**Site interactif (GitHub Pages)** : https://anonyme2704.github.io/audit-droit-ue/

Analyse technique, **strictement apolitique**, **0 €** et **100 % déterministe** (**sans Lean ni LLM**) de la cohérence formelle du droit de l'Union européenne et de son articulation avec les 69 codes français en vigueur, à partir des API Open Data officielles (**CELLAR SPARQL**, **CELLAR REST XHTML FR/EN** et **DILA LEGI**).

---

## Principaux résultats (V3.0 — 100 % vérifiables sur EUR-Lex & Légifrance)

### 1. Cross-check UE × France (69 codes français `VIGUEUR` × CELLAR `in-force`)
- **4 005 articles de codes français en vigueur** (`2,52 %` des `159 113` articles) citent explicitement **`799` règlements/directives UE** (en tête : **Code monétaire et financier** `11,99 %` / `620` art., **Code rural** `608`, **Transports** `442`, **Santé publique** `425`, **Environnement** `384`, **CGI** `7,24 %`, **Douanes** `6,79 %`, **CPCE** `6,68 %`).
- **435 renvois actifs** dans **`359` articles de codes français en vigueur** pointent vers **`169` règlements ou directives UE officiellement ABROGÉS** dans CELLAR — **âge moyen : `8,38 ans` (médiane `8,0 ans`)** :
  - **CGCT art. L. 2213-5** → directive Seveso I `82/501/CEE` (**abrogée en février 1999 — 27,8 ans**).
  - **Code rural art. L. 667-1** → règlement `(CEE) n° 2262/84` (abrogé oct. 2005 — **21,1 ans**).
  - **Code de la sécurité sociale art. L. 162-17-4** → règlement `(CEE) n° 2309/93` (abrogé nov. 2005 — **21,1 ans**).
  - **Code de l'environnement art. R. 541-7** → directive `75/442/CEE` (abrogée mai 2006 — **20,6 ans**).
  - Top actes UE abrogés encore cités dans nos codes : **Règlement PAC `1307/2013`** (`31×`), **Dublin III `604/2013`** (`22×`), **OCM `1234/2007`** (`19×`), **F-Gas `517/2014`** (`13×`), **IGP/AOP `1151/2012`** (`11×`).

### 2. Audit multilingue FR vs EN au Journal officiel de l'UE (`1 647` articles alignés sur 28 textes)
- **`705 930` mots FR** vs **`615 737` mots EN** (expansion linguistique française moyenne : **`×1,146`**, soit `+14,6 %`).
- Concordance > 99,9 % sur les seuils monétaires, pourcentages et délais, mais **3 défauts officiels certifiés au JOUE** :
  1. **Directive Marchés publics (`2014/24/UE`), Art. 60 § 3** : la version française renvoie à **`« l’article 55, paragraphes 1 et 2 »`** (information des candidats) alors que la version anglaise renvoie correctement à **`« paragraphs 1 and 2 … of Article 57 »`** (motifs d'exclusion !).
  2. **Règlement Procédure d'asile (`2024/1348`), Art. 28 § 1** : faute grammaticale au JOUE FR (`« peuvent communique une heure »`).
  3. **Règlement Emballages PPWR (`2025/40`), Art. 58 § 8 & § 9** : coquille typographique au JOUE EN (`« 3months »` deux fois).

### 3. Graphe Tarjan, Délégations à la Commission & Anomalies UE → UE
- **Macro CELLAR** : **216 cycles directs `A ↔ B`**, **116 SCC** (2014–2026, max `10` actes sur le Pacte Asile 2024), **3 151 citations** vers actes UE abrogés (âge moyen `6,98 ans`).
- **28 grands textes UE (4 piliers)** : **1 166 délégations** à la Commission (`430` actes délégués + `736` actes d'exécution), **1 402 restrictions RegData UE**, **212 2-cycles d'articles**, cycles inter-textes **Pacte Asile (4 en boucle)** & **`DORA ↔ NIS2`**, **27 renvois actifs → actes UE abrogés** (ex. DMA art. 2 → NIS1, Data Act art. 1 → `2015/847`), et **3 coquilles `de de` JOUE FR** (Data Act art. 1, MiCA art. 55, RED II/III art. 2).

---

## Projet frère (apolitique)
- **Compilateur du droit français (69 codes + 118 531 TNC + 308 IDCC KALI + IG 2.0)** : https://anonyme2704.github.io/compilateur-droit-fr/
