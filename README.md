# Projet Y6 – Détection de signatures dans des documents avec YOLO11n

Projet de Master 2 (projets YOLO, détection d'objets). Un détecteur YOLO11n vérifie qu'un contrat ou un formulaire
scanné est signé et localise les signatures. L'application accepte une image ou un PDF de plusieurs pages, indique
les pages signées, encadre et recadre les signatures. Elle existe en deux versions : une version Gradio (`app/`), et
une version web déployée sur un Space statique gratuit de Hugging Face (`web/`), où le modèle exporté en ONNX tourne
dans le navigateur (depuis l'été 2026, les Spaces Gradio sont réservés aux comptes payants).

- **Application en ligne** : https://huggingface.co/spaces/kanazoe226/detection-signatures
- **Rapport** : [`rapport/`](rapport/) (versions .docx et .pdf)
- **Données** : Signature Detection (Ultralytics) + 20 documents synthétiques générés par l'équipe – voir [`data/README.md`](data/README.md)

## Résultats

<!-- RESULTATS -->
| Expérience | P | R | mAP50 (val. d'origine) | mAP50-95 | mAP50 (val. complétée) |
|---|---|---|---|---|---|
| YOLO11n – 25 époques | 0.870 | 0.782 | 0.857 | 0.643 | 0.864 |
| YOLO11n – 50 époques | 0.827 | 0.789 | 0.855 | 0.680 | 0.836 |
| YOLO11n – 100 époques | 0.883 | 0.810 | 0.896 | 0.718 | 0.893 |
| YOLO11n – 150 époques | 0.831 | 0.864 | 0.888 | 0.728 | 0.884 |

Modèle retenu : **YOLO11n – 100 époques** – mAP50 sur la validation complétée : **0.893** (objectif ≥ 0,80), seuil de confiance : **0.55**.
<!-- /RESULTATS -->

![Application](rapport/figures/capture_app.png)

## Démarche

1. Exploration des documents : nombre de signatures, taille et position des signatures, variété (texte, tampons, manuscrit).
2. Génération de 20 documents fictifs (signatures fictives, écriture simulée, annotations calculées), qui complètent la validation.
3. Étude de l'effet du nombre d'époques (25, 50, 100, 150) sur YOLO11n.
4. Évaluation (précision, rappel, mAP50, mAP50-95) sur la validation d'origine, nos documents et la validation complétée.
5. Choix du seuil de confiance (F1 maximal) et décision « page signée / non signée ».
6. Analyse des erreurs, en particulier des confusions avec l'écriture manuscrite.
7. Traitement des PDF de plusieurs pages (PyMuPDF), recadrage des signatures, vitesse CPU et ONNX, déploiement.

## Organisation du dépôt

```
projet-y6-signatures/
├── README.md
├── requirements.txt          bibliothèques pour refaire les expériences
├── notebooks/
│   └── projet_y6_signatures.ipynb   notebook complet (exécuté)
├── src/
│   ├── documents_synthetiques.py   génère les 20 documents de test et leurs annotations
│   ├── outils.py             import des annotations, exploration, seuil, erreurs, PDF, recadrage, vitesse
│   └── generer_rapport.py    génère le rapport Word à partir des résultats
├── app/                      version Gradio (app.py, best.pt, best.onnx, config.json, exemples/)
├── web/                      version web déployée (index.html, detecteur.js, README.md du Space)
├── rapport/                  rapport .docx et .pdf, figures, resultats.json
└── data/
    ├── README.md             comment obtenir les données
    └── perso/                les 20 documents synthétiques (images + étiquettes YOLO)
```

## Refaire les expériences

**Avec Google Colab (recommandé, GPU gratuit)**

1. Ouvrir `notebooks/projet_y6_signatures.ipynb` dans Colab (Fichier > Importer le notebook > GitHub).
2. Exécution > Modifier le type d'exécution > GPU.
3. Remplir la cellule de configuration, puis Exécution > Tout exécuter (environ 45 à 75 min sur T4).

**En local (Python 3.9 à 3.12)**

```bash
git clone https://github.com/kanazoe226/projet-y6-signatures.git
cd projet-y6-signatures
pip install -r requirements.txt
jupyter notebook notebooks/projet_y6_signatures.ipynb   # mettre USE_DRIVE = False et REPO_GIT = ""
```

Le jeu Signature Detection se télécharge automatiquement (`signature.yaml`, environ 28 Mo) ; nos documents
sont déjà dans `data/perso/`.

## Lancer l'application en local

Version Gradio :

```bash
cd app
pip install gradio ultralytics pymupdf
python app.py        # puis ouvrir http://127.0.0.1:7860
```

Version web (le modèle tourne dans le navigateur) : copier `best.onnx`, `config.json` et `exemples/` de `app/`
dans `web/`, puis servir le dossier :

```bash
cd web
python -m http.server 8000   # puis ouvrir http://localhost:8000
```

Pour la déployer, envoyer ces mêmes fichiers dans un Space Hugging Face de type « Static ».

## Auteurs

KANAZOE Moubarak et IMA Igor Adam – Master 2.
