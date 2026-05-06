# Hawas — Problèmes rencontrés (3 diapositives)

*Contenu prêt à copier-coller dans PowerPoint / Google Slides, ou à afficher avec [Marp](https://marp.app/) (`---` = séparation des slides).*

---

## Diapositive 1 — NER multilingue et limites du modèle

**Titre suggéré :** Défis d’extraction d’entités (tourisme algérien)

- **Tokenisation (WordPiece)** : noms coupés en sous-mots (ex. *Timgad* → plusieurs tokens) → frontières d’entités fragiles.
- **Arabe / darija** : préfixes (**لـ** devant un site), guillemets, formulations courtes → le modèle ne couvre parfois que un suffixe (**يلة** au lieu du site entier).
- **Code-switching** : **f** collé à la wilaya (**Djémila f Sétif**) → étiquette **WILAYA** mal alignée.
- **Anglais / français** : articles (**the**, **le**) parfois étiquetés **TYPE** ; grands noms (**Casbah**, **Tipaza**) confondus entre **SITE** et **WILAYA**.
- **Généralisation** : quelques exemples « main » et des règles en inférence aident, mais le modèle ne remplace pas une couverture de données variée.

---

## Diapositive 2 — Données, scraping et outillage

**Titre suggéré :** Corpus, web et exécution

- **Wikipédia** : titres d’articles ≠ noms du catalogue (**Wilaya de Alger** inexistant ; plutôt *Alger (wilaya)*, *Wilaya d’Alger*…) → beaucoup de *not found* avant requêtes multi-titres.
- **Wikivoyage ≠ Wikipédia** : pas les mêmes URL ni la même couverture ; le script ne ciblait d’abord que le **fr** → impression de « rien en arabe » alors que l’arabe vit surtout sur **ar.wikipedia**.
- **Reddit (retiré)** : contenu surtout en anglais → risque de brouiller le modèle multilingue cible ; source exclue du pipeline.
- **Équilibre synthétique / réel** : ratio **max-synthetic-ratio**, scrapers optionnels, besoin de **rebuild + retrain** à chaque changement de données.
- **Environnement Windows** : confusion **PowerShell** (`.ps1`) vs **`py -3`** pour le script Python → erreur de syntaxe si on lance le mauvais interpréteur.

---

## Diapositive 3 — Pistes de correction et bilan

**Titre suggéré :** Ce que nous avons mis en place

- **Post-traitement** : nettoyage des **TYPE** « articles », recentrage **WILAYA** après **f**, expansion partielle via catalogue / wilayas.
- **Jeu de données** : exemples **synthétiques** ciblés (frontières NER), **templates** plus variés, script **`build_corpus_diverse`** (Wikipedia, Wikivoyage, augment, ratio).
- **Scraping plus robuste** : plusieurs titres candidats (sites, wilayas FR, thèmes AR/FR), variantes **Wikivoyage** (dont **ar**), cache à invalider si les titres changent.
- **Bilan** : problèmes à la **fois linguistiques** (multilingue, style réseaux sociaux) et **opérationnels** (API, noms de pages, cache) ; la solution reste **hybride** : données + modèle + règles + gazetteer.

---

*Projet Hawas — NER tourisme (FR / AR / darija).*
