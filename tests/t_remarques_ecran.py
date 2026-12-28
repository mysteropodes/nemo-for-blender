"""Avec fenêtre : poser un commentaire d'un clic, dessiner une note sur l'image, l'ouvrir depuis sa pastille et depuis la timeline"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import docking, remarques as R, remarques_compo as C, remarques_ui, remarques_vue as V
def cadre():
    r = G("VIEW_3D", "WINDOW")
    with vue(): return r, V.Cadre(bpy.context, r, A("VIEW_3D").spaces.active.region_3d)
def ou(u, v): r, k = cadre(); x, y = k.vue(u, v); return r.x + x, r.y + y
def op(f):
    def g():
        with vue(): f()
    return g
def outil(): bpy.ops.nemo_kit.remarque("INVOKE_DEFAULT")
def ecrit(t):
    def f():
        for c in t: W().event_simulate(type="A" if not c.isalpha() else c.upper(), value="PRESS", unicode=c, x=900, y=550); W().event_simulate(type="A" if not c.isalpha() else c.upper(), value="RELEASE", x=900, y=550)
    return f
def entree(): simule(W(), type="RET", value="PRESS", x=900, y=550); simule(W(), type="RET", value="RELEASE", x=900, y=550)
def debut(): bpy.ops.nemo_kit.add_layer(kind="RECT"); remarques_ui.prefs().partage_nom = "Ana"; bpy.ops.nemo_kit.remarques_ouvre()
def trait():
    ev(*ou(.2, .3)); ev(*ou(.2, .3), "LEFTMOUSE", "PRESS")
    for i in range(1, 12): ev(*ou(.2 + i * .03, .3 + .1 * math.sin(i * .6)))
    ev(*ou(.53, .33), "LEFTMOUSE", "RELEASE")
L = lambda: [r for _n, r in V.numeros(S())]
def etat(): return [(r["image"], r["texte"], r["place"], len(r["traits"]), r["fait"]) for r in L()]
def va(f): return lambda: S().frame_set(f)
def marque():
    r = G("DOPESHEET_EDITOR", "WINDOW"); b = T.marker_band(r); return r.x + T.x_of(r, L()[0]["image"] + .5), r.y + b[0] + T.px(6)
at = [rien] * 3
def seul(o):
    for x in S().objects: x.select_set(x is o)
    bpy.context.view_layer.objects.active = o
PLACE = []
def pose():
    """Un calque sous la pastille du premier commentaire, la pastille sur son bord ou en plein milieu"""
    o = next(o for o in S().objects if o.get("ak_calque") and o.type != "CAMERA"); PLACE[:] = [o]; S().frame_set(10)
def pastille(du, dv):
    r = L()[0]; C.pose(S(), R.change(r, place=[.5 + du, .5 + dv])); V.choisi[0] = None; C.redessine()
def outil_de(k): bpy.ops.wm.tool_set_by_id(name=k) if "." in k else bpy.ops.nemo_kit.tool(tool=k)
def sur_calque():
    Q = [op(pose), rien]
    for k in ("builtin.select", "builtin.move", "builtin.scale", "builtin.rotate"):
        for d in ((0, 0), (.06, .04)):
            Q += [op(lambda k=k: (seul(PLACE[0]), outil_de(k))), lambda d=d: pastille(*d), *at, lambda d=d: ev(*ou(.5 + d[0], .5 + d[1])), rien, lambda d=d: clic(*ou(.5 + d[0], .5 + d[1])), *at,
                  lambda k=k, d=d: ok(f"la pastille s'ouvre au-dessus du calque choisi, {k} {d}", V.choisi[0] == L()[0]["id"] and PLACE[0].select_get(), V.choisi)]
    Q += [op(lambda: (outil_de("builtin.select"), seul(None))), lambda: pastille(.06, .04), *at, lambda: clic(*ou(.56, .54)), *at,
          lambda: ok("le clic s'arrête à la pastille : le calque dessous n'est pas choisi", V.choisi[0] == L()[0]["id"] and not PLACE[0].select_get(), [o.name for o in S().objects if o.select_get()]),
          lambda: clic(*ou(.45, .45)), *at, lambda: ok("à côté, un clic choisit bien le calque", PLACE[0].select_get()), lambda: pastille(.2, -.25), rien]
    return Q
def fait(do): return op(lambda: bpy.ops.nemo_kit.remarque_fait("INVOKE_DEFAULT", but=L()[0]["id"], do=do))
def bouge(): PLACE[0].location.x = 1.5; bpy.ops.ed.undo_push(message="bouge")
def choisit(k): V.choisi[0] = L()[k]["id"]; C.redessine()
def montres(f): S().frame_set(f); return [r["image"] for _n, r in V.ici(S())]
X = lambda: round(next(o for o in S().objects if o.get("ak_calque") and o.type != "CAMERA").location.x, 3)
def la_note():
    def coche(): C.pose(S(), R.change(L()[1], fait=True))
    return [lambda: choisit(1), lambda: ok("choisie, une note ne se montre qu'à son image", montres(24) == [24] and montres(30) == [] and montres(10) == [10], (montres(24), montres(30))),
            coche, lambda: ok("cochée aussi, même choisie", montres(24) == [24] and montres(30) == []), lambda: V.choisi.__setitem__(0, None), lambda: ok("et plus du tout quand on n'y est plus", montres(24) == []), lambda: C.pose(S(), R.change(L()[1], fait=False))]
def annuler():
    return [op(pose), op(bouge), fait("FAIT"), *at, op(lambda: bpy.ops.ed.undo()), *at, lambda: ok("Annuler après une coche ne défait pas le geste d'avant sur un calque", X() == 1.5 and L()[0]["fait"], (X(), etat())),
            op(lambda: bpy.ops.ed.undo()), *at, lambda: ok("un second Annuler le défait, la coche reste", X() != 1.5 and L()[0]["fait"], (X(), etat())), fait("FAIT"), *at]
oui = op(lambda: bpy.ops.nemo_kit.remarque_fait("EXEC_DEFAULT", but=L()[0]["id"], do="EFFACE"))      # ce que fait le bouton Effacer
def corbeille():
    return [lambda: ev(900, 550), rien, fait("EFFACE"), *at, lambda: ok("la corbeille demande avant d'effacer", len(L()) == 2, etat()), shot("remarque_corbeille"), esc, *at, lambda: ok("Échap garde le commentaire", len(L()) == 2, etat()),
            lambda: ev(900, 550), rien, fait("EFFACE"), *at, entree, *at, lambda: ok("Entrée le garde aussi : c'est définitif, le oui se clique", len(L()) == 2, etat()), oui, *at, lambda: ok("un oui l'efface", len(L()) == 1, etat())]
Q = [esc, rien, op(debut), *at, *at, lambda: ok("le panneau s'ouvre", docking.en_vue("AK_PT_commentaires")), va(10), op(outil), *at, lambda: clic(*ou(.7, .25)), *at, shot("remarque_ecrire"), ecrit("trop vite"), rien, entree, rien, entree, *at,
     lambda: ok("un clic pose la remarque à sa place", len(L()) == 1 and L()[0]["image"] == 10 and L()[0]["place"] and abs(L()[0]["place"][0] - .7) < .01 and abs(L()[0]["place"][1] - .25) < .01, etat()),
     lambda: ok("avec son texte", L() and L()[0]["texte"].replace("a", " ") == "trop vite".replace("a", " "), etat()), shot("remarque_posee"),
     va(24), op(outil), *at, trait, rien, shot("remarque_dessin"), entree, *at, ecrit("ici"), rien, entree, rien, entree, *at,
     lambda: ok("une note dessinée", len(L()) == 2 and len(L()[1]["traits"]) == 1 and len(L()[1]["traits"][0]["points"]) > 16, etat()), shot("remarque_note"),
     lambda: clic(*marque()), *at, lambda: ok("un clic sur la marque de la timeline va à son image", S().frame_current == 10 and V.choisi[0] == L()[0]["id"], (S().frame_current, V.choisi)), shot("remarque_timeline"),
     lambda: V.choisi.__setitem__(0, None), rien, lambda: clic(*ou(.7, .25)), *at, lambda: ok("un clic sur la pastille l'ouvre", V.choisi[0] == L()[0]["id"], V.choisi),
     *sur_calque(),
     op(outil), *at, trait, rien, esc, *at, lambda: ok("Échap ne laisse rien", len(L()) == 2 and not V.essai["traits"], etat()),
     lambda: ok("rien dans la scène : la note n'est jamais dans le rendu", not [o for o in S().objects if o.type in {"GREASEPENCIL"}]), *la_note(), *annuler(), *corbeille()]
deroule(Q)
