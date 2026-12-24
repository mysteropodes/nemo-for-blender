"""Un .riv comme calque : import, artboard, animation, state machine, réglages avec clés, temps, transparence, enregistrement, projet relu.
Le fichier d'essai (869 octets, fait pour cela) : artboard Barre 200 × 100, un carré rouge qui va de x=20 à x=180 en une seconde, un repère vert au milieu ; artboard Bleu, un carré bleu à moitié transparent"""
GARDE = "Bonjour"
import sys, os, base64, json, shutil
sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import fx_noeuds, fx_pile, rive_atelier as A, rive_calque as R, rive_moteur as M

RIV = ("UklWRQcGAMQB7AHuA6oEqwStBLAEsQS2BLwEvgS/BMIEwwTHBMoEzATlBOYE5wToBOkE6gTrBOwE8QTyBAAAAAAARwAAAIQAAAAFAAAAAQAAAAAAAAAAAAAAFwC2A7wEBlRhaWxsZQC9A8IEBXBldGl0wwQFUGV0aXQAvQPCBAVncmFuZMME"
       "BUdyYW5kALMDrQQIUmVnbGFnZXMArwOtBAdoYXV0ZXVyALgDrQQGdGVpbnRlAMADrQQGdG91cm5lAPYDrQQFc2F1dGUAtwO+BACtBAZ0YWlsbGUAuwOtBAV0aXRyZQC1A7YEAAQHRGVmYXVsdAC6A78EAAAgQqoEAACqA6sEAAD//6oEAQDB"
       "A6oEAgD1A6oEAwCwA7AEAKoEBACxA7EEB0JvbmpvdXKqBAUAAcQBAOwBAMcEAAcAAEhDCAAAyELuAwEEBUJhcnJlAKQD5QQB5gQB5wQB6AQB6QQB6gQB6wQB7AQB8QQB8gQBBAFTBQAAAw0AAMhCDgAASEIEBlJlcGVyZQUAAAcUAACgQRUA"
       "AKBBBAFSBQIAFAQBRgUCABIlAP8A/wQBQwUEAAMNAACgQQ4AAEhCBAVDYXJyZQUAAAcUAACgQRUAACBCBAFSBQYAvwPMBAIAAMoEFQAUBAFGBQYAEiUAAP//BAFDBQgAvwPMBAIAAcoEJQAfOwEAGTMGABo1DQAeRgAAoEFEAQAeRgAANENE"
       "AUM8AB8AGTMCABo1EgAeRgAAgD8AHwAZMwIAGjUSAB4AHwAZMwIAGjUOAB5GAABAQQA1NwdNYWNoaW5lADuKAQVjYWNoZQA4igEGbml2ZWF1ADqKAQVmbGFzaAA5AD4AQAA/AEGXAQMAPZUBAAA5AD4AQAA/AEGXAQMAPZUBAQBBlwEEAEeb"
       "AQAAQZcBBQBEmwECAD2VAQIAQZcBAwBHnAEBmwEAAD2VAQMANTcEVmlkZQA5AD4AQAA/AAHEAQDsAQAHAADIQggAAMhC7gMBDQAAlkMEBEJsZXUApAPlBAHmBAHnBAHoBAHpBAHqBAHrBAHsBAHxBAHyBAEEAVMFAAADDQAASEIOAABIQgQE"
       "Rm9uZAUAAAcUAABwQhUAAHBCBAFSBQIAFAQBRgUCABIl/wAAgAQBQwUEADU3BEZpeGUAOQA+AEAAPwA=")
ICI = os.path.join(OUT, "rive_essai")


def carre(px, h=100, w=200, t=60):
    """(centre, demi-largeur) du carré rouge, d'après un rendu dont le calque est au centre d'une compo 200 × 100"""
    L = [x for x in range(w) if px(x, h // 2)[0] > 180 and px(x, h // 2)[1] < t]
    return (L[0] + L[-1] + 1) / 2 if L else None


def regle(o, nom):
    i, _ou, _nom, genre, _v = next(q for q in R.fiche(o)["regles"] if q[2] == nom)
    return fx_pile.prop(i, R.GENRES[genre][1])


def cle(o, nom, v, f):
    p = regle(o, nom)
    o[p] = v
    o.keyframe_insert(f'["{p}"]', frame=f)
    for c in R.T().curves_for(o, f'["{p}"]'):
        for k in c.keyframe_points: k.interpolation = "LINEAR"


def refaites(o, geste):
    """Combien d'images ce geste fait recalculer"""
    R.finit()
    avant = list(R._suivi[R.fiche(o)["id"]])
    geste(); bpy.context.view_layer.update(); R.finit()
    apres = R._suivi[R.fiche(o)["id"]]
    return [i for i, m in enumerate(apres) if i >= len(avant) or m != avant[i]]


def essais():
    shutil.rmtree(ICI, ignore_errors=True); os.makedirs(ICI)
    p = os.path.join(ICI, "essai.riv")
    with open(p, "wb") as f: f.write(base64.b64decode(RIV))
    compo(200, 100, (0, 0, 0)); sc.frame_set(0)
    bpy.ops.nemo_kit.import_footage(filepath=p, directory=ICI, files=[{"name": "essai.riv"}])
    o = bpy.context.object
    d = R.fiche(o)
    ok("un calque de 200 × 100", d and d["taille"] == [200, 100] and abs(o.dimensions.x * 100 - 200) < .1, d and d["taille"])
    ok("ses 9 réglages", d and [(q[2], q[3]) for q in d["regles"]] == [("cache", "boolean"), ("niveau", "number"), ("flash", "trigger"), ("hauteur", "number"), ("teinte", "color"), ("tourne", "boolean"), ("saute", "trigger"), ("taille", "enum"), ("titre", "string")])
    ok("leurs valeurs de départ", o[regle(o, "hauteur")] == 40 and tuple(o[regle(o, "teinte")]) == (1, 0, 0, 1) and o[regle(o, "taille")] == 1 and o[regle(o, "titre")] == "Bonjour")
    im = {f: rendu(f"rive_{f}", f) for f in (0, 5, 20)}
    L = [carre(px) for px in im.values()]
    ok("calé sur la timeline", all(c and abs(c - v) <= 1 for c, v in zip(L, (20, 52, 148))), L)
    ok("le repère est vert", proche(im[0](100, 50), (0, 255, 0, 255), 6), im[0](100, 50))
    print("NOTE couleurs", im[0](20, 50))

    def monte(): cle(o, "hauteur", 40.0, 10); cle(o, "hauteur", 90.0, 20)
    n = refaites(o, monte)
    ok("des clés ne refont que la suite", n and n[0] == 11 and n[-1] == 49, (n[:1], n[-1:], len(n)))
    a, b = rendu("rive_h15", 15), rendu("rive_h30", 30)
    haut = lambda px, x: sum(px(x, y)[0] > 180 and px(x, y)[1] < 60 for y in range(100))
    ok("hauteur à mi-chemin, puis tenue", abs(haut(a, 116) - 65) <= 1 and abs(haut(b, 52) - 90) <= 1, (haut(a, 116), haut(b, 52)))
    cle(o, "cache", 0.0, 0); cle(o, "cache", 1.0, 5)
    a, b = rendu("rive_c4", 1), rendu("rive_c6", 8)
    ok("une entrée de la state machine", a(100, 50)[1] > 200 and max(b(100, 50)[:3]) < 20, (a(100, 50), b(100, 50)))
    o[regle(o, "teinte")] = (0.0, 0.0, 1.0, 1.0); o.update_tag()
    ok("une couleur", proche(rendu("rive_t", 0)(20, 50), (0, 0, 255, 255), 6))
    o[regle(o, "teinte")] = (1.0, 0.0, 0.0, 1.0); o.update_tag()
    cle(o, "flash", 0.0, 20); cle(o, "flash", 1.0, 21)      # un déclencheur part quand sa case s'allume
    cle(o, "cache", 0.0, 0); cle(o, "cache", 0.0, 5)
    a, b = rendu("rive_f1", 18), rendu("rive_f2", 25)
    ok("un déclencheur", a(100, 50)[1] > 200 and max(b(100, 50)[:3]) < 20 and max(b(100, 100 - 12)[:3]) > 200, (a(100, 50), b(100, 50), b(100, 88)))
    temps(o)
    choix(o)
    volet(o)
    projet(o, p)


def temps(o):
    c = o.animation_data.action
    o.animation_data.action = None                      # sans clés : seul le calque bouge
    n = refaites(o, lambda: (o.__setitem__("ak_start", 5.0), R.bind(o)))
    x = carre(rendu("rive_plus5", 10))
    ok("déplacé de 5 images : rien à refaire, le mouvement suit", not [i for i in n if i < 45] and x and abs(x - 52) <= 1, (len(n), x))
    n = refaites(o, lambda: (o.__setitem__("ak_stretch", 50.0), R.bind(o)))
    x = carre(rendu("rive_etire", 5 + 10))
    ok("étiré à 50 % : deux fois plus vite", x and abs(x - 148) <= 1, (len(n), x, o["ak_n"]))
    o["ak_stretch"], o["ak_start"] = 100.0, 0.0
    R.bind(o); o.animation_data.action = c
    R.finit()


def choix(o):
    C = bpy.context
    R.change(C, o, sorte=2, n=1); R.finit()
    ok("une state machine vide ne bouge pas", R.fiche(o)["sorte"] == 2 and "cache" not in [q[2] for q in R.fiche(o)["regles"]], [q[2] for q in R.fiche(o)["regles"]])
    ok("les réglages du ViewModel restent, avec leurs clés", len(R.T().curves_for(o, f'["{regle(o, "hauteur")}"]')) == 1)
    R.change(C, o, sorte=1, n=0); R.finit()
    c = carre(rendu("rive_anim", int(o["ak_start"]) + 5))
    ok("une animation seule", c and abs(c - 52) <= 1, c)
    R.change(C, o, board=1, sorte=0, n=0); C.view_layer.update()
    ok("un autre artboard", R.fiche(o)["taille"] == [100, 100] and not R.fiche(o)["regles"] and abs(o.dimensions.x * 100 - 100) < .1, tuple(o.dimensions))
    sc.render.film_transparent = True
    px = rendu("rive_bleu", 20)
    sc.render.film_transparent = False
    print("NOTE bleu", px(100, 50), px(60, 50))
    R.change(C, o, **{"def": 2.0}); R.finit()
    ok("définition double", tuple(fx_noeuds.image_node(o).image.size) == (200, 200), tuple(fx_noeuds.image_node(o).image.size))
    R.change(C, o, board=0, **{"def": 1.0}); R.finit()


def volet(o):
    """Le menu qui choisit, et ce qu'il écrit en tête des contrôles. Le vrai panneau demande une fenêtre"""
    from bl_ext.user_default.nemo_kit import rive_volet as V
    ecrits = []

    class Faux:
        def __getattr__(self, nom):
            def f(*_a, **k):
                ecrits.append(k.get("text", ""))
                return self
            return f

    class Soi: quoi, layout = "JOUE", Faux()
    ok("la liste de ce qui se joue", [q[0] for q in V._choix(Soi, bpy.context)] == ["0:0", "2:0", "2:1", "1:0", "1:1", "1:2", "1:3"], [q[1] for q in V._choix(Soi, bpy.context)])
    r = bpy.ops.nemo_kit.rive_joue(quoi="JOUE", choix="2:1")
    V._tete(Soi, bpy.context)
    ok("choisie au menu, écrite dans le panneau", r == {"FINISHED"} and R.fiche(o)["n"] == 1 and "essai.riv" in ecrits and "Vide" in ecrits, ecrits)
    bpy.ops.nemo_kit.rive_joue(quoi="JOUE", choix="0:0")


def projet(o, p):
    R.finit()
    blend = os.path.join(ICI, "projet.blend")
    v = rendu("rive_avant", 20)
    bpy.ops.wm.save_as_mainfile(filepath=blend, relative_remap=True)
    img = fx_noeuds.image_node(o).image
    ok("ses images à côté du projet", img.filepath.startswith("//projet - Rive"), img.filepath)
    ok("toutes", len([f for f in os.listdir(os.path.dirname(bpy.path.abspath(img.filepath))) if f.endswith(".png")]) == o["ak_n"], o["ak_n"])
    ident, nom = R.fiche(o)["id"], o.name
    shutil.rmtree(R.dossier(ident))                     # comme sur une autre machine
    ailleurs = os.path.join(ICI, "ailleurs"); os.makedirs(ailleurs)
    for f in ("projet.blend", "projet - Rive"): shutil.move(os.path.join(ICI, f), ailleurs)
    os.rename(p, p + "x")
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ailleurs, "projet.blend"))
    globals()["sc"] = __import__("commun").sc = bpy.context.scene
    o = bpy.data.objects[nom]
    w = rendu("rive_apres", 20)
    ok("relu ailleurs, sans le .riv : la même image", all(v(x, 50) == w(x, 50) for x in range(0, 200, 3)))
    os.rename(p + "x", p)
    ok("le .riv revenu, rien à refaire", not refaites(o, lambda: None))
    q = o.copy(); q.data = o.data; bpy.context.collection.objects.link(q)
    q[regle(q, "hauteur")] = 10.0; q.animation_data_clear(); q.update_tag()
    bpy.context.view_layer.update(); R.finit()
    ok("une copie retouchée a ses images", R.fiche(q)["id"] != R.fiche(o)["id"] and fx_noeuds.image_node(q).image != fx_noeuds.image_node(o).image, (R.fiche(q)["id"], R.fiche(o)["id"]))
    def reexporte():
        with open(p, "r+b") as f:
            b = f.read(); f.seek(0); f.write(b.replace(b"\x00\x00\xff\xff", b"\xff\x00\x00\xff"))
        o.update_tag()
    n = refaites(o, reexporte)
    ok("réexporté : tout se refait", len(n) == o["ak_n"], len(n))


if M.lib() is None:
    print("A PART lecteur Rive : pas de bibliothèque pour cette machine, rien à essayer")
else:
    essais()
    A.ferme()
