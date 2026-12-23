"""Dans la vraie interface : calque son et sa forme d'onde, copier-coller, courbes, remplacement."""
GARDE = "Compo 1|clip"
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import folders, footage, sound, press, curves, fx, precomp
Q = []; pas = lambda *F: Q.extend(F); M = os.environ["S"] + "/snd/"
def choisir(*n):
    for o in S().objects: o.select_set(o.name in n)
    bpy.context.view_layer.objects.active = O(n[0]) if n else None
def choisis(): return {o.name for o in S().objects if o.select_get()}
def lignes():
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): return [(s[0].name, s[1]) for s in T.rows(bpy.context, r)[1]]
def cree():
    with vue():
        for k, c in (("SOLID", (.2, .3, .6)), ("ELLIPSE", (.9, .5, .2))): bpy.ops.nemo_kit.add_layer(kind=k, color=c)
        S().frame_set(20); bpy.ops.nemo_kit.import_footage("INVOKE_DEFAULT", filepath=M + "bip.wav"); bpy.ops.nemo_kit.import_footage("INVOKE_DEFAULT", filepath=M + "musique.wav"); bpy.ops.nemo_kit.import_footage("INVOKE_DEFAULT", filepath=M + "clip.mp4")
X = lambda f: G("DOPESHEET_EDITOR", "WINDOW").x + T.x_of(G("DOPESHEET_EDITOR", "WINDOW"), f)
B = lambda n="bip": S().sequence_editor.strips_all[O(n)["ak_sid"]]
pas(esc, esc, cree, rien, rien, rien, rien, rien, lambda: ok("son et video en calques", "bip" in bpy.data.objects and "clip" in bpy.data.objects and len(S().sequence_editor.strips_all) == 3, [o.name for o in S().objects]), lambda: choisir("bip"), rien, shot("son"),
    lambda: touche("L", "DOPESHEET_EDITOR"), rien, rien, lambda: ok("L montre le niveau", lignes() == [("bip", sound.PATH)], lignes()), lambda: col("bip", tl_places.WATCH, sound.PATH), rien, rien, lambda: ok("chronometre du niveau", len(T.curves_for(O("bip"), sound.PATH, None)) == 1), shot("niveau"),
    geste(lambda: tire(X(50), ligne("bip")[1], X(60) - X(50))), rien, rien, rien, rien, rien, lambda: ok("glisser la barre deplace le son", T.span_of(O("bip"), S())[0] == 30 and round(B().content_start) == 30, (T.span_of(O("bip"), S()), B().content_start)),
    lambda: touche("Z", oskey=True), rien, rien, rien, rien, rien, lambda: ok("Cmd+Z le ramene", T.span_of(O("bip"), S())[0] == 20 and round(B().content_start) == 20, (T.span_of(O("bip"), S()), B().content_start)),
    lambda: col("bip", skin.EYE), rien, rien, rien, rien, rien, lambda: ok("oeil : muet", B().mute), lambda: col("bip", skin.EYE), rien, rien, rien, rien, rien, lambda: ok("rallume", not B().mute))
def n(x): return len([o for o in S().objects if o.name.startswith(x)])
pas(lambda: choisir("Ellipse"), rien, lambda: touche("C", oskey=True), rien, rien, lambda: choisir("Solide"), rien, lambda: touche("V", oskey=True), rien, rien, rien, lambda: ok("Cmd+C, Cmd+V sur la compo", n("Ellipse") == 2, [o.name for o in S().objects]),
    lambda: ok("colle au-dessus du calque choisi", [o.name for o in T.ordered_layers(bpy.context)][-3].startswith("Ellipse"), [o.name for o in T.ordered_layers(bpy.context)]),
    lambda: touche("X", "DOPESHEET_EDITOR", oskey=True), rien, rien, rien, lambda: ok("Cmd+X dans la timeline", n("Ellipse") == 1), lambda: touche("V", "DOPESHEET_EDITOR", oskey=True, alt=True), rien, rien, rien, lambda: ok("Cmd+Alt+V", n("Ellipse") == 2))
def nouvelle():
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
pas(lambda: choisir("bip"), lambda: touche("C", oskey=True), rien, rien, nouvelle, rien, rien, rien, rien, lambda: touche("V", oskey=True), rien, rien, rien, rien, rien, rien, lambda: ok("coller le son dans une autre compo", [o.name for o in S().objects if o.get("ak_son")] != [] and len(S().sequence_editor.strips_all) == 1, (S().name, [o.name for o in S().objects])), shot("autre"),
    lambda: bpy.ops.nemo_kit.open_comp(name="Compo 1"), rien, rien, rien)
def courbe():
    with vue(): bpy.ops.nemo_kit.fx_add(kind="curves")
pas(lambda: choisir("Solide"), rien, courbe, rien, rien, lambda: curves.shape(O("Solide"), 1, [(0, 0), (.35, .7), (1, 1)]), rien, rien, shot("courbes"), lambda: ok("courbes posees", fx.stack(O("Solide"))[0][1] == "curves"))
def dupe():
    with vue(): choisir("Solide"); bpy.ops.nemo_kit.duplicate()
pas(dupe, rien, rien, lambda: ok("copie : ses propres courbes", O("Solide")["ak_crb1"] != bpy.context.object["ak_crb1"]))
def change():
    with vue(): choisir("clip"); bpy.ops.nemo_kit.replace("EXEC_DEFAULT", filepath=M + "rouge.png")
pas(change, rien, rien, rien, rien, rien, lambda: ok("clip remplace, son retire", "rouge" in bpy.data.objects and len(S().sequence_editor.strips_all) == 2, [o.name for o in S().objects]), shot("remplace"))
deroule(Q)
