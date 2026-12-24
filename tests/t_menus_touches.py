"""Les menus montrent leurs raccourcis, comme dans After, et lancent toujours leurs commandes ; Alt+1 à 4 : les couches ; Cmd+Alt+Maj+S : enregistrer une copie numérotée"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
at, CMD, R = [rien] * 3, {"oskey": True} if sys.platform == "darwin" else {"ctrl": True}, {}
def debut():
    for n, x in (("A", 500), ("B", 1100)):
        with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT")
        o = bpy.context.object; o.name = n; o.ak_x, o.ak_y, o.scale = x, 400, (.5, .7, 1)
    with vue(): T.pick(bpy.context, [O("A")])
    S().frame_set(20)
def fenetre(): return [i for i in bpy.context.window_manager.keyconfigs.addon.keymaps["Window"].keymap_items if i.idname.startswith("nemo_kit")]
def muettes(): return [i for i in fenetre() if i.value == "NOTHING"]
def vives(): return [(i.idname, i.type) for i in fenetre() if i.value != "NOTHING" and i.idname not in {"nemo_kit.space_hand", "nemo_kit.list_leave", "nemo_kit.project_leave", "nemo_kit.vitrine_leave", "nemo_kit.apercu_guet"}]      # celles qui répondent pour de bon : la main, le survol, le guet de la lecture
def ouvre(nom):
    def f():
        with vue(): bpy.ops.wm.call_menu(name=nom)
    return f
def haut():
    """Le menu Calque de la barre du haut, à la souris : place relevée sur une capture de 1800 x 1100"""
    k = W().width / 1800; x, y = 195 * k, W().height - 13 * k; return [lambda: ev(x - 9, y), rien, lambda: ev(x, y), rien, rien, rien, rien, lambda: ev(x, y, "LEFTMOUSE", "PRESS"), rien, lambda: ev(x, y, "LEFTMOUSE", "RELEASE")]
couche = lambda n, v: lambda: ok(n, S().ak_channel == v, S().ak_channel)
def sauve():
    R["p"] = OUT + "/projet.blend"
    for f in os.listdir(OUT):
        if f.startswith("projet") and f.endswith(".blend"): os.remove(OUT + "/" + f)
    with vue(): bpy.ops.wm.save_as_mainfile(filepath=R["p"])
def par_menu(op, args, tl, type):
    """Un clic de menu : la commande part d'un clic, sans touche. Vue libre : la touche, elle, ne doit rien faire"""
    from types import SimpleNamespace as N
    from bl_ext.user_default.nemo_kit.commands import AK_OT_key as K
    with vue(): return K.invoke(N(op=op, args=args, tl=tl, execute=lambda c: "PARTI", report=print), bpy.context, N(type=type))
long = [rien] * 16                                      # un menu met plus d'une seconde à se dessiner : une capture prise avant ne montre rien
Q = [esc, debut, *at, *at, ouvre("AK_MT_layer"), *long, shot("calque"), esc, *at, ouvre("AK_MT_anim"), *long, shot("animation"), esc, *at, ouvre("AK_MT_transform"), *long, shot("geometrie"), esc, *at, *long, geste(haut), *long, shot("haut"), esc, esc, *at,
     lambda: ok("depuis la compo, menu et touche passent", par_menu("nemo_kit.erase", "{}", True, "LEFTMOUSE") == "PARTI" == par_menu("nemo_kit.erase", "{}", True, "DEL")),
     lambda: A("VIEW_3D").spaces.active.region_3d.__setattr__("view_perspective", "PERSP"), rien, lambda: ok("vue libre : la touche est rendue à Blender, le menu marche", par_menu("nemo_kit.erase", "{}", True, "DEL") == {"PASS_THROUGH"} and par_menu("nemo_kit.erase", "{}", True, "LEFTMOUSE") == "PARTI"), lambda: A("VIEW_3D").spaces.active.region_3d.__setattr__("view_perspective", "CAMERA"), rien,
     lambda: ok("les touches des menus ne se déclenchent pas : aucune n'attend un appui", len(muettes()) > 80 and not vives(), vives()),
     lambda: touche("ONE", alt=True), *at, couche("Alt+1 : la couche rouge", "R"), shot("rouge"), lambda: touche("ONE", alt=True), *at, couche("encore : toutes", "RGB"), lambda: touche("FOUR", "DOPESHEET_EDITOR", alt=True), *at, couche("Alt+4 depuis la timeline : l'alpha", "A"), lambda: touche("TWO", alt=True), *at, couche("Alt+2 : le vert", "G"), lambda: touche("TWO", alt=True), *at,
     sauve, *at, lambda: touche("S", alt=True, shift=True, **CMD), *at, *at, *at, lambda: ok("Cmd+Alt+Maj+S : une copie numérotée", len([f for f in os.listdir(OUT) if f.startswith("projet") and f.endswith(".blend")]) == 2, [f for f in os.listdir(OUT) if f.endswith(".blend")])]
deroule(Q, .12)
