"""Calques animés seulement : la liste de la timeline ne garde que ce qui a des clés ou une expression, dossiers et recherche compris ; un clic sur le losange de la barre ramène tout"""
import os, sys, json; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import expr_notes, folders
Q = []; pas = lambda *F: Q.extend(F); att = (rien,) * 4; D = {}; C = bpy.context; N = bpy.ops.nemo_kit; K = lambda: bpy.data.collections[D["c"]]
def chan(): return G("DOPESHEET_EDITOR", "CHANNELS")
def liste():
    with C.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=chan(), space_data=A("DOPESHEET_EDITOR").spaces.active): return {o.name for _i, o, *_ in T.rows(C, chan())[0]}
def arbre():
    with C.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=chan(), space_data=A("DOPESHEET_EDITOR").spaces.active): return {x.name for _k, x, _d, vu in T.tree_rows(C) if vu}
def cree():
    with vue():
        for x in [x for x in S().objects if x.type != "CAMERA"]: bpy.data.objects.remove(x)
        for n in ("Fixe", "Bouge", "Calcule", "Dedans", "Cache"): N.add_layer("EXEC_DEFAULT", kind="RECT"); C.object.name = n; C.object.scale = (.2, .2, 1)
        c = folders.new(C, [O("Dedans"), O("Cache")], "Lot"); c.ak_ouvert = True; D["c"] = c.name
        for n in ("Bouge", "Dedans"): O(n).keyframe_insert("location", frame=1)
        O("Calcule")[expr_notes.KEY] = json.dumps({"location": {"src": "value", "on": True}}); T.pick(C, [])
pas(cree, *att, lambda: ok("au départ, tout est là", {"Fixe", "Bouge", "Calcule", "Dedans", "Cache"} <= liste(), liste()))
pas(lambda: ok("la commande allume le filtre", N.only_animated() == {"FINISHED"} and S().ak_anim_only), *att, shot("fa_1"), lambda: ok("seuls restent les calques animés, et le dossier qui en contient un", arbre() == {"Bouge", "Calcule", "Dedans", D["c"]} and liste() == {"Bouge", "Calcule", "Dedans"}, (arbre(), liste())))
pas(lambda: setattr(K(), "ak_ouvert", False), *att, lambda: ok("dossier replié : il reste", D["c"] in arbre() and "Dedans" not in arbre(), arbre()), lambda: setattr(K(), "ak_ouvert", True))
def cherche(t): A("DOPESHEET_EDITOR").spaces.active.dopesheet.filter_text = t
pas(lambda: cherche("lot"), *att, lambda: ok("avec un mot cherché : les deux à la fois", arbre() == {D["c"], "Dedans"}, arbre()), lambda: cherche(""))
pas(lambda: O("Dedans").animation_data_clear(), *att, lambda: ok("sa dernière clé partie, le calque s'en va, et son dossier avec", arbre() == {"Bouge", "Calcule"}, arbre()))
pas(lambda: O("Fixe").keyframe_insert("scale", frame=1), *att, lambda: ok("une première clé : il revient", "Fixe" in arbre(), arbre()))
def losange(): r = G("DOPESHEET_EDITOR", "HEADER"); return presse(r.x + r.width - 143 * C.preferences.system.ui_scale, r.y + r.height / 2)
pas(geste(losange), *att, lambda: ok("un clic sur le losange de la barre ramène tout", not S().ak_anim_only and {"Fixe", "Cache"} <= liste(), (S().ak_anim_only, liste())), shot("fa_2"))
deroule(Q, .15)
