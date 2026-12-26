"""Les touches de Blender qui n'ont pas de sens dans une compo ne font plus rien : on les frappe toutes, et rien ne change. Hors d'une compo, elles marchent"""
GARDE = "Animation"                                    # ici, le nom d'une table de touches de Blender
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import touches_muettes as M, viewer
D, at, CMD, DO = {}, [rien] * 2, {"oskey": True} if sys.platform == "darwin" else {"ctrl": True}, "DOPESHEET_EDITOR"
def debut():
    S().tool_settings.use_keyframe_insert_auto = False
    for n, x in (("A", 500), ("B", 1100)):
        with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT")
        o = bpy.context.object; o.name = n; o.ak_x, o.ak_y, o.scale = x, 400, (.5, .7, 1); o.keyframe_insert("location", frame=10); o.keyframe_insert("location", frame=50)
    with vue(): T.pick(bpy.context, [O("A"), O("B")])
    S().frame_set(30)
def etat():
    v = A("VIEW_3D").spaces.active
    return {"calques": sorted(o.name for o in S().objects), "choisis": sorted(o.name for o in bpy.context.view_layer.objects.selected), "places": [tuple(round(q, 3) for q in (*O(n).location, *O(n).scale, *O(n).rotation_euler)) for n in "AB" if n in S().objects],
            "modif": sum(len(o.modifiers) for o in S().objects), "caches": [o.hide_get() for o in S().objects], "mode": bpy.context.mode, "vue": (v.region_3d.view_perspective, round(v.region_3d.view_camera_zoom, 1), tuple(round(q, 3) for q in v.region_3d.view_camera_offset)), "seul": v.local_view is None,
            "ombrage": (v.shading.type, v.shading.show_xray, v.overlay.show_overlays, v.show_gizmo), "cam": S().camera and S().camera.name, "rendu": S().render.use_border, "zones": [a.type for a in W().screen.areas], "aimant": S().tool_settings.use_snap, "quad": len(v.region_quadviews),
            "dossiers": len(bpy.data.collections), "duree": (S().frame_start, S().frame_end, S().frame_current, S().use_preview_range), "cles": sorted((round(k.co.x, 1), k.interpolation) for n in "AB" if n in S().objects for fc in T.curves_of(O(n)) for k in fc.keyframe_points), "gestes": [m.bl_idname for m in W().modal_operators], "vues": len(bpy.context.window_manager.windows)}
def prises(ou):
    """Les touches que le kit emploie déjà là, à ne pas frapper"""
    noms = ("Object Mode", "3D View", "Object Non-modal", "Frames") if ou == "VIEW_3D" else ("View2D", "Markers", "Animation", "Frames", "Dopesheet")
    return {(i.type, i.shift == 1, i.ctrl == 1, i.alt == 1, i.oskey == 1) for n in noms for i in bpy.context.window_manager.keyconfigs.addon.keymaps[n].keymap_items if i.idname.startswith("nemo_kit") and i.idname != "nemo_kit.hush" and i.map_type == "KEYBOARD"}
def frappe(ou, L):
    pas, C = [], [M.C] + ([M.CMD] if M.CMD != M.C else [])
    for key, *mods in L:
        for c in C if M.C in mods else (M.C,):
            m = {(c if q == M.C else q): True for q in mods}
            def un(key=key, m=m):
                if (key, *(bool(m.get(q)) for q in ("shift", "ctrl", "alt", "oskey"))) in D.setdefault(ou, prises(ou)): D["n"] = "KIT"; return
                D["n"], D["e"] = "+".join([*m, key]), etat(); touche(key, ou, **m)
            def juge():
                if D["n"] == "KIT": return
                e = etat(); d = {k: (D["e"][k], e[k]) for k in e if e[k] != D["e"][k]}; D["vus"] = D.get("vus", 0) + 1
                if d: ok(f"{ou} {D['n']} ne fait rien", False, d)
            pas += [un, rien, juge]
    return pas + [lambda: ok(f"{ou} : {D.get('vus', 0)} touches frappées, rien n'a bougé", D.get("vus", 0) > 5, D.pop("vus", 0))]
fl = lambda n, w: lambda: ok(n, S().frame_current == w, S().frame_current)
lache = lambda: [ev(*D["m"], k, "RELEASE") for k in ("OSKEY", "LEFT_CTRL", "LEFT_ALT", "LEFT_SHIFT")]
def milieu(): r = G("VIEW_3D", "WINDOW"); D["m"] = r.x + r.width / 2, r.y + r.height / 2
Q = [esc, debut, milieu, rien, rien, *frappe("VIEW_3D", M.CALQUES + M.VUE + M.MODE + M.AIRES), shot("vue"), *frappe(DO, M.TEMPS + M.PLAGE + M.AIRES), shot("timeline"),
     lambda: S().frame_set(30), lambda: touche("RIGHT_ARROW", DO, **CMD), *at, fl("Cmd+flèche sur la timeline : une image, pas une seconde", 31), lambda: touche("LEFT_ARROW", DO, shift=True, **CMD), *at, fl("Cmd+Maj+flèche : dix", 21), lambda: touche("RIGHT_ARROW", "VIEW_3D", **CMD), *at, fl("souris sur la compo : pareil", 22),
     lambda: touche("HOME", DO, **CMD), *at, lambda: ok("Cmd+Début sur la timeline : les calques au centre, la durée ne change pas", S().frame_start == D["e"]["duree"][0] and round(O("A").ak_x + O("B").ak_x) in (1920, 1600, 2520), (S().frame_start, O("A").ak_x, O("B").ak_x)), lache,
     # hors d'une compo : Blender garde ses touches
     lambda: A("VIEW_3D").spaces.active.region_3d.__setattr__("view_perspective", "PERSP"), rien, lambda: setattr(O("A"), "location", (3, 3, 0)), lambda: touche("G", "VIEW_3D", alt=True), *at, lambda: ok("vue libre : Alt+G reste à Blender", tuple(O("A").location) != (3, 3, 0), tuple(O("A").location))]
deroule(Q, .06)
