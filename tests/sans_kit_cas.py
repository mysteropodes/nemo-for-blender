"""Projets d'essai de t_sans_kit_vue : un cas par famille de calques. À exécuter avec le kit, vue 3D sous la main."""
import bpy
from bl_ext.user_default.nemo_kit import fusion_modes as blending, folders, precomp, fx, layers, exprs, expr_commandes, units, source_text, index, text_range as tr, text_prets, multiparent as mp, folder_time, links
A, T, CAS = bpy.ops.nemo_kit, units.T(), {}
W, H, F, FIN = 480, 270, (3, 24, 47), 74
def S(): return bpy.context.scene
def tri(): folders.settle(S()); layers.sync_stack(S()); T.refresh_visibility(S()); bpy.context.view_layer.update()
def lay(k, name, color=(1, 1, 1), x=0, y=0, s=1):
    bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind=k, color=color); o = bpy.context.object; o.name = name; o.location.x += x; o.location.y += y; o.scale = (s, s, 1); return o
def cles(o, p, *K):
    for f, v in K: setattr(o, p, v); o.keyframe_insert(p, frame=f)
def cles_id(o, q, *K):
    for f, v in K: o[q] = v; o.keyframe_insert(f'["{q}"]', frame=f)
def effet(o, k, **v):
    i = fx.add(bpy.context, o, k)
    for q in fx.FX[k][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
    return i
def mode(o, m): o.active_material.ak_mode = m; return o
def cas(f): CAS[f.__name__] = f; return f
def bouge(o, a, b): cles(o, "location", (0, (a, o.location.y, o.location.z)), (60, (b, o.location.y, o.location.z)))
@cas
def modes():
    lay("SOLID", "fond", (.2, .4, .8)); lay("RECT", "bande", (.9, .7, .2), s=.25)
    for i, m in enumerate(("MULTIPLY", "SCREEN", "ADD", "OVERLAY", "DIFFERENCE", "HUE")): mode(lay("ELLIPSE", "e" + m, (1, .5, .1), x=-2 + .8 * i, y=.3 * (-1) ** i, s=.18), m)
@cas
def modes_bougent():
    lay("SOLID", "fond", (.2, .4, .8)); a = mode(lay("ELLIPSE", "a", (1, .5, .1), s=.4), "MULTIPLY"); bouge(a, -2, 2); b = mode(lay("RECT", "b", (.3, .9, .4), y=.4, s=.2), "OVERLAY"); print("EXPR", expr_commandes.put(b, "location", "[thisComp.width/2 + Math.sin(time*3)*120, 90]")); lay("TEXT", "Dessus", s=.4)
@cas
def dossier_mode():
    lay("SOLID", "fond", (.2, .4, .8)); a, b = lay("RECT", "a", (1, .5, .1), x=-.6, s=.25), lay("ELLIPSE", "b", (.1, .9, .3), x=.5, s=.3); c = folders.new(bpy.context, [a, b]); c.ak_mode = "DIFFERENCE"
@cas
def effets_en_haut(): lay("RECT", "a", (1, .4, 0), s=.3); q = lay("ADJUST", "e"); fx.add(bpy.context, q, "invert"); fx.add(bpy.context, q, "vignette")
@cas
def effets_au_milieu(): lay("RECT", "a", (1, .4, 0), s=.35); q = lay("ADJUST", "e"); fx.add(bpy.context, q, "invert"); fx.add(bpy.context, q, "blur"); lay("ELLIPSE", "b", (.1, .5, .9), x=.8, s=.2)
@cas
def modes_et_effets_haut(): modes(); q = lay("ADJUST", "e"); fx.add(bpy.context, q, "invert")
@cas
def tous_les_modes():
    lay("SOLID", "fond", (.2, .4, .8)); lay("RECT", "bande", (.9, .7, .2), y=.35, s=.5); lay("RECT", "gris", (.25, .25, .25), y=-.8, s=.3); L = [t[0] for t in blending.TABLE if t and t[0] not in ("NORMAL", "DISSOLVE") and not t[0].startswith(("STENCIL", "SILHOUETTE"))]
    for i, m in enumerate(L): mode(lay("ELLIPSE", "e" + m, ((1, .5, .1), (.3, .6, .4), (.1, .2, .7))[i % 3], x=-2.1 + .42 * (i % 11), y=.8 - .75 * (i // 11), s=.13), m)
@cas
def trois_d():
    A.comp_settings(preset="CUSTOM", width=W, height=H, fps=25, seconds=3, color=(.02, .03, .05), mode="3D"); lay("SOLID", "fond", (.2, .4, .8)); a = mode(lay("ELLIPSE", "a", (1, .5, .1), s=.4), "MULTIPLY"); a.location.z += .6; a.rotation_euler.y = .5; b = mode(lay("RECT", "b", (.3, .9, .4), x=.8, s=.3), "SCREEN"); b.location.z += 1.2
@cas
def hd():
    A.comp_settings(preset="CUSTOM", width=1920, height=1080, fps=25, seconds=3, color=(.02, .03, .05), mode="2D"); lay("SOLID", "fond", (.2, .4, .8))
    for i in range(12): o = lay("ELLIPSE" if i % 2 else "RECT", f"o{i}", (.9 - .06 * i, .3 + .05 * i, .5), x=-2 + .35 * i, y=.5 * (-1) ** i, s=.2); bouge(o, o.location.x, -o.location.x); i % 3 or mode(o, ("MULTIPLY", "SCREEN", "OVERLAY", "ADD")[i // 3])
@cas
def ordre_anime():
    lay("SOLID", "fond", (.2, .4, .8)); a = mode(lay("ELLIPSE", "a", (1, .5, .1), s=.4), "MULTIPLY"); lay("RECT", "b", (.3, .9, .4), x=.8, s=.3); tri(); index.key(a, 0, 1); index.key(a, 20, 2)
@cas
def expressions():
    a = lay("RECT", "a", (1, .4, 0), x=-1.4, s=.15); b = lay("RECT", "b", (.2, .8, .4), s=.15); c = lay("ELLIPSE", "c", (.3, .5, 1), x=1.4, s=.15); i = effet(c, "shadow")
    print("EXPR", expr_commandes.put(a, "location", "wiggle(2, 60)"), expr_commandes.put(b, units.ROT, "time*120"), expr_commandes.put(b, "scale", "[15 + 10*Math.sin(time*4), 15]"), expr_commandes.put(c, units.OPA, "50 + 50*Math.cos(time*5)"))
    q = next(q for q in fx.FX["shadow"][3] if q[2] == fx.F); print("EXPR effet", q[0], expr_commandes.put(c, fx.path(i, q[0]), "value + time*20"))
@cas
def liens(): a = lay("RECT", "a", (1, .4, 0), x=-1, s=.2); cles(a, "rotation_euler", (0, (0, 0, 0)), (60, (0, 0, 2))); b = lay("RECT", "b", (.2, .8, .4), x=1, s=.2); print("LIEN", links.put(b, units.ROT, 2, "valeur * -2 + sin(time) * 20", a, units.ROT, 2))
@cas
def texte_cles(): o = lay("TEXT", "t", s=.8); [source_text.key(o, f, v) for f, v in ((0, "UN"), (20, "DEUX"), (40, "TROIS"))]
@cas
def compteur(): print("EXPR", expr_commandes.put(lay("TEXT", "t", s=.8), exprs.TEXT, 'Math.round(time * 60) + " €"'))
def lettres(o): i = effet(o, "texte"); text_prets.set_use(o, i, ["t_y", "t_rot"]); o[fx.prop(i, "t_y")] = 60.0; o[fx.prop(i, "t_rot")] = 40.0; fx.rebuild(o); return i
@cas
def texte_lettres(): o = lay("TEXT", "t", s=.8); i = lettres(o); cles_id(o, fx.prop(i, "t_debut"), (0, 0.0), (60, 100.0))
@cas
def lettres_expression():
    o = lay("TEXT", "t", s=.8); i = lettres(o); print("EXPR", expr_commandes.put(o, fx.path(i, "t_debut"), "time*40")); [source_text.key(o, f, v) for f, v in ((0, "UN"), (20, "DEUX"), (40, "TROIS"))]
@cas
def parents():
    p, q = lay("NULL", "p", x=-1), lay("NULL", "q", x=1); cles(p, "rotation_euler", (0, (0, 0, 0)), (60, (0, 0, 3))); cles(q, "location", (0, (1, 0, 0)), (60, (2, 1, 0))); o = lay("RECT", "o", (.4, 1, 1), x=.4, y=-.5, s=.15); tri(); mp.add(o, p); mp.add(o, q); mp.now(S())
@cas
def remappe():
    a = lay("ELLIPSE", "a", (1, .8, .1), s=.2); bouge(a, -2, 2); t = lay("TEXT", "t", y=.8, s=.4); [source_text.key(t, f, v) for f, v in ((0, "UN"), (10, "DEUX"), (20, "TROIS"))]; k = precomp.ctl(folders.new(bpy.context, [a, t])); tri(); folder_time.on(k, S(), [(0, 0), (30, 30), (74, 5)])
@cas
def cache(): b = lay("SOLID", "b", (0, 1, 0)); a = lay("ELLIPSE", "a", s=.4); bouge(a, -1, 1); tri(); T.pick(bpy.context, [b]); print("MATTE", A.track_matte(do="ABOVE"))
@cas
def compo_posee():
    """La même compo trois fois, chacune à son moment ; l'une dépasse son cadre, l'autre est tournée et à moitié opaque"""
    from bl_ext.user_default.nemo_kit import comp, comp_layer as cl
    H0, w = S(), bpy.context.window; lay("SOLID", "f", (.1, .15, .3)); tri(); B = bpy.data.scenes.new("Posee"); comp.setup(B, 240, 140, 25, 3, (0, 0, 0), "2D", 0); w.scene = B
    bouge(lay("RECT", "pa", (1, .3, 0), y=.2, s=.2), -1.3, 1.3); lay("ELLIPSE", "pb", (0, .5, 1), x=.7, y=-.4, s=.3); layers.sync_stack(B); w.scene = H0
    a, b, c = (cl.place(bpy.context, B, frame=f, at=q) for f, q in ((0, (-1.1, .5)), (15, (1.1, .5)), (6, (0, -.7)))); b.rotation_euler.z = .4; b.scale = (.8, .8, 1); T.ensure_opacity(c); c["ak_opacite"] = 50.0; c.update_tag(); cl.settle(H0)
@cas
def compo_bloc():
    """Une compo à moitié opaque, une autre floutée, une troisième dont l'opacité s'anime : chacune d'un bloc"""
    from bl_ext.user_default.nemo_kit import comp, comp_layer as cl
    H0, w = S(), bpy.context.window; lay("SOLID", "f", (.1, .15, .3)); tri(); B = bpy.data.scenes.new("Bloc"); comp.setup(B, 240, 140, 25, 3, (0, 0, 0), "2D", 0); w.scene = B
    lay("RECT", "pa", (1, .3, 0), y=.1, s=.4); bouge(lay("ELLIPSE", "pb", (0, .5, 1), s=.3), -.5, .5); layers.sync_stack(B); w.scene = H0
    a, b, c = (cl.place(bpy.context, B, at=q) for q in ((-1.1, .5), (1.1, .5), (0, -.7))); [T.ensure_opacity(k) for k in (a, b, c)]; a["ak_opacite"] = 50.0; fx.add(bpy.context, b, "blur"); c["ak_opacite"] = 20.0; c.keyframe_insert('["ak_opacite"]', frame=1); c["ak_opacite"] = 100.0; c.keyframe_insert('["ak_opacite"]', frame=30); [k.update_tag() for k in (a, b, c)]; cl.settle(H0); layers.sync_stack(H0)
def monte(n):
    """La compo du cas n, dans la scène courante"""
    s = bpy.context.scene
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)       # profil neuf : la scène de Blender a un cube, une lampe et une caméra
    for c in list(bpy.data.collections): bpy.data.collections.remove(c)
    if s.get("ak_compo"):
        s.compositing_node_group = None; [bpy.data.node_groups.remove(g) for g in list(bpy.data.node_groups) if g.bl_idname == "CompositorNodeTree"]
    A.comp_settings(preset="CUSTOM", width=W, height=H, fps=25, seconds=3, color=(.02, .03, .05), mode="2D"); s.eevee.taa_render_samples = s.eevee.taa_samples = 16
    CAS[n](); tri(); exprs.settle(); im = s.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"; s.render.resolution_percentage = 100
