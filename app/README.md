---
title: Detection de signatures (YOLO11n)
emoji: ✍️
colorFrom: gray
colorTo: blue
sdk: gradio
sdk_version: 6.32.0
python_version: "3.12"
app_file: app.py
pinned: false
---

# Détection de signatures dans des documents avec YOLO11n

Projet Y6 (Master 2). L'utilisateur dépose un document (image ou PDF de plusieurs pages) : l'application indique
les pages signées, encadre les signatures et les recadre.

Fichiers : `app.py` (application Gradio), `best.pt` (poids YOLO), `config.json` (seuil choisi),
`requirements.txt`, `packages.txt`, `exemples/`.

Lancement local : `pip install gradio ultralytics pymupdf` puis `python app.py`.
