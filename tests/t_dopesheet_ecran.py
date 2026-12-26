"""La timeline du kit hors de l'espace Motion, avec la Dope Sheet de Blender à côté : le choix se fait zone par zone, et le projet le garde"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import commands, largeurs, reperes, tl_rows, zones
att = [rien] * 6; Q = []; pas = lambda *F: Q.extend(F); D = lambda: sorted((a for a in W().screen.areas if a.type == "DOPESHEET_EDITOR"), key=lambda a: a.x)
def espace(n):
    def f():
        with vue(): bpy.ops.nemo_kit.open_space(name=reperes.space3d().name if n == "Layout" else n)      # un Blender chinois traduit ce nom
    return f
def decor():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT")
    o = bpy.context.object; o.keyframe_insert("location", frame=1); o.location.x = 2; o.keyframe_insert("location", frame=30); R["c"] = S().name
def deux():
    """Dans l'espace « Layout » de Blender : la bande du bas devient deux Dope Sheet"""
    W().scene = bpy.data.scenes[R["c"]]; a = min(W().screen.areas, key=lambda a: (a.y, -a.width)); a.ui_type = "DOPESHEET"
    with bpy.context.temp_override(window=W(), area=a, region=next(r for r in a.regions if r.type == "WINDOW")): bpy.ops.screen.area_split(direction="VERTICAL", factor=.5)
def haute():
    a = D()[0]; v = A("VIEW_3D")
    largeurs.pousse(W(), v.x + v.width // 2, (a.y + a.height + v.y) / 2, 260)
def ouverte(a):
    with bpy.context.temp_override(window=W(), area=a, region=next(r for r in a.regions if r.type == "WINDOW")): return tl_rows.is_open(bpy.context)
def bascule(i):
    def f():
        a = D()[i]
        with bpy.context.temp_override(window=W(), area=a, region=next(r for r in a.regions if r.type == "WINDOW")): bpy.ops.nemo_kit.dopesheet()
    return f
def etat(): return [(ouverte(a), a.spaces.active.dopesheet.show_summary, a.spaces.active.dopesheet.show_only_errors) for a in D()]
KIT, BL = (True, False, True), (False, True, False)
def choisies(): return [k.select_control_point for fc in T.curves_for(O("Rectangle"), "location") for k in fc.keyframe_points]
def touche_la(i, k): a = D()[i]; r = next(r for r in a.regions if r.type == "WINDOW"); clic(r.x + r.width // 2, r.y + r.height // 3, k)
def garde(): p = OUT + "/deux.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, check_existing=False); bpy.ops.wm.open_mainfile(filepath=p, load_ui=True)
pas(esc, esc, decor, rien, espace("Layout"), *att, deux, *att, haute, *att, *att, lambda: ok("hors de l'espace Motion, la timeline du kit s'affiche dans une Dope Sheet", W().workspace == reperes.space3d() and etat() == [KIT, KIT], (W().workspace.name, etat())),
    bascule(1), *att, lambda: ok("une zone passe à la Dope Sheet de Blender, l'autre garde la timeline", etat() == [KIT, BL], etat()), shot("deux"), lambda: ok("les commandes du kit visent la sienne", commands.timeline_area(bpy.context)["area"] == D()[0] and zones.zones(W().screen)["TIME"] == D()[0]))
def tout(v): [setattr(k, "select_control_point", v) for fc in T.curves_for(O("Rectangle"), "location") for k in fc.keyframe_points]
pas(lambda: tout(False), lambda: touche_la(1, "A"), *att, lambda: ok("là, les touches sont celles de Blender : A choisit toutes les clés", all(choisies()), choisies()),
    *[rien] * 25, lambda: ok("la veille n'y change rien", etat() == [KIT, BL], etat()), garde, *att, *att, *[rien] * 10, lambda: ok("enregistré, rouvert : chaque zone a gardé la sienne", etat() == [KIT, BL], etat()), shot("rouvert"),
    bascule(1), *att, lambda: ok("et la timeline du kit revient d'un clic", etat() == [KIT, KIT], etat()), lambda: setattr(W(), "scene", next(s for s in bpy.data.scenes if not reperes.in_comp(s))), *[rien] * 25, lambda: ok("scène 3D : Dope Sheet de Blender partout", etat() == [BL, BL], etat()),
    espace("Motion"), *att, *att, lambda: ok("l'espace Motion n'a pas bougé", etat() == [KIT], etat()), lambda: ok("dessin sans erreur", not skin._error, skin._error))
deroule(Q)
