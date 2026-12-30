"""Parcours guidés, sans fenêtre : les leçons se tiennent dans les deux langues, une ligne lointaine vient au milieu de la liste, les cadres suivent la largeur du texte"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from types import SimpleNamespace as Sn
from commun import *
from bl_ext.user_default.nemo_kit import gfx, langue, parcours as P, parcours_etat as etat, parcours_lecons as L, parcours_lieux as at, reperes, units
T = units.T()
C = list(L.COURSES.values())
dit = lambda s: s.text() if callable(s.text) else s.text
ok("cinquante et une leçons, sept thèmes", len(C) == 51 and len(L.THEMES) == 7, (len(C), len(L.THEMES)))
bad = [(c.name, len(c.steps)) for c in C if not 4 <= len(c.steps) <= 8]; ok("de quatre à huit étapes", not bad, bad)
bad = [(c.name, i + 1) for c in C for i, s in enumerate(c.steps) if not (s.title and s.text and callable(s.where) and callable(s.measure))]; ok("chaque étape a son texte, son lieu, sa mesure", not bad, bad)
bad = [(c.name, i + 1, len(dit(s))) for c in C for i, s in enumerate(c.steps) if len(dit(s)) > 130 or len(s.title) > 34]; ok("textes courts", not bad, bad)
if langue.EN:
    A = set("éèêàùçîôœÉÈÀ")
    bad = [t for c in C for t in [c.title, c.theme, c.end, c.tip, *[q for s in c.steps for q in (s.title, dit(s))]] if A & set(t)]; ok("rien en français", not bad, bad)
from bl_ext.user_default.nemo_kit.parcours_lecons_outils import a_word
ok("écrire un mot : trois lettres, ou deux caractères chinois", [a_word(t) for t in ("abc", "ab", "", "你好", "你")] == [True, False, False, True, False])
seen, c = [], C[0]
while c: seen.append(c.name); c = L.COURSES.get(c.next)
ok("« Leçon suivante » les enchaîne toutes", seen == [c.name for c in C], seen)
ok("au repos : ni dessin ni horloge", P.now_on is None and not P._handles and not bpy.app.timers.is_registered(P._beat), P._handles)

# une ligne loin dans la liste, dans une petite timeline
s = bpy.context.scene; compo(400, 300)
for i in range(30): at.shape(f"Rond{i:02d}", "ELLIPSE", 60, (100, 100), at.SUN)
R = Sn(width=540, height=420, x=0, y=0, type="CHANNELS")
try: main = T.rows(Sn(scene=s, space_data=None, view_layer=bpy.context.view_layer, object=None, window=None, screen=None, area=None, region=R), R)[0]
except Exception as e: main = []; print("lignes :", repr(e))
ok("les lignes se mesurent sans fenêtre", len(main) >= 30, len(main))
KEPT = at.home, at.timeline, at.need, at.strip
at.home = lambda: Sn(scene=s)
at.timeline = lambda kind="WINDOW": (Sn(scene=s, view_layer=bpy.context.view_layer, screen=None), Sn(spaces=Sn(active=None)), R)
lo, hi = T.foot(R)[1], T.marker_band(R)[0]
for n, i in (("en bas", 29), ("au milieu", 15), ("en haut", 0)) if main else ():
    o = sorted(main, key=lambda q: -q[3])[i][1]
    at.need = lambda name, o=o: o
    s.ak_defile = 0 if i else 600
    try: at.row(o.name); first = "visible"
    except at.Away as e: first = e; e.args[2]() if len(e.args) > 2 else e.act()
    try: q = at.row(o.name); y = q[3:5]
    except at.Away as e: y = None
    print(n, o.name, "avant :", first, "après :", y, "liste :", (lo, hi), "défilement :", s.ak_defile)
    ok(f"ligne {n} : montrée en entier", y and y[0] >= lo and y[1] <= hi and (i == 0 or y[1] - y[0] > 15), y)

# les deux boutons d'Animation 2D : bords du bouton relevés sur les captures, en points. Le cadre contient le bouton sans atteindre le deuxième voisin
at.strip = lambda a, n, k, r, x0=0, x1=None: (x0, x1)
for k, fr, en, zh in (("new", (194, 309), (194, 291), (195, 271)), ("onion", (-283, -144), (-256, -144), (-236, -149))):
    want, got = {"fr": fr, "en": en, "zh": zh}[langue.LANGUE], at.cell_bar(k)
    ok(f"cadre « {k} » à la largeur du texte", got[0] <= want[0] + 4 and got[1] >= want[1] - 4 and got[1] - got[0] < want[1] - want[0] + 24, (got, want))
at.home, at.timeline, at.need, at.strip = KEPT; s.ak_defile = 0

# le moteur, battement par battement : chaque leçon s'ouvre, remet en place et mesure chaque étape, puis s'en va sans trace
import time, traceback
B = bpy.data                                            # par attribut : l'essai en anglais traduit les chaînes
data = lambda: {n: sorted(q.name for q in K) for n, K in enumerate((B.scenes, B.objects, B.curves, B.meshes, B.materials, B.actions, B.collections, B.worlds, B.cameras, B.grease_pencils, B.node_groups, B.images, B.workspaces))}
from bl_ext.user_default.nemo_kit import anim2d, anim2d_ops, canvas, depart, viewer
etat.stretch = at.fit = anim2d.zoom_cells = anim2d_ops.zoom_cells = canvas.fit = viewer.set_percent = lambda *_a, **_k: None         # jamais dessinées sans fenêtre, la timeline et la vue ne se déplacent pas : Blender y plante
P.reperes = Sn(**{**vars(reperes), "gesture": lambda *_a: False})
def leçon(c):
    r = P.Lesson(c, bpy.context.window_manager.windows[0]); P.now_on = r
    r.open(); r.make(); w = P.by(r.win); faults = []
    r.phase = "STEP"
    for i, st in enumerate(c.steps):
        for what, f in (("before", st.before), ("measure", st.measure), ("texte", st.text if callable(st.text) else None)):
            try:
                with P.over(w): f and f()
            except Exception as e: faults.append((i + 1, what, repr(e)[:90])); traceback.print_exc()
        try:
            r.i = i; r.seen = 0; r.lay_key = None; r.look_at(time.time() + 1)
        except Exception as e: faults.append((i + 1, "bulle", repr(e)[:90])); traceback.print_exc()
        if not r.bubble or not r.lines: faults.append((i + 1, "bulle vide", ""))
    r.end()
    for _ in range(5):
        if P.now_on is None: break
        r.beat()
    return faults
if bpy.context.window_manager.windows:
    if not reperes.space():                             # un profil neuf : l'espace Motion vient du fichier du kit, comme au premier lancement (depart.py)
        with bpy.data.libraries.load(depart.BLEND) as (_there, here): here.workspaces = [reperes.SPACE]
        here.workspaces[0]["ak_espace"] = True
    was = data()
    for c in C:
        f = leçon(c); left = {k: sorted(set(v) ^ set(was[k])) for k, v in data().items() if v != was[k]}
        ok(f"{c.name} : se déroule et s'efface", not f and not left and P.now_on is None and not P.lessons(), (f, left))
else: ok("une fenêtre pour le moteur", False)
print("FIN")
