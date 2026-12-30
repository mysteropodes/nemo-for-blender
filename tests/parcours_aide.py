"""Outils communs aux essais des parcours guidés : gestes au centre des cadres montrés, travail de quelqu'un, empreinte du projet."""
import os, sys
sys.path.insert(0, os.environ["AK_TESTS"])
from ecran import *
from bl_ext.user_default.nemo_kit import parcours as P, parcours_lieux as at, units, tools
from bl_ext.user_default.nemo_kit.parcours_lecons import COURSES
N = os.environ.get("PART") or "cles"
C = COURSES[N]
r = lambda: P.now_on
CLE = dict(ctrl=True) if machine.CMD == "ctrl" else dict(oskey=True)


# ---------------------------------------------------------------- gestes, au centre du cadre n° k
def milieu(k=0, fx=.5, fy=.5):
    x0, y0, x1, y1 = r().rects[k]; return x0 + (x1 - x0) * fx, y0 + (y1 - y0) * fy
def cl(k=0, fx=.5, fy=.5, **m): return [lambda: ev(*milieu(k, fx, fy)), rien, lambda: clic(*milieu(k, fx, fy), **m)]
def deux():
    """Blender ne simule pas les doubles clics : on change le second appui, comme t_comps_ecran"""
    import bl_ext.user_default.nemo_kit.mouse as m
    from types import SimpleNamespace as NS
    k = next(v for v in vars(m).values() if isinstance(v, type) and hasattr(v, "dossier")); f = k.dossier
    def g(self, context, e, *a):
        k.dossier = f; return f(self, context, NS(value="DOUBLE_CLICK", shift=False, oskey=False, ctrl=False, alt=False, mouse_region_x=e.mouse_region_x, mouse_region_y=e.mouse_region_y, type=e.type), *a)
    k.dossier = g; clic(*milieu())
def t(k, ou=0, **m): return [lambda: clic(*(milieu(ou) if r().rects else (900, 700)), k, **m)]
def gl(dx, dy=0, k=0, fx=.5, fy=.5, **m): return [geste(lambda: tire(*milieu(k, fx, fy), dx, dy, **m))]
def pt(x, y):
    """Un point de la compo, en pixels de la fenêtre"""
    g = G("VIEW_3D", "WINDOW"); a, b = at.point(x, y); return g.x + a, g.y + b
def trait(L, **m):
    """Un trait dessiné d'un geste par ces points de la compo"""
    def f():
        q = [pt(*p) for p in L]
        return [lambda: (ev(*q[0]), ev(q[0][0] + 1, q[0][1])), lambda: ev(*q[0], "LEFTMOUSE", "PRESS", **m), *[(lambda p=p: ev(*p, **m)) for p in q[1:]], lambda: ev(*q[-1], "LEFTMOUSE", "RELEASE", **m), rien]
    return [geste(f)]
def tape(mot):
    def f():
        return [(lambda c=c: simule(W(), type="A", value="PRESS", x=900, y=700, unicode=c)) for c in mot]
    return [geste(f)]


def choix(d, k=0, dx=0):
    """Ouvre un menu de la barre du bas et y clique, d pixels au-dessus du bouton"""
    return [*cl(k), rien, rien, rien, lambda: ev(milieu(k)[0] + dx, milieu(k)[1] + d), rien, lambda: clic(milieu(k)[0] + dx, milieu(k)[1] + d)]
def ou(x, y, **m): return [lambda: clic(*pt(x, y), **m)]
def bouge(x, y): return [lambda: ev(*pt(x, y))]
def coin():
    """Tire le coin du cadre de sélection vers l'intérieur"""
    def f():
        x0, y0, x1, y1 = r().rects[0]; return tire(x1 - 16, y1 - 16, -40, -40)
    return [geste(f)]
def vers(a, b, fx=.5):
    """Du cadre a au cadre b"""
    def f():
        p, q = milieu(a), milieu(b, fx); return tire(*p, q[0] - p[0], q[1] - p[1])
    return [geste(f)]
P1 = [(300, 500), (330, 380), (400, 300), (480, 260), (560, 280)]


# ---------------------------------------------------------------- empreinte du projet
def nombre(v):
    try: return [round(float(q), 4) for q in v]
    except (TypeError, ValueError): return round(v, 4) if isinstance(v, float) else str(v)
def empreinte():
    """Tout ce qu'une leçon pourrait déranger : données, valeurs, choix, temps, vue, onglets"""
    B = bpy.data                                         # par attribut : les essais en anglais traduisent les chaînes, « images » compris
    D = {str(n): sorted(q.name for q in L) for n, L in enumerate((B.scenes, B.objects, B.curves, B.meshes, B.materials, B.actions, B.collections, B.worlds, B.cameras, B.grease_pencils, B.node_groups, B.images, B.texts))}
    D["objets"] = {o.name: [nombre(o.location), nombre(o.scale), nombre(o.rotation_euler), o.select_get() if o.name in W().view_layer.objects else 0, o.hide_viewport, o.hide_render, len(o.modifiers), sorted((k, nombre(v) if not hasattr(v, "keys") else "") for k, v in o.items())] for o in bpy.data.objects}
    D["clés"] = {o.name: [[c.data_path, c.array_index, [nombre(q.co) for q in c.keyframe_points]] for c in T.all_curves([o])] for o in bpy.data.objects}
    s, v = S(), A("VIEW_3D").spaces.active
    D["compo"] = [s.name, s.frame_current, s.ak_2d, s.ak_graph, s.ak_defile, s.render.use_border, s.render.preview_pixel_size, W().view_layer.objects.active.name if W().view_layer.objects.active else ""]
    D["vue"] = [W().workspace.name, v.region_3d.view_perspective, round(v.region_3d.view_camera_zoom, 2), nombre(v.region_3d.view_camera_offset), v.shading.type, v.overlay.show_overlays, v.overlay.show_floor]
    D["annuler"] = bpy.context.preferences.edit.undo_steps
    D["onglets"] = [getattr(q, "active_panel_category", "") for a in W().screen.areas if a.type == "NLA_EDITOR" for q in a.regions if q.type == "UI"]
    return D
def ecarts(a, b): return [(k, a[k], b[k]) for k in a if a[k] != b[k]]


# ---------------------------------------------------------------- le travail de quelqu'un, avant la leçon
avant = {}
def travail():
    with vue():
        at.shape("Mon rond", "ELLIPSE", 300, (700, 500), (.2, .7, .3)); at.words("Mon titre", 120, (900, 300))
        o = O("Mon rond"); o.keyframe_insert("location", frame=0); o.location.x += 2; o.keyframe_insert("location", frame=30); S().frame_set(12)
        T.pick(bpy.context, [o]); bpy.ops.ed.undo_push(message="Mon travail")
def note(): avant.update(empreinte())
def ouvre():
    with bpy.context.temp_override(window=W()): bpy.ops.nemo_kit.parcours(name=N)


def pret(i): return quand(lambda: r() is None or r().phase == "STEP" and r().i == i and (r().ended or r().base is not None) and r().still and not r().done_at, 2, 60)
def ouvert(i):
    """Un autre onglet est devant le volet : la bulle propose Ouvrir, on y clique, comme une personne"""
    q = r()
    if q and q.away and q.away[1] == "Ouvrir": print("VOLET OUVERT par la bulle", N, i + 1); b = q.buttons["SHOW"]; clic((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
def montre(i): return [lambda: ouvert(i), rien, quand(lambda: r() is None or r().still and not r().away, 2, 30)]
def cadre(i):
    st, w, q = C.steps[i], W(), r()
    R, b = q.rects, q.bubble
    ok(f"{N} {i + 1} élément encadré", R and not q.away, (R, q.away))
    ok(f"{N} {i + 1} bulle dans la fenêtre", b[0] >= 0 and b[1] >= 0 and b[2] <= w.width and b[3] <= w.height, [round(v) for v in b])
    ok(f"{N} {i + 1} bulle à côté de l'élément", all(b[2] <= x0 or b[0] >= x1 or b[3] <= y0 or b[1] >= y1 for x0, y0, x1, y1 in R), ([round(v) for v in b], R))
    ok(f"{N} {i + 1} texte dans la bulle", all(L[-1][2] + L[-1][3] <= b[2] - b[0] - 20 for L in q.lines if L) and len(q.lines) <= 5, len(q.lines))
def seule(i): ok(f"{N} {i + 1} n'avance pas seule", r() and r().i == i and not r().done_at, r() and r().i)
def faite(i):
    bien = r() is not None and r().i == i + 1
    ok(f"{N} {i + 1} avance une fois le geste fait", bien, "" if bien else (r() and (r().i, r().base, picked_now())))
    if not bien and r(): r().obey("SKIP")
def picked_now(): return [o.name for o in S().objects if o.select_get()], bpy.context.mode, tools.current(bpy.context) if False else ""


# ---------------------------------------------------------------- une police de Google, sans réseau
def faux_google():
    """La fenêtre des polices marche comme en ligne ; ce qu'elle télécharge est une police de cette machine"""
    import shutil, tempfile
    from bl_ext.user_default.nemo_kit import polices_google as G, polices_google_ui as U, sysfonts
    d = tempfile.mkdtemp(); U.en_ligne, U.dossier = lambda: True, lambda: d
    def prend(dossier, nom, s, travail=None): return shutil.copy(sysfonts.find("dejavusans")[0], os.path.join(dossier, G.fichier(nom, s)))
    G.prend = prend
def police():
    """Dans la fenêtre des polices : Entrée quitte la recherche, un clic essaie la première de la liste, Entrée la garde"""
    from bl_ext.user_default.nemo_kit import polices_google_ui as U
    def premier(): c = U.S["cadre"]; clic(c.x + c.width * .35, c.y + c.height * .74)
    return [quand(lambda: "cadre" in U.S, 2, 30), rien, lambda: touche("RET"), rien, rien, premier, quand(lambda: U.S.get("police") and not U.S.get("travail"), 2, 400), rien, shot(f"{N}_police"),
            lambda: ok(f"{N} essayer une police ne finit pas l'étape", r().i == 4 and not r().done_at, r().i), lambda: ev(900, 700), rien, lambda: touche("RET")]
