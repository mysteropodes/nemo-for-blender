"""La matière, l'opacité, les effets et la durée d'un objet 3D dans la vraie fenêtre. Un groupe animé garde ses liens : Blender les coupe si on relit un objet au mauvais moment"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import chrono, decor_duree as U, decor_marques, decor_objets as Q, fx_pile, matiere3d as M, matiere3d_aspects as A3, tl_places
D, N, V = bpy.data, bpy.ops.nemo_kit, {}
def vue():
    a = A("VIEW_3D"); return bpy.context.temp_override(window=W(), area=a, region=next(r for r in a.regions if r.type == "WINDOW"))
def pas(n):
    with vue(): bpy.ops.ed.undo_push(message=n)
def boite(s, nom, lieu, taille, c, parent=None):
    import bmesh; me = D.meshes.new(nom); b = bmesh.new(); bmesh.ops.create_cube(b, size=1); bmesh.ops.scale(b, vec=taille, verts=b.verts); b.to_mesh(me); b.free(); m = D.materials.new(nom); next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*c, 1); me.materials.append(m)
    o = D.objects.new(nom, me); o.location, o.parent = lieu, parent; s.collection.objects.link(o); return o
def monte():
    s = D.scenes.new("Plateau"); s.eevee.taa_render_samples = 4; s.view_settings.view_transform = "Standard"; s.render.resolution_x, s.render.resolution_y = 960, 540; s.world = D.worlds.new("Air")
    boite(s, "Sol", (0, 0, -.05), (30, 30, .1), (.4, .45, .5)); g = D.objects.new("Grue", None); s.collection.objects.link(g); boite(s, "Mat", (0, 0, 1), (.8, .8, 2), (.9, .03, .03), g); boite(s, "Bras", (0, 0, 2.3), (2, .5, .5), (.9, .8, .03), g); boite(s, "Caisse", (3, 0, .5), (1, 1, 1), (.1, .2, .9))
    l = D.lights.new("Cle", "SUN"); l.energy = 3; q = D.objects.new("Cle", l); q.rotation_euler = (.6, .3, 0); s.collection.objects.link(q); c = D.objects.new("Oeil", D.cameras.new("Oeil")); c.location, c.rotation_euler = (0, -9, 2), (1.5, 0, 0); s.collection.objects.link(c); s.camera = c
    V["s"], V["c"] = s, S(); S().eevee.taa_samples = 1; pas("scène")
def ajoute():
    with vue(): N.project_add(key="C:Plateau")
    pas("ajout")
def ligne3d(nom):
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): _r, subs, *_ = T.rows(bpy.context, r)
    q = next((s for s in subs if s[0].name == nom and s[1].startswith(Q.LIGNE)), None); return (r.x, r.y + (q[2] + q[3]) / 2) if q else None
def clic3d(nom, x, **m): x0, y = ligne3d(nom); clic(x0 + T.px(x), y, **m)
def ouvre(): k = decor_marques.du(S()); S().frame_start, S().frame_end = 0, 60; S().frame_set(0); col(k.name, tl_places.TWIRL)
def choisit(): clic3d("Grue", tl_places.NAME + 30)
def lance_(f, **m):
    def g():
        with vue(): f(**m)
    return g
def anime():
    ok("le groupe est choisi", Q.pris(S()) == [O("Grue")])
    with vue():
        for q in fx_pile.paths(O("Grue")): chrono.stopwatch(bpy.context, O("Grue"), q)
va = lambda f: lambda: S().frame_set(f)
aspect = lambda k: lance_(N.matiere, do="ASPECT", cle=k)
def suit(f, metal, verre):
    def g():
        m = O("Mat"); L = [m.get("fx1_metal"), m.get("fx1_verre")]; ok(f"image {f} : chaque objet suit le groupe", abs(L[0] - metal) < 1 and abs(L[1] - verre) < 1, L)
    return g
def voile(v): return lambda: ok(f"l'opacité du groupe arrive à ses objets : {v}", abs(O("Mat").get(M.VOILE, -1) - v) < .01, O("Mat").get(M.VOILE))
def demi():
    with vue(): O("Grue").ak_opacity = 40
def seul(): clic3d("Caisse", tl_places.NAME + 30)
def effet():
    ok("la caisse est choisie", Q.pris(S()) == [O("Caisse")], Q.pris(S()))
    with vue(): N.fx_add(kind="lisere")
def pose(): ok("un effet va à l'objet 3D choisi", [q[1] for q in fx_pile.stack(O("Caisse"))] == ["lisere"] and M.RECETTE in O("Caisse").material_slots[0].material); T.redraw()
def bout(nom, sortie=True):
    r = G("DOPESHEET_EDITOR", "WINDOW"); a, b = U.montree(S(), O(nom)); return r.x + (T.x_of(r, b + 1) - 3 if sortie else (T.x_of(r, a) + T.x_of(r, b + 1)) / 2), ligne3d(nom)[1]
px = lambda n: n / T.frames_per_pixel(G("DOPESHEET_EDITOR", "WINDOW"))
coupe = lambda: tire(*bout("Caisse"), -px(20))
def coupee(): V["u"] = U.duree(O("Caisse")); ok("tirer le bout de la barre coupe l'objet", V["u"] and V["u"][0] == 0 and abs(V["u"][1] - 40) <= 2, V["u"])
def eteint(f, non): return lambda: ok(f"image {f} : {'caché' if non else 'visible'}", O("Caisse").hide_viewport == non and O("Caisse").hide_render == non)
glisse = lambda: tire(*bout("Caisse", False), px(10))
def glissee(): u = U.duree(O("Caisse")); ok("tirer le milieu la déplace", u and u[1] - u[0] == V["u"][1] - V["u"][0] and 8 <= u[0] <= 12, u)
def recule():
    with vue(): bpy.ops.ed.undo()
def annule(): ok("Annuler la remet", U.duree(O("Caisse")) == V["u"], U.duree(O("Caisse"))); shot("matiere3d")()
def ouverte():
    F = [w for w in bpy.context.window_manager.windows if w != W()]; e = next((a.spaces.active for w in F for a in w.screen.areas if a.ui_type == "ShaderNodeTree"), None)
    ok("le bouton ouvre les nœuds de sa matière, à part, et la compo reste", e is not None and e.pin and e.node_tree == D.materials["Caisse"].node_tree and W().scene == V["c"], (len(F), e and e.node_tree)); V["n"] = e and e.node_tree
def retouche(): n = next(n for n in V["n"].nodes if n.type == "BSDF_PRINCIPLED"); n.inputs["Base Color"].default_value = (.1, .2, .9, 1); V["n"].update_tag()
def suivie():
    m = O("Caisse").material_slots[0].material; n = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); L = [n.inputs["Base Color"].links[0].from_node.inputs[0].default_value[:] if n.inputs["Base Color"].is_linked else None, tuple(n.inputs["Base Color"].default_value)]
    ok("retouchée dans ses nœuds, l'objet suit", m[M.DE].name == "Caisse" and m.get(M.SIGNE) == M._signe(m[M.DE]) and abs(n.inputs["Base Color"].default_value[2] - .9) < .01, L)
    for w in [w for w in bpy.context.window_manager.windows if w != W()]:
        with bpy.context.temp_override(window=w): bpy.ops.wm.window_close()
a = [rien] * 8
deroule([esc, monte, rien, ajoute, *a, *a, ouvre, *a, choisit, *a, aspect("plastique"), *a, anime, *a, va(20), *a, aspect("or"), *a, va(40), *a, aspect("verre"), *a, *a, va(0), *a, suit(0, 0, 0), va(20), *a, suit(20, 100, 0), va(40), *a, suit(40, 0, 100), va(20), *a, suit(20, 100, 0),
         lance_(N.matiere, do="OPACITE"), *a, voile(0), demi, *a, voile(.6), va(0), *a, voile(.6), seul, *a, effet, *a, pose, *a, geste(coupe), *a, coupee, va(50), *a, eteint(50, True), va(10), *a, eteint(10, False), geste(glisse), *a, glissee, va(5), *a, eteint(5, True), recule, *a, annule, lance_(N.matiere, do="NOEUDS"), *a, *a, ouverte, retouche, *a, *a, suivie])
