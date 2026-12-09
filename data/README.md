# Données

## 1. Signature Detection (Ultralytics)

https://docs.ultralytics.com/datasets/detect/signature/ – licence AGPL-3.0.

- 581 images de documents (475 entraînement, 106 validation) dans la version de l'archive de fin 2026
  (143 et 35 auparavant), déjà au format YOLO ;
- 1 classe : `0 signature`.

Les images ne sont pas dans le dépôt : elles se téléchargent automatiquement au premier lancement du notebook.

```python
from ultralytics.data.utils import check_det_dataset
data = check_det_dataset("signature.yaml")   # ~28 Mo, placé dans le dossier datasets/ d'Ultralytics
```

## 2. Documents ajoutés par l'équipe (`perso/`)

20 documents **synthétiques**, générés par `src/documents_synthetiques.py` (graine 2026) :
modèles de documents fictifs, écriture manuscrite simulée, signatures fictives tracées par programme
(n'imitant aucune personne réelle), rendu « photo », annotations YOLO calculées à partir des tracés.

- 14 documents signés (1 à 3 signatures chacun), 6 documents remplis mais non signés (étude des confusions) ;
- `perso/images/perso_XX.jpg` et `perso/labels/perso_XX.txt` (fichier vide = document non signé) ;
- `perso/correspondance_noms.csv` : nom d'origine de chaque document.

Pour les régénérer : `python src/documents_synthetiques.py data` puis section 2 du notebook.
Pour utiliser de vrais documents annotés à la main à la place : vider `perso/`, déposer l'export YOLO
(makesense.ai, Roboflow, labelImg, Label Studio) dans `data/mes_documents.zip` et mettre `DOCUMENTS_SYNTHETIQUES = False`.

## Jeux d'évaluation

| Jeu | Contenu | Rôle |
|---|---|---|
| `val_origine` | validation d'Ultralytics | choix du nombre d'époques et du seuil |
| `perso` | nos 20 documents | jeu de test (aucun réglage) |
| `val_complete` | `val_origine` + `perso` | validation complétée : vérification de l'objectif mAP50 ≥ 0,80 |
