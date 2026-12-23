"""Règles, repères, calque voisin, réglages de solide, caméra, image arrêtée."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import rulers, comp
from bpy_extras.view3d_utils import location_3d_to_region_2d
act = lambda: bpy.context.view_layer.objects.active
def ecr(x, y):
    g = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, ((x - 960) / 100, (540 - y) / 100, 0)); return g.x + q.x, g.y + q.y
def coin():
    with vue(): return rulers.inner(bpy.context)
def gl(a, b, **m): return geste(lambda: (lambda p, q: tire(*p, q[0] - p[0], q[1] - p[1], True, **m))(a(), b()))
haut = lambda x: lambda: (ecr(x, 0)[0], G("VIEW_3D", "WINDOW").y + coin()[3] - T.px(8))
gauche = lambda y: lambda: (G("VIEW_3D", "WINDOW").x + coin()[0] + T.px(8), ecr(0, y)[1])
la = lambda x, y: lambda: ecr(x, y)
def op(nom, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(**k)
    return f
gs = lambda: rulers.guides(S())
pres = lambda q, a, v: q[0] == a and abs(q[1] - v) <= 2
noms = lambda: [o.name for o in T.layers(bpy.context)]
Q = [esc, op("add_layer", kind="SOLID"), op("add_layer", kind="RECT"), op("add_layer", kind="ELLIPSE"), lambda: touche("R", oskey=True), rien, rien, lambda: ok("Cmd+R : règles", S().ak_rulers), rien, shot("regles"),
  gl(haut(900), la(900, 300)), lambda: ok("tirer depuis la règle du haut : repère horizontal", len(gs()) == 1 and pres(gs()[0], "y", 300), gs()), gl(gauche(400), la(500, 400)), lambda: ok("depuis la gauche : repère vertical", len(gs()) == 2 and pres(gs()[1], "x", 500), gs()), rien, shot("reperes"),
  gl(la(500, 900), la(700, 900)), lambda: ok("un repère se déplace", any(pres(q, "x", 700) for q in gs()), gs()), gl(la(700, 900), la(847, 900), shift=True), lambda: ok("Maj : valeur ronde", ["x", 850] in gs(), gs()), gl(la(1500, 300), haut(1500)), lambda: ok("rapporté sur la règle : enlevé", len(gs()) == 1, gs()),
  lambda: touche("Z", oskey=True), rien, rien, lambda: ok("Cmd+Z le ramène", len(gs()) == 2, gs()), op("rulers", do="GUIDES"), lambda: ok("repères masqués, pas perdus", not S().ak_show_guides and len(gs()) == 2), op("rulers", do="GUIDES"), op("rulers", do="CLEAR"), lambda: ok("effacés", gs() == []), lambda: touche("R", oskey=True), rien, lambda: ok("Cmd+R les range", not S().ak_rulers),
  lambda: T.pick(bpy.context, [O(noms()[0])]), lambda: touche("DOWN_ARROW", oskey=True), rien, lambda: ok("Cmd+bas : calque d'en dessous", act().name == noms()[1] and len(bpy.context.selected_objects) == 1, act().name), lambda: touche("DOWN_ARROW", oskey=True, shift=True), rien, lambda: ok("Maj : en plus", len(bpy.context.selected_objects) == 2), lambda: touche("UP_ARROW", oskey=True), rien, lambda: ok("Cmd+haut", act().name == noms()[1], act().name),
  lambda: T.pick(bpy.context, [O("Solide")]), op("solid", name="Fond", width=800, height=600, color=(1, .2, 0)), lambda: ok("réglages de solide", act().name == "Fond" and tuple(round(v * 100) for v in act().dimensions[:2]) == (800, 600)), lambda: touche("Y", oskey=True, shift=True), rien, rien, rien, rien, shot("solide"), esc, rien,
  lambda: touche("Y", oskey=True, shift=True, ou="DOPESHEET_EDITOR"), rien, rien, rien, rien, shot("solide2"), esc, rien,
  op("camera"), lambda: ok("caméra", act().type == "CAMERA" and act().data.type == "PERSP" and act().name in noms(), act().name), op("still", filepath=OUT + "/arret.png"), lambda: ok("image enregistrée", os.path.getsize(OUT + "/arret.png") > 1000 and bpy.data.images.load(OUT + "/arret.png").size[0] == 1920)]
deroule(Q, .15)
