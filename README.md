# Audit déterministe du droit européen (EUR-Lex / CELLAR — V4.1)

**Site interactif (GitHub Pages)** : https://anonyme2704.github.io/audit-droit-ue/

Analyse technique, **strictement apolitique**, **0 €** et **100 % déterministe** (**sans Lean ni LLM**) de la cohérence formelle du droit de l'Union européenne et de son articulation avec les 69 codes français en vigueur, à partir des API Open Data officielles (**CELLAR SPARQL**, **CELLAR REST XHTML FR/EN/DE**, **textes consolidés `0...`**, **rectificatifs `...R(...)`** et **DILA LEGI**).

---

## Nouveautés V4.1 — Vérification des *corrigenda* & Classement rigoureux A / B / C

À la suite de l'échange méthodologique indépendant avec le projet **[ValentinStrach/eu-law-lean](https://github.com/ValentinStrach/eu-law-lean)** (voir son rapport comparatif `reports/2026-12-comparison-independent-audit.md`), la V4.1 intègre deux contrôles systématiques supplémentaires :

### 1. Vérification automatique des versions consolidées (`0...`) et *corrigenda* (`...R(xx)`) sur nos 10 défauts JOUE
Chaque défaut détecté au JOUE initial a été vérifié contre la dernière version consolidée et tous les rectificatifs publiés dans CELLAR au 10 décembre 2026 :
- **🚨 4 défauts TOUJOURS ACTIFS aujourd'hui (jamais rectifiés)** :
  1. **Directive Marchés publics (`2014/24/UE`), Art. 60 § 3 (FR)** — **Toujours présent dans la version consolidée `02014L0024-20260101` après 12 ans et 20 rectificatifs !** La version française renvoie à `« l’article 55, paragraphes 1 et 2 »` (information des candidats) alors que l'anglais (`Article 57`) et l'allemand (`Artikel 57`) renvoient correctement aux motifs d'exclusion.
  2. **Règlement Data Act (`2023/2854`), Art. 1 § 1 d) (FR)** — doublon `« changement de de service »` (non corrigé par `32023R2854R(01)`).
  3. **Règlement MiCA (`2023/1114`), Art. 55 al. 3 (FR)** — doublon `« ou de de la date d’admission »` (toujours présent dans `02023R1114-20240109`).
  4. **Règlement Emballages PPWR (`2025/40`), Art. 58 § 8 & § 9 (EN)** — `« 3months »` deux fois (aucun rectificatif EN).
- **✅ 6 erreurs réelles du JOUE original déjà rectifiées depuis par *corrigendum* ou révision** (qui confirment la sensibilité du triangulateur FR/EN/DE sur les publications initiales) :
  - **Pacte Asile APR (`2024/1348`)** : Art. 9 § 1 DE (`[Artikel 9` → `Artikel 17`), Art. 23 § 7 DE (`Artikel 35` → `Artikel 33`) et Art. 28 § 1 FR (`peuvent communique`) — rectifiés par `32024R1348R(01)` (`02024R1348-20260227`).
  - **RGPD (`2016/679`)** : Art. 28 § 7 DE (`Artikel 87` → `Artikel 93`) et Art. 33 § 1 DE (`Artikel 51` → `Artikel 55`) — rectifiés par `32016R0679R(01)`.
  - **RED II (`2018/2001`)** : Art. 2 pt 15 FR (`de de la chaleur`) — corrigé lors de la révision RED III (`02018L2001-20240716`).

### 2. Classification Classe A / B / C des chaînes d'abrogation & clauses de correspondance (`repeals`)
- **Codes français (`69` codes) → Actes UE abrogés (`435` renvois / `169` actes)** :
  - **`63` renvois en CLASSE A CERTIFIÉE** (vrais liens morts sans clause de correspondance générale ou acte expiré sans successeur dans CELLAR) : **`31×` PAC `1307/2013`** (abrogé par `2021/2115` Art. 154 sans redirection externe), **`7×` `436/2009`** (secteur vitivinicole), **`6×` RGEC `800/2008`**, **`6×` *de minimis* `1407/2013`** (expiré 2023 sans successeur), **`5×` plateforme ODR `524/2013`** (supprimée par `2024/3228`), etc.
  - **`203` renvois en Classe C-UE / obsolète Légifrance** : juridiquement redirigés en droit UE par clause de correspondance, mais affichant toujours un texte abrogé dans les codes français.
  - **`169` renvois** dont l'abrogeant est hors top 35 téléchargé (à vérifier).
- **28 grands textes UE → actes UE abrogés (`27` renvois)** : par transparence, **les 27 relèvent de la Classe C** (`3` dispositions transitoires d'auto-abrogation + `24` renvois redirigés en droit par clause de correspondance de l'acte successeur).

---

## Modules V4.0 inclus

1. **Benchmark européen NIM (France vs 26 États membres, directives 2014–2025)** : France **#5/27** (`2 803` textes notifiés, `5,88` / directive, vs moy. UE `1 817,4` ; **`×1,66`** l'Allemagne, **`×2,66`** les Pays-Bas ; `107` textes FR pour Électricité `2019/944`, `98` pour RED II `2018/2001`, `36` pour Déchets `2008/98/CE`).
2. **Arbre généalogique réel des actes dérivés publiés (`based_on`)** : **`704` actes secondaires EN VIGUEUR** (sur `815` publiés) greffés sur nos 38 textes (CDU `283`, TVA `128`, RED `52`, eIDAS `41`, IED `38`, MiCA `37`…) + `58` échéances d'adoption.
3. **Calendrier 2026–2034 des clauses de réexamen UE** : **`38` fenêtres légales** à venir (pic **2028 : `12` clauses**, **2027 : `8` clauses** : DSA, MiCA, NIS2, DORA, EUDR, AI Act, CRA, Data Act, CSRD).
4. **Jurisprudence CJUE × France** : **`7` arrêts en manquement** visant directement la République française (`2015–2026`), **Top 25** textes UE en préjudiciel FR (`2020–2026`), **`5` arrêts Directive Services `2006/123/CE`**.
5. **Graphe Tarjan CELLAR & RegData UE** : `216` cycles directs `A ↔ B`, `116` SCC (2014–2026, max `10` actes), `1 166` délégations à la Commission, `1 402` restrictions RegData UE, `212` 2-cycles d'articles.

---

## Projets frères & complémentaires
- **Compilateur du droit français (apolitique — 69 codes + 118 531 TNC + 308 IDCC KALI + IG 2.0)** : https://anonyme2704.github.io/compilateur-droit-fr/
- **Formalisation Lean 4 du droit UE & vérificateur de chaînes d'abrogation (projet indépendant)** : https://github.com/ValentinStrach/eu-law-lean
