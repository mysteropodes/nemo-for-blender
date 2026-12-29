"""Avec fenêtre : le volet Palette, ses dossiers et la bibliothèque. Les captures se regardent."""
import os, sys, shutil; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import palette as P, palette_ops as PO, palette_biblio as B
X = bpy.ops.nemo_kit; Q = []; pas = lambda *F: Q.extend(F); att = [rien] * 5; wm = bpy.context.window_manager
Z = os.path.join(OUT, "biblio"); shutil.rmtree(Z, ignore_errors=True); os.makedirs(Z); B.racine = lambda: Z        # la bibliothèque de l'essai, pas celle de la machine
C = lambda t: [("", P.from_hex(h)) for h in t.split()]
MER, FEU, GRIS, FORET, NUIT, SABLE = map(C, ("264653 2A9D8F E9C46A F4A261 E76F51", "FFBA08 FAA307 F48C06 E85D04 DC2F02 9D0208 6A040F", "F8F9FA CED4DA 868E96 343A40", "D8F3DC 95D5B2 52B788 2D6A4F 1B4332", "10002B 3C096C 7B2CBF C77DFF", "EDEDE9 D6CCC2 E3D5CA D5BDAF"))
def cree():
    for i, (n, c) in enumerate(zip(("Fond", "Rond", "Barre"), MER)):
        with vue(): X.add_layer(kind=("SOLID", "ELLIPSE", "RECT")[i], color=c[1])
        o = bpy.context.view_layer.objects.active; o.name = n
        if i: o.ak_scale_free = True; o.scale = ((.3, .3, 1), (.8, .06, 1))[i - 1]; o.location.y = (.4, -1.2)[i - 1]
    B.garder("Clients/Café Lune", "Affiche", SABLE); B.garder("Clients/Café Lune", "Réseaux", FEU); B.garder("Clients", "Studio Vert", FORET); B.garder("", "Gris de base", GRIS)
    P.new("Mer", MER, "Film/Jour"); P.new("Feu", FEU, "Film/Jour"); P.new("Nuit", NUIT, "Film"); P.new("Gris", GRIS); P.store().ak_palette_i = 0
def volet():
    with vue(): X.tool_show(name="palette")
def onglet(l): return lambda: (setattr(wm, "ak_pal_lieu", l), T.redraw())
def op(n, **k):
    def f():
        r = G("VIEW_3D", "WINDOW"); ev(r.x + r.width // 2, r.y + r.height * .6)
        with vue(): getattr(X, n)("INVOKE_DEFAULT", **k)
    return f
pas(esc, esc, cree, volet, *att, *att, shot("pa_1_projet"), op("palette_ranger"), *att, shot("pa_2_ranger"), esc, *att)
pas(op("palette_garder"), *att, shot("pa_3_garder"), lambda: touche("RET"), *att, lambda: ok("gardée d'une touche, dans son dossier", B.fiche("Film/Jour/Mer.ase") is not None and wm.ak_pal_lieu == "BIBLIO", B.dossiers()), *att, shot("pa_4_biblio"))
pas(lambda: B.garder("", "Encore", NUIT), onglet("BIBLIO"), *att, lambda: (setattr(wm, "ak_pal_cherche", "lune"), T.redraw()), *att, shot("pa_5_cherche"), lambda: setattr(wm, "ak_pal_cherche", ""))
def prend():
    with vue(): X.palette_prendre(chemin="Clients/Café Lune/Réseaux.ase")
pas(prend, *att, lambda: ok("prise : montrée dans le projet", wm.ak_pal_lieu == "PROJET" and P.current().dossier == "Clients/Café Lune"), shot("pa_6_prise"), op("palette_ecrire"), *att, *att, shot("pa_7_fichier"))
# un nouveau dossier se voit dès qu'il est créé, sans rien toucher d'autre
from bl_ext.user_default.nemo_kit import palette_volet as PV
VU = []; arbre = PV.arbre
def note(L, dossiers=()): VU.append(tuple(dossiers)); return arbre(L, dossiers)
def tape():
    for c in "Neuf": W().event_simulate("A", "PRESS", unicode=c); W().event_simulate("A", "RELEASE")
pas(esc, *att, onglet("BIBLIO"), *att, lambda: setattr(PV, "arbre", note), op("palette_biblio", do="NEW"), *att, tape, lambda: touche("RET"), lambda: touche("RET"), *att, shot("pa_8_dossier"),
    lambda: ok("un nouveau dossier se voit tout de suite", "Neuf" in B.dossiers() and VU and "Neuf" in VU[-1], (B.dossiers(), VU[-1:])))
deroule(Q)
