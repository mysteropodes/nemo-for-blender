"""Palettes rangées : dossiers du projet, bibliothèque commune, fichiers ; et un projet relu puis réenregistré sans le kit"""
import sys, os, shutil, subprocess, bpy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import palette as P, palette_ops as PO, palette_volet as PV, palette_biblio as B, palette_fichiers as F, aplats
X = bpy.ops.nemo_kit; wm = bpy.context.window_manager; Z = os.path.join(OUT, "biblio"); shutil.rmtree(Z, ignore_errors=True); os.makedirs(Z); B.racine = lambda: Z        # la bibliothèque de l'essai, pas celle de la machine
H = lambda *L: [("", P.from_hex(h)) for h in L]; hx = lambda W: [P.hexa(c) for _n, c in W]
def refuse(f, *a, **k):
    try: return f(*a, **k) == {"CANCELLED"}
    except (ValueError, RuntimeError): return True
compo(400, 200)
# fichiers
N = [("Corail", (1, .2, .05)), ("", P.from_hex("264653")), ("Été / nuit", (0, 0, .03))]; L = [("Client/Affiche", "Série 1", N), ("", "Seule", H("FFFFFF", "000000"))]
for fin in F.ECRITS:
    p = os.path.join(OUT, "toutes" + fin); F.write(p, L); r = F.lire(p); ok("aller-retour des couleurs " + fin, [h for _d, _n, W in r for h in hx(W)] == [h for _d, _n, W in L for h in hx(W)], r)
r = F.lire(os.path.join(OUT, "toutes.ase")); ok(".ase : dossiers, noms et teintes nommées", [(d, n, [t for t, _c in W]) for d, n, W in r] == [("Client/Affiche", "Série 1", ["Corail", "", "Été / nuit"]), ("toutes", "Seule", ["", ""])], r)
ok(".ase : couleurs exactes", max(abs(a - b) for (_n, c), (_m, d) in zip(N, r[0][2]) for a, b in zip(c, d)) < 1e-6)
F.write(os.path.join(OUT, "une.gpl"), L[:1]); r = F.lire(os.path.join(OUT, "une.gpl")); ok(".gpl : nom et teintes", r[0][1] == "Série 1" and r[0][2][0][0] == "Corail", r)
open(os.path.join(OUT, "casse.ase"), "wb").write(b"ASEF\0\1\0\0\0\0\0\4\0\1"); n = len(P.every()); ok("fichier abîmé : refusé, rien ne change", refuse(X.palette_open, filepath=os.path.join(OUT, "casse.ase")) and len(P.every()) == n)
# dossiers du projet
X.palette_open(filepath=os.path.join(OUT, "toutes.ase")); ok("ouvrir un .ase à deux groupes : deux palettes rangées", [(p.dossier, p.name) for p in P.every()] == [("Client/Affiche", "Série 1"), ("toutes", "Seule")])
X.palette_ranger(name="Neutres", dossier=" /Base// "); ok("ranger", (P.current().name, P.current().dossier) == ("Neutres", "Base"), P.current().dossier)
a = PV.arbre([(p.dossier, p) for p in P.every()], ("Vide/Dedans",)); ok("arbre", sorted(a["sous"]) == ["Base", "Client", "Vide"] and PV.combien(a) == 2 and PV.combien(a["sous"]["Client"]["sous"]["Affiche"]) == 1 and "Dedans" in a["sous"]["Vide"]["sous"])
P.store().ak_palette_i = 0
# bibliothèque
X.palette_garder(name="Série 1", dossier="Client/Affiche"); c = P.current().biblio; ok("gardée : un vrai fichier, dans de vrais dossiers", c == "Client/Affiche/Série 1.ase" and os.path.isfile(os.path.join(Z, "Client", "Affiche", "Série 1.ase")), c)
X.palette_garder(name='Un:nom/im*possible?', dossier="../../dehors"); ok("noms impossibles et sortie du dossier", all(os.path.commonpath([Z, os.path.realpath(os.path.join(Z, d["chemin"]))]) == os.path.realpath(Z) for d in B.tout()) and len(B.tout()) == 2, [d["chemin"] for d in B.tout()])
ok("nom réservé de Windows", B.place("", "CON") == "_CON.ase" and B.place("", " . ") == "Palette.ase")
B.enlever(P.current().biblio); P.current().biblio = c
o = (X.add_layer("EXEC_DEFAULT", kind="RECT", color=(1, 1, 1)), bpy.context.object)[1]; u = P.current().swatches[0].uid; X.swatch(uid=u)
n = len(P.every()); X.palette_prendre(chemin=c); ok("prise deux fois : la même", len(P.every()) == n and P.current().biblio == c)
B.garder("Client/Affiche", "Série 1", [("Corail", P.from_hex("00FF00")), *N[1:], ("Ajout", (1, 1, 1))]); X.palette_suivre()
ok("reprendre les couleurs : le calque relié suit, une teinte de plus", P.hexa(aplats.flat_color(o)) == "00FF00" and len(P.current().swatches) == 4 and P.current().swatches[0].uid == u, P.hexa(aplats.flat_color(o)))
ok("rien à reprendre", refuse(X.palette_suivre))
P.current().swatches[0].color = P.from_hex("0000FF"); X.palette_prendre(chemin=c); ok("changée dans le projet, puis reprise : une copie à côté", len(P.every()) == n + 1 and P.current().name == "Série 1 2" and P.hexa(aplats.flat_color(o)) == "0000FF")
X.palette_biblio("EXEC_DEFAULT", do="RENAME", chemin=c, name="Série A", dossier="Client"); c = "Client/Série A.ase"; ok("déplacer : le projet suit", B.fiche(c) and P.current().biblio == c)
B.garder("Client", "Autre", H("112233")); ok("place prise : refusé", refuse(X.palette_biblio, "EXEC_DEFAULT", do="RENAME", chemin=c, name="Autre", dossier="Client") and len(B.tout()) == 2)
X.palette_biblio("EXEC_DEFAULT", do="RENAME", chemin="Client/Autre.ase", name="autre", dossier="Client"); ok("changer les majuscules", B.fiche("Client/autre.ase") and len(B.tout()) == 2)
X.palette_biblio("EXEC_DEFAULT", do="RENAME_DIR", chemin="Client", name="Marque"); ok("renommer un dossier : tout suit", "Marque" in B.dossiers() and "Client" not in B.dossiers() and P.current().biblio == "Marque/Série A.ase", B.dossiers())
ok("un dossier dans lui-même : refusé", refuse(X.palette_biblio, "EXEC_DEFAULT", do="RENAME_DIR", chemin="Marque", name="Marque/Dedans"))
ok("dossier plein : jamais supprimé", refuse(X.palette_biblio, "EXEC_DEFAULT", do="DELETE_DIR", chemin="Marque") and len(B.tout()) == 2)
X.palette_biblio("EXEC_DEFAULT", do="NEW", name="Vide/Dedans"); X.palette_biblio("EXEC_DEFAULT", do="DELETE_DIR", chemin="Vide"); ok("dossier vide : créé puis supprimé", not os.path.exists(os.path.join(Z, "Vide")))
shutil.copy(os.path.join(OUT, "une.gpl"), os.path.join(Z, "x.gpl")); shutil.copy(os.path.join(OUT, "casse.ase"), os.path.join(Z, "casse.ase")); shutil.copy(os.path.join(OUT, "toutes.ase"), os.path.join(Z, "Déposée.ase")); B.relire()
ok("un fichier déposé apparaît, un fichier abîmé non", [d["nom"] for d in B.tout()] == ["Déposée", "autre", "Série A"], [d["nom"] for d in B.tout()])
X.palette_open(filepath=os.path.join(OUT, "toutes.ase"), garder=True); X.palette_open(filepath=os.path.join(OUT, "toutes.ase"), garder=True); ok("importer deux fois : à côté, jamais par-dessus", B.fiche("toutes/Seule.ase") and B.fiche("toutes/Seule 2.ase"))
n = len(P.every()); X.palette_prendre(dossier="Client"); ok("prendre un dossier entier", len(P.every()) == n + 2 and P.current().dossier == "Client/Affiche", len(P.every()) - n)
X.palette_biblio("EXEC_DEFAULT", do="DELETE", chemin="Marque/autre.ase"); ok("supprimer de la bibliothèque : le projet garde", B.fiche("Marque/autre.ase") is None and len(P.every()) == n + 2)
q = os.path.join(OUT, "ecrite.gpl"); X.palette_ecrire("EXEC_DEFAULT", filepath=q); ok("enregistrer dans un fichier", os.path.isfile(q) and hx(F.lire(q)[0][2]) == [P.hexa(w.color) for w in P.current().swatches])
q = os.path.join(OUT, "ecrites.ase"); X.palette_ecrire("EXEC_DEFAULT", filepath=q, tout=True); ok("toutes dans un fichier", len(F.lire(q)) == len(P.every()))
# sans bibliothèque, puis à travers un Blender sans le kit
f = os.path.join(OUT, "range.blend"); etat = lambda: [(p.dossier, p.name, p.biblio, [(w.uid, w.name, P.hexa(w.color)) for w in p.swatches]) for p in P.every()]; avant, lien = etat(), P.links(o); nom = o.name
bpy.ops.wm.save_as_mainfile(filepath=f); shutil.rmtree(Z); os.makedirs(Z); B.relire()
r = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", f, "--python-expr", "import bpy; assert not hasattr(bpy.types.NodeTree, 'ak_palettes'); bpy.context.scene.name = 'Passee ailleurs'; bpy.ops.wm.save_mainfile()"], capture_output=True, text=True, timeout=200)
bpy.ops.wm.open_mainfile(filepath=f); ok("réenregistré sans le kit : palettes, dossiers et liens intacts", "Passee ailleurs" in bpy.data.scenes and etat() == avant and P.links(bpy.data.objects[nom]) == lien, r.stderr[-300:])
P.find(u).color = P.from_hex("FF8800"); ok("et le lien marche encore", P.hexa(aplats.flat_color(bpy.data.objects[nom])) == "FF8800")
print("FIN")
