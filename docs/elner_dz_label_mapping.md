# Correspondance des labels Hawas avec ELNER-DZ (référence WANLP)

Le cahier des charges du projet 3 (tourisme) mentionne les catégories **ELNER-DZ** (PER, LOC, ORG, PROD, EVENT, LANG, LAW, MISC, DATE, NORP). Hawas utilise des labels **métier** adaptés au patrimoine touristique algérien, en complément du gazetteer et du modèle BIO défini dans `docs/label_taxonomy.json`.

## Table de correspondance (conceptuelle)

| Label Hawas (entité extraite) | Rôle | Analogie ELNER-DZ / remarque |
|-------------------------------|------|------------------------------|
| `SITE` | Nom du lieu touristique (Timgad, Djémila, etc.) | **LOC** — lieu nommé |
| `WILAYA` | Localisation administrative (wilaya, code ou nom) | **LOC** |
| `TYPE` | Catégorie du site (mosquée, plage, site archéologique…) | **MISC** ou type de lieu spécifique au domaine |
| `PERIOD` | Époque historique (romain, ottoman…) | **MISC** / **DATE** selon le contexte (ici plutôt attribut historique) |
| `ATTR` | Descripteurs (mosaïque, dune, randonnée…) | **MISC** / mots-clés descriptifs |
| Sentiment (champ `sentiment` sur le résultat) | Avis du texte | Hors NER ELNER-DZ — analyse de sentiment appliquée au tourisme |

Les positions `start` / `end`, les formes **normalisées** et les **identifiants Wikidata** (`wikidata_id` sur les entités quand disponibles) suivent l’esprit des annotations JSON d’ELNER-DZ décrit dans le sujet.

## Fine-tuning

Le jeu d’étiquettes BIO pour le transformeur (MARBERT, etc.) reste défini dans la taxonomie du projet (`label_taxonomy.json`) ; l’alignement ci-dessus sert surtout à **justifier les choix** face au référentiel ELNER-DZ en soutenance.
