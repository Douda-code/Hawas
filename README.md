# Hawas — Système intelligent d'extraction d'entités nommées pour le patrimoine touristique algérien

Projet WANLP (M1-SDIA) — Extraction NER multilingue (arabe, darija, français) appliquée au tourisme algérien.

## Fonctionnalités

| Fonctionnalité | Description |
|---|---|
| **Extraction NER** | Identification automatique des sites touristiques, wilayas, types de sites, périodes historiques et descripteurs |
| **Analyse de sentiment** | Détection du sentiment (positif/négatif/neutre/mixte) dans les avis de visiteurs |
| **Base de connaissances** | Catalogue de 40+ sites touristiques algériens avec coordonnées GPS, descriptions FR/AR |
| **Carte interactive** | Carte Leaflet avec marqueurs clusterisés, filtres par type/période/UNESCO |
| **Upload fichier** | Support TXT et PDF |
| **Recherche & filtres** | Recherche par mot-clé, wilaya, type de site, période historique |
| **Découverte** | Sites au hasard ou recommandés (UNESCO / pas encore enregistrés), fiche détaillée par site |
| **Avis agrégés** | Synthèse des enregistrements liés au catalogue sur la carte et dans la fiche site |
| **Export** | CSV des entités (analyse courante) et CSV des sites enregistrés |
| **Visualisation NER** | Entités colorées dans le texte avec tableau structuré |

## Architecture

```
Hawas/
├── app/
│   ├── main.py              # API FastAPI
│   ├── schemas.py            # Modèles Pydantic
│   ├── ner/
│   │   ├── pipeline.py       # Pipeline NER (gazetteer + transformer optionnel)
│   │   ├── gazetteers.py     # Matching par gazetteer
│   │   └── sentiment.py      # Analyse de sentiment bilingue
│   └── storage/
│       └── sites_store.py    # Persistance JSON des sites utilisateur
├── data/
│   ├── wilayas.json          # 58 wilayas algériennes (code, FR, AR, GPS)
│   ├── tourism_catalog.json  # Catalogue de 42 sites touristiques
│   ├── tourism_lexicon.json  # Types, périodes, descripteurs, sentiment
│   ├── sites.json            # Sites enregistrés par l'utilisateur
│   └── corpus/               # Dataset NER généré (train/dev/test JSONL)
├── models/
│   └── ner_tourism/          # Modèle fine-tuné (généré via le notebook)
├── notebooks/
│   └── kaggle_ner_train.ipynb  # Fine-tuning MARBERTv2
├── scripts/
│   └── build_tourism_dataset.py  # Génération du dataset NER
├── static/                   # CSS + JS frontend
├── templates/                # Template HTML Jinja2
└── docs/                     # Taxonomie des labels
```

## Pipeline NER

Approche hybride en 3 couches :

1. **Gazetteer matching** (toujours actif) — Correspondance dictionnaire pour les entités connues :
   - `SITE` : 42 sites touristiques algériens (noms FR, AR, alias)
   - `WILAYA` : 58 wilayas (noms FR, AR, codes numériques)
   - `TYPE` : Types de sites (mosquée, site archéologique, plage, etc.)
   - `PERIOD` : Périodes historiques (romain, ottoman, médiéval, etc.)
   - `ATTR` : Descripteurs touristiques (mosaïque, colonne, dune, etc.)

2. **Transformer NER** (optionnel) — Si un modèle fine-tuné existe dans `models/ner_tourism/`, il complète l'extraction par gazetteer.

3. **Analyse de sentiment** — Détection lexicale bilingue FR/AR/Darija avec négation.

## Installation

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Ouvrez **http://127.0.0.1:8000**.

## Génération du dataset & entraînement

### 1. Générer le dataset NER

```powershell
# Dataset synthétique uniquement (~4000 exemples)
py -3 scripts/build_tourism_dataset.py

# Avec scraping Wikipedia (~4500+ exemples)
py -3 scripts/build_tourism_dataset.py --scrape

# Doubler les variantes (~8000+ exemples)
py -3 scripts/build_tourism_dataset.py --scrape --variants 2
```

**Build diversifié recommandé** (plus de texte réel, variantes, augmentation, plafond synthétique) :

```powershell
# Script PowerShell : résout le venv comme run.bat, puis lance Wikipedia + Wikivoyage, cache, variants 2, augment, ratio 0.45
.\scripts\build_corpus_diverse.ps1
```

**Important :** `build_corpus_diverse.ps1` est un script **PowerShell**, pas Python — ne pas lancer `py -3 scripts\build_corpus_diverse.ps1` (cela provoque une `SyntaxError`). Depuis **cmd.exe** : `powershell -ExecutionPolicy Bypass -File scripts\build_corpus_diverse.ps1`.

Si l’exécution des scripts est bloquée : `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Équivalent en une commande :

```powershell
py -3 scripts/build_tourism_dataset.py --scrape --wikivoyage --cache --variants 2 --augment --max-synthetic-ratio 0.45
```

- **`--max-synthetic-ratio`** (ex. `0.45`) : limite la part des sources « synthétiques » (templates, augmentations, descriptions catalogue, négatifs, multi-sites) par rapport au texte issu des scrapers. Si les scrapers renvoient peu d’exemples, augmentez temporairement cette valeur (ex. `0.55`) ou relancez avec d’autres sources.
- **Optionnel** : `--instagram` (nécessite `instaloader`, voir `requirements.txt`) ; `--youtube` si la variable d’environnement **`YOUTUBE_API_KEY`** est définie.

Le script génère des exemples annotés en **français**, **arabe (MSA)**, **darija (arabe)** et **darija (arabizi)** à partir de :
- Templates synthétiques diversifiés (blog, avis, réseaux sociaux, questions, guides)
- Descriptions du catalogue touristique
- Articles Wikipedia, guides Wikivoyage, et optionnellement Instagram / YouTube, scrapés et auto-annotés
- Exemples multi-sites et exemples négatifs

Sortie dans `data/corpus/` : `train.jsonl`, `dev.jsonl`, `test.jsonl` (80/10/10), découpage stratifié par `(langue, source)`.

### 2. Fine-tuner MARBERTv2

1. Uploadez `train.jsonl`, `dev.jsonl`, `test.jsonl` comme **Dataset Kaggle** nommé `hawas-tourism`
2. Ouvrez `notebooks/kaggle_ner_train.ipynb` sur Kaggle (GPU T4 x2)
3. Exécutez toutes les cellules
4. Téléchargez le modèle depuis `/kaggle/working/ner_tourism/`
5. Copiez dans `Hawas/models/ner_tourism/` — le pipeline le détecte automatiquement

## Données

| Ressource | Description |
|---|---|
| `data/wilayas.json` | 58 wilayas avec codes, noms FR/AR, coordonnées GPS |
| `data/tourism_catalog.json` | 42 sites touristiques (noms, descriptions, GPS, Wikidata) |
| `data/tourism_lexicon.json` | Lexique : types de sites, périodes, descripteurs, sentiment |
| `data/corpus/*.jsonl` | Dataset NER annoté (train/dev/test) |
| `docs/label_taxonomy.json` | Taxonomie des labels NER (BIO) |
| `docs/elner_dz_label_mapping.md` | Correspondance labels Hawas ↔ ELNER-DZ (soutenance) |

## API

| Endpoint | Méthode | Description |
|---|---|---|
| `/api/extract` | POST | Extraction NER depuis texte |
| `/api/extract/file` | POST | Extraction NER depuis fichier (TXT/PDF) |
| `/api/sites` | GET/POST | Lister / ajouter des sites à la base |
| `/api/search` | GET | Rechercher des sites (q, wilaya, type, période) |
| `/api/catalog` | GET | Catalogue des sites touristiques (filtrable) |
| `/api/catalog/random` | GET | Échantillon aléatoire ou recommandé (`n`, `mode`, mêmes filtres que `/api/catalog`) |
| `/api/catalog/{id}` | GET | Fiche détaillée d’un site du catalogue |
| `/api/catalog/{id}/reviews` | GET | Avis agrégés (enregistrements utilisateur liés au catalogue) |
| `/api/reviews/aggregate-by-catalog` | GET | Synthèse des avis par `catalog_site_id` (carte / popups) |
| `/api/export/user-sites.csv` | GET | Export CSV UTF-8 des sites enregistrés |
| `/api/wilayas` | GET | Liste des 58 wilayas |
| `/api/lexicon` | GET | Lexique (types, périodes, descripteurs) |
| `/api/stats` | GET | Statistiques du système |

Documentation Swagger : **http://127.0.0.1:8000/docs**
