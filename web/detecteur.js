/* Détecteur YOLO11n au format ONNX, exécuté dans le navigateur (onnxruntime-web).
 *
 * Reprend les traitements d'Ultralytics pour un modèle ONNX de taille fixe (640 × 640) :
 *  - prétraitement « letterbox » : redimensionnement bilinéaire en gardant les proportions, puis bandes
 *    grises (114) pour obtenir un carré ; pixels RGB divisés par 255, tenseur 1 × 3 × 640 × 640 ;
 *  - post-traitement : sortie 1 × (4 + nc) × N (cx, cy, w, h puis un score par classe), filtre sur la
 *    confiance, suppression des doublons (NMS, IoU 0,7), puis retour aux coordonnées de l'image d'origine.
 *
 * Remarque RGB / BGR : l'application Gradio donne l'image à Ultralytics, qui attend du BGR (convention
 * OpenCV) et l'inverse lui-même avant le réseau. Ici on construit directement le tenseur du réseau, qui
 * attend du RGB : les pixels du navigateur (RGBA) sont déjà dans le bon ordre, aucune inversion.
 *
 * Le fichier fonctionne dans le navigateur (window.Detecteur) et sous Node.js (require), pour les tests.
 */
(function (racine) {
  "use strict";

  var GRIS = 114;

  /** rgba : pixels RGBA (Uint8ClampedArray ou Uint8Array) d'une image largeur × hauteur. */
  function letterbox(rgba, largeur, hauteur, taille) {
    taille = taille || 640;
    var r = Math.min(taille / largeur, taille / hauteur);
    var nl = Math.round(largeur * r), nh = Math.round(hauteur * r);
    var gauche = Math.round((taille - nl) / 2 - 0.1), haut = Math.round((taille - nh) / 2 - 0.1);
    var plan = taille * taille;
    var donnees = new Float32Array(3 * plan).fill(GRIS / 255);
    var sx = largeur / nl, sy = hauteur / nh;
    for (var y = 0; y < nh; y++) {
      // même convention que cv2.resize (INTER_LINEAR) : centre du pixel de sortie projeté sur l'entrée
      var fy = Math.max((y + 0.5) * sy - 0.5, 0);
      var y0 = Math.min(Math.floor(fy), hauteur - 1), y1 = Math.min(y0 + 1, hauteur - 1), wy = fy - y0;
      for (var x = 0; x < nl; x++) {
        var fx = Math.max((x + 0.5) * sx - 0.5, 0);
        var x0 = Math.min(Math.floor(fx), largeur - 1), x1 = Math.min(x0 + 1, largeur - 1), wx = fx - x0;
        var a = (y0 * largeur + x0) * 4, b = (y0 * largeur + x1) * 4;
        var c = (y1 * largeur + x0) * 4, d = (y1 * largeur + x1) * 4;
        var o = (y + haut) * taille + (x + gauche);
        for (var k = 0; k < 3; k++) {
          var v = (rgba[a + k] * (1 - wx) + rgba[b + k] * wx) * (1 - wy)
                + (rgba[c + k] * (1 - wx) + rgba[d + k] * wx) * wy;
          donnees[k * plan + o] = Math.round(v) / 255;
        }
      }
    }
    return { donnees: donnees, taille: taille, ratio: r, gauche: gauche, haut: haut };
  }

  function iou(p, q) {
    var l = Math.max(p.x1, q.x1), t = Math.max(p.y1, q.y1);
    var rr = Math.min(p.x2, q.x2), bb = Math.min(p.y2, q.y2);
    var inter = Math.max(0, rr - l) * Math.max(0, bb - t);
    var union = (p.x2 - p.x1) * (p.y2 - p.y1) + (q.x2 - q.x1) * (q.y2 - q.y1) - inter;
    return union > 0 ? inter / union : 0;
  }

  /** NMS glouton, classe par classe, du plus confiant au moins confiant. */
  function nms(boites, seuilIou) {
    var triees = boites.slice().sort(function (p, q) { return q.conf - p.conf; });
    var gardees = [];
    for (var i = 0; i < triees.length; i++) {
      var ok = true;
      for (var j = 0; j < gardees.length; j++) {
        if (gardees[j].cls === triees[i].cls && iou(gardees[j], triees[i]) > seuilIou) { ok = false; break; }
      }
      if (ok) gardees.push(triees[i]);
    }
    return gardees;
  }

  /** sortie : Float32Array de forme dims = [1, 4 + nc, N]. lb : résultat de letterbox. */
  function decoder(sortie, dims, lb, largeur, hauteur, seuilConf, seuilIou, maxDet) {
    seuilIou = seuilIou === undefined ? 0.7 : seuilIou;
    maxDet = maxDet || 300;
    var n = dims[2], nc = dims[1] - 4, candidats = [];
    for (var i = 0; i < n; i++) {
      var meilleur = -1, cls = 0;
      for (var c = 0; c < nc; c++) {
        var s = sortie[(4 + c) * n + i];
        if (s > meilleur) { meilleur = s; cls = c; }
      }
      if (!(meilleur > seuilConf)) continue;
      var cx = sortie[i], cy = sortie[n + i], w = sortie[2 * n + i], h = sortie[3 * n + i];
      candidats.push({ x1: cx - w / 2, y1: cy - h / 2, x2: cx + w / 2, y2: cy + h / 2, conf: meilleur, cls: cls });
    }
    function borne(v, max) { return Math.min(Math.max(v, 0), max); }
    return nms(candidats, seuilIou).slice(0, maxDet).map(function (p) {
      return {
        x1: borne((p.x1 - lb.gauche) / lb.ratio, largeur), y1: borne((p.y1 - lb.haut) / lb.ratio, hauteur),
        x2: borne((p.x2 - lb.gauche) / lb.ratio, largeur), y2: borne((p.y2 - lb.haut) / lb.ratio, hauteur),
        conf: p.conf, cls: p.cls
      };
    });
  }

  var api = { letterbox: letterbox, decoder: decoder, nms: nms, iou: iou };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else racine.Detecteur = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
