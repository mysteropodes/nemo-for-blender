# Outils des essais t_fusion_ecran… : comparer la vue et le rendu, pixel à pixel
import bpy, os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np, gpu
from bl_ext.user_default.nemo_kit import fusion, fusion_tranches, fusion_vue, fusion_modes as FM, viewer, layers, precomp
D = OUT + "/"; C = {}; REEL = {"NORMAL", "MULTIPLY", "HARD_MIX", "zoom60", "lueur", "bouge", "3d", "3d_penche", "sans_mode"}
def sel(o):
    for x in S().objects: x.select_set(x == o)
    W().view_layer.objects.active = o
def ajoute(kind, **k):
    with vue(): bpy.ops.nemo_kit.add_layer(kind=kind, **k)
    return bpy.context.object
def mire():
    """Un dégradé de teintes et de gris, fabriqué ici"""
    w, h = 400, 240; x, y = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h)); p = np.ones((h, w, 4), np.float32)
    p[..., 0], p[..., 1], p[..., 2] = (np.floor(x * 8) / 7), (np.floor(y * 5) / 4), (np.floor((1 - x) * 8) / 7)
    i = bpy.data.images.new("mire", w, h); i.pixels.foreach_set(p.ravel()); i.filepath_raw = D + "mire.png"; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i); return D + "mire.png"
def debut():
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=960, height=540, fps=25, seconds=4, color=(.05, .06, .08), mode="2D")
    S().eevee.taa_render_samples = S().eevee.taa_samples = 16
    ajoute("SOLID", color=(.35, .12, .5))
    with vue(): bpy.ops.nemo_kit.import_footage(filepath=mire())
    C["mire"] = bpy.context.object
    t = ajoute("TEXT"); t.name = "Dessous"; t.location = (-2, -1.6, 0)
    C["B"] = b = ajoute("RECT", color=(.9, .45, .1)); b.name = "Fondu"; b.scale = (.55, .55, 1); b["ak_opacite"] = 60.0; b.update_tag()
    t = ajoute("TEXT"); t.name = "Dessus"; t.location = (1.5, 1.2, 0)
def cadre():
    with vue(): viewer.set_percent(bpy.context, 100)
def carte_finie():
    """Attend la carte graphique en lisant un pixel. Sous OpenGL, l'image active peut être vide à cet instant : la mesure est alors moins juste, la vue n'y est pour rien"""
    try: gpu.state.active_framebuffer_get().read_color(0, 0, 1, 1, 4, 0, "FLOAT")
    except ValueError: pass
def lisse():
    """Attend l'image aux bords lissés"""
    if not fusion.LIVE: return
    for _ in range(120):
        with bpy.context.temp_override(window=W()): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        if fusion_tranches._view.get("fine") and not fusion_tranches._view.get("stale"): break
        for f in (fusion_vue._prepare, fusion_vue._show, fusion_vue._poke):     # les minuteurs, bloqués pendant l'essai
            if bpy.app.timers.is_registered(f): bpy.app.timers.unregister(f); f()
        A("VIEW_3D").tag_redraw()
    fusion_vue._show(); W().view_layer.update()
    with bpy.context.temp_override(window=W()): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2)
def vu():
    """La vue telle qu'elle est dessinée, en valeurs d'écran, ramenée aux pixels de la compo"""
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW"); sp = a.spaces.active; r3 = sp.region_3d; off = gpu.types.GPUOffScreen(r.width, r.height, format="RGBA16F"); ov = sp.overlay.show_overlays; sp.overlay.show_overlays = False
    with fusion_vue.offscreen(S(), W().view_layer, r, sp): off.draw_view3d(S(), W().view_layer, sp, r, r3.view_matrix, r3.window_matrix, do_color_management=False, draw_background=False)
    sp.overlay.show_overlays = ov
    b = off.texture_color.read(); b.dimensions = r.width * r.height * 4; p = np.array(b, dtype=np.float32).reshape(r.height, r.width, 4)
    c = type("C", (), {"region": r, "space_data": sp, "scene": S()}); f = viewer.frame(c, r, r3); w, h = S().render.resolution_x, S().render.resolution_y
    X = np.floor(f[0] + (np.arange(w) + .5) / w * (f[2] - f[0])).astype(int); Y = np.floor(f[1] + (np.arange(h) + .5) / h * (f[3] - f[1])).astype(int)
    q = np.zeros((h, w, 4), np.float32); ix, iy = (X >= 0) & (X < r.width), (Y >= 0) & (Y < r.height); q[np.ix_(iy, ix)] = p[np.ix_(Y[iy], X[ix])]; C["dedans"] = np.outer(iy, ix); v = np.clip(q[..., :3], 0, None); return np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055), q[..., 3]
def ecran_reel(n, x):
    """Ce que montre vraiment la fenêtre, lu dans une capture, contre le rendu x"""
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW"); sp = a.spaces.active; ov = sp.overlay.show_overlays, sp.show_gizmo; sp.overlay.show_overlays = sp.show_gizmo = False; sel(None)
    lisse()
    with bpy.context.temp_override(window=W()): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=18)
    for _ in range(2 if logiciel() else 0):                  # sans carte graphique, la première image arrive en retard
        time.sleep(2); bpy.context.view_layer.update(); A("VIEW_3D").tag_redraw(); lisse()
        with bpy.context.temp_override(window=W()): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=6)
    shot(n + "_ecran")()
    for _ in range(10):                                      # une vue encore vide est unie : la photographier ne dirait rien des modes
        i = bpy.data.images.load(D + n + "_ecran.png", check_existing=False); W_, H_ = i.size; p = np.empty(W_ * H_ * 4, np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i); k = W_ / W().width
        if p.reshape(H_, W_, 4)[int((r.y + r.height * .2) * k):int((r.y + r.height * .8) * k), int((r.x + r.width * .2) * k):int((r.x + r.width * .8) * k), :3].std() > .02: break
        time.sleep(2); A("VIEW_3D").tag_redraw()
        with bpy.context.temp_override(window=W()): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=18)
        shot(n + "_ecran")()
    sp.overlay.show_overlays, sp.show_gizmo = ov
    i = bpy.data.images.load(D + n + "_ecran.png", check_existing=False); i.colorspace_settings.name = "Non-Color"; W_, H_ = i.size; p = np.empty(W_ * H_ * 4, np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i); p = p.reshape(H_, W_, 4)
    c = type("C", (), {"region": r, "space_data": sp, "scene": S()}); f = viewer.frame(c, r, sp.region_3d); w, h = S().render.resolution_x, S().render.resolution_y; k = W_ / W().width
    X = np.floor((r.x + f[0] + (np.arange(w) + .5) / w * (f[2] - f[0])) * k).astype(int).clip(0, W_ - 1); Y = np.floor((r.y + f[1] + (np.arange(h) + .5) / h * (f[3] - f[1])) * k).astype(int).clip(0, H_ - 1)
    return p[np.ix_(Y, X)][..., :3]
def posee():
    """La vue une fois ses calques peints : sans carte graphique, une compo filmée y vient plusieurs secondes après le reste"""
    a = vu(); calme = 0
    for _ in range(12 if logiciel() else 0):
        time.sleep(1); A("VIEW_3D").tag_redraw(); lisse(); b = vu(); calme = calme + 1 if a[0].shape == b[0].shape and float((np.abs(a[0] - b[0]).max(2) > .1).mean()) < 1e-3 else 0; a = b
        if calme >= 3: break
    return a
def rendu(n):
    r = S().render; r.image_settings.media_type = "IMAGE"; r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGBA"; r.filepath = D + n + ".png"; bpy.ops.render.render(write_still=True); fusion.disarm() if fusion._armed else None
    i = bpy.data.images.load(r.filepath); i.colorspace_settings.name = "Non-Color"; w, h = i.size; p = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i); p = p.reshape(h, w, 4); return p[..., :3], p[..., 3]
def image(n, v): i = bpy.data.images.new(n, v.shape[1], v.shape[0]); i.pixels.foreach_set(np.dstack([v, np.ones(v.shape[:2])]).astype(np.float32).ravel()); i.filepath_raw = D + n + ".png"; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i)
def endroit(d, v, x): j, i = np.unravel_index(d.argmax(), d.shape); return (int(i), int(j)), [round(float(q) * 255) for q in v[j, i]], [round(float(q) * 255) for q in x[j, i]], int((d > 3).sum())
def mini(n, *I):
    """Dans le journal, faute de pouvoir ouvrir l'image : capture, rendu, écart, en petit, du plus sombre au plus clair"""
    for nom, i in zip(("capture", "rendu", "écart"), I):
        i = i[::-1] if i.ndim == 2 else i[::-1].mean(2) * 255; h, w = i.shape; print("MINI", n, nom, i.shape)
        for y in range(24): print("DIAG |" + "".join(" .:-=+*#%@"[min(9, int(i[int((y + .5) * h / 24), int((x + .5) * w / 80)] / 25.6))] for x in range(80)) + "|")
    r = G("VIEW_3D", "WINDOW"); print("DIAG vue", r.x, r.y, r.width, r.height, "fenêtre", W().width, W().height, [(a.type, a.x, a.y, a.width, a.height) for a in W().screen.areas], flush=True)
def compare(n, seuil=2.5, bords=.01):      # la vue n'est pas calée au pixel sur la compo : selon la hauteur de la fenêtre, le cadre tombe entre deux pixels et 2 à 4 % des bords diffèrent, même sans mode. D'où une comparaison à un pixel de la vue près
    if not fusion.LIVE: rendu(n); return print("INFO vue non fondue avant Blender 5.3 :", n)
    fusion_vue.refresh(S()); lisse(); (v, va), (x, xa) = posee(), rendu(n); d = np.abs(v - x).max(2) * 255 * C["dedans"]
    plat = np.ones_like(d, bool)                          # loin de tout bord : un voisinage uni
    c = type("C", (), {"region": G("VIEW_3D", "WINDOW"), "space_data": A("VIEW_3D").spaces.active, "scene": S()}); q = int(np.ceil(2 / min(1, viewer.percent(c, c.region, c.space_data.region_3d) / 100 + .01)))      # 2 pixels de la vue
    for dx in range(-q, q + 1):
        for dy in range(-q, q + 1): plat &= np.abs(np.roll(np.roll(x, dx, 1), dy, 0) - x).max(2) < 1 / 255
    plat[:3], plat[-3:], plat[:, :3], plat[:, -3:] = False, False, False, False      # le bord du cadre tombe entre deux pixels de la vue, même sans mode
    image(n + "_vue", v) if n.startswith(("3d", "zoom", "lueur", "apres")) else None
    if n in REEL:
        er = ecran_reel(n, x); e = np.abs(er - x).max(2) * 255; e[~C["dedans"]] = 0; (e[plat] > 4).mean() >= .003 and mini(n, er, x, e); ok("capture de la fenêtre = rendu, " + n, float((e[plat] > 4).mean()) < .003 and float((e > 24).mean()) < .03, (round(float((e[plat] > 4).mean()), 4), round(float((e > 24).mean()), 4), float(e[plat].max())))
    m = float(d[plat].max()) if plat.any() else 0; e = max(1, q // 2); V = [np.roll(np.roll(x, dx, 1), dy, 0) for dx in range(-e, e + 1) for dy in range(-e, e + 1)]; loin = float((np.maximum(np.min(V, 0) - v, v - np.max(V, 0)).max(2) * 255 * C["dedans"] > 12).mean()); C.setdefault("pire", []).append((round(m, 2), round(loin, 4), n))
    if not (m <= seuil and loin < bords):
        L = np.maximum(np.min(V, 0) - v, v - np.max(V, 0)).max(2) * 255 * C["dedans"]; mini(n, v, x, L); J, I = np.nonzero(L > 12); print("DIAG", n, "où", (I.min(), J.min(), I.max(), J.max()) if len(I) else "", "vue", [(np.quantile(v[J, I], z, 0) * 255).round().tolist() for z in (.1, .5, .9)] if len(I) else "", "rendu", [(np.quantile(x[J, I], z, 0) * 255).round().tolist() for z in (.1, .5, .9)] if len(I) else "", flush=True)
    ok("vue = rendu, " + n, m <= seuil and loin < bords, (round(m, 2), "pixels loin", round(loin, 4), "aplats", round(float(plat.mean()), 2), endroit(d * plat, v, x) if m > seuil else ""))
def modes(L):
    for k in L:
        C["B"].active_material.ak_mode = k; W().view_layer.update()
        if k != "DISSOLVE": compare(k)
    print("INFO pire", sorted(C.get("pire", []))[-3:])   # vide avant Blender 5.3 : la vue ne fond pas, rien à comparer
def zoom():
    C["B"].active_material.ak_mode = "OVERLAY"
    with vue(): viewer.set_percent(bpy.context, 60)
def surcouches():
    sel(C["B"]); shot("selection")(); ok("l'écran n'est dans aucune liste", not [n for n in T.layers(bpy.context) if "ak_ecran" in n], [o.name for o in T.layers(bpy.context)])
def dessin():
    from bl_ext.user_default.nemo_kit import paint
    gp = bpy.data.grease_pencils.new("Dessin"); o = bpy.data.objects.new("Dessin", gp); S().collection.objects.link(o); o["ak_calque"] = True; l = gp.layers.new("L"); f = l.frames.new(0); dr = f.drawing; dr.add_strokes([4]); st = dr.strokes[0]
    for p, xy in zip(st.points, ((-3, -2), (-1, 2), (1, -2), (3, 2))): p.position = (*xy, 0); p.radius = .15
    m = bpy.data.materials.new("Trait"); bpy.data.materials.create_gpencil_data(m); m.grease_pencil.color = (.2, .9, .6, 1); gp.materials.append(m); C["gp"] = o; W().view_layer.update()
def dessin2():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="DRAW") if "DRAW" in {i.identifier for i in bpy.ops.nemo_kit.add_layer.get_rna_type().properties["kind"].enum_items} else None
def lueur():
    from bl_ext.user_default.nemo_kit import fx
    sel(C["B"])
    try:
        with vue(): bpy.ops.nemo_kit.fx_add(kind="glow")
    except Exception as e: print("INFO lueur", e)
    W().view_layer.update()
def regle():
    """Un calque d'effets par-dessus : ses effets passent sur l'image fondue"""
    from bl_ext.user_default.nemo_kit import fx
    a = ajoute("ADJUST"); sel(a)
    try:
        with vue(): bpy.ops.nemo_kit.fx_add(kind="invert")
    except Exception as e: print("INFO effet", e)
    W().view_layer.update(); print("INFO compositeur", S().compositing_node_group, [q for q in fx.stack(a)])
def transp(): S().render.film_transparent = S().ak_alpha = True
def transp2():
    if not fusion.LIVE: return
    fusion_vue.refresh(S()); lisse(); (v, va), (x, xa) = vu(), rendu("transparent"); d = np.abs(va - xa) * C["dedans"]; ok("transparence : vue = rendu", (d > .05).mean() < .02, (float((d > .05).mean()), xa.min(), xa.max())); S().render.film_transparent = S().ak_alpha = False
def annule():
    C["B"] = O("Fondu"); m = C["B"].active_material; sel(C["B"])
    with vue(): bpy.ops.ed.undo_push(message="a"); bpy.ops.nemo_kit.set_mode("EXEC_DEFAULT", True, mode="DIFFERENCE"); bpy.ops.ed.undo()
def annule2():
    C["B"] = O("Fondu"); ok("annuler rend le mode d'avant", C["B"].active_material.ak_mode == "OVERLAY", C["B"].active_material.ak_mode); compare("annulé")
def normal():
    C["B"].active_material.ak_mode = "NORMAL"; W().view_layer.update()
def normal2(): lisse(); ok("sans mode, l'écran est caché et rien ne se calcule", "prog" not in fusion_tranches._view and all(o.hide_viewport for o in S().objects if "ak_ecran" in o), fusion_tranches._view.keys()); compare("sans_mode")
def bouge():
    C["B"].active_material.ak_mode = "MULTIPLY"; b = C["B"]; b.location.x = -2; b.keyframe_insert("location", frame=0); b.location.x = 2; b.keyframe_insert("location", frame=60); S().frame_end = 60; S().frame_set(30)
nb = [0, 0]
def compte(*a): nb[0] += 1                                # les images jouées, pas les dessins de la vue
def joue():
    bpy.app.handlers.frame_change_post.append(compte)
    with vue(): bpy.ops.screen.animation_play()
    nb[:] = [0, time.time()]
def stop():
    d = time.time() - nb[1]; print("INFO lecture", round(nb[0] / d, 1), "images par seconde, compo à", S().render.fps)
    with vue(): bpy.ops.screen.animation_cancel(restore_frame=False)
    bpy.app.handlers.frame_change_post.remove(compte)
def repos():
    """Au repos, rien ne doit se recalculer"""
    vieux = fusion_vue._compose; C["n"] = 0
    def note(*a): C["n"] += 1; return vieux(*a)
    fusion_vue._compose = note; C["vieux"] = vieux
def repos2(n): fusion_vue._compose = C["vieux"]; ok("au repos rien ne se recalcule, " + n, C["n"] <= 1, C["n"])
def trois():
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=960, height=540, fps=25, seconds=4, color=(.05, .06, .08), mode="3D")
    C["B"].active_material.ak_mode = "MULTIPLY"; C["B"].animation_data_clear(); W().view_layer.update()
def penche():
    import math; c = S().camera; c.location = (3, -4, 11); c.rotation_euler = (math.radians(20), math.radians(12), 0); W().view_layer.update()
