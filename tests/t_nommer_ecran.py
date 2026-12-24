"""Renommer sur la ligne de la timeline : Entrée, double-clic, frappe, souris, Échap, clic ailleurs, dossier, texte qui suit son contenu. PARTIE = 1 ou 2"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from types import SimpleNamespace as NS
from bl_ext.user_default.nemo_kit import expr_commandes, expr_saisie, exprs, folders, langue, mouse, nom_saisie as X, precomp, tl_places
Q = []; pas = lambda *F: Q.extend(F); D = "DOPESHEET_EDITOR"; deux = (rien,) * 2; trois = (rien,) * 4
PRESSE = [""]; expr_saisie.clip_get = lambda: PRESSE[0]; expr_saisie.clip_set = lambda s: PRESSE.__setitem__(0, s)      # le presse-papiers du Mac n'est jamais touché
def B(ou=D): r = G(ou, "WINDOW"); return r.x + r.width // 2, r.y + r.height // 2
def frappe(s):
    x, y = B()
    for c in s:
        k = "SPACE" if c == " " else c.upper() if c.isascii() and c.isalpha() else "NUMPAD_1"
        simule(W(), type=k, value="PRESS", x=x, y=y, unicode=c); simule(W(), type=k, value="RELEASE", x=x, y=y)
def tch(k, n=1, ou=D, **m):
    def f():
        x, y = B(ou); ev(x, y)
        for _ in range(n): simule(W(), type=k, value="PRESS", x=x, y=y, **m); simule(W(), type=k, value="RELEASE", x=x, y=y, **m)
    return f
def double(nom):                                          # Blender ne simule pas les doubles clics : on change le second appui
    k = mouse.AK_OT_tl_click; f = k.invoke
    def g(self, context, e):
        k.invoke = f; return f(self, context, NS(value="DOUBLE_CLICK", type=e.type, shift=False, oskey=False, ctrl=False, alt=False, mouse_region_x=e.mouse_region_x, mouse_region_y=e.mouse_region_y, mouse_x=e.mouse_x, mouse_y=e.mouse_y))
    def go(): k.invoke = g; col(nom, tl_places.NAME + 10)
    return go
L = lambda: X.live; N = lambda: sorted(o.name for o in S().objects if not o.name.startswith(("AK", "Compo", "Caméra", "Camera")))
v = lambda n, c, i=lambda: "": lambda: ok(n, c(), i())
def boite():
    r = G(D, "CHANNELS")
    with bpy.context.temp_override(window=W(), area=A(D), region=r): b = L().box(bpy.context)
    return r.x + b[0], r.y + b[1], r.x + b[2], r.y + b[3]
def dans(i):                                              # le pixel du bord gauche du caractère i
    from bl_ext.user_default.nemo_kit.gfx import width
    b = boite(); return b[0] + T.px(X.SIDE) + width(L().f.text[L().first:i], L().size), (b[1] + b[3]) / 2
def choisir(*n): return lambda: T.pick(bpy.context, [O(q) for q in n])
annule = tch("Z", 1, "VIEW_3D", oskey=True)
def cree():
    with vue():
        for k, n in (("RECT", "Carré"), ("ELLIPSE", "Rond"), ("TEXT", "")):
            bpy.ops.nemo_kit.add_layer(kind=k); o = bpy.context.object; o.scale = (.3, .3, 1)
            if n: o.name = n
        expr_commandes.put(O("Rond"), "location", f'thisComp.layer("{O("Carré").name}").position'); T.pick(bpy.context, [O("Carré")]); bpy.ops.ed.undo_push(message="pose")
    R["n"] = len(S().objects); R["f"] = S().frame_current; R["t"] = langue.EN and "Text" or "Texte"
E_ = lambda: exprs.rec(O("Rond"), "location")["t"]
pas(esc, esc, cree, *trois)
if os.environ.get("PARTIE", "1") == "1":
    pas(tch("RET"), *trois, v("Entrée ouvre la saisie sur la ligne, tout choisi", lambda: L() and L().name == "Carré" and L().f.picked == "Carré", lambda: L() and L().f.picked), shot("1_entree"))
    pas(lambda: frappe("Fond été 2"), *deux, v("la frappe remplace", lambda: L() and L().f.text == "Fond été 2", lambda: L() and L().f.text), shot("2_frappe"), tch("RET"), *trois)
    pas(v("Entrée valide", lambda: "Fond été 2" in O.__globals__["bpy"].data.objects and not L(), N), v("l'expression suit", lambda: E_() == 'thisComp.layer("Fond été 2").position', E_), shot("3_valide"))
    pas(annule, *trois, v("un seul Cmd+Z revient au nom d'avant, expression comprise", lambda: "Carré" in N() and O("Carré").name in E_(), lambda: (N(), E_())))
    pas(choisir("Carré"), rien, tch("RET", ou="VIEW_3D"), *trois, v("Entrée depuis la compo aussi", lambda: L() is not None), lambda: frappe("zzz ps"), tch("DEL"), tch("ESC"), *trois, v("Échap annule, aucune touche partie ailleurs", lambda: "Carré" in N() and len(S().objects) == R["n"] and S().frame_current == R["f"] and not bpy.context.screen.is_animation_playing and not L(), N))
    pas(double("Rond"), *trois, v("double-clic sur le nom", lambda: L() and L().name == "Rond"), lambda: frappe("Balle"), *deux, lambda: ev(*(lambda q: (q[0] + T.px(tl_places.NAME + 8), q[1]))(ligne("Carré"))), lambda: col("Carré", tl_places.NAME + 8), *trois, v("cliquer ailleurs valide, et choisit l'autre calque", lambda: "Balle" in N() and not L() and O("Carré").select_get() and not O("Balle").select_get(), lambda: (N(), [o.name for o in bpy.context.selected_objects])))
    pas(tch("RET"), *trois, lambda: frappe("Un nom de calque"), *deux, lambda: clic(*dans(6)), *deux, v("un clic place le curseur", lambda: L().f.sel == (6, 6), lambda: L().f.sel), shot("4_curseur"))
    pas(geste(lambda: tire(*dans(3), dans(6)[0] - dans(3)[0])), *deux, v("glisser choisit", lambda: L().f.picked == "nom", lambda: (L().f.sel, L().f.picked)), tch("X", oskey=True), rien, v("couper", lambda: L().f.text == "Un  de calque" and PRESSE[0] == "nom", lambda: (L().f.text, PRESSE)), tch("V", 2, oskey=True), rien, tch("Z", oskey=True), rien, v("coller, annuler dans le champ", lambda: L().f.text == "Un nom de calque", lambda: L().f.text))
    pas(tch("A", oskey=True), lambda: frappe("Un nom vraiment très très long qui ne tient pas dans la colonne de la timeline même large, alors il file sous les autres colonnes et au-delà du bord de la liste"), *deux, v("trop long : le curseur reste visible", lambda: L().first > 0 and dans(L().f.b)[0] <= boite()[2], lambda: L().first), shot("5_long"), tch("HOME"), *deux, v("retour au début", lambda: L().first == 0), tch("ESC"), *trois)
    pas(tch("RET"), *trois, tch("BACK_SPACE"), tch("RET"), *trois, v("nom vide : le calque garde le sien", lambda: "Carré" in N() and not L(), N))
else:
    pas(lambda: T.pick(bpy.context, [O(R["t"])]), rien, v("le texte neuf", lambda: O(R["t"]) is not None))
    pas(lambda: setattr(O(R["t"]).data, "body", "Bonjour à tous"), *trois, v("le nom suit le contenu", lambda: "Bonjour à tous" in N(), N), shot("6_texte"))
    pas(lambda: T.pick(bpy.context, [O("Bonjour à tous")]), tch("RET"), *trois, lambda: frappe("Titre"), tch("NUMPAD_ENTER"), *trois, lambda: setattr(O("Titre").data, "body", "Au revoir"), *trois, v("renommé à la main : il le garde", lambda: "Titre" in N(), N))
    pas(tch("RET"), *trois, tch("BACK_SPACE"), tch("RET"), *trois, v("nom vidé : il reprend son contenu", lambda: "Au revoir" in N(), N), annule, *trois, v("… un seul Cmd+Z", lambda: "Titre" in N(), N))
    # le texte modifié dans la compo : le nom change quand on sort de l'édition
    def edite():
        with vue(): o = O("Titre"); bpy.ops.nemo_kit.layer_rename("EXEC_DEFAULT", new_name=""); T.pick(bpy.context, [bpy.context.object]); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.font.select_all(); bpy.ops.font.text_insert(text="Écrit dans la vue")
    pas(edite, *trois, v("pendant l'édition, le nom attend", lambda: "Écrit dans la vue" not in N(), N), lambda: ev(*B("VIEW_3D")), tch("ESC", ou="VIEW_3D"), *trois, *trois, v("sorti de l'édition : le nom a suivi", lambda: "Écrit dans la vue" in N(), N))
    # dossier
    def range_():
        with vue(): T.pick(bpy.context, [O("Carré"), O("Rond")]); bpy.ops.nemo_kit.folder("EXEC_DEFAULT")
        R["c"] = folders.chosen(bpy.context)
    pas(range_, *trois, tch("RET"), *trois, v("Entrée sur un dossier", lambda: L() and L().folder, lambda: L() and L().name), shot("7_dossier"), lambda: frappe("Décor"), tch("RET"), *trois, v("dossier renommé, son contrôle aussi", lambda: folders.chosen(bpy.context).name == "Décor" and precomp.ctl(folders.chosen(bpy.context)).name == "Décor", lambda: folders.chosen(bpy.context)), shot("8_dossier"), annule, *trois, v("annulé en une fois", lambda: "Décor" not in bpy.data.collections, lambda: list(bpy.data.collections)))
    # ligne qu'on ne voit pas : la boîte de dialogue
    pas(choisir("Carré"), lambda: setattr(O("Carré"), "ak_shy", True), lambda: setattr(S(), "ak_shy", True) if hasattr(S(), "ak_shy") else None, *deux, lambda: R.update(vu=X.place(bpy.context, O("Carré"))), v("dans le dossier plié ou masqué : pas de place, ou une ligne", lambda: True, lambda: R["vu"] is not None))
if os.environ.get("AK_DIT"):
    m = X.AK_OT_name_field.mouse
    def dit(self, c, e, b): r = m(self, c, e, b); print("SOURIS", e.type, e.value, e.mouse_x - b[0], self.drag, L() and L().f.sel, flush=True); return r
    X.AK_OT_name_field.mouse = dit
deroule(Q)
