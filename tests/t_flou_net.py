"""Le flou de mouvement allumé sur la compo, éteint sur tous les calques : rien ne doit changer, ni sur une clé de texte, ni sur une entrée, ni dans un dossier remappé. PARTIE = un cas"""
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
exec(open(os.environ["AK_TESTS"] + "/t_gros_projet.py").read().split("t0 = time.time()")[0])
from bl_ext.user_default.nemo_kit import expr_commandes
def rang(): a = lay("RECT", "Rang", (1, 0, 0), s=.3); b = lay("RECT", "Rang 2", (0, 1, 0), x=.3, y=-.3, s=.3); tri(); index.key(b, 0, 1); index.key(b, 25, 4); index.key(b, 50, 1)
def echo(): o = lay("ELLIPSE", "Traînée", (.8, .4, 1), s=.05); cles(o, "location", (0, (-3.5, 1.9, 0)), (60, (3.5, 1.6, 0))); effet(o, "echo")
def compteur(): c = lay("TEXT", "Compteur", s=.8); expr_commandes.put(c, exprs.TEXT, 'Math.round(time * 60) + " %"')
def entrees(): plage(lay("RECT", "a", s=.3), 25, 49); o = lay("RECT", "b", (0, 1, 0), x=1, s=.2); o.keyframe_insert("ak_visible", frame=0) if False else None; plage(o, 0, 24); cles(o, "location", (0, (0, 0, 0)), (74, (2, 0, 0)))
E_ = [video, grille, remappe, imbrique, matte, textes, compteur, expressions, parents, membre, traces, dessin, modes, rang, echo, entrees]; G = (12, 24, 25, 26, 40, 50, 51)
for f in E_:
    if os.environ.get("PARTIE", f.__name__) not in f.__name__: continue
    compo(480, 270, (.02, .02, .02)); sc.frame_end = 74; sc.render.use_motion_blur = False
    try: f()
    except Exception: traceback.print_exc()
    tri(); exprs.settle(); mp.now(sc); im = sc.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"; I = {}
    for m in (False, True):
        sc.render.use_motion_blur = m; C.view_layer.update()
        for q in G: sc.frame_set(q); sc.render.filepath = f"{D}/n_{f.__name__}_{q}_{int(m)}.png"; bpy.ops.render.render(write_still=True); i = bpy.data.images.load(sc.render.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"; v = np.array(i.pixels[:]).reshape(270, 480, 4)[::-1]; bpy.data.images.remove(i); I[q, m] = v[..., :3] * v[..., 3:]
    B = {q: round(float((np.abs(I[q, False] - I[q, True]).max(2) > .1).mean() * 100), 3) for q in G}; ok("net : " + f.__name__, max(B.values()) < .02, {q: v for q, v in B.items() if v >= .02} or "")
if os.environ.get("PARTIE") == "textes":
    sc.render.motion_blur_shutter = 1.0; p = rendu("net_360", 25); a = {p(x, 135)[0] for x in range(100, 380)}; sc.render.use_motion_blur = False; q = rendu("net_0", 25); n = sum(abs(p(x, y)[0] - q(x, y)[0]) > 40 for x in range(0, 480, 3) for y in range(0, 270, 3)); ok("obturateur grand ouvert : un seul mot sur la clé", n < 12, n)
print("FIN")
