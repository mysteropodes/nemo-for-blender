"""Les gestes d'After sur les outils : cadre de texte tiré, forme déplacée avec Espace, double-clic sur un bouton d'outil"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from types import SimpleNamespace as N
from ecran import *
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as l2d
from bl_ext.user_default.nemo_kit import canvas, footage, outils_clic, texte_cadre, viewer
R, at = {}, [rien] * 2
bpy.context.preferences.inputs.mouse_double_click_time = 1000                     # une machine sans carte graphique met plus d'un tiers de seconde entre deux clics
from bl_ext.user_default.nemo_kit import tools
T0 = time.monotonic(); depuis = lambda: round(time.monotonic() - T0, 2)
def espion(tool, event):
    avant, t = list(outils_clic._click), time.monotonic(); oui = outils_clic.twice(tool, event)
    if len(R.get("suivi", ())): print("DIAG bouton reçu", depuis(), tool, event.type, event.value, "| avant", avant[0], round(t - avant[1], 2), "s | double", oui, flush=True)
    return oui
tools.twice = espion
act = lambda: bpy.context.view_layer.objects.active
def ecr(x, y): r = G("VIEW_3D", "WINDOW"); p = l2d(r, r.data, Vector(((x - 960) / 100, (540 - y) / 100, 0))); return r.x + p.x, r.y + p.y
def outil(k):
    def f():
        with vue():
            if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
            bpy.ops.nemo_kit.tool(tool=k)
    return f
def cadre(o):
    bpy.context.view_layer.update(); c = [o.matrix_world @ Vector(v) for v in o.bound_box]
    return [round(v) for v in (min(p.x for p in c) * 100 + 960, 540 - max(p.y for p in c) * 100, max(p.x for p in c) * 100 + 960, 540 - min(p.y for p in c) * 100)]
near = lambda a, b, t=5: len(a) == len(b) and all(abs(x - y) <= t for x, y in zip(a, b))
va = lambda x, y, k="MOUSEMOVE", v="NOTHING", **m: lambda: ev(*ecr(x, y), k, v, **m)
def textes(): return [o for o in S().objects if o.type == "FONT"]
def page(): b = act().data.text_boxes[0]; return [round(act().ak_x), round(act().ak_y), round(b.width * 100), round(b.height * 100)]
def ecrit(t):
    def f():
        with vue(): bpy.ops.font.text_insert(text=t)
    return f
def tourne(a):
    def f():
        with vue(): bpy.ops.nemo_kit.canvas_view(do="SET", value=a)
    return f
def bouton(k, n=2, type="LEFTMOUSE"):
    """Le bouton d'outil cliqué n fois : même chemin que Blender, invoke avec l'événement"""
    def f():
        with vue():
            for _ in range(n):
                e = N(type=type)
                bpy.ops.nemo_kit.tool_twice(tool=k) if outils_clic.twice(k, e) else bpy.ops.nemo_kit.tool(tool=k)
    return f
def image():
    p = OUT + "/uni.png"; im = bpy.data.images.new("uni", 400, 200); im.filepath_raw = p; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
    with vue(): R["img"] = footage.add_image(bpy.context, p)
n0 = lambda: R.update(n=len(S().objects))
Q = [esc, rien, rien, outil("TEXT"), rien, n0, va(400, 300), va(400, 300, "LEFTMOUSE", "PRESS"), va(700, 450), va(1000, 600), va(1000, 600), rien, lambda: ok("le cadre se voit pendant le geste", len(texte_cadre._now) == 4, texte_cadre._now), shot("cadre"),
     va(1000, 600, "LEFTMOUSE", "RELEASE"), *at, lambda: ok("texte ouvert, prêt à taper", bpy.context.mode == "EDIT_TEXT", bpy.context.mode), lambda: ok("le cadre a les mesures tirées", near(page(), [400, 300, 600, 300]), page()), lambda: ok("un seul calque de plus", len(S().objects) == R["n"] + 1),
     ecrit("Un texte assez long pour passer à la ligne tout seul"), *at, shot("texte"), lambda: ok("il passe à la ligne et reste dans la largeur", cadre(act())[2] <= 1005 and cadre(act())[3] - cadre(act())[1] > 150, cadre(act())), lambda: ok("il commence en haut du cadre", 295 <= cadre(act())[1] <= 330, cadre(act())), lambda: touche("ESC"), rien, lambda: ok("Échap termine", bpy.context.mode == "OBJECT"),
     # à l'envers, et vue tournée
     outil("TEXT"), rien, va(1500, 900), va(1500, 900, "LEFTMOUSE", "PRESS"), va(1300, 800), va(1200, 700), va(1200, 700, "LEFTMOUSE", "RELEASE"), *at, lambda: ok("tiré vers le haut et la gauche : pareil", near(page(), [1200, 700, 300, 200]), page()), lambda: touche("ESC"), rien,
     outil("TEXT"), rien, n0, va(300, 800), va(300, 800, "LEFTMOUSE", "PRESS"), va(500, 900), va(600, 950), rien, lambda: touche("ESC"), *at, va(600, 950, "LEFTMOUSE", "RELEASE"), rien, lambda: ok("Échap pendant le geste : rien n'est créé, le cadre s'efface", len(S().objects) == R["n"] and not texte_cadre._now, (len(S().objects), R["n"])),
     va(300, 800), va(300, 800, "LEFTMOUSE", "PRESS"), va(300, 800, "LEFTMOUSE", "RELEASE"), *at, lambda: ok("un simple clic : texte sans cadre", bpy.context.mode == "EDIT_TEXT" and page()[2:] == [0, 0], page()), lambda: touche("ESC"), rien,
     tourne(.5), *at, outil("TEXT"), rien, lambda: ok("la vue est tournée", canvas.turned(A("VIEW_3D").spaces.active.region_3d)), va(1300, 200), va(1300, 200, "LEFTMOUSE", "PRESS"), va(1500, 300), va(1700, 400), va(1700, 400), rien, shot("cadre_tourne"), va(1700, 400, "LEFTMOUSE", "RELEASE"), *at,
     lambda: ok("vue tournée : le cadre reste d'aplomb dans la compo", near(page(), [1300, 200, 400, 200]), page()), lambda: touche("ESC"), rien, tourne(0), *at,
     # Espace pendant qu'on trace
     outil("RECT"), rien, va(200, 200), va(200, 200, "LEFTMOUSE", "PRESS"), va(300, 260), va(400, 300), rien, va(400, 300, "SPACE", "PRESS"), va(500, 400), va(600, 500), rien, lambda: ok("Espace tenue : la forme se déplace, sa taille reste", near(cadre(act()), [400, 400, 600, 500]), cadre(act())), va(600, 500, "SPACE", "RELEASE"), va(700, 600), va(700, 600), rien,
     lambda: ok("Espace relâchée : la taille reprend", near(cadre(act()), [400, 400, 700, 600]), cadre(act())), va(700, 600, "LEFTMOUSE", "RELEASE"), rien, lambda: ok("et la lecture n'est pas partie", not W().screen.is_animation_playing),
     # double-clic sur les boutons
     lambda: T.pick(bpy.context, []), n0, bouton("ELLIPSE", 1), rien, lambda: ok("un clic sur le bouton : rien n'est créé", len(S().objects) == R["n"]), lambda: outils_clic._click.__setitem__(0, ""), bouton("ELLIPSE"), *at, lambda: ok("deux clics : une ellipse aux mesures de la compo", len(S().objects) == R["n"] + 1 and near(cadre(act()), [0, 0, 1920, 1080]), cadre(act())), shot("ellipse"),
     n0, lambda: T.pick(bpy.context, []), bouton("RECT", 2, "Q"), rien, lambda: ok("la touche Q tapée deux fois ne crée rien", len(S().objects) == R["n"]),
     image, rien, lambda: (setattr(R["img"], "ak_x", 700), setattr(R["img"], "ak_y", 400), T.pick(bpy.context, [R["img"]])), rien, bouton("RECT"), *at, lambda: ok("image choisie : le masque a les mesures de l'image", act() != R["img"] and near(cadre(act()), cadre(R["img"])), (act().name, cadre(act()), cadre(R["img"]))),
     lambda: A("VIEW_3D").spaces.active.region_3d.__setattr__("view_camera_zoom", 40), rien, bouton("ZOOM"), *at, lambda: ok("Zoom deux fois : 100 %", (lambda: [vue().__enter__(), abs(viewer.percent(bpy.context) - 100) < 1][1])()), bouton("HAND"), *at, lambda: ok("Main deux fois : toute la compo se voit", (lambda a, b, r: a[0] >= r.x and b[0] <= r.x + r.width)(ecr(0, 1080), ecr(1920, 0), G("VIEW_3D", "WINDOW")))]
# les vrais boutons, à la souris : places relevées sur une capture de 1800 x 1100
def encore():
    """Deux clics d'affilée, même si la machine met plus d'une seconde à les jouer"""
    outils_clic._click[1] = time.monotonic(); print("DIAG encore", depuis(), outils_clic._click[0], flush=True)
def bouton_vrai(y, n=2):
    def f():
        k = W().width / 1800; R["suivi"] = [1]; print("DIAG vise", y, depuis(), W().width, W().height, flush=True); return [lambda: ev(338 * k, W().height - y * k)] + [encore, lambda: (print("DIAG clic envoyé", depuis(), flush=True), clic(338 * k, W().height - y * k))] * n + [rien]
    return geste(f)
Q += [lambda: outils_clic._click.__setitem__(0, ""), lambda: T.pick(bpy.context, []), lambda: A("VIEW_3D").spaces.active.region_3d.__setattr__("view_camera_zoom", 40), rien, bouton_vrai(137), *at, lambda: ok("vrai bouton Zoom, deux clics : 100 %", (lambda: [vue().__enter__(), abs(viewer.percent(bpy.context) - 100) < 1][1])()),
      bouton_vrai(106), *at, lambda: ok("vrai bouton Main, deux clics : tout se voit", ecr(0, 1080)[0] >= G("VIEW_3D", "WINDOW").x, ecr(0, 1080)), n0, bouton_vrai(267, 1), *at, lambda: ok("vrai bouton Forme, un clic : rien", len(S().objects) == R["n"], len(S().objects) - R["n"]), lambda: outils_clic._click.__setitem__(0, ""),
      bouton_vrai(267), *at, lambda: ok("vrai bouton Forme, deux clics : une forme aux mesures de la compo", len(S().objects) == R["n"] + 1 and near(cadre(act()), [0, 0, 1920, 1080]), (len(S().objects) - R["n"], cadre(act()))), shot("boutons")]
deroule(Q, .07)
