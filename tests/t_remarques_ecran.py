"""Avec fenêtre : poser un commentaire d'un clic, dessiner une note sur l'image, l'ouvrir depuis sa pastille et depuis la timeline"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import docking, remarques_compo as C, remarques_ui, remarques_vue as V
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
Q = [esc, rien, op(debut), *at, *at, lambda: ok("le panneau s'ouvre", docking.en_vue("AK_PT_commentaires")), va(10), op(outil), *at, lambda: clic(*ou(.7, .25)), *at, shot("remarque_ecrire"), ecrit("trop vite"), rien, entree, rien, entree, *at,
     lambda: ok("un clic pose la remarque à sa place", len(L()) == 1 and L()[0]["image"] == 10 and L()[0]["place"] and abs(L()[0]["place"][0] - .7) < .01 and abs(L()[0]["place"][1] - .25) < .01, etat()),
     lambda: ok("avec son texte", L() and L()[0]["texte"].replace("a", " ") == "trop vite".replace("a", " "), etat()), shot("remarque_posee"),
     va(24), op(outil), *at, trait, rien, shot("remarque_dessin"), entree, *at, ecrit("ici"), rien, entree, rien, entree, *at,
     lambda: ok("une note dessinée", len(L()) == 2 and len(L()[1]["traits"]) == 1 and len(L()[1]["traits"][0]["points"]) > 16, etat()), shot("remarque_note"),
     lambda: clic(*marque()), *at, lambda: ok("un clic sur la marque de la timeline va à son image", S().frame_current == 10 and V.choisi[0] == L()[0]["id"], (S().frame_current, V.choisi)), shot("remarque_timeline"),
     lambda: V.choisi.__setitem__(0, None), rien, lambda: clic(*ou(.7, .25)), *at, lambda: ok("un clic sur la pastille l'ouvre", V.choisi[0] == L()[0]["id"], V.choisi),
     op(outil), *at, trait, rien, esc, *at, lambda: ok("Échap ne laisse rien", len(L()) == 2 and not V.essai["traits"], etat()),
     lambda: ok("rien dans la scène : la note n'est jamais dans le rendu", not [o for o in S().objects if o.type in {"GREASEPENCIL"}])]
deroule(Q)
