"""Clés automatiques d'After : un glissé pose une clé si la propriété est animée, sinon non."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
src = open(os.environ["R"] + "/tests/t_traj_ecran.py").read().split("trois = (rien,) * 3")[0]; exec(src)
from bl_ext.user_default.nemo_kit import reperes
trois = (rien,) * 4
from bl_ext.user_default.nemo_kit import autokey
etat = lambda: (S().tool_settings.use_keyframe_insert_auto, bpy.context.preferences.edit.use_keyframe_insert_available, bpy.context.preferences.edit.use_auto_keyframe_insert_needed, S().ak_key_all, reperes.in_comp(S()))
K = lambda: sorted((fc.data_path, fc.array_index, len(fc.keyframe_points)) for fc in T.curves_of(o_())) if o_().animation_data and o_().animation_data.action else []
def seul():
    o = o_(); o.animation_data_clear(); o.location = (0, 0, 0); S().frame_set(25)
pas(esc, esc, cree, *trois, lambda: ok("reglages en place", etat() == (True, True, True, False, True), etat()), lambda: S().frame_set(25), rien, lambda: R.update(p=pos(25)),
    geste(lambda: (lambda p: tire(*ecr(*p), 60, 40))(pos(25))), *trois, lambda: ok("tirer : une cle de position", K() == [("location", i, 4) for i in range(3)], (K(), etat(), o_().location[:], [q.bl_idname for q in bpy.context.window_manager.operators])),
    lambda: touche("Z", oskey=True), *trois, lambda: ok("annuler", K() == [("location", i, 3) for i in range(3)], K()),
    seul, *trois, geste(lambda: tire(*ecr(960, 540), 60, 40)), *trois, lambda: ok("sans chronometre : pas de cle, mais il bouge", K() == [] and abs(o_().location.x) > .3, (K(), o_().location[:])),
    lambda: setattr(S(), "ak_key_all", True), *trois, geste(lambda: tire(*ecr(o_().ak_x, o_().ak_y), 60, 40)), *trois, lambda: ok("tout animer : cle partout", ("location", 0, 1) in K(), (K(), etat())),
    lambda: setattr(S(), "ak_key_all", False), seul, *trois, lambda: skin and __import__("bl_ext.user_default.nemo_kit.mouse", fromlist=["x"]).stopwatch(bpy.context, o_(), "scale"), rien, lambda: ok("chronometre : la premiere cle se pose", K() == [("scale", i, 1) for i in range(3)], K()),
    lambda: setattr(o_(), "ak_sx", 70), lambda: S().frame_set(40), lambda: setattr(o_(), "ak_sx", 90), rien, lambda: ok("champ : cle sur la propriete animee seulement", ("scale", 0, 2) in K() and not any(q[0] == "location" for q in K()), K()), lambda: setattr(o_(), "ak_x", 300), rien, lambda: ok("champ sans chronometre : pas de cle", not any(q[0] == "location" for q in K()), K()),
    *trois, lambda: R.update(moi=autokey._mine()), lambda: setattr(W(), "scene", next(s for s in bpy.data.scenes if not reperes.in_comp(s))) if any(not reperes.in_comp(s) for s in bpy.data.scenes) else None, *([rien] * 12), quand(lambda: autokey._mine() is None, 3), lambda: ok("ailleurs : ses reglages reviennent", R["moi"] is not None and {k: getattr(bpy.context.preferences.edit, k) for k in autokey.PREFS} == R["moi"] and autokey._mine() is None, (etat(), R["moi"])))
def compo(oui): W().scene = next(s for s in bpy.data.scenes if reperes.in_comp(s) == oui)
siens = lambda: {k: getattr(bpy.context.preferences.edit, k) for k in autokey.PREFS}
pas(lambda: setattr(bpy.context.preferences.edit, "use_auto_keying_warning", True), lambda: R.update(moi=siens()), lambda: compo(True), *([rien] * 12), quand(lambda: autokey._mine() is not None, 3), lambda: os.remove(autokey._file()), lambda: compo(False), *([rien] * 12), quand(lambda: siens() == R["moi"], 3),
    lambda: ok("un autre Blender a effacé le fichier : ils reviennent quand même", siens() == R["moi"], (siens(), R["moi"])))
deroule(Q)
