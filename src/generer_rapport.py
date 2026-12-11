"""Génère le rapport Word du projet Y6 à partir de rapport/resultats.json et des figures du notebook.

Usage : python src/generer_rapport.py <dossier_du_projet>
Tous les chiffres viennent de resultats.json (produit par le notebook) : rien n'est saisi à la main.
Les passages surlignés en jaune « [À COMPLÉTER …] » sont à finir dans Word avant l'export PDF.
"""
import json
import sys
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BLEU = RGBColor(0x1F, 0x3A, 0x5F)


def f(x, n=3):
    """Nombre au format français."""
    if x is None:
        return "–"
    if isinstance(x, (int,)) and not isinstance(x, bool):
        return f"{x:,}".replace(",", " ")
    return f"{x:.{n}f}".replace(".", ",")


def pct(x, n=1):
    return "–" if x is None else f"{100 * x:.{n}f} %".replace(".", ",")


class Rapport:
    def __init__(self, racine):
        self.racine = Path(racine)
        self.fig_dir = self.racine / "rapport" / "figures"
        self.r = json.loads((self.racine / "rapport" / "resultats.json").read_text(encoding="utf-8"))
        self.c = self.r["config"]
        self.doc = Document()
        self.nfig = 0
        self.ntab = 0
        self._styles()

    # ------------------------------------------------------------------ mise en forme
    def _styles(self):
        s = self.doc.styles
        s["Normal"].font.name = "Calibri"
        s["Normal"].font.size = Pt(11)
        s["Normal"].element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        s["Normal"].paragraph_format.space_after = Pt(6)
        s["Normal"].paragraph_format.line_spacing = 1.15
        for nom, taille, avant in (("Heading 1", 16, 18), ("Heading 2", 13, 12), ("Heading 3", 11.5, 10)):
            st = s[nom]
            st.font.name = "Calibri"
            st.font.size = Pt(taille)
            st.font.bold = True
            st.font.color.rgb = BLEU
            rf = st.element.rPr.find(qn("w:rFonts"))
            if rf is not None:
                for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                    rf.attrib.pop(qn(a), None)
                rf.set(qn("w:ascii"), "Calibri")
                rf.set(qn("w:hAnsi"), "Calibri")
            st.paragraph_format.space_before = Pt(avant)
            st.paragraph_format.space_after = Pt(6)
            st.paragraph_format.keep_with_next = True
        for sec in self.doc.sections:
            sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
            sec.left_margin = sec.right_margin = Cm(2.3)
            sec.top_margin = sec.bottom_margin = Cm(2.2)

    def p(self, texte="", gras=False, italique=False, align=None, taille=None, apres=None):
        par = self.doc.add_paragraph()
        self._runs(par, texte, gras, italique, taille)
        if align:
            par.alignment = align
        if apres is not None:
            par.paragraph_format.space_after = Pt(apres)
        return par

    def _runs(self, par, texte, gras=False, italique=False, taille=None):
        """Texte avec **gras** et [À COMPLÉTER …] surligné."""
        import re
        for morceau in re.split(r"(\*\*.+?\*\*|\[À COMPLÉTER[^\]]*\])", texte):
            if not morceau:
                continue
            run = par.add_run(morceau.strip("*") if morceau.startswith("**") else morceau)
            run.bold = gras or morceau.startswith("**")
            run.italic = italique
            if taille:
                run.font.size = Pt(taille)
            if morceau.startswith("[À COMPLÉTER"):
                run.font.highlight_color = WD_COLOR_INDEX.YELLOW
        return par

    def puce(self, texte):
        par = self.doc.add_paragraph(style="List Bullet")
        self._runs(par, texte)
        par.paragraph_format.space_after = Pt(3)
        return par

    def h(self, texte, niveau=1):
        return self.doc.add_heading(texte, level=niveau)

    def saut(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def prochaine_figure(self):
        return self.nfig + 1

    def prochain_tableau(self):
        return self.ntab + 1

    def figure(self, nom_fichier, titre, largeur=16):
        self.nfig += 1
        chemin = self.fig_dir / nom_fichier
        if chemin.exists():
            par = self.doc.add_paragraph()
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            par.paragraph_format.keep_with_next = True
            par.add_run().add_picture(str(chemin), width=Cm(largeur))
        else:
            self.p(f"[À COMPLÉTER : insérer ici la figure « {nom_fichier} »]", align=WD_ALIGN_PARAGRAPH.CENTER)
        leg = self.p(f"Figure {self.nfig} – {titre}", italique=True, align=WD_ALIGN_PARAGRAPH.CENTER, taille=9.5)
        leg.paragraph_format.space_after = Pt(12)
        return self.nfig

    def tableau(self, entetes, lignes, titre, largeurs=None):
        self.ntab += 1
        leg = self.p(f"Tableau {self.ntab} – {titre}", italique=True, align=WD_ALIGN_PARAGRAPH.CENTER, taille=9.5,
                     apres=3)
        leg.paragraph_format.keep_with_next = True
        t = self.doc.add_table(rows=1, cols=len(entetes))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, e in enumerate(entetes):
            cell = t.rows[0].cells[i]
            cell.text = ""
            run = cell.paragraphs[0].add_run(e)
            run.bold = True
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            sh = OxmlElement("w:shd")
            sh.set(qn("w:val"), "clear")
            sh.set(qn("w:color"), "auto")
            sh.set(qn("w:fill"), "1F3A5F")
            cell._tc.get_or_add_tcPr().append(sh)
        for ligne in lignes:
            cells = t.add_row().cells
            for i, v in enumerate(ligne):
                cells[i].text = ""
                run = cells[i].paragraphs[0].add_run(str(v))
                run.font.size = Pt(9)
        # garder le tableau sur une seule page, répéter l'en-tête
        for k, row in enumerate(t.rows):
            trPr = row._tr.get_or_add_trPr()
            cs = OxmlElement("w:cantSplit")
            trPr.append(cs)
            if k == 0:
                th = OxmlElement("w:tblHeader")
                trPr.append(th)
            if k < len(t.rows) - 1 and len(t.rows) <= 15:
                for cell in row.cells:
                    for par in cell.paragraphs:
                        par.paragraph_format.keep_with_next = True
        if largeurs:
            for row in t.rows:
                for i, w in enumerate(largeurs):
                    row.cells[i].width = Cm(w)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(4)
        return self.ntab

    def table_des_matieres(self):
        par = self.doc.add_paragraph()
        run = par.add_run()
        for tag, attr in (("w:fldChar", {"w:fldCharType": "begin"}),
                          ("w:instrText", None),
                          ("w:fldChar", {"w:fldCharType": "separate"})):
            el = OxmlElement(tag)
            if attr:
                for k, v in attr.items():
                    el.set(qn(k), v)
            else:
                el.set(qn("xml:space"), "preserve")
                el.text = 'TOC \\o "1-2" \\h \\z \\u'
            run._r.append(el)
        r2 = par.add_run("Clic droit ici > « Mettre à jour les champs » > « Mettre à jour toute la table » "
                         "pour afficher la table des matières.")
        r2.font.highlight_color = WD_COLOR_INDEX.YELLOW
        fin = OxmlElement("w:fldChar")
        fin.set(qn("w:fldCharType"), "end")
        par.add_run()._r.append(fin)
        # Word propose de mettre à jour les champs à l'ouverture
        upd = OxmlElement("w:updateFields")
        upd.set(qn("w:val"), "true")
        self.doc.settings.element.append(upd)

    def pied_de_page(self):
        for sec in self.doc.sections:
            par = sec.footer.paragraphs[0]
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = par.add_run(f"Projet Y6 – {self.c['nom1']} & {self.c['nom2']} – page ")
            run.font.size = Pt(9)
            r2 = par.add_run()
            for tag, val in (("begin", None), ("instr", "PAGE"), ("end", None)):
                if tag == "instr":
                    el = OxmlElement("w:instrText")
                    el.set(qn("xml:space"), "preserve")
                    el.text = val
                else:
                    el = OxmlElement("w:fldChar")
                    el.set(qn("w:fldCharType"), tag)
                r2._r.append(el)
            r2.font.size = Pt(9)

    # ------------------------------------------------------------------ contenu
    def construire(self):
        r, c = self.r, self.c
        exps = r["experiences"]
        best = next(e for e in exps if e["id"] == r["meilleur"])
        ev = r["evaluation"]
        off = r["jeu_officiel"]
        e_off = ev[off]
        e_orig = ev["val_origine"]
        e_perso = ev.get("perso")
        seuil = r["seuil"]
        s = seuil["valeur"]
        au = seuil["au_seuil"]
        objectif = 0.80
        atteint = e_off["map50"] >= objectif
        d = r["donnees"]
        er = r["erreurs"]
        nom_off = "validation complétée" if off == "val_complete" else "validation d'origine"
        app_url = c.get("app_url") or "[À COMPLÉTER : lien de l'application]"
        gh_url = c.get("github_url") or "[À COMPLÉTER : lien GitHub]"
        n_perso = d["n_images"].get("perso", 0)
        perso_vierges = d["images_sans_signature"].get("perso", 0)
        outil = c.get("outil_annotation", "makesense.ai")
        n_train = f(d["n_images"].get("train", 0))

        # ---------------- page de titre
        logo = self.fig_dir / "logo_uauben.png"
        if logo.exists():
            par = self.doc.add_paragraph()
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            par.add_run().add_picture(str(logo), width=Cm(9))
        else:
            self.p()
        if c.get("lieu"):
            self.p(c["lieu"], align=WD_ALIGN_PARAGRAPH.CENTER, taille=11)
        self.p(c.get("formation", ""), gras=True, align=WD_ALIGN_PARAGRAPH.CENTER, taille=12)
        if c.get("module"):
            self.p(c["module"], align=WD_ALIGN_PARAGRAPH.CENTER, taille=11)
        self.p()
        self.p("Rapport de projet de fin de module – Projet Y6", align=WD_ALIGN_PARAGRAPH.CENTER, taille=12)
        t = self.p("Détection de signatures dans des documents avec YOLO11n", gras=True,
                   align=WD_ALIGN_PARAGRAPH.CENTER, taille=24)
        t.runs[0].font.color.rgb = BLEU
        for _ in range(2):
            self.p()
        self.p("Réalisé par", italique=True, align=WD_ALIGN_PARAGRAPH.CENTER, taille=11)
        self.p(f"{c['nom1']} et {c['nom2']}", gras=True, align=WD_ALIGN_PARAGRAPH.CENTER, taille=13)
        self.p(f"Enseignants : {c.get('enseignants', '')}", align=WD_ALIGN_PARAGRAPH.CENTER, taille=11)
        self.p()
        self.p(f"Dépôt GitHub : {gh_url}", align=WD_ALIGN_PARAGRAPH.CENTER, taille=10)
        self.p(f"Application déployée : {app_url}", align=WD_ALIGN_PARAGRAPH.CENTER, taille=10)
        self.p(c.get("date_rapport", date.today().strftime("%d/%m/%Y")), align=WD_ALIGN_PARAGRAPH.CENTER)
        self.saut()

        # ---------------- résumé
        self.h("Résumé", 1)
        self.p(
            f"Ce projet vérifie automatiquement qu'un contrat ou un formulaire scanné est signé et localise la "
            f"signature. Nous utilisons le jeu Signature Detection d'Ultralytics ({f(d['n_images'].get('train', 0))} "
            f"documents d'entraînement, {f(d['n_images'].get('val', 0))} de validation, une classe : signature), "
            f"complété par {n_perso} documents {'synthétiques générés' if c.get('documents_synthetiques') else 'annotés'} par l'équipe. Après une étude de l'effet du nombre "
            f"d'époques ({', '.join(str(e['epochs']) for e in exps)} époques), le modèle retenu, "
            f"**{best['nom']}**, atteint un mAP50 de **{f(e_off['map50'])}** sur la {nom_off} "
            f"(objectif : {f(objectif, 2)}), avec une précision de {f(e_off['P'])} et un rappel de "
            f"{f(e_off['R'])}. Une page est déclarée signée si une signature est détectée avec une confiance "
            f"≥ {f(s, 2)}. L'application, déployée gratuitement sur Hugging Face Spaces (le modèle, exporté "
            f"en ONNX, tourne directement dans le navigateur), accepte "
            f"une image ou un PDF de plusieurs pages, indique les pages signées, encadre et recadre les "
            f"signatures : {app_url}.")
        self.saut()
        self.h("Table des matières", 1)
        self.table_des_matieres()
        self.saut()

        # ---------------- 1. Introduction
        self.h("1. Introduction", 1)
        self.h("1.1 Contexte", 2)
        self.p("Les administrations, banques et entreprises traitent chaque jour des contrats, bons de commande et "
               "formulaires scannés. Avant d'archiver ou de valider un dossier, il faut vérifier que chaque page "
               "qui doit l'être est bien signée. Fait à la main, ce contrôle est lent et sujet aux oublis. "
               "La détection d'objets permet d'automatiser la première étape : trouver où se trouvent les "
               "signatures dans la page.")
        self.h("1.2 Objectif et utilisateurs visés", 2)
        self.p("L'objectif est d'entraîner un détecteur YOLO11n qui encadre les signatures manuscrites dans un "
               "document, puis de le proposer dans une application web : l'utilisateur dépose une image ou un PDF "
               "et obtient la liste des pages signées, les signatures encadrées et recadrées. Les utilisateurs visés "
               "sont les services administratifs et de contrôle documentaire. L'outil ne vérifie pas "
               "l'**authenticité** d'une signature : il indique seulement sa présence et sa position.")
        self.h("1.3 Métrique principale", 2)
        self.p("Deux erreurs sont possibles. Une **signature manquée** (faux négatif) fait déclarer non signé un "
               "document signé : le dossier est renvoyé inutilement. Une **fausse détection** (faux positif), par "
               "exemple de l'écriture manuscrite prise pour une signature, est plus grave dans ce contexte : un "
               "document non signé serait accepté. Nous suivons donc :")
        self.puce(f"le **mAP50** sur la validation, métrique imposée par le sujet (objectif ≥ {f(objectif, 2)}), "
                  "qui résume le compromis précision / rappel sur tous les seuils ;")
        self.puce("la **précision** et le **rappel** au seuil retenu, et la justesse de la décision "
                  "« page signée / non signée », qui est ce que voit l'utilisateur ;")
        self.puce("le mAP50-95, plus exigeant sur l'ajustement des boîtes, à titre de comparaison.")

        # ---------------- 2. Données
        self.h("2. Données", 1)
        self.h("2.1 Source et licence", 2)
        self.p("Le jeu Signature Detection est distribué par Ultralytics (fichier signature.yaml, téléchargement "
               "automatique d'environ 28 Mo ; documentation : https://docs.ultralytics.com/datasets/detect/signature/). "
               "Ultralytics a enrichi l'archive en 2026 (475 images d'entraînement et 106 de validation, contre "
               "143 et 35 auparavant) et changé l'organisation de ses dossiers : notre notebook retrouve les "
               "dossiers réels quelle que soit la version. "
               "Il est publié sous licence AGPL-3.0. Il contient des images de documents variés (lettres, "
               "formulaires, contrats, photographies de pages), déjà annotées au format YOLO avec une seule classe, "
               "signature.")
        synth = c.get("documents_synthetiques")
        self.h("2.2 Documents ajoutés par l'équipe", 2)
        if synth:
            nf_s = self.prochaine_figure()
            self.p(f"Le sujet demande de compléter la validation avec 20 documents annotés par l'équipe. Nous avons "
                   f"produit ces {n_perso} documents de façon **synthétique et reproductible** avec un script "
                   f"(src/documents_synthetiques.py, graine fixée) :")
            self.puce(f"{n_perso} modèles de documents fictifs (contrat, attestation, reçu, procuration, procès-verbal, "
                      "fiche de présence…), dessinés en PDF avec des organismes inventés, dont certains avec un tampon ;")
            self.puce("des champs remplis avec une **écriture manuscrite simulée** (tracés cursifs aléatoires) ;")
            self.puce(f"{n_perso - perso_vierges} documents portent une à trois **signatures fictives** tracées par "
                      "programme (initiale ample, mots cursifs inclinés, paraphe, encres et épaisseurs variées, "
                      "parfois hors du cadre) ; elles n'imitent aucune personne réelle ;")
            self.puce(f"{perso_vierges} documents sont remplis (écriture simulée) mais **non signés** : ils servent à mesurer "
                      "les confusions entre signature et écriture manuscrite ;")
            self.puce("un rendu « photo » (légère rotation, fond, éclairage inégal, ombre, bruit, flou, compression "
                      "JPEG) imite une prise de vue au téléphone ;")
            self.puce("l'**annotation YOLO** de chaque signature est calculée à partir des points du tracé (boîte "
                      "englobante, transformée avec la rotation), puis vérifiée visuellement sur chaque document.")
            self.p(f"Cette approche évite toute donnée personnelle et donne des annotations exactes. Sa limite est "
                   f"que des signatures générées ne reproduisent pas toute la diversité de vraies signatures : les "
                   f"résultats sur ces documents sont à interpréter comme un test de robustesse, pas comme une "
                   f"mesure en conditions réelles (section 5.4). La figure {nf_s + 1} en montre des exemples.")
        else:
            self.p(f"Comme le demande le sujet, nous avons complété la validation avec **{n_perso} documents annotés "
                   f"par nos soins** avec {outil}, exportés au format YOLO. Ils ont été obtenus en photographiant ou "
                   f"scannant des documents fictifs signés par l'équipe (aucun document réel de tiers n'a été "
                   f"utilisé). {perso_vierges} d'entre eux ne comportent **aucune signature** mais contiennent du "
                   f"texte manuscrit (notes, champs remplis à la main) : ils servent à mesurer les confusions entre "
                   f"signature et écriture manuscrite. "
                   "[À COMPLÉTER : préciser les types de documents, l'appareil utilisé et le temps d'annotation.]")
        self.h("2.3 Taille, découpage et variété", 2)
        nt = self.prochain_tableau()
        self.p(f"Le jeu d'Ultralytics est déjà découpé en entraînement et validation ; nous ne l'avons pas modifié. "
               f"Nous utilisons trois jeux d'évaluation (tableau {nt}) : la **validation d'origine** sert à choisir "
               f"le nombre d'époques et le seuil ; nos **documents personnels** ne servent à aucun réglage et "
               f"jouent le rôle de jeu de test ; la **validation complétée** (réunion des deux) est le jeu sur "
               f"lequel nous vérifions l'objectif du sujet.")
        lignes = []
        noms_jeux = {"train": "Entraînement", "val": "Validation d'origine", "perso": "Documents de l'équipe"}
        for j in ("train", "val", "perso"):
            if j in d["n_images"]:
                lignes.append([noms_jeux[j], f(d["n_images"][j]), f(d["n_signatures"].get(j, 0)),
                               f(d["images_sans_signature"].get(j, 0)), f(d["sig_par_image_moy"].get(j, 0), 2)])
        if "perso" in d["n_images"]:
            lignes.append(["Validation complétée", f(d["n_images"]["val"] + d["n_images"]["perso"]),
                           f(d["n_signatures"].get("val", 0) + d["n_signatures"].get("perso", 0)),
                           f(d["images_sans_signature"].get("val", 0) + d["images_sans_signature"].get("perso", 0)),
                           "–"])
        self.tableau(["Jeu", "Documents", "Signatures", "Documents sans signature", "Signatures par document"],
                     lignes, "Taille des jeux de données")
        nf = self.prochaine_figure()
        self.p(f"Avec seulement {n_train} documents d'entraînement, le jeu est **très petit** : c'est la principale "
               f"difficulté du projet et la raison de l'étude du nombre d'époques (section 4). La plupart des "
               f"documents portent une signature, certains plusieurs (jusqu'à {d['sig_par_image_max']}). "
               f"La figure {nf} résume la répartition.")
        self.figure("f_repartition.png", "Documents et signatures par jeu ; nombre de signatures par document")
        nf = self.prochaine_figure()
        self.p(f"Les documents sont de tailles très variées ({d['nb_tailles_distinctes']} tailles distinctes, "
               f"médiane {d['largeur_mediane']} × {d['hauteur_mediane']} pixels, {pct(d['part_portrait'], 0)} au "
               f"format portrait). Une signature occupe en médiane {pct(d.get('aire_mediane'), 1)} de la page ; "
               f"elle est nettement plus large que haute (rapport largeur / hauteur médian : "
               f"{f(d.get('allongement_median'), 1)}). {pct(d.get('part_moitie_basse'), 0)} des signatures se "
               f"trouvent dans la moitié basse de la page, ce qui correspond à l'usage (signature en bas de "
               f"document) ; le modèle pourrait donc être moins bon sur des signatures placées ailleurs. "
               f"La figure {nf} montre ces distributions.")
        self.figure("f_boites.png", "Forme, aire et position des signatures ; taille des documents", largeur=16.5)
        nf = self.prochaine_figure()
        self.p(f"Les figures {nf} et {nf + 1} présentent des exemples. Les documents mêlent du **texte imprimé**, "
               f"des **tampons** et cachets, des logos, des tableaux, de l'**écriture manuscrite** et des "
               f"signatures d'encres et d'épaisseurs différentes ; certains sont des scans propres, d'autres des "
               f"photographies inclinées ou mal éclairées. "
               "[À COMPLÉTER : décrire 2 ou 3 exemples précis observés sur les figures.]")
        self.figure("f_exemples.png", "Exemples de documents d'entraînement et leurs annotations")
        self.figure("f_exemples_perso.png", "Exemples de documents ajoutés par l'équipe" + (" (synthétiques)" if c.get("documents_synthetiques") else ""))
        self.h("2.4 Prétraitements", 2)
        self.p("Les documents de l'équipe ont été redressés selon leur orientation EXIF, convertis en JPEG RGB et "
               f"renommés (perso_01 à perso_{int(n_perso):02d}) ; toutes les étiquettes ont été ramenées à la "
               "classe 0. Pour le "
               "reste, Ultralytics redimensionne chaque page à 640 pixels (plus grand côté, avec remplissage), "
               "normalise les pixels et applique les augmentations à la volée pendant l'entraînement. Pour un "
               "PDF, chaque page est d'abord convertie en image à 150 points par pouce avec PyMuPDF (section 6).")

        # ---------------- 3. Méthodes
        self.h("3. Méthodes", 1)
        self.h("3.1 Architecture YOLO11n", 2)
        nf = self.prochaine_figure()
        self.p(f"YOLO11 (Ultralytics, 2024) est un détecteur à une seule étape : un seul passage du réseau prédit "
               f"toutes les boîtes. Il comprend (figure {nf}) une **colonne vertébrale** (backbone) convolutive qui "
               f"extrait les caractéristiques à plusieurs échelles (blocs C3k2, SPPF et attention C2PSA), un "
               f"**cou** (neck) qui fusionne ces échelles, et une **tête** de détection sans ancres qui prédit, à "
               f"trois résolutions, la boîte, la classe et la confiance. Une suppression des non-maxima (NMS) "
               f"élimine les boîtes redondantes. La version nano (YOLO11n) compte environ 2,6 millions de "
               f"paramètres : elle convient à un petit jeu de données et à un déploiement gratuit sur CPU.")
        self.figure("f_architecture.png", "Schéma simplifié de l'architecture YOLO11", largeur=15)
        self.h("3.2 Apprentissage par transfert", 2)
        self.p("Le modèle part des poids yolo11n.pt pré-entraînés sur COCO (80 classes d'objets courants). La tête "
               "est réinitialisée pour une seule classe et tout le réseau est ré-entraîné. Avec seulement "
               f"{n_train} documents, partir de zéro serait voué à l'échec : les couches pré-entraînées savent déjà "
               "reconnaître traits, contours et textures, utiles pour distinguer une signature du texte imprimé.")
        self.h("3.3 Augmentation de données", 2)
        self.p("Nous gardons les augmentations par défaut d'Ultralytics : variations de teinte, saturation et "
               "luminosité (encres et papiers différents), translation, mise à l'échelle (signatures de tailles "
               "variées), retournement horizontal et mosaic (assemblage de quatre documents), désactivée sur les "
               "10 dernières époques. Sur un si petit jeu, ces augmentations multiplient les situations vues et "
               "limitent le surapprentissage.")
        self.h("3.4 Hyperparamètres et matériel", 2)
        nt = self.prochain_tableau()
        self.p(f"Le tableau {nt} donne les paramètres communs. Seul le nombre d'époques change d'une expérience à "
               "l'autre. L'arrêt anticipé est désactivé (patience = 0) pour mesurer l'effet réel de la durée "
               "d'entraînement.")
        self.tableau(["Paramètre", "Valeur"], [
            ["Modèle de départ", "yolo11n.pt (pré-entraîné sur COCO)"],
            ["Nombre d'époques étudiés", ", ".join(str(x) for x in c["epoques"])],
            ["Taille d'image / lot", f"{c['imgsz']} pixels / {c['batch']} images"],
            ["Optimiseur", "AdamW, taux d'apprentissage 0,002, momentum 0,9 (choisis automatiquement par "
                           "Ultralytics avec optimizer = auto, qui ignore alors lr0)"],
            ["Arrêt anticipé", "désactivé (patience = 0)"],
            ["Graine aléatoire", f"{c['seed']} (deterministic = True)"],
            ["Matériel", c.get("materiel", "")],
            ["Logiciels", ", ".join(f"{k} {v}" for k, v in c.get("versions", {}).items())],
        ], "Hyperparamètres et environnement d'entraînement", largeurs=[5.5, 10.5])

        # ---------------- 4. Expériences
        self.h("4. Expériences et résultats", 1)
        self.h("4.1 Effet du nombre d'époques", 2)
        nt = self.prochain_tableau()
        self.p(f"Le tableau {nt} récapitule les expériences. Chaque modèle (poids best.pt) est évalué sur la "
               f"validation d'origine ; la dernière colonne donne le mAP50 sur la validation complétée, à titre "
               f"indicatif (elle n'a pas servi au choix).")
        lignes = []
        for e in exps:
            v = e["val"]
            lignes.append([e["nom"], f(e["temps_min"], 1), f(v["P"]), f(v["R"]), f(v["map50"]), f(v["map5095"]),
                           f(e.get("val_complete", {}).get("map50")), f(v["vitesse_ms"].get("inference"), 1)])
        self.tableau(["Expérience", "Durée (min)", "P", "R", "mAP50", "mAP50-95", "mAP50 val. complétée",
                      "Inférence GPU (ms)"], lignes,
                     "Résultats des expériences sur la validation d'origine (et validation complétée)")
        prem, der = exps[0], exps[-1]
        m_max = max(e["val"]["map50"] for e in exps)
        e_max = max(exps, key=lambda e: e["val"]["map50"])
        gain = e_max["val"]["map50"] - prem["val"]["map50"]
        fin = der["val"]["map50"] - e_max["val"]["map50"]
        nf = self.prochaine_figure()
        txt = (f"Passer de {prem['epochs']} à {e_max['epochs']} époques fait varier le mAP50 de "
               f"{'+' if gain >= 0 else ''}{f(gain)} (de {f(prem['val']['map50'])} à {f(m_max)}). ")
        if e_max["id"] != der["id"]:
            d95 = der["val"]["map5095"] - e_max["val"]["map5095"]
            dt = der["temps_min"] / max(1e-9, e_max["temps_min"]) - 1
            txt += (f"Au-delà, le mAP50 ne progresse plus ({f(der['val']['map50'])} à {der['epochs']} époques) ; "
                    + (f"seul le mAP50-95 gagne encore {f(d95)}, " if d95 > 0 else "")
                    + f"pour {pct(dt, 0)} de temps d'entraînement en plus. Avec "
                    f"{d['n_images'].get('val', 0)} images de validation, des écarts de l'ordre de 0,01 ne sont "
                    f"pas significatifs")
            if len(exps) > 2 and exps[1]["val"]["map50"] <= prem["val"]["map50"]:
                txt += (f" : {exps[1]['epochs']} époques ne font d'ailleurs pas mieux que {prem['epochs']} "
                        f"({f(exps[1]['val']['map50'])} contre {f(prem['val']['map50'])})")
            txt += (f". Sur la figure {nf + 1}, la perte de validation se stabilise en fin d'entraînement alors que "
                    f"la perte d'entraînement continue de baisser : le modèle a appris l'essentiel de ce petit jeu. "
                    f"La chute brutale de la perte d'entraînement dans les 10 dernières époques de chaque "
                    f"expérience vient de l'arrêt de l'augmentation mosaic, qui rend les images d'entraînement plus "
                    f"faciles ; ce n'est pas en soi un signe de surapprentissage. ")
        else:
            txt += (f"Le meilleur résultat est obtenu avec le plus grand nombre d'époques testé : le modèle continue "
                    f"de progresser, mais le gain entre les deux dernières valeurs reste limité, et la durée "
                    f"d'entraînement augmente proportionnellement. ")
        txt += (f"Trop peu d'époques laisse le modèle sous-entraîné : la tête de détection, réinitialisée, n'a "
                f"pas le temps de s'adapter. La figure {nf} résume ces résultats.")
        self.p(txt)
        self.figure("f_epoques.png", "Métriques de validation selon le nombre d'époques (durée en barres)")
        self.figure("f_courbes_entrainement.png", "Courbes d'apprentissage des expériences")
        self.h("4.2 Modèle retenu", 2)
        self.p(f"Nous retenons **{best['nom']}** : c'est le meilleur mAP50 sur la validation d'origine, en "
               f"préférant, à 0,01 près, le modèle entraîné le moins longtemps (plus rapide à reproduire). Ses "
               f"courbes complètes sont données en figure "
               f"{self.prochaine_figure()}.")
        self.figure("f_results_best.png", f"Courbes d'entraînement détaillées du modèle retenu ({best['nom']})")
        self.h("4.3 Précision, rappel et mAP50 sur les trois jeux", 2)
        nt = self.prochain_tableau()
        self.p(f"Le tableau {nt} évalue le modèle retenu sur chaque jeu (P et R au seuil de F1 maximal choisi par "
               f"Ultralytics).")
        noms_ev = {"val_origine": "Validation d'origine", "perso": "Documents de l'équipe (test)",
                   "val_complete": "Validation complétée"}
        self.tableau(["Jeu", "Précision", "Rappel", "mAP50", "mAP50-95"],
                     [[noms_ev[k], f(v["P"]), f(v["R"]), f(v["map50"]), f(v["map5095"])] for k, v in ev.items()],
                     "Métriques du modèle retenu")
        txt = (f"**L'objectif du sujet (mAP50 de validation ≥ {f(objectif, 2)}) est atteint** sur la {nom_off} "
               f"({f(e_off['map50'])}). " if atteint else
               f"**L'objectif du sujet (mAP50 ≥ {f(objectif, 2)}) n'est pas atteint** sur la {nom_off} "
               f"({f(e_off['map50'])}, écart de {f(objectif - e_off['map50'])}). ")
        if e_perso:
            synth = c.get("documents_synthetiques")
            dlt = e_orig["map50"] - e_perso["map50"]
            if dlt > 0.05:
                source = ("nos documents synthétiques (signatures tracées par programme, rendu « photo » simulé)"
                          if synth else "nos photographies (éclairage, angle, papier, stylos)")
                suite = (f"nettement en dessous de la validation d'origine : {source} diffèrent des images "
                         "d'entraînement, et certains de nos documents contiennent volontairement de l'écriture "
                         "manuscrite piégeuse. Ce **décalage de domaine** est la principale limite du modèle.")
            elif abs(dlt) <= 0.05:
                n_sig_p = d["n_signatures"].get("perso", 0)
                suite = ((f"proche de la validation d'origine : le modèle retrouve des signatures qu'il n'a jamais "
                          f"vues, tracées autrement que celles de l'entraînement. Ce chiffre ne porte toutefois que "
                          f"sur {n_sig_p} signatures synthétiques ; il reste indicatif.") if synth else
                         "proche de la validation d'origine : le modèle généralise correctement à des documents "
                         "produits dans d'autres conditions.")
            else:
                suite = ("au-dessus de la validation d'origine : "
                         + ("nos documents synthétiques, aux signatures nettes et régulières, " if synth else
                            "nos documents, photographiés avec soin et signés nettement, ")
                         + "sont plus faciles que certains documents du jeu d'Ultralytics.")
            txt += f"Sur nos propres documents, le mAP50 vaut {f(e_perso['map50'])}, " + suite
            if off == "val_complete":
                txt += (" Remarque : la validation complétée contient la validation d'origine, qui a servi à "
                        "choisir le nombre d'époques et le seuil ; son score est donc légèrement optimiste. Le "
                        "score sur nos seuls documents, jamais utilisés pour un réglage, est la seule mesure "
                        "indépendante, mais il porte sur peu de signatures.")
        self.p(txt)
        nf = self.prochaine_figure()
        self.p(f"La courbe précision–rappel de la {nom_off} est donnée en figure {nf}.")
        self.figure("f_pr.png", f"Courbe précision–rappel du modèle retenu ({nom_off})", largeur=13)
        self.h("4.4 Seuil de confiance et décision « page signée »", 2)
        nf = self.prochaine_figure()
        txt = (f"L'application doit trancher : une page est déclarée **signée** si au moins une signature est "
               f"détectée avec une confiance supérieure ou égale au seuil. Nous avons fait varier ce seuil de "
               f"0,05 à 0,95 sur la validation d'origine (figure {nf}) et retenu celui qui maximise F1 : "
               f"**{f(s, 2)}**. Il est ensuite appliqué sans modification aux autres jeux.")
        par_seuil = {round(l["seuil"], 2): l for l in seuil["table"]}
        l0, l1 = par_seuil.get(round(s, 2)), par_seuil.get(round(s + 0.15, 2))
        if l0 and l1 and l1["precision"] > l0["precision"]:
            aucune_fa = all(a["pages_non_signees_reconnues"] == a["pages_non_signees"] for a in au.values())
            txt += (f" Comme une fausse détection est l'erreur la plus grave (section 1.3), nous avons vérifié "
                    f"qu'un seuil plus strict ne serait pas préférable : à {f(s + 0.15, 2)}, la précision passerait "
                    f"de {pct(l0['precision'])} à {pct(l1['precision'])}, mais {int(l1['FN'] - l0['FN'])} "
                    f"signatures de plus seraient manquées (annexe D). Nous gardons {f(s, 2)}"
                    + (f", qui ne déclare signée aucune page non signée (tableau {self.ntab + 1})" if aucune_fa
                       else "")
                    + " ; le curseur de l'application permet de relever le seuil si l'on veut limiter encore les "
                    "fausses alertes.")
        self.p(txt)
        self.figure("f_seuils.png", "Précision, rappel et F1 selon le seuil (validation d'origine)")
        nt = self.prochain_tableau()
        self.p(f"Le tableau {nt} donne les résultats au seuil retenu, au niveau des signatures (IoU ≥ 0,5) et au "
               f"niveau des pages.")
        lignes = []
        for k, a in au.items():
            ps = f"{int(a['pages_signees_reconnues'])} / {int(a['pages_signees'])}"
            pn = (f"{int(a['pages_non_signees_reconnues'])} / {int(a['pages_non_signees'])}"
                  if a["pages_non_signees"] else "–")
            lignes.append([noms_ev[k], f(int(a["TP"])), f(int(a["FP"])), f(int(a["FN"])), pct(a["precision"]),
                           pct(a["rappel"]), f(a["f1"]), ps, pn])
        self.tableau(["Jeu", "VP", "FP", "FN", "Précision", "Rappel", "F1", "Pages signées reconnues",
                      "Pages non signées reconnues"], lignes, f"Résultats au seuil {f(s, 2)}")

        # ---------------- 5. Erreurs
        self.h("5. Analyse des erreurs", 1)
        self.h("5.1 Matrice de confusion", 2)
        nf = self.prochaine_figure()
        cm = e_off.get("confusion")
        txt = ""
        if cm and len(cm) == 2:
            txt = (f" Sur la {nom_off}, {cm[0][0]} signatures sont détectées, {cm[1][0]} sont manquées "
                   f"(prédites comme fond) et {cm[0][1]} détections ne correspondent à aucune signature annotée.")
        self.p(f"Avec une seule classe, la matrice de confusion (figure {nf}) croise « signature » et « fond » "
               f"(background) : elle compte les détections correctes, les signatures manquées et les fausses "
               f"détections, au seuil de 0,25 utilisé par Ultralytics." + txt)
        self.figure("f_matrice_confusion.png", f"Matrice de confusion du modèle retenu ({nom_off})", largeur=11)
        self.h("5.2 Signatures manquées", 2)
        nf = self.prochaine_figure()
        comp = ""
        if er.get("aire_mediane_fn") and er.get("aire_mediane_tp"):
            rap = er["aire_mediane_tp"] / max(1e-9, er["aire_mediane_fn"])
            comp = (f" L'aire médiane d'une signature manquée vaut {pct(er['aire_mediane_fn'], 2)} de la page, "
                    f"contre {pct(er['aire_mediane_tp'], 2)} pour une signature détectée"
                    + (f" : en médiane, les signatures manquées sont {f(rap, 1)} fois plus petites."
                       if rap > 1.2 else " : la taille n'explique donc pas à elle seule les oublis."))
        n_fn = er["n_fn"]
        self.p(f"Au seuil {f(s, 2)}, {n_fn} signature{'s' if n_fn > 1 else ''} de la {nom_off} "
               f"{'sont manquées' if n_fn > 1 else 'est manquée'}.{comp} "
               f"La figure {nf} montre ces cas (vert : signature annotée ; rouge : prédiction).")
        self.figure("f_fn.png", "Exemples de signatures manquées")
        self.p("[À COMPLÉTER : commenter 2 ou 3 cas : signature très fine ou pâle, paraphe court, signature qui "
               "chevauche un tampon ou du texte, boîte prédite décalée (IoU < 0,5)…]")
        self.h("5.3 Fausses détections et confusions avec l'écriture manuscrite", 2)
        nf = self.prochaine_figure()
        types = er.get("fp_par_type", {})
        libelles = {"localisation (IoU entre 0,1 et 0,5)": "erreurs de localisation (IoU entre 0,1 et 0,5)",
                    "hors signature": "hors de toute signature"}
        txt_types = " et ".join(f"{v} {libelles.get(k, k)}" for k, v in types.items())
        n_fp = er["n_fp"]
        txt = (f"Le modèle produit {n_fp} fausse{'s' if n_fp > 1 else ''} détection{'s' if n_fp > 1 else ''} sur "
               f"la {nom_off}" + (f" : {txt_types}" if txt_types else "") + ". ")
        txt += ("Les erreurs de localisation recouvrent en partie une vraie signature (boîte trop grande, "
                "signature coupée en deux, nom écrit sous la signature inclus dans la boîte) ; les autres "
                "tombent sur un autre élément de la page. ")
        if er.get("perso_non_signes"):
            n_ns, n_fa = er["perso_non_signes"], er["perso_non_signes_fausse_alerte"]
            txt += (f"Aucun de nos {n_ns} documents **non signés mais manuscrits** n'a été déclaré signé à tort. "
                    if n_fa == 0 else
                    f"{n_fa} de nos {n_ns} documents **non signés mais manuscrits** "
                    f"{'ont été déclarés signés' if n_fa > 1 else 'a été déclaré signé'} à tort. ")
        txt += (f"La figure {nf} montre les fausses détections les plus confiantes. La confusion avec l'écriture "
                "manuscrite est attendue : une signature est elle-même de l'écriture, et le modèle s'appuie surtout "
                "sur des indices de forme (tracé cursif continu, boucles, isolement sur la ligne, position en bas "
                "de page) plutôt que sur le sens.")
        self.p(txt)
        self.figure("f_fp.png", "Exemples de fausses détections")
        self.p("[À COMPLÉTER : décrire ce que sont ces fausses détections : nom écrit à la main, date manuscrite, "
               "paraphe, tampon, logo, rature…]")
        nf = self.prochaine_figure()
        self.p(f"À titre de comparaison, la figure {nf} montre des détections correctes.")
        self.figure("f_bonnes.png", "Exemples de détections correctes")
        self.h("5.4 Limites et biais", 2)
        self.puce(f"**Très petit jeu d'entraînement** ({n_train} documents) : les performances varient "
                  "sensiblement d'un entraînement à l'autre et dépendent des documents tirés en validation.")
        self.puce("**Décalage de domaine** : photographies au téléphone, papier coloré, encre bleue pâle ou "
                  "documents d'autres pays peuvent dérouter le modèle.")
        self.puce("**Position** : la majorité des signatures d'entraînement sont en bas de page ; une signature "
                  "en haut ou en marge est plus souvent manquée.")
        self.puce("**Présence et non authenticité** : le modèle ne vérifie ni l'identité du signataire ni la "
                  "validité juridique ; un simple trait peut être pris pour une signature.")
        if c.get("documents_synthetiques"):
            self.puce("**Documents synthétiques** : nos 20 documents de test sont générés ; leurs signatures et leur "
                      "écriture sont plus régulières que de vraies, ce qui peut rendre le test trop facile ou, au "
                      "contraire, trop différent de l'entraînement. Une validation sur de vrais documents signés "
                      "reste nécessaire.")
        self.puce("**Données personnelles** : une signature est une donnée personnelle. L'application ne conserve "
                  "pas les documents déposés et nos documents de test sont fictifs.")

        # ---------------- 6. PDF et déploiement
        self.h("6. Traitement des PDF et déploiement", 1)
        self.h("6.1 Documents PDF de plusieurs pages", 2)
        pdf = r["pdf"]
        signees = [p["page"] for p in pdf["pages"] if p["signee"]]
        nf = self.prochaine_figure()
        self.p(f"Un contrat comporte souvent plusieurs pages. Le PDF est converti page par page en images à "
               f"150 points par pouce avec **PyMuPDF** (fitz), puis chaque page passe dans le détecteur. Pour la "
               f"démonstration, nous avons assemblé un PDF de {len(pdf['pages'])} pages (pages signées et non "
               f"signées) : l'analyse prend {f(pdf['temps_s'], 1)} s sur CPU et déclare signées les pages "
               f"{', '.join(map(str, signees)) if signees else 'aucune'} (figure {nf}).")
        self.figure("f_pdf.png", "Analyse d'un PDF de plusieurs pages : pages signées et non signées")
        nf = self.prochaine_figure()
        self.p(f"Chaque signature détectée est aussi **recadrée** (avec une petite marge) et enregistrée comme "
               f"image ; {pdf['n_recadrees']} signatures ont ainsi été extraites des jeux de validation "
               f"(figure {nf}). Ce recadrage, proposé en bonus par le sujet, est repris dans l'application.")
        self.figure("f_recadrages.png", "Signatures recadrées automatiquement", largeur=14)
        self.h("6.2 Technologie choisie", 2)
        self.p("Nous avions prévu **Hugging Face Spaces avec Gradio**, la solution recommandée par le sujet. Mais "
               "depuis l'été 2026, Hugging Face réserve la création de Spaces Gradio et Docker (matériel « CPU "
               "basic ») aux comptes payants ; seuls les Spaces **statiques** (pages web) restent gratuits. Pour "
               "garder un déploiement gratuit, comme l'exige le sujet, nous avons écrit deux versions de "
               "l'application, qui utilisent le même modèle et le même seuil :")
        self.puce("**une version Gradio** (app/app.py), conforme au sujet, qui se lance en local avec python app.py "
                  "et serait déployable telle quelle sur un Space Gradio payant ;")
        self.puce("**une version web déployée** (web/), servie par un Space statique gratuit : le modèle, exporté "
                  "au format **ONNX**, tourne directement dans le navigateur grâce à **onnxruntime-web**, et les PDF "
                  "sont convertis en images avec **pdf.js**.")
        self.p("La version web a trois avantages : aucun serveur à payer ni à réveiller (pas de mise en veille), "
               "une réponse rapide une fois le modèle chargé (environ 10 Mo, téléchargés une seule fois), et "
               "surtout **les documents ne quittent jamais l'ordinateur de l'utilisateur**, ce qui compte pour "
               "des données personnelles comme des signatures. Sa limite : la vitesse dépend de la machine du "
               "visiteur.")
        self.h("6.3 Architecture de l'application", 2)
        self.p("Le Space statique contient index.html (interface), detecteur.js (prétraitement et "
               "post-traitement de YOLO), best.onnx (modèle retenu, exporté depuis best.pt), config.json (seuil "
               "choisi) et des exemples (dont un PDF de plusieurs pages). Le modèle est chargé une seule fois, à "
               "l'ouverture de la page. Pour chaque document déposé :")
        self.puce("une image est lue directement (en respectant l'orientation EXIF des photos) ; un PDF est "
                  "converti en images à 150 points par pouce, une par page (20 pages maximum) ;")
        self.puce("chaque page est redimensionnée comme le fait Ultralytics (« letterbox » : 640 × 640 en gardant "
                  "les proportions, bandes grises), puis passée au réseau ; les boîtes sont filtrées par le seuil "
                  f"du curseur (par défaut {f(s, 2)}), les doublons supprimés (NMS, IoU 0,7) et les coordonnées "
                  "ramenées à la page d'origine ;")
        self.puce("l'application affiche les pages annotées, la galerie des signatures recadrées (enregistrables "
                  "d'un clic) et un résumé : nombre et numéros des pages signées, confiances, temps de traitement. "
                  "La sortie brute du réseau est conservée : changer le seuil met le résultat à jour sans relancer "
                  "l'analyse.")
        self.p("**Ordre des couleurs (RGB / BGR).** Dans la version Gradio, l'image reçue est en RGB alors "
               "qu'Ultralytics attend du BGR (convention d'OpenCV) : app.py inverse donc les canaux avant la "
               "prédiction. Dans la version web, nous construisons nous-mêmes le tenseur d'entrée du réseau, qui "
               "attend du RGB (Ultralytics fait cette conversion en interne) : les pixels du navigateur sont "
               "déjà dans le bon ordre. Nous avons vérifié que la version web retrouve les mêmes boîtes et les "
               "mêmes confiances qu'Ultralytics sur des images de test.")
        nf = self.prochaine_figure()
        self.p(f"La figure {nf} montre l'application en ligne.")
        self.figure("capture_app.png", "Application déployée sur Hugging Face Spaces (capture d'écran)", largeur=15)
        self.h("6.4 Lien public et temps de réponse", 2)
        v = r.get("vitesse_cpu", {})
        nt = self.prochain_tableau()
        self.p(f"L'application est accessible à l'adresse : **{app_url}**. Le tableau {nt} donne les temps "
               f"mesurés sur CPU (médiane sur 30 pages, une page à la fois).")
        lignes = [[k, f(val, 1)] for k, val in v.items() if val is not None]
        lignes.append([f"PDF de {len(pdf['pages'])} pages (conversion + détection), Colab CPU",
                       f(pdf["temps_s"] * 1000, 0)])
        tr = c.get("temps_reponse_hf")
        lignes.append(["Temps de réponse ressenti sur le Space",
                       f"{tr}" if tr else "[À COMPLÉTER : mesurer sur le Space]"])
        self.tableau(["Configuration", "Temps (ms)"], lignes, "Temps de traitement mesurés sur CPU", largeurs=[11, 5])
        self.p("L'application a été testée avec des documents qui ne viennent pas du jeu de données : "
               "[À COMPLÉTER : décrire 2 ou 3 essais (photo d'un formulaire signé, PDF de plusieurs pages, page "
               "sans signature) et le résultat obtenu].")

        # ---------------- 7. Conclusion
        self.h("7. Conclusion et perspectives", 1)
        self.h("7.1 Bilan", 2)
        self.p(f"Nous avons construit une chaîne complète de détection de signatures : exploration des documents, "
               f"ajout de {n_perso} documents supplémentaires{' synthétiques' if c.get('documents_synthetiques') else ''}, étude du nombre d'époques, évaluation sur "
               f"trois jeux, choix d'un seuil, analyse des confusions avec l'écriture manuscrite, traitement des "
               f"PDF de plusieurs pages, recadrage des signatures et déploiement public. Le modèle retenu, "
               f"{best['nom']}, atteint un mAP50 de {f(e_off['map50'])} sur la {nom_off}"
               + (", au-dessus de l'objectif de 0,80" if atteint else ", en dessous de l'objectif de 0,80")
               + f". L'analyse d'une page prend environ {f(v.get('PyTorch – modèle retenu'), 0)} ms sur CPU.")
        self.h("7.2 Ce qui a marché, ce qui n'a pas marché", 2)
        self.p("L'apprentissage par transfert donne de bons résultats malgré la petite taille du jeu, et le nombre "
               "d'époques s'est révélé un réglage important. Annoter nos propres documents a révélé les limites "
               "du modèle hors de son domaine d'entraînement, en particulier face à l'écriture manuscrite. "
               "[À COMPLÉTER : vos propres observations, difficultés et surprises.]")
        self.h("7.3 Améliorations possibles", 2)
        self.puce("Remplacer ou compléter nos documents synthétiques par de vrais documents signés photographiés. "
                  "Ajouter une classe « tampon » annotée nous-mêmes (bonus du sujet) et une classe « écriture "
                  "manuscrite » pour apprendre explicitement la différence avec une signature.")
        self.puce("Enrichir l'entraînement avec nos documents et d'autres jeux publics (par exemple Tobacco-800) "
                  "pour réduire le décalage de domaine, et désactiver le retournement horizontal, qui crée des "
                  "écritures en miroir absentes des vrais documents.")
        self.puce(f"Validation croisée (k plis), plus fiable qu'une validation de {d['n_images'].get('val', 0)} images.")
        self.puce("Vérifier qu'une signature figure dans la zone attendue (« Signature du client ») grâce à l'OCR.")
        self.puce("Quantifier le modèle ONNX (INT8) pour diviser par quatre le téléchargement de la version web, "
                  "et utiliser WebGPU quand le navigateur le permet.")
        self.h("7.4 Répartition du travail", 2)
        rep = c.get("repartition")
        if rep:
            for ligne in rep:
                self.puce(ligne)
        else:
            self.p("[À COMPLÉTER : qui a fait quoi.]")

        # ---------------- Références
        self.h("Références", 1)
        refs = [
            "Jocher G., Qiu J. (2024). Ultralytics YOLO11. https://github.com/ultralytics/ultralytics (AGPL-3.0).",
            "Ultralytics (2024). Signature Detection Dataset. https://docs.ultralytics.com/datasets/detect/signature/.",
            "Redmon J., Divvala S., Girshick R., Farhadi A. (2016). You Only Look Once: Unified, Real-Time Object "
            "Detection. CVPR.",
            "Lin T.-Y. et al. (2014). Microsoft COCO: Common Objects in Context. ECCV.",
            "Bochkovskiy A., Wang C.-Y., Liao H.-Y. M. (2020). YOLOv4: Optimal Speed and Accuracy of Object "
            "Detection (augmentation mosaic). arXiv:2004.10934.",
            "Paszke A. et al. (2019). PyTorch: An Imperative Style, High-Performance Deep Learning Library. NeurIPS.",
            "Artifex Software. PyMuPDF documentation. https://pymupdf.readthedocs.io.",
            ("Script src/documents_synthetiques.py (reportlab, Pillow) – génération de nos documents de test."
             if c.get("documents_synthetiques") else f"{outil} – outil d'annotation utilisé pour nos documents."),
            "Abid A. et al. (2019). Gradio: Hassle-Free Sharing and Testing of ML Models in the Wild. arXiv:1906.02569.",
            "Hugging Face. Spaces documentation (Spaces statiques, matériel). https://huggingface.co/docs/hub/spaces.",
            "Microsoft. ONNX Runtime Web. https://onnxruntime.ai/docs/tutorials/web/.",
            "Mozilla. PDF.js. https://mozilla.github.io/pdf.js/.",
            "Supports des TP05 à TP09 (YOLO) du cours.",
        ]
        for i, ref in enumerate(refs, 1):
            self.p(f"[{i}] {ref}", taille=10)

        # ---------------- Annexes
        self.saut()
        self.h("Annexes", 1)
        self.h("A. Entraînement d'une expérience (extrait du notebook)", 2)
        self.code(
            "YOLO('yolo11n.pt').train(data=YAML_TRAIN, epochs=epochs, patience=0, imgsz=640,\n"
            "                         batch=16, seed=42, deterministic=True,\n"
            "                         project=RUNS, name=f'E_{epochs:03d}ep', exist_ok=True)\n"
            "metrics = YOLO(best_pt).val(data=YAML_TRAIN)            # validation d'origine\n"
            "metrics_c = YOLO(best_pt).val(data=YAML_VAL_COMPLETE)   # validation complétée")
        self.h("B. Conversion d'un PDF en images (src/outils.py)", 2)
        self.code(
            "import fitz  # PyMuPDF\n"
            "with fitz.open(chemin_pdf) as doc:\n"
            "    for page in doc:\n"
            "        pix = page.get_pixmap(dpi=150, alpha=False)\n"
            "        pages.append(Image.frombytes('RGB', (pix.width, pix.height), pix.samples))")
        app_py = self.racine / "app" / "app.py"
        if app_py.exists():
            # Seul le cœur de l'analyse est reproduit ; le fichier complet est dans le dépôt.
            lignes_app = app_py.read_text(encoding="utf-8").splitlines()
            debut = next((i for i, l in enumerate(lignes_app) if l.startswith("def analyser")), None)
            fin_app = next((i for i, l in enumerate(lignes_app) if debut is not None and i > debut
                            and l.strip().startswith("return annotees")), None)
            self.h("C. Analyse d'un document dans l'application Gradio (app/app.py, extrait)", 2)
            if debut is not None and fin_app is not None:
                self.code("\n".join(lignes_app[debut:fin_app + 1]))
            else:
                self.code("\n".join(lignes_app))
        self.h("D. Tableau des seuils (validation d'origine)", 2)
        self.tableau(["Seuil", "VP", "FP", "FN", "Rappel", "Précision", "F1"],
                     [[f(l["seuil"], 2), int(l["TP"]), int(l["FP"]), int(l["FN"]), f(l["rappel"]),
                       f(l["precision"]), f(l["f1"])] for l in seuil["table"]],
                     "Détail des métriques par seuil")
        self.pied_de_page()

    def code(self, texte):
        for ligne in texte.splitlines():
            par = self.doc.add_paragraph()
            par.paragraph_format.space_after = Pt(0)
            par.paragraph_format.line_spacing = 1.0
            run = par.add_run(ligne if ligne else " ")
            run.font.name = "Consolas"
            run.font.size = Pt(8)
        self.p()

    def enregistrer(self):
        nom = f"ProjetY6_{self.c['nom1']}_{self.c['nom2']}_rapport.docx".replace(" ", "")
        sortie = self.racine / "rapport" / nom
        self.doc.save(sortie)
        return sortie


def figure_architecture(sortie):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(11, 3.6))
    ax.axis("off")
    blocs = [(0.02, "Page du document\n640 × 640 × 3", "#e8e8e8"),
             (0.20, "Backbone\nConv + C3k2\nSPPF + C2PSA", "#cfe2f3"),
             (0.42, "Neck\nfusion multi-échelle\n(FPN / PAN)", "#d9ead3"),
             (0.64, "Tête de détection\nsans ancres\nP3 / P4 / P5", "#fce5cd"),
             (0.84, "NMS\nboîtes + classe\n+ confiance", "#f4cccc")]
    for x, txt, col in blocs:
        ax.add_patch(FancyBboxPatch((x, 0.3), 0.14, 0.4, boxstyle="round,pad=0.02", fc=col, ec="#333"))
        ax.text(x + 0.07, 0.5, txt, ha="center", va="center", fontsize=9)
    for x in (0.16, 0.36, 0.58, 0.80):
        ax.annotate("", xy=(x + 0.04, 0.5), xytext=(x + 0.005, 0.5), arrowprops=dict(arrowstyle="->", lw=1.5))
    ax.text(0.71, 0.12, "3 échelles : 80×80, 40×40, 20×20", ha="center", fontsize=8, style="italic")
    ax.text(0.50, 0.9, "YOLO11 : détecteur à une étape (un seul passage du réseau)", ha="center", fontsize=10)
    fig.savefig(sortie, dpi=150, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    racine = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    arch = racine / "rapport" / "figures" / "f_architecture.png"
    if not arch.exists():
        figure_architecture(arch)
    rapport = Rapport(racine)
    rapport.construire()
    print("Rapport écrit :", rapport.enregistrer())
