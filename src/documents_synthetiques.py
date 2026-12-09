"""Génère les 20 documents de l'équipe de façon synthétique et reproductible (projet Y6).

1. 20 modèles de documents fictifs (contrat, attestation, reçu…) sont dessinés en PDF avec reportlab ;
2. chaque page est convertie en image ;
3. des champs sont remplis avec une « écriture manuscrite » simulée (tracés cursifs) ;
4. les documents 1 à 14 reçoivent une ou plusieurs signatures fictives tracées par programme
   (courbes cursives aléatoires, n'imitant aucune personne réelle) ; les documents 15 à 20 restent non signés ;
5. un rendu « photo » est appliqué (légère rotation, fond, éclairage, bruit, compression JPEG) ;
6. l'annotation YOLO de chaque signature est calculée à partir des points du tracé (aucune saisie manuelle).

Usage : python src/documents_synthetiques.py <dossier_de_sortie> [graine]
Sortie : <dossier>/mes_documents.zip (images + étiquettes YOLO), prêt pour le notebook.
"""
import math
import random
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

CM = 72 / 2.54  # points PDF par cm
DPI = 120

ORGS = ["Société Fictive Alpha SARL", "Institut Imaginaire de Formation", "Coopérative Exemple du Sahel",
        "Banque Pédagogique Beta", "Mairie de Villefictive", "Clinique Démonstration", "Agence Test Immobilier",
        "Association Projet Gamma"]
PHRASES = [
    "Les parties conviennent des conditions décrites dans le présent document, établi en deux exemplaires.",
    "Le présent engagement prend effet à compter de la date indiquée ci-dessous et pour une durée d'un an.",
    "Toute modification devra faire l'objet d'un avenant écrit, approuvé par l'ensemble des signataires.",
    "Les informations fournies sont exactes et peuvent être vérifiées par l'organisme à tout moment.",
    "Le paiement sera effectué par virement bancaire dans un délai de trente jours après réception.",
    "En cas de litige, les parties s'engagent à rechercher en priorité une solution amiable.",
    "Ce document est fictif et a été créé pour un projet pédagogique de détection de signatures.",
    "Le bénéficiaire reconnaît avoir pris connaissance du règlement intérieur et l'accepter sans réserve.",
]
LONGS = ("Description", "Commentaires", "Observations", "Message", "Participants", "Remarques", "Réserves")
# (titre, champs, zones de signature (libellé, x cm, y cm depuis le bas), signé ?)
DOCS = [
    ("CONTRAT DE PRESTATION DE SERVICES", ["Client", "Prestataire", "Montant (FCFA)"], [("Le client", 2, 4), ("Le prestataire", 11.5, 4)], True),
    ("ATTESTATION SUR L'HONNEUR", ["Nom et prénom", "Né(e) le", "Demeurant à"], [("Signature", 11.5, 5)], True),
    ("BON DE COMMANDE N° 0457", ["Article", "Quantité", "Prix unitaire"], [("Bon pour accord", 2, 3.5)], True),
    ("PROCURATION", ["Mandant", "Mandataire", "Objet"], [("Le mandant", 2, 6), ("Le mandataire", 11.5, 6)], True),
    ("REÇU DE PAIEMENT", ["Reçu de", "Somme de", "Motif"], [("Le caissier", 12, 11)], True),
    ("FICHE D'INSCRIPTION", ["Nom", "Prénom", "Téléphone", "Formation"], [("Signature de l'étudiant", 11, 3)], True),
    ("CONTRAT DE LOCATION", ["Bailleur", "Locataire", "Adresse du logement", "Loyer mensuel"], [("Le bailleur", 2, 3), ("Le locataire", 11.5, 3)], True),
    ("DEMANDE DE CONGÉ", ["Agent", "Service", "Du", "Au"], [("L'agent", 2, 8), ("Le chef de service", 11.5, 4)], True),
    ("LETTRE D'ENGAGEMENT", ["Destinataire"], [("", 12, 7)], True),
    ("AUTORISATION PARENTALE", ["Parent", "Enfant", "Activité"], [("Signature du parent", 2, 4.5)], True),
    ("PROCÈS-VERBAL DE RÉCEPTION", ["Chantier", "Date de réception", "Réserves"], [("Le maître d'ouvrage", 1.5, 3), ("L'entreprise", 7.6, 3), ("Le contrôleur", 13.7, 3)], True),
    ("CONVENTION DE STAGE", ["Stagiaire", "Entreprise", "Tuteur", "Période"], [("Visa du directeur", 12.5, 9), ("Le stagiaire", 2, 3.5)], True),
    ("RECONNAISSANCE DE DETTE", ["Débiteur", "Créancier", "Montant"], [("Le débiteur", 7, 5)], True),
    ("ORDRE DE MISSION", ["Agent", "Destination", "Durée"], [("L'ordonnateur", 11.5, 3.5)], True),
    ("FICHE DE RENSEIGNEMENTS", ["Nom", "Prénom", "Adresse", "Profession", "Observations"], [("Signature", 11.5, 3)], False),
    ("FORMULAIRE DE RÉCLAMATION", ["Nom", "Numéro client", "Objet", "Description"], [("Signature", 2, 3)], False),
    ("QUESTIONNAIRE DE SATISFACTION", ["Nom (facultatif)", "Service évalué", "Note sur 10", "Commentaires"], [], False),
    ("FICHE DE PRÉSENCE", ["Séance", "Date", "Participants"], [], False),
    ("BORDEREAU D'ENVOI", ["Expéditeur", "Destinataire", "Contenu", "Remarques"], [("Visa", 12, 4)], False),
    ("NOTE DE SERVICE", ["Objet", "Destinataires", "Message"], [("Le directeur", 12, 4)], False),
]


# ----------------------------------------------------------------------------- 1. modèles PDF
def dessiner_modeles(chemin_pdf, graine=7):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    rng = random.Random(graine)
    W, H = A4
    c = canvas.Canvas(str(chemin_pdf), pagesize=A4)
    positions = []  # par document : liste des lignes de champs (x_debut_cm, y_cm, long)
    for num, (titre, champs, sigs, _) in enumerate(DOCS, 1):
        c.setFont("Helvetica-Bold", 10)
        c.drawString(2 * CM, H - 2 * CM, ORGS[num % len(ORGS)])
        c.setFont("Helvetica", 8.5)
        c.drawString(2 * CM, H - 2.5 * CM, f"BP {100 + num * 7} – Villefictive – Tél. 00 00 00 {num:02d} – document fictif")
        if num % 3 == 0:
            c.setStrokeColorRGB(0.2, 0.3, 0.7)
            c.setFillColorRGB(0.2, 0.3, 0.7)
            c.circle(W - 4 * CM, H - 3 * CM, 1.3 * CM)
            c.circle(W - 4 * CM, H - 3 * CM, 1.0 * CM)
            c.setFont("Helvetica-Bold", 7)
            c.drawCentredString(W - 4 * CM, H - 3.1 * CM, "CACHET")
            c.setStrokeColorRGB(0, 0, 0)
            c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica-Bold", 15)
        c.drawCentredString(W / 2, H - 4.8 * CM, titre)
        c.setFont("Helvetica", 7)
        c.drawRightString(W - 2 * CM, H - 1.3 * CM, f"Doc. {num}")
        y = H - 6.5 * CM
        c.setFont("Helvetica", 10.5)
        lignes = []
        for ch in champs:
            c.drawString(2 * CM, y, f"{ch} :")
            x_deb = 2 * CM + c.stringWidth(f"{ch} : ", "Helvetica", 10.5)
            c.setDash(1, 2)
            c.line(x_deb, y - 1, W - 2 * CM, y - 1)
            lignes.append((x_deb / CM, (y - 1) / CM))
            if ch.startswith(LONGS):
                for k in range(1, 3):
                    c.line(2 * CM, y - 1 - k * 0.9 * CM, W - 2 * CM, y - 1 - k * 0.9 * CM)
                    lignes.append((2.0, (y - 1 - k * 0.9 * CM) / CM))
                y -= 1.8 * CM
            c.setDash()
            y -= 1.1 * CM
        y -= 0.3 * CM
        for ph in rng.sample(PHRASES, 3 if not sigs or sigs[0][2] > 7 else 4):
            c.drawString(2 * CM, y, ph)
            y -= 0.6 * CM
        y -= 0.4 * CM
        c.drawString(2 * CM, y, "Fait à ......................................   le ........ / ........ / 2026")
        lignes.append(("fait", y / CM))
        for lib, x, ys in sigs:
            if lib:
                c.setFont("Helvetica-Bold", 10)
                c.drawString(x * CM, (ys + 2.6) * CM, lib)
            c.setStrokeColorRGB(0.6, 0.6, 0.6)
            c.rect(x * CM, ys * CM, (5.3 if len(sigs) > 2 else 6) * CM, 2.3 * CM)
            c.setStrokeColorRGB(0, 0, 0)
        c.setFont("Helvetica", 7)
        c.drawCentredString(W / 2, 1 * CM, f"Page 1/1 – {titre.title()} – modèle fictif pour projet pédagogique")
        c.showPage()
        positions.append(lignes)
    c.save()
    return positions


def pdf_en_images(chemin_pdf, dossier):
    dossier.mkdir(parents=True, exist_ok=True)
    try:
        import fitz
        with fitz.open(str(chemin_pdf)) as doc:
            for i, page in enumerate(doc, 1):
                pix = page.get_pixmap(dpi=DPI, alpha=False)
                Image.frombytes("RGB", (pix.width, pix.height), pix.samples).save(dossier / f"p-{i:02d}.png")
    except ImportError:
        subprocess.run(["pdftoppm", "-png", "-r", str(DPI), str(chemin_pdf), str(dossier / "p")], check=True)
    return sorted(dossier.glob("p-*.png"))


# ----------------------------------------------------------------------------- 2. tracés manuscrits
def _lisser(pts, n=6):
    pts = np.array(pts, dtype=float)
    for _ in range(n):  # lissage de Chaikin
        q = 0.75 * pts[:-1] + 0.25 * pts[1:]
        r = 0.25 * pts[:-1] + 0.75 * pts[1:]
        pts = np.vstack([pts[:1], np.stack([q, r], 1).reshape(-1, 2), pts[-1:]])
    return pts


def mot_cursif(rng, x0, y0, hauteur, n_lettres, boucles=0.6):
    """Tracé cursif : trochoïde (lettres bouclées) + hampes et jambages aléatoires. Renvoie (points, x_fin)."""
    pts = []
    x = x0
    for k in range(n_lettres):
        larg = hauteur * rng.uniform(0.45, 0.8)
        haut = hauteur * (rng.choice([1, 1, 1, 2.0, 1.8]) if k else rng.uniform(1.6, 2.4))
        bas = hauteur * (rng.choice([0, 0, 0, 0.9]))
        boucle = rng.random() < boucles
        pts.append((x, y0))
        if boucle:
            pts += [(x + larg * 0.55, y0 - haut), (x + larg * 0.15, y0 - haut * 0.8), (x + larg * 0.35, y0)]
        else:
            pts += [(x + larg * 0.4, y0 - haut * rng.uniform(0.6, 1)), (x + larg * 0.6, y0 - haut * 0.3)]
        if bas:
            pts += [(x + larg * 0.7, y0 + bas), (x + larg * 0.5, y0 + bas * 0.6), (x + larg * 0.8, y0)]
        x += larg
    pts.append((x, y0 - hauteur * 0.2))
    pts = [(px + rng.gauss(0, hauteur * 0.05), py + rng.gauss(0, hauteur * 0.05)) for px, py in pts]
    return _lisser(pts), x


def signature(rng, x0, y0, largeur, hauteur):
    """Signature fictive : initiale ample, un ou deux mots cursifs inclinés, paraphe final, parfois soulignée."""
    traits = []
    h = hauteur * rng.uniform(0.25, 0.4)
    pente = rng.uniform(-0.25, 0.05)
    x, base = x0, y0 + hauteur * 0.65
    # initiale
    r = hauteur * rng.uniform(0.3, 0.5)
    t = np.linspace(0, 2 * math.pi * rng.uniform(1.0, 1.6), 40)
    traits.append(np.stack([x + r * 0.6 * (1 - np.cos(t)) * 0.8, base - r * np.sin(t) - r * 0.4], 1))
    x += r * 0.9
    for _ in range(rng.choice([1, 1, 2])):
        n = rng.randint(3, 7)
        p, x = mot_cursif(rng, x, base, h, n, boucles=rng.uniform(0.3, 0.8))
        traits.append(p)
        x += h * rng.uniform(0.5, 1.2)
    # inclinaison générale
    traits = [np.stack([p[:, 0], p[:, 1] + (p[:, 0] - x0) * pente], 1) for p in traits]
    # paraphe / soulignement
    if rng.random() < 0.7:
        xa, xb = x0 + rng.uniform(-0.1, 0.2) * largeur, x + rng.uniform(0, 0.15) * largeur
        yb = base + h * rng.uniform(0.6, 1.2)
        ctrl = [(xb, yb - h * 1.5), (xb - (xb - xa) * 0.3, yb), (xa, yb + h * rng.uniform(-0.3, 0.3)),
                (xa + (xb - xa) * 0.9, yb + h * 0.4)]
        traits.append(_lisser(ctrl, 5))
    # mise à l'échelle dans la zone
    tous = np.vstack(traits)
    lx, ly = tous[:, 0].max() - tous[:, 0].min(), tous[:, 1].max() - tous[:, 1].min()
    sx = largeur * rng.uniform(0.55, 1.0) / max(lx, 1)
    sy = hauteur * rng.uniform(0.7, 1.1) / max(ly, 1)
    sx = min(max(sx, sy * 0.7), sy * 2.2)   # étirement horizontal limité, comme une vraie signature
    sy = min(sy, sx * 1.4)
    cx, cy = tous[:, 0].min(), tous[:, 1].min()
    ox = x0 + rng.uniform(0, max(1, largeur - lx * sx)) * 0.6
    oy = y0 + rng.uniform(-0.15, 0.25) * hauteur
    return [np.stack([(p[:, 0] - cx) * sx + ox, (p[:, 1] - cy) * sy + oy], 1) for p in traits]


def ecriture(rng, x0, y0, x_max, hauteur):
    """Quelques mots manuscrits simulés sur une ligne (écriture régulière, peu bouclée)."""
    traits, x = [], x0
    x_fin = x0 + (x_max - x0) * rng.uniform(0.35, 0.95)
    while x < x_fin:
        p, x = mot_cursif(rng, x, y0, hauteur, rng.randint(2, 7), boucles=0.25)
        traits.append(p)
        x += hauteur * rng.uniform(0.8, 1.6)
    return traits


def tracer(draw, traits, couleur, epaisseur):
    for p in traits:
        draw.line([tuple(v) for v in p], fill=couleur, width=epaisseur, joint="curve")


# ----------------------------------------------------------------------------- 3. rendu « photo »
def effet_photo(rng, img, boites):
    w, h = img.size
    angle = rng.uniform(-4, 4)
    fond = tuple(int(v) for v in rng.choice([(90, 70, 55), (160, 160, 165), (60, 60, 65), (200, 190, 170)]))
    marge = int(0.04 * w)
    toile = Image.new("RGB", (w + 2 * marge, h + 2 * marge), fond)
    toile.paste(img, (marge, marge))
    boites = [[x1 + marge, y1 + marge, x2 + marge, y2 + marge] for x1, y1, x2, y2 in boites]
    cx, cy = toile.width / 2, toile.height / 2
    toile = toile.rotate(angle, resample=Image.BICUBIC, fillcolor=fond)
    a = math.radians(-angle)

    def rot(x, y):
        return cx + (x - cx) * math.cos(a) - (y - cy) * math.sin(a), cy + (x - cx) * math.sin(a) + (y - cy) * math.cos(a)

    nouvelles = []
    for x1, y1, x2, y2 in boites:
        c = [rot(x, y) for x, y in ((x1, y1), (x2, y1), (x1, y2), (x2, y2))]
        nouvelles.append([min(p[0] for p in c), min(p[1] for p in c), max(p[0] for p in c), max(p[1] for p in c)])
    arr = np.asarray(toile).astype(np.float32)
    # éclairage : dégradé + éventuelle ombre
    gx = np.linspace(rng.uniform(0.8, 1.0), rng.uniform(0.9, 1.08), arr.shape[1])[None, :, None]
    gy = np.linspace(rng.uniform(0.85, 1.05), rng.uniform(0.85, 1.05), arr.shape[0])[:, None, None]
    arr = arr * gx * gy
    if rng.random() < 0.35:
        x_om = int(arr.shape[1] * rng.uniform(0.5, 0.85))
        arr[:, x_om:] *= rng.uniform(0.65, 0.85)
    teinte = np.array([rng.uniform(0.95, 1.03), rng.uniform(0.95, 1.02), rng.uniform(0.9, 1.0)])
    arr = arr * teinte + np.random.default_rng(rng.randint(0, 10 ** 6)).normal(0, rng.uniform(2, 7), arr.shape)
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    if rng.random() < 0.4:
        out = out.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 0.9)))
    return out, nouvelles


# ----------------------------------------------------------------------------- 4. assemblage
def generer(dossier, graine=2026):
    dossier = Path(dossier)
    tmp = dossier / "_pages"
    if tmp.exists():
        shutil.rmtree(tmp)
    rng = random.Random(graine)
    tmp.mkdir(parents=True)
    positions = dessiner_modeles(tmp / "modeles.pdf")
    shutil.copy(tmp / "modeles.pdf", dossier / "modeles_documents_fictifs.pdf")
    pages = pdf_en_images(tmp / "modeles.pdf", tmp)
    sortie = dossier / "mes_documents"
    if sortie.exists():
        shutil.rmtree(sortie)
    (sortie / "images").mkdir(parents=True)
    (sortie / "labels").mkdir(parents=True)
    px = DPI / 2.54
    bilan = []
    for num, (page, (titre, champs, sigs, signe), lignes) in enumerate(zip(pages, DOCS, positions), 1):
        img = Image.open(page).convert("RGB")
        W, H = img.size
        d = ImageDraw.Draw(img)
        # écriture manuscrite dans les champs (tous les documents)
        encre_txt = rng.choice([(20, 30, 110), (25, 25, 30), (10, 50, 140)])
        for x_cm, y_cm in lignes:
            if x_cm == "fait":
                ecr = ecriture(rng, 3.4 * px, H - y_cm * px - 2, 7.5 * px, 0.28 * px)
                ecr += ecriture(rng, 9.2 * px, H - y_cm * px - 2, 11.0 * px, 0.28 * px)
            else:
                ecr = ecriture(rng, x_cm * px + 0.2 * px, H - y_cm * px - 3, (21 - 2.2) * px, rng.uniform(0.28, 0.36) * px)
            tracer(d, ecr, encre_txt, rng.choice([1, 2, 2]))
        # signatures
        boites = []
        if signe:
            for lib, x, ys in sigs:
                larg = (5.3 if len(sigs) > 2 else 6) * px
                hzone = 2.3 * px
                x0, y0 = x * px, H - (ys + 2.3) * px
                if rng.random() < 0.25:  # signature qui déborde ou décalée
                    x0 += rng.uniform(-0.6, 0.6) * px
                    y0 += rng.uniform(-0.5, 0.5) * px
                tr = signature(rng, x0 + 0.2 * px, y0 + 0.1 * px, larg * 0.9, hzone * 0.85)
                encre = rng.choice([(15, 25, 120), (20, 20, 25), (30, 40, 160), (10, 10, 60)])
                ep = rng.choice([2, 2, 3, 3, 4])
                tracer(d, tr, encre, ep)
                tous = np.vstack(tr)
                boites.append([tous[:, 0].min() - ep, tous[:, 1].min() - ep, tous[:, 0].max() + ep,
                               tous[:, 1].max() + ep])
        photo, boites = effet_photo(rng, img, boites)
        nom = f"doc_{num:02d}"
        photo.save(sortie / "images" / f"{nom}.jpg", quality=rng.randint(78, 92))
        Wp, Hp = photo.size
        lignes_yolo = [f"0 {(b[0] + b[2]) / 2 / Wp:.6f} {(b[1] + b[3]) / 2 / Hp:.6f} {(b[2] - b[0]) / Wp:.6f} "
                       f"{(b[3] - b[1]) / Hp:.6f}" for b in boites]
        (sortie / "labels" / f"{nom}.txt").write_text("\n".join(lignes_yolo) + ("\n" if lignes_yolo else ""))
        bilan.append((nom, titre, len(boites)))
    shutil.rmtree(tmp)
    zip_path = dossier / "mes_documents.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(sortie.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(dossier))
    return zip_path, bilan


if __name__ == "__main__":
    dest = Path(sys.argv[1] if len(sys.argv) > 1 else "data")
    graine = int(sys.argv[2]) if len(sys.argv) > 2 else 2026
    dest.mkdir(parents=True, exist_ok=True)
    z, bilan = generer(dest, graine)
    for nom, titre, n in bilan:
        print(f"{nom}  {n} signature(s)  {titre}")
    print("Archive :", z)
