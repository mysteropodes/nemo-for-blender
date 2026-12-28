"""Sans fenêtre : un calque à plusieurs parents, ou suivi à moitié, dans une compo posée. Il garde sa place dans le dessin quand la compo posée bouge, grandit ou tourne."""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
exec(open(os.environ["AK_TESTS"] + "/t_comps.py").read().split("def base()")[0])
from mathutils import Matrix
from bl_ext.user_default.nemo_kit import multiparent as mp, parents_lus
from bl_ext.user_default.nemo_kit.parents_lus import KEY, WORLD

def dedans(part=31.0):
    """Une balle qui a bougé, un motif qui ne la suit qu'à moitié"""
    s = neuve("Dedans"); b = lay("ELLIPSE", "Balle", x=-1, y=.5); m = lay("RECT", "Motif", (1, 0, 0), x=-1.2, y=.6, s=.05); tri(); mp.add(m, b); mp.set_value(m, 1, part); mp.now(s)
    b.location.x += .5; tri(); mp.now(s); return s, b, m
def vu(o, k=None, f=None):
    """La place du calque dans le dessin de la compo, comme Blender l'affiche. Sans fenêtre, il ne recalcule tout qu'en changeant d'image"""
    s = C.scene; g = s.frame_current if f is None else f; s.frame_set(g + 1); s.frame_set(g); dg = C.evaluated_depsgraph_get(); m = o.evaluated_get(dg).matrix_world
    return (k.evaluated_get(dg).matrix_world.inverted() @ m if k else m).copy()
def loin(a, b): return max(abs(a[r][c] - b[r][c]) for r in range(4) for c in range(4) if (r, c) != (2, 3))      # sauf la profondeur : le rang dans la pile
def refait(): tri(); veille(); mp.now(C.scene); tri()
def pose(k, x=0, y=0, e=1, r=0): k.location.x, k.location.y, k.scale, k.rotation_euler.z = x, y, (e, e, 1), r; C.view_layer.update()
CAS = [dict(e=.38), dict(e=.685), dict(x=1.5, y=-.7), dict(x=-1, e=.5, r=.6)]

def echelle():
    h = vide(); s, b, m = dedans(); ref = {n: vu(o) for n, o in (("Balle", b), ("Motif", m))}
    va(h); k = cl.place(C, s); tri(); r = {n: loin(vu(o, k), ref[n]) for n, o in membres(k).items()}; ok("posee : comme dans l'origine", max(r.values()) < 1e-4, r)
    for q in CAS:
        pose(k, **q); r = {n: round(loin(vu(o, k), ref[n]), 4) for n, o in membres(k).items()}; ok(f"compo posee {q} : le motif reste sur la balle", max(r.values()) < 1e-3, r)
        refait(); r = {n: round(loin(vu(o, k), ref[n]), 4) for n, o in membres(k).items()}; ok("et apres la mise en ordre", max(r.values()) < 1e-3, r)
    va(s); ok("l'origine n'a pas bouge", loin(vu(m), ref["Motif"]) < 1e-5 and WORLD in m[KEY]["b0"].parent)
def change():
    h = vide(); s, b, m = dedans(); va(h); k = cl.place(C, s); pose(k, x=1, e=.5); refait()
    va(s); m.location.x += .3; m.update_tag(); mp.set_value(m, 1, 60.0); tri(); mp.now(s); ref = vu(m)      # le motif seul : la balle n'est pas recopiee
    va(h); refait(); M = membres(k); ok("un seul calque change dans l'origine : il suit la balle posee a cote", M["Motif"][KEY]["k1"].parent == M["Balle"], M["Motif"][KEY]["k1"].parent.name); r = loin(vu(M["Motif"], k), ref); ok("a sa place", r < 1e-3, r)
    M["Motif"].scale = (.1, .1, 1); M["Motif"].location.y += .2; mp.set_value(M["Motif"], 1, 45.0); M["Motif"].update_tag(); refait(); M = membres(k); a = vu(M["Motif"], k)
    va(s); m = O["Motif"]; tri(); ok("change dans la compo posee : l'origine suit, sans garder la place de la compo posee", WORLD in m[KEY]["b0"].parent and m[KEY]["k1"].parent == O["Balle"] and loin(vu(m), a) < 1e-3, (m[KEY]["b0"].parent.name, m[KEY]["k1"].parent.name, loin(vu(m), a)))
def anime():
    """Passer d'un parent a l'autre en cours de route, compo posee plus tard et reduite"""
    h = vide(); s, b, m = dedans(100.0); n = lay("NULL", "B"); lin(n, "location", (1, 0.0), (50, 2.0), i=1); lin(b, "location", (1, -1.0), (50, 1.0), i=0); tri(); mp.now(s); s.frame_set(20); mp.pass_to(m, n); mp.now(s)
    F = (1, 10, 19, 20, 21, 30, 45); ref = {f: vu(m, f=f) for f in F}
    for dec in (1, 9):
        va(h); h.frame_end = 90; k = cl.place(C, s, frame=dec); pose(k, x=.5, e=.5); x = membres(k)["Motif"]; r = {f: round(loin(vu(x, k, f + dec - 1), ref[f]), 4) for f in F}; ok(f"passage entre parents, posee a {dec}", max(r.values()) < 2e-3, r)
        refait(); x = membres(k)["Motif"]; r = {f: round(loin(vu(x, k, f + dec - 1), ref[f]), 4) for f in F}; ok("et apres la mise en ordre", max(r.values()) < 2e-3, r)
def range_():
    """Dans un dossier de la compo ; puis des calques precomposes d'un dossier deplace"""
    h = vide(); s, b, m = dedans(); c = folders.new(C, [b, m], "Lot"); q = precomp.ctl(c); q.location.x = .4; tri(); mp.now(s); ref = vu(m); va(h); k = cl.place(C, s); pose(k, x=1, e=.4); r = loin(vu(membres(k)["Motif"], k), ref); ok("dans un dossier de la compo", r < 1e-3, r)
    h = vide(); s, b, m = dedans(); c = folders.new(C, [b, m], "Lot"); k = precomp.ctl(c); tri(); mp.now(s); ref = vu(m, k); av = vu(m); pose(k, x=1, e=.5); tri(); mp.now(s); av = vu(m); o, _n = cl.convert(C, c); refait(); r = loin(vu(membres(k)["Motif"]), av); ok("precomposer un dossier deplace : l'image ne bouge pas", r < 1e-3, r)
    va(o); r = loin(vu(next(x for x in o.objects if x.name.startswith("Motif"))), ref); ok("la nouvelle compo garde sa place a elle", r < 1e-3, r)
def fichier():
    h = vide(); s, b, m = dedans(); ref = vu(m); va(h); k = cl.place(C, s); pose(k, x=1, e=.4); refait(); p = os.path.join(OUT, "comps_parents.blend"); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); bpy.ops.wm.open_mainfile(filepath=p)
    k = next(o for o in C.scene.objects if cl.comp_of(o)); x = next(o for o in C.scene.objects if o.name.startswith("Motif")); r = loin(vu(x, k), ref); ok("enregistre, relu", r < 1e-3, r); pose(k, x=-1, e=.7); r = loin(vu(x, k), ref); ok("puis agrandi", r < 1e-3, r)
def avant():
    """Un projet d'avant : sa place « sans parent » ne suit pas la compo posee. L'ouvrir ou bouger la tete de lecture ne change pas son image"""
    h = vide(); s, b, m = dedans(); va(h); k = cl.place(C, s); x = membres(k)["Motif"]; q = x[KEY]["b0"]; w = q.matrix_parent_inverse.copy(); q.parent = m[KEY]["b0"].parent; q.matrix_parent_inverse = w; pose(k, x=1, e=.4); old = vu(x)
    for _ in range(3): veille(); h.frame_set(h.frame_current + 1)
    r = loin(vu(membres(k)["Motif"]), old); ok("rien ne bouge", r < 1e-6 and WORLD in membres(k)["Motif"][KEY]["b0"].parent, r)
    va(s); m.location.x += .01; m.update_tag(); tri(); mp.now(s); ref = vu(m); va(h); refait(); r = loin(vu(membres(k)["Motif"], k), ref); ok("toucher au calque dans l'origine le remet a sa place", r < 1e-3, r)
def flou():
    """Un motif de la 0.8.5, avec contour et flou, dans une compo posee : eteindre puis rallumer un effet dans l'origine suffit, la compo du dessus suit"""
    from bl_ext.user_default.nemo_kit import fx_build
    def pile(on): fx.save(m, [[i, q, on or q != "blur"] for i, q, _a in fx.stack(m)])
    def sous(o): return ["contour" in g.node_group.name for g in o.modifiers if g.type == "NODES" and g.node_group and "Halo" in g.node_group.name]
    h = vide(); s, b, m = dedans(); fx.add(C, m, "stroke"); fx.add(C, m, "blur"); neuf, note = fx_build.halo, fx_build._net
    ok("un calque neuf porte la marque", m.get("ak_net") == 1 and sous(m) == [True], (m.get("ak_net"), sous(m)))
    try:                                                # le kit d'avant : le meme groupe pour tous les flous, et aucune marque
        fx_build._net = lambda o: None; soft = fx_build.Pile.soft
        def ancien(self, *a): t, self.has_stroke = self.has_stroke, False; r = soft(self, *a); self.has_stroke = t; return r
        fx_build.Pile.soft = ancien; del m["ak_net"]; fx.rebuild(m); va(h); k = cl.place(C, s); pose(k, x=1, e=.4); refait(); x = membres(k)["Motif"]
        q = x[KEY]["b0"]; w = q.matrix_parent_inverse.copy(); q.parent = m[KEY]["b0"].parent; q.matrix_parent_inverse = w
    finally: fx_build._net, fx_build.Pile.soft = note, soft
    old = vu(x)
    for _ in range(3): veille(); h.frame_set(h.frame_current + 1)
    x = membres(k)["Motif"]; ok("ouvrir le vieux projet n'y change rien", sous(x) == sous(m) == [False] and "ak_net" not in x and loin(vu(x), old) < 1e-6, (sous(x), sous(m)))
    va(s); pile(False); tri(); pile(True); tri(); mp.now(s); ref = vu(m); ok("rallume dans l'origine : le flou passe sous le contour", sous(m) == [True] and m.get("ak_net") == 1, sous(m))
    va(h); refait(); x = membres(k)["Motif"]; r = loin(vu(x, k), ref); ok("la compo du dessus suit : le contour", sous(x) == [True], sous(x)); ok("et la place", r < 1e-3, r)
    n = [bool(veille()) for _ in range(4)]; ok("puis plus rien a accorder", not any(n) and not cl.owed(h), n)
    va(s); fx.save(m, [q for q in fx.stack(m) if q[1] != "stroke"]); ok("sans contour, plus de marque", "ak_net" not in m and sous(m) == [False], sous(m)); va(h); refait(); x = membres(k)["Motif"]; ok("la compo du dessus aussi", "ak_net" not in x and sous(x) == [False], sous(x))
for f in [globals()[n] for n in (os.environ.get("AK_Q") or os.environ.get("PARTIE") or "echelle,change,anime,range_,fichier,avant,flou").split(",")]: essai(f)
