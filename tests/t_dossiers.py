"""Dossiers de calques : Cmd+G, glisser dedans et dehors, œil, solo, verrou, barre, ordre à l'image, menus, annulation."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import folders, dossiers_lus, folders_ops, layers
Q = []; pas = lambda *F: Q.extend(F)
C = lambda n="Dossier 1": bpy.data.collections.get(n)
wm = lambda: bpy.context.window_manager
def arbre(ns=None): return [n[1].name if n[0] == "OBJ" else (n[1].name, arbre(n[2])) for n in (folders.tree(S()) if ns is None else ns) if not (n[0] == "OBJ" and n[1].type == "CAMERA")]
def pile(): layers.sync_stack(S()); return [o.name for o in sorted((o for o in S().objects if o.type != "CAMERA" and not dossiers_lus.inner(o)), key=lambda o: -o.delta_location.z)]
def choisis(): return {o.name for o in S().objects if o.select_get()}
def choisir(*n):                                       # comme l'interface : un calque hors de sa durée est caché, Blender refuse de le choisir tel quel
    with vue(): T.pick(bpy.context, [O(q) for q in reversed(n)])
def rang(nom):
    """Milieu et hauteur d'une ligne, calque ou dossier"""
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): b = next(b for b in folders_ops.blocks(bpy.context) if b[2].name == nom)
    return r.x, r.y + (b[0] + b[1]) / 2, b[0] - b[1]
def clicd(nom, x, t="LEFTMOUSE", **m): x0, y, _h = rang(nom); clic(x0 + T.px(x), y, t, **m)
def glisse(a, b, k=0, **m):
    """Tire la ligne a sur la ligne b, k = -0,4 (haut) à 0,4 (bas)"""
    x, y, h = rang(a); _x, y2, h2 = rang(b); return tire(x + T.px(tl_places.NAME + 25), y, 0, y2 - k * h2 - y, **m)
def X(f): r = G("DOPESHEET_EDITOR", "WINDOW"); return r.x + T.x_of(r, f)
def cree():
    with vue():
        for k in ("TEXT", "ELLIPSE", "RECT", "SOLID"): bpy.ops.nemo_kit.add_layer(kind=k)
    for n, a, b in (("Solide", 1, 100), ("Rectangle", 10, 40), ("Ellipse", 30, 90), ("Texte", 20, 60)): T.give_span(O(n), S()); T.set_span(O(n), a, b)
    S().frame_set(35); choisir("Rectangle", "Ellipse")
pas(esc, esc, cree, rien, rien, lambda: ok("depart", arbre() == ["Solide", "Rectangle", "Ellipse", "Texte"], arbre()))
pas(lambda: touche("G", oskey=True), rien, rien, lambda: ok("Cmd+G range la selection a sa place", arbre() == ["Solide", ("Dossier 1", ["Rectangle", "Ellipse"]), "Texte"], arbre()),
    lambda: ok("le dossier est choisi", dossiers_lus.chosen(bpy.context) == C() and choisis() == {"Dossier 1"}), lambda: ok("empilement = liste", pile() == ["Solide", "Rectangle", "Ellipse", "Texte"], pile()),
    lambda: ok("barre du dossier = premier debut, derniere fin", dossiers_lus.span(C(), S()) == (10, 90), dossiers_lus.span(C(), S())), shot("dossier"))
# ouvrir, masquer, isoler, verrouiller
pas(lambda: clicd("Dossier 1", tl_places.TWIRL), rien, lambda: ok("triangle : ferme", not C().ak_ouvert), shot("dossier_ferme"), lambda: clicd("Dossier 1", tl_places.TWIRL), rien, lambda: ok("triangle : rouvre", C().ak_ouvert))
pas(lambda: choisir("Texte"), lambda: clicd("Dossier 1", skin.EYE), rien, rien, lambda: ok("oeil du dossier : masque ses calques, pas leur reglage", O("Rectangle").hide_render and O("Ellipse").hide_render and not O("Texte").hide_render and O("Rectangle").ak_visible), shot("dossier_masque"),
    lambda: clicd("Dossier 1", skin.EYE), rien, rien, lambda: ok("oeil : les remontre", not O("Rectangle").hide_render))
pas(lambda: clicd("Dossier 1", skin.SOLO), rien, rien, lambda: ok("solo du dossier", O("Texte").hide_render and not O("Rectangle").hide_render), lambda: clicd("Dossier 1", skin.SOLO), rien, rien, lambda: ok("solo retire", not O("Texte").hide_render))
pas(lambda: clicd("Ellipse", skin.LOCK), rien, rien, lambda: clicd("Dossier 1", skin.LOCK), rien, rien, lambda: ok("verrou du dossier", O("Rectangle").hide_select and O("Ellipse").hide_select), lambda: clicd("Rectangle", skin.LOCK), rien, rien, lambda: ok("un calque ne s'ouvre pas seul", O("Rectangle").hide_select),
    lambda: clicd("Dossier 1", skin.LOCK), rien, rien, lambda: ok("deverrouille, sauf celui qui l'etait avant", not O("Rectangle").hide_select and O("Ellipse").hide_select), lambda: clicd("Ellipse", skin.LOCK), rien, rien, lambda: ok("puis lui", not O("Ellipse").hide_select))
# glisser
pas(geste(lambda: glisse("Texte", "Dossier 1", fin=False) + [shot("dossier_glisse"), lambda: ev(*(lambda q: (q[0] + T.px(tl_places.NAME + 25), q[1]))(rang("Dossier 1")), "LEFTMOUSE", "RELEASE"), rien, rien]), lambda: ok("glisser sur le dossier : range en haut", arbre() == ["Solide", ("Dossier 1", ["Texte", "Rectangle", "Ellipse"])], arbre()),
    lambda: ok("empilement suit", pile() == ["Solide", "Texte", "Rectangle", "Ellipse"], pile()))
pas(geste(lambda: glisse("Texte", "Ellipse", .4)), rien, lambda: ok("glisser dans le dossier : change l'ordre", arbre()[1][1] == ["Rectangle", "Ellipse", "Texte"], arbre()))
pas(geste(lambda: glisse("Texte", "Solide", -.4)), rien, lambda: ok("glisser au-dessus du dossier : le sort", arbre() == ["Texte", "Solide", ("Dossier 1", ["Rectangle", "Ellipse"])], arbre()))
pas(geste(lambda: glisse("Dossier 1", "Texte", -.4)), rien, lambda: ok("glisser un dossier emporte ses calques", arbre() == [("Dossier 1", ["Rectangle", "Ellipse"]), "Texte", "Solide"] and pile() == ["Rectangle", "Ellipse", "Texte", "Solide"], (arbre(), pile())))
pas(geste(lambda: (lambda x, y, h: tire(x + T.px(tl_places.NAME + 25), y, 0, -h * 6))(*rang("Rectangle"))), rien, lambda: ok("lacher sous la liste : sort du dossier, tout en bas", arbre() == [("Dossier 1", ["Ellipse"]), "Texte", "Solide", "Rectangle"], arbre()))
pas(lambda: touche("Z", oskey=True), rien, rien, rien, lambda: ok("Cmd+Z remet dans le dossier", arbre()[0] == ("Dossier 1", ["Rectangle", "Ellipse"]), arbre()))
pas(geste(lambda: glisse("Rectangle", "Solide", .4, fin=False) + [lambda: touche("ESC", "DOPESHEET_EDITOR"), rien]), lambda: ok("Echap pendant le glisse : rien ne bouge", arbre()[0] == ("Dossier 1", ["Rectangle", "Ellipse"]) and folders_ops.drop is None, arbre()), lambda: ev(5, 5, "LEFTMOUSE", "RELEASE"))
# selection
pas(lambda: clicd("Dossier 1", tl_places.NAME + 20), rien, rien, lambda: ok("clic sur le dossier : lui seul, comme une precomp", choisis() == {"Dossier 1"}, choisis()), lambda: clicd("Ellipse", tl_places.NAME + 20), rien, rien, lambda: ok("clic sur un calque deja choisi : lui seul", choisis() == {"Ellipse"}, choisis()),
    lambda: clicd("Solide", tl_places.NAME + 20, shift=True), rien, rien, lambda: ok("Maj : tout l'intervalle", choisis() == {"Ellipse", "Texte", "Solide"}, choisis()), lambda: clicd("Texte", tl_places.NAME + 20, oskey=True), rien, rien, lambda: ok("Cmd : en retire un", choisis() == {"Ellipse", "Solide"}, choisis()))
# barre
def barre(): _x, y, _h = rang("Dossier 1"); return tire(X(50), y, X(57) - X(50))
pas(geste(barre), rien, lambda: ok("tirer la barre du dossier deplace ses calques", [T.span_of(O(n), S()) for n in ("Rectangle", "Ellipse", "Texte")] == [(17, 47), (37, 97), (20, 60)], [T.span_of(O(n), S()) for n in ("Rectangle", "Ellipse", "Texte")]))
# Cmd+[ et ]
def cran(k):
    def f():
        with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")): bpy.ops.nemo_kit.layer_order(direction=k)
    return f
pas(lambda: choisir("Texte"), cran("UP"), lambda: ok("un cran vers le haut saute le dossier entier", arbre() == ["Texte", ("Dossier 1", ["Rectangle", "Ellipse"]), "Solide"], arbre()), lambda: choisir("Ellipse"), cran("TOP"), lambda: ok("tout en haut de son dossier", arbre()[1] == ("Dossier 1", ["Ellipse", "Rectangle"]), arbre()))
# nouveau calque, copie, sortie
def neuf():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="NULL")
pas(neuf, lambda: ok("un nouveau calque arrive en haut, hors du dossier", arbre()[0] == "Nul", arbre()), lambda: choisir("Rectangle"), lambda: touche("D", oskey=True), rien, rien, lambda: ok("Cmd+D : la copie reste dans le dossier", arbre()[2] == ("Dossier 1", ["Ellipse", "Rectangle.001", "Rectangle"]), arbre()))
def cmd(**k):
    def f():
        with vue(): bpy.ops.nemo_kit.folder(**k)
    return f
pas(cmd(do="OUT"), lambda: ok("sortir du dossier", arbre()[2:4] == [("Dossier 1", ["Ellipse", "Rectangle"]), "Rectangle.001"], arbre()), cmd(do="INTO", name="Dossier 1"), lambda: ok("ranger dans (menu)", set(arbre()[2][1]) == {"Ellipse", "Rectangle", "Rectangle.001"}, arbre()))
# recherche
def cherche(t):
    def f(): A("DOPESHEET_EDITOR").spaces.active.dopesheet.filter_text = t; A("DOPESHEET_EDITOR").tag_redraw()
    return f
def vus():
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): return [b[2].name for b in folders_ops.blocks(bpy.context)]
pas(cherche("Ellipse".lower()), rien, lambda: ok("la recherche garde le dossier du calque trouve", vus() == ["Dossier 1", "Ellipse"], vus()), cherche("Texte".lower()), rien, lambda: ok("et cache les autres dossiers", vus() == ["Texte"], vus()), cherche(""))
# renommer, clic droit, supprimer
pas(lambda: clicd("Dossier 1", tl_places.NAME + 20), rien, rien, lambda: clicd("Dossier 1", tl_places.NAME + 20, "RIGHTMOUSE"), rien, rien, shot("dossier_menu"), esc, rien, lambda: clicd("Ellipse", tl_places.NAME + 20, "RIGHTMOUSE"), rien, rien, shot("calque_menu"), esc, rien)
pas(lambda: clicd("Dossier 1", tl_places.NAME + 20), rien, rien, lambda: touche("RET"), rien, rien, rien, shot("dossier_nom"), esc, rien, rien)
def nom():
    with vue(): bpy.ops.nemo_kit.folder_rename("EXEC_DEFAULT", old="Dossier 1", name="Titres")
pas(nom, lambda: ok("renomme, et reste choisi", C("Titres") and dossiers_lus.chosen(bpy.context) == C("Titres")), cmd(do="UNGROUP"), lambda: ok("degrouper : les calques restent a leur place", C("Titres") is None and set(arbre()[2:5]) == {"Ellipse", "Rectangle", "Rectangle.001"} and len(arbre()) == 6, arbre()))
pas(lambda: choisir(), cmd(do="NEW"), rien, lambda: ok("dossier vide, garde et visible", vus()[0] == "Dossier 1", vus()), shot("dossier_vide"), geste(lambda: glisse("Texte", "Dossier 1")), rien, lambda: ok("on y glisse un calque", arbre()[0] == ("Dossier 1", ["Texte"]), arbre()),
    lambda: clicd("Dossier 1", tl_places.NAME + 20), rien, rien, lambda: touche("DEL"), rien, rien, lambda: ok("Suppr : le dossier et son calque", C() is None and "Texte" not in bpy.data.objects, arbre()), lambda: touche("Z", oskey=True), rien, rien, rien, lambda: ok("Cmd+Z les rend", arbre()[0] == ("Dossier 1", ["Texte"]), arbre()))
# precomposer, enregistrer
def precomp():
    choisir("Nul", "Solide")
    with vue(): bpy.ops.nemo_kit.group()
def relit(): R["a"] = arbre(); C().ak_hide = True; p = OUT + "/dossiers.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, check_existing=False); bpy.ops.wm.open_mainfile(filepath=p, load_ui=True)
pas(precomp, rien, lambda: ok("precomposer donne aussi un dossier", any(isinstance(n, tuple) and n[0] == "Précomp" for n in arbre()), arbre()), relit, rien, rien, rien, lambda: ok("enregistre et relu", arbre() == R["a"] and C().ak_hide, arbre()))
pas(lambda: ok("dessin sans erreur", not skin._error, skin._error))
deroule(Q, .12)
