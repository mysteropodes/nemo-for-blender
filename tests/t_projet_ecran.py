"""Le panneau Projet à l'écran : choisir, tirer dans un dossier, dans la timeline, déplier, double-clic, clic droit"""
import os, sys, shutil; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *; import bpy
from bl_ext.user_default.nemo_kit import comp, panes, projet_lu as P, projet_range as R, projet_ligne as V, projet_zones as Z_, shortcuts, tl_places
D = bpy.data; Dm = OUT + "/medias"; by = lambda n: next(x for x in P.everything() if x.name == n)
def png(p, c):
    i = bpy.data.images.new("t", 64, 36); i.pixels = list(c) * (64 * 36); i.filepath_raw = p; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i)
def cree():
    H = S(); H.name = "Film"; shutil.rmtree(Dm, ignore_errors=True); os.makedirs(Dm)
    for q in list(D.scenes):
        if q != H: comp.drop_scene(q)
    for i, c in enumerate(((.9, .3, .2, 1), (.2, .7, .4, 1), (.2, .4, .9, 1), (.9, .8, .3, 1))): png(f"{Dm}/plan {i + 1}.png", c)
    shutil.copy(os.environ["S"] + "/snd/bip.wav", Dm + "/voix.wav"); png(Dm + "/perdue.png", (1, 0, 1, 1))
    with vue():
        for i in (1, 2): bpy.ops.nemo_kit.place(path=f"{Dm}/plan {i}.png")
        bpy.ops.nemo_kit.place(path=Dm + "/voix.wav")
        for n in ("plan 3", "plan 4", "perdue"): bpy.ops.nemo_kit.import_footage(filepath=f"{Dm}/{n}.png", alone=True)
    for n in ("Logo", "Générique"): B = D.scenes.new(n); comp.setup(B, 1100, 700, 25, 4, (0, 0, 0), "2D", 0); B.ak_timeline = True
    W().scene = H; os.remove(Dm + "/perdue.png"); a = R.new("Tournage"); R.put(by("plan 1.png"), a); b = R.new("Essais", a, 8); R.put(by("plan 2.png"), b); R.new("Musique", label=6); P.stale(); panes.show(bpy.context, "Projet", "L")
pan = lambda: G("NLA_EDITOR", "UI")
def place(n, dx=110, genre="ROW"):
    r = pan(); q = Z_.box(r, genre, by(n).key if genre == "ROW" else n); return r.x + q[0] + dx, r.y + (q[1] + q[3]) / 2
def clic(n, **k): return lambda: (lambda x, y: [lambda: ev(x - 3, y), lambda: ev(x, y), rien, lambda: ev(x, y, "LEFTMOUSE", "PRESS", **k), lambda: ev(x, y, "LEFTMOUSE", "RELEASE", **k), rien, rien])(*place(n))
def deux(n): return lambda: (lambda x, y: [lambda: ev(x - 3, y), lambda: ev(x, y), rien, lambda: [ev(x, y, "LEFTMOUSE", v) for v in ("PRESS", "RELEASE", "PRESS", "RELEASE")], rien, rien])(*place(n))
def zone(genre, k, bouton="LEFTMOUSE"): return lambda: (lambda x, y: [lambda: ev(x - 2, y), lambda: ev(x, y), rien, lambda: ev(x, y, bouton, "PRESS"), lambda: ev(x, y, bouton, "RELEASE"), rien, rien, rien])(*(lambda r, q: (r.x + (q[0] + q[2]) / 2, r.y + (q[1] + q[3]) / 2))(pan(), Z_.box(pan(), genre, k)))
def tire(n, ou):
    def f():
        a, b = place(n); x, y = ou(); return [lambda: ev(a - 3, b), lambda: ev(a, b), rien, lambda: ev(a, b, "LEFTMOUSE", "PRESS"), *[(lambda q=q: ev(a + (x - a) * q / 5, b + (y - b) * q / 5)) for q in range(1, 6)], rien, shot("tire_" + n.split(".")[0]), lambda: ev(x, y, "LEFTMOUSE", "RELEASE"), rien, rien, rien]
    return f
noms = lambda: [D_.split(":", 1)[1].split("/")[-1] for D_ in V.shown]; Z = {}
def droit(): x, y = place("plan 1.png"); return [lambda: ev(x, y), rien, lambda: ev(x, y, "RIGHTMOUSE", "PRESS"), lambda: ev(x, y, "RIGHTMOUSE", "RELEASE"), rien, rien, shot("menu"), lambda: ev(x - 200, y, "ESC", "PRESS"), rien, esc]
def tl(): r = G("DOPESHEET_EDITOR", "WINDOW"); return r.x + r.width * .3, r.y + r.height * .6
def petites(): shortcuts.prefs().projet_taille = 0; V.redraw()      # sur un écran bas, la dernière ligne sortirait du volet
def temoin():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.ops.ed.undo_push(message="témoin")
def annule(): r = G("VIEW_3D", "WINDOW"); commande(r.x + r.width // 2, r.y + r.height // 2, "Z")
Q = [esc, cree, *[rien] * 6, quand(lambda: not P.waiting(), 5, 60), shot("projet"), geste(clic("plan 1.png")), lambda: ok("un clic choisit la bonne ligne", V.chosen == [by("plan 1.png").key], (V.chosen, noms())), shot("choisi"),
     geste(clic("voix.wav")), lambda: ok("la dernière ligne aussi", V.chosen == [by("voix.wav").key], V.chosen), geste(clic("plan 3.png")), geste(clic("voix.wav", shift=True)), lambda: ok("Maj : jusqu'ici", len(V.chosen) == 3 and V.chosen[-1] == by("plan 3.png").key, V.chosen),
     geste(clic("plan 4.png")), geste(tire("plan 4.png", lambda: place("Musique"))), lambda: ok("tiré dans un dossier", by("plan 4.png").home == by("Musique").key[2:], by("plan 4.png").home), rien, rien,
     geste(tire("plan 1.png", lambda: (pan().x + 110, pan().y + 45))), lambda: ok("tiré sous la liste : sorti du dossier", by("plan 1.png").home == "", by("plan 1.png").home), rien, rien,
     lambda: Z.update(n=len(S().objects)), geste(tire("plan 3.png", tl)), lambda: ok("tiré dans la timeline : un calque", len(S().objects) == Z["n"] + 1, (len(S().objects), Z)), rien, rien, geste(droit), rien,
     lambda: panes.show(bpy.context, "Projet", "L"), geste(clic("Logo")), lambda: ok("un clic n'ouvre pas la compo", S().name == "Film", S().name), *[rien] * 20, geste(deux("Logo")), lambda: ok("double-clic : la compo s'ouvre", S().name == "Logo", S().name), rien, rien,
     geste(deux("Tournage")), lambda: ok("double-clic : le dossier se replie", not by("Tournage").open), geste(zone("FOLD", lambda: 0) if 0 else lambda: zone("FOLD", by("Tournage").key)()), lambda: ok("le triangle le déplie", by("Tournage").open),
     geste(zone("CHIP", "IMAGE")), lambda: ok("filtre Images", noms() and all(n.endswith("png") for n in noms()), noms()), shot("images"), geste(zone("CHIP", "HERE")), lambda: ok("filtre Dans la compo : Logo est vide", noms() == [], noms()), geste(zone("CHIP", "ALL")), geste(zone("SORT", "KIND")), shot("genre"),
     geste(zone("MODE", "GRID")), rien, rien, lambda: ok("grille", shortcuts.prefs().projet_grille and "plan 2.png" not in noms(), noms()), shot("grille"), geste(deux("Tournage")), lambda: ok("on entre dans le dossier", "Essais" in " ".join(P.find(k).name for k in V.shown), noms()), shot("grille_dossier"),
     geste(lambda: zone("UP", "")()), lambda: ok("retour", len(V.shown) > 4), geste(zone("ZOOM", "")), lambda: ok("la taille se règle", .4 < shortcuts.prefs().projet_taille < .6, shortcuts.prefs().projet_taille), rien, rien, shot("grille_grande"), geste(zone("MODE", "LIST")), rien, rien, shot("liste_grande"), geste(clic("plan 3.png")), geste(zone("TOOL", "FOLDER")), lambda: ev(900, 500, "RET", "PRESS"), lambda: ev(900, 500, "RET", "RELEASE"), rien, rien, rien, lambda: ok("nouveau dossier autour du choisi", any(x.kind == "FOLDER" and x.name.startswith("Dossier") for x in P.everything())), geste(lambda: clic(next(x.name for x in P.everything() if x.kind == "FOLDER" and x.name.startswith("Dossier")))()), geste(lambda: (lambda q: [lambda: ev(*q), rien, lambda: ev(*q, "DEL", "PRESS"), lambda: ev(*q, "DEL", "RELEASE"), rien])(place(next(x.name for x in P.everything() if x.kind == "FOLDER" and x.name.startswith("Dossier"))))), rien, rien, rien, lambda: ok("Suppr sur le panneau : le dossier part, plan 3 reste", not any(x.kind == "FOLDER" and x.name.startswith("Dossier") for x in P.everything()) and any(x.name == "plan 3.png" for x in P.everything()), [x.name for x in P.everything()]), rien, rien,
     petites, *[rien] * 3, temoin, rien, lambda: Z.update(n=len(S().objects)), geste(clic("plan 3.png")), geste(lambda: zone("ADD", by("plan 3.png").key)()), rien, lambda: ok("le + pose le média", len(S().objects) == Z["n"] + 1, (len(S().objects), Z, Z_.over, V.chosen, [o.name for o in S().objects], bpy.context.mode)),
     annule, *[rien] * 4, lambda: ok("annuler retire ce que le + a posé, et rien d'autre", len(S().objects) == Z["n"], (len(S().objects), Z)), shot("fin")]
deroule(Q)
