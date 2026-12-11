"""Outils du projet Y6 : détection de signatures dans des documents.

Exploration, import des documents annotés soi-même, analyse du seuil et des erreurs, traitement des PDF
de plusieurs pages, recadrage des signatures, mesure de vitesse.
Toutes les fonctions sont utilisées par notebooks/projet_y6_signatures.ipynb.
"""
import json
import os
import random
import shutil
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageOps

NOMS = {0: "signature"}
EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
COULEUR_JEU = {"train": "#1f77b4", "val": "#ff7f0e", "perso": "#2ca02c"}


# ----------------------------------------------------------------------------- généralités
def fixer_graine(graine=42):
    random.seed(graine)
    np.random.seed(graine)
    try:
        import torch
        torch.manual_seed(graine)
        torch.cuda.manual_seed_all(graine)
    except ImportError:
        pass


def lister_images(dossier):
    dossier = Path(dossier)
    if not dossier.exists():
        return []
    return sorted(p for p in dossier.rglob("*") if p.suffix.lower() in EXTENSIONS)


def chemin_label(image):
    """Même règle qu'Ultralytics : .../images/xxx.jpg -> .../labels/xxx.txt"""
    s = str(image)
    sep_img, sep_lab = f"{os.sep}images{os.sep}", f"{os.sep}labels{os.sep}"
    i = s.rfind(sep_img)
    if i >= 0:
        s = s[:i] + sep_lab + s[i + len(sep_img):]
    return Path(s).with_suffix(".txt")


def lire_labels(image):
    """Tableau (n, 5) : classe, xc, yc, w, h (normalisés)."""
    f = chemin_label(image)
    if not f.exists() or f.stat().st_size == 0:
        return np.zeros((0, 5))
    a = np.loadtxt(f, ndmin=2)
    return a[:, :5] if a.size else np.zeros((0, 5))


def xywhn_vers_xyxy(lab, w, h):
    if len(lab) == 0:
        return np.zeros((0, 4))
    xc, yc, bw, bh = lab[:, 1] * w, lab[:, 2] * h, lab[:, 3] * w, lab[:, 4] * h
    return np.stack([xc - bw / 2, yc - bh / 2, xc + bw / 2, yc + bh / 2], axis=1)


def sauver_json(obj, chemin):
    def conv(o):
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, Path):
            return str(o)
        raise TypeError(type(o))
    Path(chemin).write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=conv), encoding="utf-8")


# ----------------------------------------------------------------------------- documents annotés soi-même
def importer_documents_perso(source, destination):
    """Importe les documents annotés soi-même (zip ou dossier exporté de makesense.ai, Roboflow, labelImg
    ou Label Studio au format YOLO). Les images sont redressées (orientation EXIF) et réenregistrées en JPEG ;
    chaque étiquette est cherchée par nom de fichier n'importe où dans l'archive.
    Toute classe est ramenée à 0 (signature). Un document sans fichier d'étiquette = document non signé."""
    source, destination = Path(source), Path(destination)
    tmp = None
    if source.suffix.lower() == ".zip":
        tmp = destination.parent / "_import_tmp"
        if tmp.exists():
            shutil.rmtree(tmp)
        with zipfile.ZipFile(source) as z:
            z.extractall(tmp)
        racine = tmp
    else:
        racine = source
    (destination / "images").mkdir(parents=True, exist_ok=True)
    (destination / "labels").mkdir(parents=True, exist_ok=True)
    txts = {p.stem: p for p in racine.rglob("*.txt") if p.name.lower() not in ("classes.txt", "notes.txt")}
    bilan = []
    for img in sorted(p for p in racine.rglob("*") if p.suffix.lower() in EXTENSIONS and "__MACOSX" not in str(p)):
        nom = f"perso_{len(bilan) + 1:02d}"
        im = ImageOps.exif_transpose(Image.open(img)).convert("RGB")
        im.save(destination / "images" / f"{nom}.jpg", quality=95)
        lignes = []
        if img.stem in txts:
            for l in txts[img.stem].read_text().split("\n"):
                v = l.split()
                if len(v) >= 5:
                    lignes.append("0 " + " ".join(v[1:5]))
        (destination / "labels" / f"{nom}.txt").write_text("\n".join(lignes) + ("\n" if lignes else ""))
        bilan.append({"original": img.name, "image": f"{nom}.jpg", "signatures": len(lignes)})
    if tmp is not None:
        shutil.rmtree(tmp)
    return pd.DataFrame(bilan)


def ecrire_yaml(chemin, train, val):
    """Un fichier YAML par jeu d'évaluation : 'val' pointe vers le jeu à évaluer."""
    def vers_txt(images, nom):
        f = Path(chemin).parent / f"{nom}.txt"
        f.write_text("\n".join(str(i) for i in images) + "\n")
        return f.as_posix()
    tr = train if isinstance(train, (str, Path)) else vers_txt(train, Path(chemin).stem + "_train")
    va = val if isinstance(val, (str, Path)) else vers_txt(val, Path(chemin).stem + "_val")
    Path(chemin).write_text(f"train: {Path(tr).as_posix()}\nval: {Path(va).as_posix()}\nnames:\n  0: signature\n")
    return Path(chemin)


# ----------------------------------------------------------------------------- exploration
def stats_dataset(jeux):
    lignes_img, lignes_box = [], []
    for jeu, images in jeux.items():
        for img in images:
            lab = lire_labels(img)
            with Image.open(img) as im:
                w, h = im.size
            lignes_img.append({"jeu": jeu, "image": str(img), "w": w, "h": h, "ratio": h / w, "n_sig": len(lab)})
            for _, xc, yc, bw, bh in lab:
                lignes_box.append({"jeu": jeu, "image": str(img), "xc": xc, "yc": yc, "w": bw, "h": bh,
                                   "aire": bw * bh, "allongement": (bw * w) / max(1e-6, bh * h)})
    return pd.DataFrame(lignes_img), pd.DataFrame(lignes_box)


def resume_donnees(df_img, df_box):
    r = {"n_images": {k: int(v) for k, v in df_img.groupby("jeu").size().items()},
         "n_signatures": {k: int(v) for k, v in df_box.groupby("jeu").size().items()},
         "images_sans_signature": {k: int(v) for k, v in df_img[df_img.n_sig == 0].groupby("jeu").size().items()},
         "sig_par_image_moy": {k: round(float(g.n_sig.mean()), 2) for k, g in df_img.groupby("jeu")},
         "sig_par_image_max": int(df_img.n_sig.max()),
         "nb_tailles_distinctes": int((df_img.w.astype(str) + "x" + df_img.h.astype(str)).nunique()),
         "largeur_mediane": int(df_img.w.median()), "hauteur_mediane": int(df_img.h.median()),
         "part_portrait": round(float((df_img.ratio > 1).mean()), 3)}
    if len(df_box):
        r.update({"aire_mediane": round(float(df_box.aire.median()), 4),
                  "aire_min_max": [round(float(df_box.aire.min()), 5), round(float(df_box.aire.max()), 4)],
                  "allongement_median": round(float(df_box.allongement.median()), 2),
                  "part_moitie_basse": round(float((df_box.yc > 0.5).mean()), 3),
                  "part_petites": round(float((df_box.aire < 0.01).mean()), 3)})
    return r


def fig_repartition(df_img, sortie):
    jeux = [j for j in ("train", "val", "perso") if j in set(df_img.jeu)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    n_img = df_img.groupby("jeu").size().reindex(jeux)
    n_sig = df_img.groupby("jeu").n_sig.sum().reindex(jeux)
    x = np.arange(len(jeux))
    b1 = axes[0].bar(x - 0.2, n_img.values, 0.4, label="documents", color="#7f7f7f")
    b2 = axes[0].bar(x + 0.2, n_sig.values, 0.4, label="signatures", color="#d62728")
    axes[0].bar_label(b1, fontsize=8)
    axes[0].bar_label(b2, fontsize=8)
    axes[0].set_xticks(x, jeux)
    axes[0].set_title("Documents et signatures par jeu")
    axes[0].legend()
    m = int(df_img.n_sig.max())
    for j in jeux:
        cnt = df_img[df_img.jeu == j].n_sig.value_counts().reindex(range(m + 1), fill_value=0)
        axes[1].plot(cnt.index, cnt.values, "o-", label=j, color=COULEUR_JEU[j])
    axes[1].set(title="Nombre de signatures par document", xlabel="signatures dans le document",
                ylabel="nombre de documents")
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(sortie, dpi=150)
    plt.close(fig)


def fig_boites(df_img, df_box, sortie):
    fig, axes = plt.subplots(1, 4, figsize=(17, 4))
    for j, g in df_box.groupby("jeu"):
        c = COULEUR_JEU.get(j, "k")
        axes[0].scatter(g.w, g.h, s=8, alpha=0.6, color=c, label=j)
        axes[1].hist(g.aire, bins=30, alpha=0.6, color=c, label=j)
        axes[2].scatter(g.xc, g.yc, s=8, alpha=0.6, color=c, label=j)
    for j, g in df_img.groupby("jeu"):
        axes[3].scatter(g.w, g.h, s=8, alpha=0.6, color=COULEUR_JEU.get(j, "k"), label=j)
    axes[0].set(title="Largeur / hauteur des signatures\n(normalisées)", xlabel="largeur", ylabel="hauteur")
    axes[1].set(title="Aire relative des signatures", xlabel="aire / aire du document", ylabel="nombre")
    axes[2].set(title="Position des signatures\nsur la page", xlabel="x", ylabel="y (0 = haut)",
                xlim=(0, 1), ylim=(1, 0))
    axes[3].set(title="Taille des documents (pixels)", xlabel="largeur", ylabel="hauteur")
    for a in axes:
        a.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(sortie, dpi=150)
    plt.close(fig)


def dessiner(image, gt=None, preds=None, titre=None, ax=None):
    """gt : (n, 5) normalisé ; preds : liste de (xyxy, conf, classe) en pixels."""
    im = Image.open(image).convert("RGB") if not isinstance(image, Image.Image) else image.convert("RGB")
    w, h = im.size
    d = ImageDraw.Draw(im)
    ep = max(3, w // 250)
    if gt is not None and len(gt):
        for b in xywhn_vers_xyxy(gt, w, h):
            d.rectangle(list(b), outline="#00c000", width=ep)
    if preds:
        for b, conf, _ in preds:
            d.rectangle(list(b), outline="#ff2020", width=ep)
            d.text((b[0] + 3, b[3] + 3), f"{conf:.2f}", fill="#ff2020")
    if ax is not None:
        ax.imshow(im)
        ax.axis("off")
        if titre:
            ax.set_title(titre, fontsize=8)
    return im


def fig_exemples(images, sortie, titre, n=8, graine=42):
    rng = random.Random(graine)
    choix = rng.sample(list(images), min(n, len(images)))
    if not choix:
        return
    cols = 4
    lignes = int(np.ceil(len(choix) / cols))
    fig, axes = plt.subplots(lignes, cols, figsize=(3.2 * cols, 4.0 * lignes), squeeze=False)
    for ax, img in zip(axes.ravel(), choix):
        lab = lire_labels(img)
        dessiner(img, gt=lab, ax=ax, titre=f"{Path(img).name[:24]}\n{len(lab)} signature(s)")
    for ax in axes.ravel()[len(choix):]:
        ax.axis("off")
    fig.suptitle(titre + " (vert : signatures annotées)")
    fig.tight_layout()
    fig.savefig(sortie, dpi=130)
    plt.close(fig)


# ----------------------------------------------------------------------------- entraînement
def lire_results_csv(dossier_run):
    df = pd.read_csv(Path(dossier_run) / "results.csv")
    df.columns = [c.strip() for c in df.columns]
    # Ultralytics ajoute des lignes au fichier quand on relance dans le même dossier (exist_ok=True) :
    # on ne garde que le dernier entraînement, celui dont viennent les poids best.pt.
    reprises = df.index[df["epoch"].diff() < 0]
    if len(reprises):
        df = df.loc[reprises[-1]:].reset_index(drop=True)
    return df


def fig_courbes_entrainement(runs, sortie):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4))
    for nom, dossier in runs.items():
        df = lire_results_csv(dossier)
        l, = axes[0].plot(df["epoch"], df["train/box_loss"], label=f"{nom} train")
        axes[0].plot(df["epoch"], df["val/box_loss"], "--", color=l.get_color(), label=f"{nom} val")
        axes[1].plot(df["epoch"], df["metrics/mAP50(B)"], label=nom)
        axes[2].plot(df["epoch"], df["metrics/mAP50-95(B)"], label=nom)
    axes[0].set(title="Perte de localisation (box loss)", xlabel="époque")
    axes[1].set(title="mAP50 de validation", xlabel="époque")
    axes[2].set(title="mAP50-95 de validation", xlabel="époque")
    for a in axes:
        a.grid(alpha=0.3)
        a.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(sortie, dpi=150)
    plt.close(fig)


def metriques_val(metrics):
    b = metrics.box
    res = {"P": float(b.mp), "R": float(b.mr), "map50": float(b.map50), "map5095": float(b.map),
           "vitesse_ms": {k: round(float(v), 2) for k, v in metrics.speed.items()}}
    try:
        res["confusion"] = metrics.confusion_matrix.matrix.astype(int).tolist()
    except Exception:
        pass
    return res


def fig_epoques(experiences, sortie, objectif=0.80):
    ep = [e["epochs"] for e in experiences]
    fig, ax1 = plt.subplots(figsize=(8.5, 4.2))
    for cle, lab, st in (("map50", "mAP50", "o-"), ("map5095", "mAP50-95", "s-"), ("R", "rappel", "^-"),
                         ("P", "précision", "v-")):
        ax1.plot(ep, [e["val"][cle] for e in experiences], st, label=lab)
    if any("val_complete" in e for e in experiences):
        ax1.plot(ep, [e.get("val_complete", {}).get("map50", np.nan) for e in experiences], "o--",
                 label="mAP50 (validation complétée)")
    ax1.axhline(objectif, color="k", ls=":", lw=1, label=f"objectif mAP50 = {objectif:.2f}")
    ax1.set(xlabel="nombre d'époques d'entraînement", ylabel="métrique (validation d'origine)", ylim=(0, 1.02),
            title="Effet du nombre d'époques (YOLO11n)")
    ax1.set_xticks(ep)
    ax2 = ax1.twinx()
    ax2.bar(ep, [e["temps_min"] for e in experiences], width=max(ep) * 0.06, alpha=0.15, color="k")
    ax2.set_ylabel("durée d'entraînement (min, barres)")
    ax1.grid(alpha=0.3)
    ax1.legend(fontsize=7, loc="lower right")
    fig.tight_layout()
    fig.savefig(sortie, dpi=150)
    plt.close(fig)


# ----------------------------------------------------------------------------- prédictions, seuil, erreurs
def predire(modele, images, conf=0.001, device=None, imgsz=640):
    sortie = []
    for r in modele.predict(source=[str(i) for i in images], conf=conf, device=device, imgsz=imgsz,
                            stream=True, verbose=False):
        h, w = r.orig_shape
        preds = list(zip(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy().tolist(),
                         r.boxes.cls.cpu().numpy().astype(int).tolist()))
        sortie.append({"image": r.path, "w": w, "h": h, "gt": lire_labels(r.path), "preds": preds})
    return sortie


def _iou(a, b):
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)))
    x1 = np.maximum(a[:, None, 0], b[None, :, 0])
    y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2])
    y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    aa = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    ab = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return inter / (aa[:, None] + ab[None, :] - inter + 1e-9)


def apparier(item, seuil, iou_min=0.5):
    gt = item["gt"]
    gt_xyxy = xywhn_vers_xyxy(gt, item["w"], item["h"])
    preds = sorted([p for p in item["preds"] if p[1] >= seuil], key=lambda p: -p[1])
    p_xyxy = np.array([p[0] for p in preds]).reshape(-1, 4)
    ious = _iou(p_xyxy, gt_xyxy)
    pris, tp, fp = set(), [], []
    for i, p in enumerate(preds):
        j_best, best = -1, iou_min
        for j in range(len(gt_xyxy)):
            if j not in pris and ious[i, j] >= best:
                j_best, best = j, ious[i, j]
        if j_best >= 0:
            pris.add(j_best)
            tp.append((p, gt_xyxy[j_best], float(ious[i, j_best])))
        else:
            fp.append((p, float(ious[i].max()) if ious.shape[1] else 0.0))
    fn = [gt_xyxy[j] for j in range(len(gt_xyxy)) if j not in pris]
    return tp, fp, fn


def table_seuils(items, seuils=None, iou_min=0.5):
    seuils = np.round(np.arange(0.05, 0.951, 0.05), 2) if seuils is None else seuils
    lignes = []
    for t in seuils:
        TP = FP = FN = 0
        pages_signees = pages_signees_ok = pages_vierges = pages_vierges_ok = 0
        for it in items:
            tp, fp, fn = apparier(it, t, iou_min)
            TP, FP, FN = TP + len(tp), FP + len(fp), FN + len(fn)
            detecte = any(p[1] >= t for p in it["preds"])
            if len(it["gt"]):
                pages_signees += 1
                pages_signees_ok += int(detecte)
            else:
                pages_vierges += 1
                pages_vierges_ok += int(not detecte)
        p = TP / (TP + FP) if TP + FP else 1.0
        r = TP / (TP + FN) if TP + FN else 0.0
        lignes.append({"seuil": float(t), "TP": TP, "FP": FP, "FN": FN, "precision": p, "rappel": r,
                       "f1": 2 * p * r / (p + r) if p + r else 0.0,
                       "pages_signees": pages_signees, "pages_signees_reconnues": pages_signees_ok,
                       "pages_non_signees": pages_vierges, "pages_non_signees_reconnues": pages_vierges_ok})
    return pd.DataFrame(lignes)


def choisir_seuil(df):
    """Seuil qui maximise F1 sur la validation d'origine (à égalité, le plus bas : moins de signatures manquées)."""
    best = df.f1.max()
    return float(df[df.f1 >= best - 1e-9].seuil.min())


def fig_seuils(df, seuil, sortie):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(df.seuil, df.rappel, "o-", label="rappel", color="#d62728")
    ax.plot(df.seuil, df.precision, "s-", label="précision", color="#1f77b4")
    ax.plot(df.seuil, df.f1, "^-", label="F1", color="#2ca02c")
    ax.axvline(seuil, color="k", ls="--", lw=1.2, label=f"seuil retenu = {seuil:.2f}")
    ax.set(xlabel="seuil de confiance", ylabel="valeur", ylim=(0, 1.02),
           title="Choix du seuil de confiance (validation d'origine)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, loc="lower left")
    fig.tight_layout()
    fig.savefig(sortie, dpi=150)
    plt.close(fig)


def collecter_erreurs(items, seuil, iou_min=0.5):
    fn, fp, tp = [], [], []
    for it in items:
        t, f, n = apparier(it, seuil, iou_min)
        aire = it["w"] * it["h"]
        for b in n:
            fn.append({"item": it, "aire": float((b[2] - b[0]) * (b[3] - b[1]) / aire)})
        for p, iou_max in f:
            fp.append({"item": it, "conf": p[1], "iou_max": iou_max,
                       "type": "localisation (IoU entre 0,1 et 0,5)" if iou_max >= 0.1 else "hors signature"})
        for p, b, iou in t:
            tp.append({"item": it, "conf": p[1], "iou": iou,
                       "aire": float((b[2] - b[0]) * (b[3] - b[1]) / aire)})
    return fn, fp, tp


def galerie(erreurs, sortie, titre, seuil, n=8):
    vus, choix = set(), []
    for e in erreurs:
        if e["item"]["image"] not in vus:
            vus.add(e["item"]["image"])
            choix.append(e["item"])
        if len(choix) == n:
            break
    if not choix:
        fig, ax = plt.subplots(figsize=(6, 1.5))
        ax.text(0.5, 0.5, "Aucun cas à afficher", ha="center", va="center")
        ax.axis("off")
        fig.savefig(sortie, dpi=120)
        plt.close(fig)
        return
    cols = 4
    lignes = int(np.ceil(len(choix) / cols))
    fig, axes = plt.subplots(lignes, cols, figsize=(3.3 * cols, 4.2 * lignes), squeeze=False)
    for ax, it in zip(axes.ravel(), choix):
        preds = [p for p in it["preds"] if p[1] >= seuil]
        dessiner(it["image"], gt=it["gt"], preds=preds, ax=ax, titre=Path(it["image"]).name[:28])
    for ax in axes.ravel()[len(choix):]:
        ax.axis("off")
    fig.suptitle(f"{titre} (vert : vérité terrain ; rouge : prédictions ≥ {seuil:.2f})", fontsize=10)
    fig.tight_layout()
    fig.savefig(sortie, dpi=130)
    plt.close(fig)


# ----------------------------------------------------------------------------- PDF et recadrage
def pdf_vers_images(chemin_pdf, dpi=150, max_pages=30):
    """Convertit chaque page d'un PDF en image PIL (RGB) avec PyMuPDF."""
    import fitz  # PyMuPDF
    pages = []
    with fitz.open(str(chemin_pdf)) as doc:
        for i, page in enumerate(doc):
            if i >= max_pages:
                break
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            pages.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
    return pages


def creer_pdf(images, sortie, largeur_a4=1240):
    """Assemble des images en un PDF de plusieurs pages (une image par page)."""
    pages = []
    for img in images:
        im = ImageOps.exif_transpose(Image.open(img)).convert("RGB")
        if im.width > largeur_a4:
            im = im.resize((largeur_a4, int(im.height * largeur_a4 / im.width)))
        pages.append(im)
    pages[0].save(sortie, save_all=True, append_images=pages[1:], resolution=150)
    return sortie


def page_texte_sans_signature(sortie, graine=0):
    """Page de texte dactylographié sans signature (sert de page « non signée » pour la démonstration PDF)."""
    rng = random.Random(graine)
    im = Image.new("RGB", (1240, 1754), "white")
    d = ImageDraw.Draw(im)
    d.text((100, 100), "CONTRAT DE PRESTATION - PAGE D'EXEMPLE (sans signature)", fill="black")
    y = 180
    mots = "le prestataire s'engage à fournir les services décrits dans la présente convention".split()
    while y < 1600:
        d.text((100, y), " ".join(rng.choice(mots) for _ in range(14)), fill="black")
        y += 34
    im.save(sortie)
    return sortie


def analyser_document(modele, pages, seuil, imgsz=640):
    """Détecte les signatures page par page. pages : liste d'images PIL. Renvoie un résumé par page,
    les pages annotées et les signatures recadrées."""
    resume, annotees, recadrages = [], [], []
    for k, page in enumerate(pages, 1):
        arr = np.array(page.convert("RGB"))
        r = modele.predict(arr[:, :, ::-1], conf=seuil, imgsz=imgsz, device="cpu", verbose=False)[0]
        boites = r.boxes.xyxy.cpu().numpy()
        confs = r.boxes.conf.cpu().numpy().tolist()
        annotees.append(Image.fromarray(r.plot(line_width=3)[:, :, ::-1]))
        for b, c in zip(boites, confs):
            x1, y1, x2, y2 = [int(v) for v in b]
            recadrages.append((page.crop((max(0, x1 - 5), max(0, y1 - 5), x2 + 5, y2 + 5)), k, c))
        resume.append({"page": k, "signee": bool(len(confs)), "n_signatures": len(confs),
                       "confiances": [round(c, 2) for c in confs]})
    return resume, annotees, recadrages


def fig_pages(annotees, resume, sortie):
    n = len(annotees)
    fig, axes = plt.subplots(1, n, figsize=(3.4 * n, 4.8), squeeze=False)
    for ax, im, r in zip(axes.ravel(), annotees, resume):
        ax.imshow(im)
        ax.axis("off")
        etat = f"SIGNÉE ({r['n_signatures']})" if r["signee"] else "NON SIGNÉE"
        ax.set_title(f"Page {r['page']} : {etat}", fontsize=9, color="#c00000" if r["signee"] else "#555")
    fig.tight_layout()
    fig.savefig(sortie, dpi=130)
    plt.close(fig)


def fig_recadrages(recadrages, sortie, n=12):
    choix = recadrages[:n]
    if not choix:
        return
    cols = 4
    lignes = int(np.ceil(len(choix) / cols))
    fig, axes = plt.subplots(lignes, cols, figsize=(3.2 * cols, 1.8 * lignes), squeeze=False)
    for ax, (im, page, c) in zip(axes.ravel(), choix):
        ax.imshow(im)
        ax.axis("off")
        ax.set_title(f"page {page} – conf. {c:.2f}", fontsize=8)
    for ax in axes.ravel()[len(choix):]:
        ax.axis("off")
    fig.suptitle("Signatures recadrées automatiquement")
    fig.tight_layout()
    fig.savefig(sortie, dpi=130)
    plt.close(fig)


# ----------------------------------------------------------------------------- vitesse
def mesurer_vitesse(chemin_modele, images, device="cpu", n=30, imgsz=640):
    from ultralytics import YOLO
    m = YOLO(str(chemin_modele), task="detect")
    images = [str(i) for i in list(images)[:n]]
    for i in images[:3]:
        m.predict(i, device=device, imgsz=imgsz, verbose=False)
    t = []
    for i in images:
        t0 = time.perf_counter()
        m.predict(i, device=device, imgsz=imgsz, verbose=False)
        t.append((time.perf_counter() - t0) * 1000)
    return round(float(np.median(t)), 1)
