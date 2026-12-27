"""Double-clic sur une forme avec l'outil Sélection : ses points apparaissent, se tirent, s'ajoutent à la sélection, s'enlèvent, et la flèche ordinaire revient."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import nuls_points_ui, outil_actif, pen_points, points_trace, tools, trace
from bpy_extras.view3d_utils import location_3d_to_region_2d
C = lambda: bpy.context
Z = {}
sel = points_trace.sel
def vu(f):
    with vue(): return f()
outil = lambda k: lambda: vu(lambda: bpy.ops.nemo_kit.tool(tool=k))
en_main = lambda: vu(lambda: outil_actif.current(C()))
def ecr(x, y):
    g = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, ((x - 960) / 100, (540 - y) / 100, 0)); return g.x + q.x, g.y + q.y
def glisse(x0, y0, x1, y1, **m): return geste(lambda: (lambda a, b: tire(*a, b[0] - a[0], b[1] - a[1], **m))(ecr(x0, y0), ecr(x1, y1)))
def pt(x, y, **m): return geste(lambda: [lambda: ev(*ecr(x, y), **m), rien, lambda: clic(*ecr(x, y), **m), rien])
def cle(k, x=960, y=1000, **m): return geste(lambda: [lambda: (commande(*ecr(x, y), k) if m.get("cmd") else clic(*ecr(x, y), k, **m)), rien, rien])
def forme(nom, kind, x0, y0, x1, y1):
    def f():
        o = tools.new_shape(C(), kind); tools.write_shape(o.data, kind, (x1 - x0) / 100, (y1 - y0) / 100)
        o.location.x, o.location.y = ((x0 + x1) / 2 - 960) / 100, (540 - (y0 + y1) / 2) / 100
        Z[nom] = o.name; bpy.ops.ed.undo_push(message=nom)
    return lambda: vu(f)
def double():
    """Blender ne sait pas simuler un double-clic : sa commande, sur le calque que le premier clic a choisi"""
    vu(lambda: bpy.ops.nemo_kit.edit_text("INVOKE_DEFAULT"))
def P(nom, s=0):
    """Les points du tracé, en points de la compo"""
    o = O(Z[nom]); L = [o.matrix_world @ p[0] for p in pen_points.read(o.data)[s]["pts"]]; return [(round(q.x * 100 + 960), round(540 - q.y * 100)) for q in L]
def pres(a, b, e=2): return len(a) == len(b) and all(abs(u - v) <= e for p, q in zip(a, b) for u, v in zip(p, q))
def note(k, f): return lambda: Z.update({k: f()})
rien_choisi = lambda: [o.name for o in C().view_layer.objects.selected]
QUATRE = [(1200, 300), (400, 300), (400, 800), (1200, 800)]
Q = [esc, rien, forme("rect", "RECT", 400, 300, 1200, 800), forme("rond", "ELLIPSE", 1400, 300, 1800, 700), lambda: T.pick(C(), [O(Z["rect"])]), outil("SELECT"), rien,
  lambda: ok("au départ : la flèche, et quatre points", en_main() == "SELECT" and pres(P("rect"), QUATRE), P("rect")),
  double, rien, rien, lambda: ok("double-clic : les points, sans la plume, et le calque reste choisi", en_main() == "TRACE" and sel["o"] == Z["rect"] and rien_choisi() == [Z["rect"]], en_main()), shot("ouvert"),
  # un point, une poignée, un bord
  glisse(1200, 300, 1300, 200), lambda: ok("tirer un point : lui seul bouge", pres(P("rect"), [(1300, 200), *QUATRE[1:]]) and sel["pts"] == {(0, 0)}, P("rect")), note("place", lambda: tuple(O(Z["rect"]).location)), shot("point_tire"),
  glisse(400, 550, 300, 550), lambda: ok("tirer un bord : ses deux points", pres(P("rect"), [(1300, 200), (300, 300), (300, 800), (1200, 800)]), P("rect")),
  pt(1300, 200, alt=True), lambda: ok("Alt+clic : l'angle devient une courbe", pen_points.read(O(Z["rect"]).data)[0]["pts"][0][3] and pen_points.drawn(pen_points.read(O(Z["rect"]).data)[0], 0, pen_points.read(O(Z["rect"]).data)[0]["pts"][0][2])), shot("poignees"),
  note("av", lambda: [v.copy() for v in pen_points.read(O(Z["rect"]).data)[0]["pts"][0][:3]]),
  geste(lambda: (lambda a: tire(*a, 0, 40))((lambda q: ecr(q.x * 100 + 960, 540 - q.y * 100))(O(Z["rect"]).matrix_world @ Z["av"][2]))),
  lambda: (lambda b, a: ok("tirer une poignée : le point ne bouge pas, l'autre côté suit", (b[0] - a[0]).length < 1e-4 and (b[2] - a[2]).length > .1 and (b[1] - a[1]).length > .02, [tuple(v) for v in b]))(pen_points.read(O(Z["rect"]).data)[0]["pts"][0][:3], Z["av"]),
  # plusieurs points
  pt(300, 300), pt(300, 800, shift=True), lambda: ok("Maj+clic : un point de plus", sel["pts"] == {(0, 1), (0, 2)}, sel["pts"]), glisse(300, 300, 350, 300), lambda: ok("les points choisis partent ensemble", pres(P("rect")[1:3], [(350, 300), (350, 800)]), P("rect")),
  pt(350, 800), lambda: ok("un clic sur l'un d'eux : lui seul", sel["pts"] == {(0, 2)}, sel["pts"]),
  glisse(250, 700, 1250, 900), lambda: ok("un rectangle : les points qu'il contient", sel["pts"] == {(0, 2), (0, 3)}, sel["pts"]), shot("rectangle"),
  cle("DOWN_ARROW", 700, 550, shift=True), lambda: ok("les flèches déplacent les points choisis, pas le calque", pres(P("rect")[2:], [(350, 810), (1200, 810)]) and tuple(O(Z["rect"]).location) == Z["place"], (P("rect"), tuple(O(Z["rect"]).location))),
  pt(700, 550), lambda: ok("clic dans la forme : plus de point choisi, on reste dans le tracé", not sel["pts"] and en_main() == "TRACE"),
  cle("DEL", 700, 550), lambda: ok("Suppr sans point choisi : le calque reste", Z["rect"] in bpy.data.objects and en_main() == "TRACE"),
  cle("A", 700, 550, cmd=True), lambda: ok("Cmd+A : tous les points", len(sel["pts"]) == 4, sel["pts"]),
  # clic droit, suppression, annulation
  lambda: vu(lambda: (lambda x, y, g: Z.update(prend=nuls_points_ui.take(C(), x - g.x, y - g.y), nuls=nuls_points_ui.chosen(C(), O(Z["rect"]))))(*ecr(350, 300), G("VIEW_3D", "WINDOW"))), lambda: ok("clic droit sur un point : le menu des nuls le connaît", Z["prend"] and Z["nuls"] == [0, 1, 2, 3], (Z["prend"], Z["nuls"])),
  pt(1200, 810), cle("DEL", 700, 550), lambda: ok("Suppr : le point part, le calque reste", len(P("rect")) == 3 and en_main() == "TRACE", P("rect")),
  lambda: vu(lambda: bpy.ops.ed.undo()), rien, rien, lambda: ok("annuler le rend", len(P("rect")) == 4, P("rect")),
  # un tracé animé : une clé
  lambda: (setattr(S(), "frame_current", 1), trace.key(O(Z["rect"]), 1), S().frame_set(20)), rien, glisse(350, 300, 350, 200), lambda: ok("tracé animé : une clé de plus, ici", [round(k.co.x) for k in trace.curve(O(Z["rect"])).keyframe_points] == [1, 20], [round(k.co.x) for k in trace.curve(O(Z["rect"])).keyframe_points]),
  # sortir
  cle("ESC", 700, 550), lambda: ok("Échap : d'abord les points", not sel["pts"] and en_main() == "TRACE", (sel["pts"], en_main())), cle("ESC", 700, 550), lambda: ok("Échap encore : la flèche", en_main() == "SELECT" and rien_choisi() == [Z["rect"]], en_main()), shot("sorti"),
  double, rien, rien, pt(1600, 500), rien, lambda: ok("clic à côté, sur un autre calque : il est choisi, avec la flèche", en_main() == "SELECT" and rien_choisi() == [Z["rond"]], (en_main(), rien_choisi())),
  double, rien, rien, lambda: ok("l'ellipse s'ouvre aussi", en_main() == "TRACE" and sel["o"] == Z["rond"]), shot("ellipse"), lambda: T.pick(C(), [O(Z["rect"])]), quand(lambda: en_main() == "SELECT", max=60), lambda: ok("choisir un autre calque dans la timeline : la flèche revient", en_main() == "SELECT" and not sel["o"], en_main()),
  outil("PEN"), rien, double, rien, lambda: ok("avec la plume en main, on garde la plume", en_main() == "PEN", en_main()),
  outil("SELECT"), rien, double, rien, rien, cle("A", 700, 550, cmd=True), cle("DEL", 700, 550), rien, lambda: ok("tous les points supprimés : la forme part, la flèche revient", Z["rect"] not in bpy.data.objects and en_main() == "SELECT", en_main()),
  lambda: T.pick(C(), [O(Z["rond"])]), rien, double, rien, rien, cle("V", 700, 550), lambda: ok("V : la flèche", en_main() == "SELECT", en_main()), lambda: ok("rien de cassé dans les en-têtes", not skin._error, skin._error)]
deroule(Q, .05)
