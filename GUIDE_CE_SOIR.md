# Plan pour rendre le projet Y6 (supprimer ce fichier du dépôt avant le rendu)

Les 20 documents sont déjà dans data/perso/ (générés par src/documents_synthetiques.py) : rien à photographier ni annoter.

## 1. GitHub (10 min)
Dépôt public déjà créé (vide) : https://github.com/kanazoe226/projet-y6-signatures

Le plus simple : sur la page du dépôt, cliquer sur « uploading an existing file », glisser **le contenu** de ce
dossier (app, data, notebooks, rapport, src, README.md…), pas le dossier lui-même, puis « Commit changes ».
À la racine du dépôt, on doit voir app/, data/, notebooks/, rapport/, src/ et README.md.

Ou en ligne de commande, dans ce dossier :
```
git init
git add .
git commit -m "Projet Y6 : code, notebook, documents de test"
git branch -M main
git remote add origin https://github.com/kanazoe226/projet-y6-signatures.git
git push -u origin main
```

## 2. Colab (45 à 75 min, en tâche de fond)
https://colab.research.google.com > Fichier > Importer le notebook > GitHub > votre dépôt >
`notebooks/projet_y6_signatures.ipynb`. Exécution > Modifier le type d'exécution > GPU (T4).
La cellule 0 est déjà remplie (noms, lien GitHub, lien Hugging Face) : lancer directement Exécution > Tout exécuter.
À la fin, `resultats_y6.zip` se télécharge. Faire aussi Fichier > Télécharger > .ipynb.

En cas de problème :
- Rester devant l'écran au début : une fenêtre demande l'accès à Google Drive, il faut l'autoriser.
- Erreur qui parle de `numpy` juste après l'installation : Exécution > Redémarrer la session, puis Tout exécuter.
- Après une correction du code sur GitHub : supprimer le dossier `projet-y6-signatures` de Google Drive avant
  de relancer, sinon le notebook réutilise l'ancienne copie.

## 3. Pendant l'entraînement : Hugging Face (10 min)
Depuis l'été 2026, les Spaces Gradio sont payants : on déploie la **version web** (dossier `web/`), où le modèle
tourne dans le navigateur, sur un Space **Static**, qui reste gratuit.
1. Créer le compte sur https://huggingface.co/join avec le nom d'utilisateur **kanazoe226** (le même que GitHub),
   puis confirmer l'adresse e-mail.
2. Cliquer sur sa photo de profil (en haut à droite) > New Space.
3. Space name : **detection-signatures** ; Short description : `Détection de signatures dans des documents (YOLO11n)` ;
   License : `agpl-3.0` ; SDK : **Static** (modèle « Blank ») ; visibilité : Public. Cliquer sur « Create Space ».
4. L'adresse doit être https://huggingface.co/spaces/kanazoe226/detection-signatures (c'est celle du rapport).
   Si un autre nom a été choisi, corriger la ligne `"app_url"` de `rapport/resultats.json` (et le lien du
   README.md, ligne 7) avant l'étape 5.

## 4. Déploiement (15 min)
Dans le Space : onglet **Files** > « + Contribute » > « Upload files ». Glisser tout le contenu du dossier
`Projet-1-ReconnaissanceForme/space_a_envoyer/` (préparé et testé : index.html, detecteur.js, README.md,
best.onnx, config.json, exemples/). Il regroupe :
- depuis le dossier `web/` du projet : `index.html`, `detecteur.js` et `README.md` (remplacer ceux du Space) ;
- depuis `app/` : `best.onnx`, `config.json` et le dossier `exemples`.

**Ne pas envoyer** `app.py`, `best.pt`, `requirements.txt`, `packages.txt` ni le `README.md` de `app/`
(celui-là demande Gradio, qui est payant). Le fichier `style.css` créé par Hugging Face peut rester ou être supprimé.
Cliquer sur « Commit changes to main », ouvrir l'onglet **App** : « Modèle prêt » doit s'afficher (10 à 20 s la
première fois, le temps de télécharger le modèle et le moteur, environ 25 Mo ; ensuite c'est en cache).
Tester avec l'exemple `contrat_3_pages.pdf` et une photo de document signé, puis faire une capture d'écran.

Pour la soutenance : ouvrir la page **avant** de passer (le modèle sera déjà chargé). Ce lien direct lance
l'exemple tout seul : https://kanazoe226-detection-signatures.static.hf.space/?exemple=contrat_3_pages.pdf

## 5. Rapport (45 min)
1. Copier `rapport/` et `app/` du zip dans le dépôt ; la capture en `rapport/figures/capture_app.png`.
2. Dans un terminal ouvert dans ce dossier : `py -m pip install python-docx matplotlib`, puis
   `py src/generer_rapport.py .` pour intégrer la capture (sous Windows, `python` ouvre le Microsoft Store).
3. Ouvrir le .docx dans Word : compléter les passages surlignés en jaune, clic droit sur la table des matières >
   Mettre à jour, puis Fichier > Exporter > PDF.

## 6. Rendu
Notebook exécuté dans `notebooks/`, .docx et .pdf dans `rapport/`, dossier `web/` présent, `git add .`,
`git commit -m "Rendu final"`, `git push`. Ne pas mettre `best.onnx` sur GitHub (plus de 10 Mo, il est déjà sur le
Space et se régénère à partir de `best.pt`). Supprimer ce guide du dépôt. Vérifier les deux liens et envoyer le courriel.
