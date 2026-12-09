---
title: Detection de signatures (YOLO11n)
emoji: ✍️
colorFrom: gray
colorTo: blue
sdk: static
app_file: index.html
pinned: false
license: agpl-3.0
short_description: Détection de signatures dans des documents (YOLO11n)
---

# Détection de signatures dans des documents avec YOLO11n

Projet Y6 (Master 2) – KANAZOE Moubarak et IMA Igor Adam. L'utilisateur dépose un document (image ou PDF de
plusieurs pages) : l'application indique les pages signées, encadre les signatures et les recadre.

Version web de l'application : le modèle YOLO11n, exporté au format ONNX, tourne **dans le navigateur**
(onnxruntime-web) et les PDF sont convertis en images avec pdf.js. Aucun document n'est envoyé à un serveur.

Fichiers : `index.html` (interface), `detecteur.js` (prétraitement et post-traitement YOLO), `best.onnx` (modèle),
`config.json` (seuil choisi sur la validation), `exemples/`.

Code source et version Gradio (app/app.py) : https://github.com/kanazoe226/projet-y6-signatures
