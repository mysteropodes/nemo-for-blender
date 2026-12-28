"""La souris sur Projet, Propriétés ou Kease : les raccourcis d'After agissent sur la compo et la timeline. Dans un champ, on écrit ; dans un autre espace de Blender, rien ne change"""
import importlib.util, os, sys, types; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import tools, touches_volets, units
at, CMD, R = [rien] * 3, {"oskey": True} if sys.platform == "darwin" else {"ctrl": True}, {}
def volets():
    L = sorted((a for a in W().screen.areas if a.type == "NLA_EDITOR"), key=lambda a: a.x); return {"Projet": L[0], "Propriétés": L[-1], "Kease": next((a for a in W().screen.areas if a.type == "NODE_EDITOR"), None)}
def sur(nom, k, bas=60, **m):
    """La touche, souris dans le vide du volet"""
    def f():
        a = volets()[nom]; x, y = a.x + a.width * .5, a.y + bas; ev(x - 6, y); ev(x, y); ev(x, y, k, "PRESS", **m); ev(x, y, k, "RELEASE", **m)
        for q in ("OSKEY", "LEFT_CTRL"): ev(x, y, q, "RELEASE")
    return f
def debut():
    S().tool_settings.use_keyframe_insert_auto = False
    for n, x in (("A", 500), ("B", 1100)):
        with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT")
        o = bpy.context.object; o.name = n; o.ak_x, o.ak_y, o.scale = x, 400, (.5, .7, 1); o.keyframe_insert("location", frame=10); o.keyframe_insert("location", frame=50)
    with vue(): T.pick(bpy.context, [O("A")])
    S().frame_set(30)
def outil():
    with vue(): return tools.current(bpy.context)
n = lambda: len([o for o in S().objects if o.get("ak_calque")])
def etat():
    """Pour une touche restée sans effet : où en était la fenêtre"""
    a = A("VIEW_3D"); return {"image": S().frame_current, "choisis": [o.name for o in S().objects if o.select_get()], "vue": a.spaces.active.region_3d.view_perspective, "espace": units.at_space(W().workspace), "fenetres": len(bpy.context.window_manager.windows),
        "en cours": [m.bl_idname for m in W().modal_operators], "faites": [o.bl_idname for o in bpy.context.window_manager.operators][-4:], "zones": [(q.type, q.x, q.y, q.width, q.height) for q in W().screen.areas if q.type == "NLA_EDITOR"]}
Q = [esc, debut, *at]
for nom in ("Projet", "Propriétés", *(["Kease"] if importlib.util.find_spec("bl_ext.user_default.kease") else [])):
    v = lambda t, c, i=lambda: "", nom=nom: lambda: ok(f"{nom} : {t}", c(), i())
    Q += [lambda: (S().frame_set(30), T.pick(bpy.context, [O("A")])), rien, sur(nom, "K"), *at, v("K va à la clé suivante", lambda: S().frame_current == 50, etat), sur(nom, "J"), *at, v("J à la précédente", lambda: S().frame_current == 10, lambda: S().frame_current), lambda: T.hide_all(bpy.context) if hasattr(T, "hide_all") else O("A").__setitem__("ak_vu", ""), rien,
          sur(nom, "P"), *at, v("P montre la position", lambda: "location" in T.shown(O("A")), lambda: T.shown(O("A"))), sur(nom, "P"), *at, sur(nom, "W"), *at, v("W : l'outil Rotation", lambda: outil() == "ROTATE", outil), sur(nom, "V"), *at, v("V : l'outil Sélection", lambda: outil() == "SELECT", outil),
          lambda: R.update(n=n()), sur(nom, "D", **CMD), *at, v("Cmd+D duplique", lambda: n() == R["n"] + 1, lambda: (R["n"], n())), sur(nom, "Z", **CMD), *at, *at, v("Cmd+Z l'annule", lambda: n() == R["n"], lambda: (R["n"], n())), lambda: T.pick(bpy.context, [O("A")]), lambda: R.update(end=(S().frame_start, S().frame_end)), sur(nom, "END", **CMD), *at, sur(nom, "HOME", **CMD), *at, v("Cmd+Fin et Cmd+Début ne changent pas la durée de la compo", lambda: (S().frame_start, S().frame_end) == R["end"], lambda: (R["end"], S().frame_start, S().frame_end)), sur(nom, "DEL"), *at, v("Suppr n'efface pas le calque", lambda: n() == R["n"], n), esc, rien]
def champ():
    """Le champ Opacité de Propriétés : place relevée sur une capture de 1800 x 1100"""
    q = W().width / 1800; return 1676 * q, W().height - 222 * q
def sur_champ(k, part, **m):
    """La touche, souris sur un champ ; part : elle vient de le quitter pour le bas du volet"""
    def f():
        x, y = champ(); ev(x - 6, y); ev(x, y)
        if part: a = volets()["Propriétés"]; x, y = a.x + a.width * .5, a.y + 60; ev(x, y)
        ev(x, y, k, "PRESS", **m); ev(x, y, k, "RELEASE", **m)
        for q in ("OSKEY", "LEFT_CTRL", "LEFT_ALT"): ev(x, y, q, "RELEASE")
    return f
def sous():
    """Le réglage que Blender voit sous la souris"""
    a = volets()["Propriétés"]
    for r in a.regions:
        with bpy.context.temp_override(window=W(), area=a, region=r):
            if bpy.context.property: return bpy.context.property[1]
pilotes = lambda: sum(len(o.animation_data.drivers) for o in S().objects if o.animation_data)
prend = lambda *p: touches_volets.cle_de_blender(types.SimpleNamespace(property=p or None))
Q += [lambda: ev(*champ()), *at, lambda: ok("la souris est sur le champ Opacité", "opacity" in (sous() or ""), sous())]
for quoi, part in (("souris sur un champ", False), ("souris qui vient de le quitter", True)):
    v = lambda t, c, i=lambda: "", quoi=quoi: lambda: ok(f"{quoi} : {t}", c(), i())
    Q += [lambda: (S().frame_set(30), T.pick(bpy.context, [O("A")]), R.update(n=n(), p=pilotes(), s=T.span_of(O("A"), S()))), rien, rien, sur_champ("K", part), *at, v("K va à la clé suivante", lambda: S().frame_current == 50 and not len(S().keying_sets), etat),
          sur_champ("I", part), *at, v("I va au début du calque", lambda: S().frame_current == R["s"][0], lambda: (S().frame_current, R["s"])), lambda: S().frame_set(20), rien, sur_champ("I", part, alt=True), *at, v("Alt+I coupe ici", lambda: T.span_of(O("A"), S()) == (20, R["s"][1]), lambda: (R["s"], T.span_of(O("A"), S()))), sur("Propriétés", "Z", **CMD), *at, *at,
          sur_champ("D", part, **CMD), *at, v("Cmd+D duplique, sans poser de pilote", lambda: (n(), pilotes()) == (R["n"] + 1, R["p"]), lambda: (R["n"], n(), R["p"], pilotes())), sur("Propriétés", "Z", **CMD), *at, *at, esc, rien]
Q += [lambda: ok("I pose encore la clé d'un réglage que Blender sait animer", [prend(), prend(O("A"), "ak_opacity", 0), prend(O("A"), "location", 0), prend(O("A"), '["ak_fx"]', 0), prend(bpy.context.window_manager, "name", 0)] == [False, False, True, True, False])]
def ailleurs():
    """Un autre espace de travail, avec un éditeur NLA de Blender sur la même compo"""
    R["ws"] = W().workspace; W().workspace = next(w for w in bpy.data.workspaces if not units.at_space(w) and w != W().workspace)
def nla():
    W().scene = R["sc"]; a = next(a for a in W().screen.areas if a.type != "PROPERTIES"); a.type = "NLA_EDITOR"; R["a"] = a
def frappe(k, **m):
    def f(): a = R["a"]; x, y = a.x + a.width * .7, a.y + a.height * .5; ev(x - 5, y); ev(x, y); ev(x, y, k, "PRESS", **m); ev(x, y, k, "RELEASE", **m); ev(x, y, "OSKEY", "RELEASE")
    return f
def nom_calque(k="ev"):
    """Le champ du nom, en haut de Propriétés : place relevée sur une capture de 1800 x 1100"""
    q = W().width / 1800; return 1600 * q, W().height - 71 * q
def ecrit():
    x, y = nom_calque(); ev(x - 5, y); ev(x, y); ev(x, y, "RET", "PRESS"); ev(x, y, "RET", "RELEASE")
def lettre(k, u):
    def f(): x, y = nom_calque(); ev(x, y, k, "PRESS", unicode=u); ev(x, y, k, "RELEASE")
    return f
def onglet():
    from bl_ext.user_default.nemo_kit import panes
    with vue(): bpy.ops.nemo_kit.pane_key(name="Propriétés")
Q += [lambda: (S().frame_set(30), T.pick(bpy.context, [O("A")]), R.update(n=n(), f=30)), onglet, *at, *at, ecrit, *at, *at, shot("champ"), lettre("K", "k"), *at, lettre("W", "w"), *at, lambda: ok("en écrivant un nom : K et W s'écrivent, rien d'autre ne bouge", S().frame_current == R["f"] and outil() == "SELECT", (S().frame_current, outil())), shot("nom"), lambda: ev(*nom_calque(), "RET", "PRESS"), *at,
      lambda: ok("le nom a pris les lettres", any("k" in o.name.lower() and "w" in o.name.lower() for o in S().objects), [o.name for o in S().objects]), shot("fin"), lambda: R.update(sc=S(), n=n()), ailleurs, *at, nla, *at, lambda: ok("même compo dans un autre espace", S() == R["sc"] and not units.at_space(W().workspace), (S().name, W().workspace.name)), lambda: S().frame_set(30), frappe("D", **CMD), *at, lambda: ok("autre espace de Blender : Cmd+D n'y duplique rien", n() == R["n"], n()), frappe("K"), *at, lambda: ok("et K n'y bouge pas la tête de lecture", S().frame_current == 30, S().frame_current)]
deroule(Q, .08)
