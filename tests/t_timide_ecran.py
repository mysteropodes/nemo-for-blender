"""Timides à la souris : le fantôme de la ligne d'un clic, en glissant sur plusieurs calques, sur un dossier ; le fantôme de la barre cache et remontre la liste ; l'image ne change jamais. Marque des calques guides."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import columns, folders, fx
Q = []; pas = lambda *F: Q.extend(F); att = (rien,) * 4; D = {}; C = bpy.context; N = bpy.ops.nemo_kit
def chan(): return G("DOPESHEET_EDITOR", "CHANNELS")
def liste():
    with C.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=chan()): return [o.name for _i, o, *_ in T.rows(C, chan())[0]]
def image(n):
    r = S().render; r.filepath = OUT + "/" + n + ".png"; bpy.ops.render.render(write_still=True); i = bpy.data.images.load(r.filepath); p = tuple(round(v * 255) for v in i.pixels[:]); bpy.data.images.remove(i); return p
def fantome(nom): x, y = ligne(nom); return chan().x + skin.cols(chan())["shy"], y
def cree():
    columns.show(columns.TIMES)
    with vue():
        for x in [x for x in S().objects if x.type != "CAMERA"]: bpy.data.objects.remove(x)
        S().render.resolution_x, S().render.resolution_y = 480, 270
        for n, k, x in (("Fond", "RECT", 0), ("Rond", "ELLIPSE", -2), ("Carre", "RECT", 2), ("Chef", "NULL", 0), ("Enfant", "ELLIPSE", 3), ("Dedans", "RECT", -3)): N.add_layer("EXEC_DEFAULT", kind=k); o = C.object; o.name = n; o.location.x = x; o.scale = (.3, .3, 1)
        O("Enfant").parent = O("Chef"); c = folders.new(C, [O("Dedans")], "Lot"); c.ak_ouvert = True; D["c"] = c.name; T.pick(C, [])
    D["avant"] = image("i0")
pas(cree, *att, shot("t_avant"), lambda: ok("la colonne du fantôme est là", "shy" in skin.cols(chan()), skin.cols(chan())))
pas(lambda: clic(*fantome("Rond")), *att, lambda: ok("un clic sur le fantôme : ce calque est timide, sans être choisi ni caché", O("Rond").ak_shy and not O("Carre").ak_shy and "Rond" in liste() and O("Rond").ak_visible, liste()))
pas(lambda: clic(*fantome("Rond")), *att, lambda: ok("un second clic l'éteint", not O("Rond").ak_shy), lambda: clic(*fantome("Rond")), *att)
def glisse(): x, y = fantome("Chef"); return tire(x, y, 0, fantome("Carre")[1] - y)
pas(geste(glisse), *att, lambda: ok("glisser sur les lignes voisines : timides aussi", O("Chef").ak_shy and O("Carre").ak_shy and not O("Fond").ak_shy, [(o.name, o.ak_shy) for o in S().objects]), shot("t_marques"))
def dossier():
    c = bpy.data.collections[D["c"]]; ya = ligne("Dedans")[1]
    h = abs(ligne("Rond")[1] - ligne("Fond")[1]); clic(chan().x + skin.cols(chan())["shy"], ya + 2 * h)       # la ligne du dossier, puis « Géométrie », puis son calque
pas(dossier, *att, lambda: ok("le fantôme d'un dossier", bpy.data.collections[D["c"]].ak_shy and not O("Dedans").ak_shy))
def barre():
    r = G("DOPESHEET_EDITOR", "HEADER"); u = bpy.context.preferences.system.ui_scale; clic(r.x + r.width - float(os.environ.get("FX", 83)) * u, r.y + r.height / 2)
pas(barre, *att, lambda: ok("le fantôme de la barre : la liste ne garde que les autres", S().ak_shy_on and set(liste()) & {"Rond", "Carre", "Chef", "Dedans", "Enfant", "Fond"} == {"Enfant", "Fond"}, (S().ak_shy_on, liste())), shot("t_caches"))
def image2(): D["cache"] = image("i1"); ok("timides et cachés de la liste : image identique au pixel près", D["cache"] == D["avant"] and len(set(D["avant"])) > 3)
def parent(): x = O("Enfant").matrix_world.translation.x; O("Chef").location.x = 1; C.view_layer.update(); ok("un parent timide et caché commande toujours", abs(O("Enfant").matrix_world.translation.x - x - 1) < 1e-4); O("Chef").location.x = 0; C.view_layer.update()
pas(image2, parent, barre, *att, lambda: ok("un second clic les remontre tous", not S().ak_shy_on and {"Rond", "Carre", "Chef", "Dedans", "Enfant", "Fond"} <= set(liste()), liste()))
def guide():
    with vue(): T.pick(C, [O("Fond")]); N.switch(do="GUIDE"); T.pick(C, [])
    bpy.data.collections[D["c"]].ak_guide = True
pas(guide, *att, shot("t_guide"), lambda: ok("guides : dans la vue, plus au rendu", O("Fond").visible_get() and O("Dedans").visible_get() and image("i2") != D["avant"]))
def lit(n): i = bpy.data.images.load(OUT + "/" + n + ".png"); w, h = i.size; k = (h // 2 * w + w // 2) * 4; p = [round(v * 255) for v in i.pixels[k:k + 3]]; bpy.data.images.remove(i); return p
def effets(guide, n):
    def f():
        with vue():
            if "a" not in D: O("Fond").ak_guide = False; T.pick(C, []); N.add_layer("EXEC_DEFAULT", kind="ADJUST"); D["a"] = C.object.name; fx.add(C, C.object, "invert")
        O(D["a"]).ak_guide = guide; S().render.filepath = OUT + "/" + n + ".png"
        with C.temp_override(window=W()): bpy.ops.render.render("INVOKE_DEFAULT", write_still=True)
    return f
ferme = lambda: [touche("ESC")] and None
pas(effets(False, "i3"), *att, *att, *att, lambda: D.update(plein=lit("i3")), effets(True, "i4"), *att, *att, *att, lambda: ok("calque d'effets guide, rendu lancé dans la fenêtre : il n'agit pas au rendu, et de nouveau dans la vue", max(D["plein"]) < 150 < min(lit("i4")) and O(D["a"]).get("ak_vis") == 1.0, (D["plein"], lit("i4"), O(D["a"]).get("ak_vis"))))
pas(lambda: columns.show((*columns.TIMES, "SHY")), *att, shot("t_sans_colonne"), lambda: ok("colonne masquée", "shy" not in skin.cols(chan())), lambda: columns.show(columns.TIMES))
deroule(Q, .18)
