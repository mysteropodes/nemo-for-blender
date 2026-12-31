"""Avec fenêtre : les autres dans le bac à sable. Leur souris, leur couleur et la flèche qu'ils tirent se dessinent ; ce qu'on tient soi-même se dit ; dans un montage ouvert aussi. L'autre est simulé, sans réseau"""
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
from ecran import *
import porte
from bl_ext.user_default.nemo_kit import edit_clips as ec, edit_dessin, edit_mode as M, edit_range as er, partage_bac_sur as SUR, partage_session as PS, partage_vue_bac as V
from bl_ext.user_default.nemo_kit.edit_plan import trouve
FAUTES, X, C = [], {}, bpy.context
def garde(f):
    def g(*a):
        try: f(*a); X["dessins"] = X.get("dessins", 0) + 1
        except Exception as e: FAUTES.append(repr(e)); raise
    return g
def debut():
    bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=10, color=(0, 0, 0), mode="2D"); s = S(); s.name = "Un"; s[ec.MONTAGE] = 1; ec.nouveau(s, "Deux"); bpy.ops.nemo_kit.edit()
    X["s"] = PS.partage("Ana", box=False); edit_dessin.PAR_DESSUS[:] = [garde(f) for f in edit_dessin.PAR_DESSUS]
def cadre(i): return M.vue.ecran(er.mesure().rect(trouve(er.mesure().d, i)))
def pt(x, y): r = G("NODE_EDITOR", "WINDOW"); u = M.u(); return r.x + x * u, r.y + r.height - y * u
def autre(**b):
    def f():
        s = X["s"]; s.gens[7] = {"nom": "Ben", "teinte": "E5484D", "role": "modifier"}; s.ici[7] = {"c": "0", "f": 1, "p": None, "s": [], "b": {"s": [], "g": [], **{k: v() if callable(v) else v for k, v in b.items()}}}; M.redessine()
    return f
def pres(a, b): return a is not None and abs(a[0] - b[0]) < 1.5 and abs(a[1] - b[1]) < 1.5
un = lambda: er.lis()["edits"][0]["id"]
def note(): from bl_ext.user_default.nemo_kit import edit_faire as F; F.note(0, 420, "à tirer"); M.tout_voir(); X["n"] = er.lis()["notes"][0]["id"]
def prend(k):
    def f():
        x, y, w, h = cadre(X["n"]) if k == 0 else X["ou"]; X["ou"] = x, y, w, h; a = pt(x + w / 2, y + h / 2)
        if k == 0: ev(a[0] - 5, a[1]); ev(*a); ev(*a, "LEFTMOUSE", "PRESS")
        else: ev(a[0] + 12 * k, a[1])
    return f
def v_tient(): v = V.ici(); ok("ce que je tiens et ma souris se disent", v is not None and v["g"] and v["g"][0][0] == X["n"] and "p" in v, v)
def lache(): x, y, w, h = X["ou"]; a = pt(x + w / 2, y + h / 2); ev(a[0] + 60, a[1], "LEFTMOUSE", "RELEASE")
def v_mots(): v = SUR.main(V.ici()); ok("les autres acceptent ce que je dis de moi", v is not None and "p" in v, v)
def ouvre(): M.ouvre(un()) if hasattr(M, "ouvre") else M.montre(C, un())
lance([debut, quand(lambda: er.groupe() is not None and M.on(), 3), note, quand(lambda: M.vue.vise is None, 3), autre(p=[100.0, 50.0], s=lambda: [un()]), quand(lambda: pres(V._places.get(7), ((100 - M.vue.x) * M.vue.k, (50 - M.vue.y) * M.vue.k)), 1, 60),
       lambda: ok("la souris de l'autre est dessinée à sa place", pres(V._places.get(7), ((100 - M.vue.x) * M.vue.k, (50 - M.vue.y) * M.vue.k)), (V._places, M.vue.x, M.vue.y, M.vue.k)),
       autre(p=[300.0, 200.0], l=un), quand(lambda: pres(V._places.get(7), ((300 - M.vue.x) * M.vue.k, (200 - M.vue.y) * M.vue.k)), 1, 60), rien, lambda: ok("sa flèche se dessine, sans erreur", not FAUTES and X.get("dessins", 0) > 3, (FAUTES[:2], X.get("dessins"))),
       autre(m=lambda: [un(), 1.0, 0, .5]), rien, rien, rien, lambda: ok("travaillant dans un montage, il se voit dessus", 7 in V._places and cadre(un())[0] - 2 < V._places[7][0] < sum(cadre(un())[::2]) + 2, (V._places, cadre(un()))),
       prend(0), prend(1), prend(2), prend(3), rien, v_tient, lache, rien, v_mots, shot("partage_bac"), rien, lambda: ok("aucun dessin n'a échoué", not FAUTES, FAUTES[:3]), PS.arrete])
