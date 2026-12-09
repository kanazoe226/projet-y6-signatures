# Application web – Projet Y6 : détection de signatures dans des documents (YOLO11n)
# L'utilisateur dépose une image ou un PDF ; l'application indique les pages signées et encadre les signatures.
# Lancement local : python app.py puis ouvrir http://127.0.0.1:7860
import json
import time
from pathlib import Path

import fitz  # PyMuPDF : conversion des pages PDF en images
import gradio as gr
import numpy as np
from PIL import Image, ImageOps
from ultralytics import YOLO

ICI = Path(__file__).parent
modele = YOLO(str(ICI / "best.pt"))  # meilleur modèle du notebook

config = {"seuil": 0.25, "modele": "YOLO11n"}
if (ICI / "config.json").exists():
    config.update(json.loads((ICI / "config.json").read_text(encoding="utf-8")))

MAX_PAGES = 20   # limite pour rester rapide sur le CPU gratuit
DPI = 150        # résolution de conversion des pages PDF


def charger_pages(chemin):
    """Renvoie la liste des pages du document sous forme d'images PIL RGB."""
    chemin = Path(chemin)
    if chemin.suffix.lower() == ".pdf":
        pages = []
        with fitz.open(str(chemin)) as doc:
            for i, page in enumerate(doc):
                if i >= MAX_PAGES:
                    break
                pix = page.get_pixmap(dpi=DPI, alpha=False)
                pages.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
        return pages
    return [ImageOps.exif_transpose(Image.open(chemin)).convert("RGB")]


def analyser(fichier, seuil):
    if fichier is None:
        return [], [], "Déposer un document (image ou PDF)."
    t0 = time.perf_counter()
    pages = charger_pages(fichier)
    annotees, recadrages, lignes, signees = [], [], [], []
    for k, page in enumerate(pages, 1):
        # PIL donne du RGB ; YOLO (comme OpenCV) attend du BGR : on inverse les canaux
        r = modele.predict(np.array(page)[:, :, ::-1], conf=seuil, device="cpu", verbose=False)[0]
        confs = r.boxes.conf.cpu().numpy().tolist()
        annotees.append((r.plot(line_width=3)[:, :, ::-1], f"Page {k} – {'signée' if confs else 'non signée'}"))
        for b, c in zip(r.boxes.xyxy.cpu().numpy(), confs):
            x1, y1, x2, y2 = [int(v) for v in b]
            recadrages.append((page.crop((max(0, x1 - 5), max(0, y1 - 5), x2 + 5, y2 + 5)),
                               f"page {k} – confiance {c:.2f}"))
        if confs:
            signees.append(k)
            lignes.append(f"Page {k} : SIGNÉE – {len(confs)} signature(s), confiance "
                          + ", ".join(f"{c:.2f}" for c in sorted(confs, reverse=True)))
        else:
            lignes.append(f"Page {k} : non signée")
    duree = time.perf_counter() - t0
    bilan = (f"{len(signees)} page(s) signée(s) sur {len(pages)}"
             + (f" : page(s) {', '.join(map(str, signees))}" if signees else "") + ".")
    texte = "\n".join([bilan, ""] + lignes
                      + ["", f"Seuil de confiance : {seuil:.2f} – temps total : {duree:.1f} s (CPU)"])
    return annotees, recadrages, texte


exemples = [[str(p), config["seuil"]] for p in sorted((ICI / "exemples").iterdir())
            if p.suffix.lower() in (".pdf", ".jpg", ".png")] if (ICI / "exemples").exists() else []

demo = gr.Interface(
    fn=analyser,
    inputs=[gr.File(label="Document (image ou PDF)", file_types=[".pdf", ".png", ".jpg", ".jpeg"],
                    type="filepath"),
            gr.Slider(0.05, 0.95, value=config["seuil"], step=0.05, label="Seuil de confiance")],
    outputs=[gr.Gallery(label="Pages analysées (signatures encadrées)", columns=3, height="auto"),
             gr.Gallery(label="Signatures recadrées", columns=4, height="auto"),
             gr.Textbox(label="Résultat", lines=8)],
    examples=exemples or None,
    title="Détection de signatures dans des documents (YOLO11n)",
    description="Déposer un contrat ou un formulaire scanné (image ou PDF de plusieurs pages) : "
                "l'application indique les pages signées, encadre chaque signature et la recadre. "
                f"Seuil par défaut ({config['seuil']:.2f}) choisi sur le jeu de validation.",
    article=f"Modèle : {config.get('modele')} entraîné sur Signature Detection (Ultralytics) et complété par "
            "20 documents de test synthétiques créés par l'équipe. Projet pédagogique de Master 2. "
            "Les documents déposés ne sont pas conservés.",
    flagging_mode="never",
)

if __name__ == "__main__":
    demo.launch()
