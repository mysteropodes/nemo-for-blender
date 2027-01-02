"""Ce que les essais de l'aperçu ont en commun : comparer l'image gardée à la vue, au pixel"""
from ecran import *
import numpy as np, gpu, time
from bl_ext.user_default.nemo_kit import apercu_garde as AG, apercu_cles as AC, apercu_image as AI, apercu_lecture as AL, apercu_moteur, apercu_peint as AP, apercu_son as SON, canvas, film_garde, fusion_vue
C = {}
AG.reglages().apercu_disque = False                  # chaque essai part de rien ; le disque a les siens : t_apercu_disque.py et t_apercu_rouvre.py
def recadre():
    with vue(): canvas.fit(bpy.context)
def lu(n):
    i = bpy.data.images.load(OUT + "/" + n + ".png", check_existing=False); i.colorspace_settings.name = "Non-Color"; w, h = i.size; p = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i); return p.reshape(h, w, 4)[..., :3]
def dessine(n):
    with bpy.context.temp_override(window=W()): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=n)
def photo(n):
    with bpy.context.temp_override(window=W()): bpy.ops.screen.screenshot(filepath=OUT + "/" + n + ".png")
def peinte(n, max_=25):
    """Une photo de la vue une fois ses calques peints : sans carte graphique, ceux d'un projet neuf mettent plusieurs secondes à venir. Les bords, eux, frémissent toujours un peu d'un dessin à l'autre"""
    photo(n); a = lu(n); calme = 0; C["bruit"] = []
    for i in range(max_):
        dessine(30); photo(n); b = lu(n)                # relire une photo relance le lissage de la vue : 16 dessins au moins
        if a.shape == b.shape and (np.abs(a - b).max(2) * 255 > 40).mean() < 1e-3 and zone(b).std() > .02: calme += 1       # une vue toute unie n'a pas encore ses calques
        else: calme = 0
        if a.shape == b.shape: C["bruit"] = [*C.get("bruit", [])[-5:], float(np.abs(flou(zone(a) - zone(b))).max() * 255)]      # ce que deux photos de la même vue s'écartent
        a = b
        if calme >= (3 if logiciel() else 1): break
    print("INFO vue peinte", n, "au bout de", i + 1, "photos ; entre deux photos, lissé", [round(q, 1) for q in C.get("bruit", [])], flush=True)
def _force():
    k = C.get("montre")
    if k and bpy.context.region == G("VIEW_3D", "WINDOW"): AP.montre(k[0], S(), AP.ici(bpy.context))      # le chemin de la lecture, pas un raccourci
bpy.types.SpaceView3D.draw_handler_add(_force, (), "WINDOW", "POST_PIXEL")
def pause(): C["repos"] = C.get("repos", AG.REPOS); AG.REPOS = 1e9; AG._vie["couvre"] = None
def reprend(): AG.REPOS = C.pop("repos", .6); C["montre"] = None
def carte(): p = AG.plan(S()); return p and p[1]
def zone(img):
    """Le cadre de la compo dans une capture, sans son bord d'un pixel"""
    r = G("VIEW_3D", "WINDOW"); k = img.shape[1] / W().width; x, y, w, h = AI.cadre(S(), AI.place(S())); return img[int((r.y + y + 2) * k):int((r.y + y + h - 2) * k), int((r.x + x + 2) * k):int((r.x + x + w - 2) * k)]
def flou(m, k=5):
    """Moyenne par carrés de k points : le frémissement d'un bord s'y annule ; une image fausse, ou décalée d'un seul point, y ressort"""
    c = np.cumsum(np.cumsum(np.pad(m.astype(np.float64), ((1, 0), (1, 0), (0, 0))), 0), 1); return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / k / k
def ecart(a, b, q, max_=.15, bords=False):
    """Part des points qui diffèrent de plus de 16 niveaux sur 255, en %. bords : une page de texte frémit partout à ses bords d'un lissage à l'autre ; une image fausse, elle, s'écarte franchement quelque part (deux dessins de la même vue diffèrent déjà de .7 en moyenne, et de .3 à .9 % des points)"""
    x, y = zone(lu(a)), zone(lu(b)); print("INFO COULEUR", q, *[(z.mean((0, 1)) * 255).round(1).tolist() for z in (x, y)], x.shape, flush=True)
    d = np.abs(x - y).max(2) * 255; part = float((d > 16).mean() * 100); net = float(np.abs(flou(x - y)).max() * 255)       # mesuré le 24/12 : 8 à 12 pour deux lissages de la même vue, 47 décalée d'un point, 217 pour une autre image. Du moteur 2D à la vue de Blender : 15 à 17 sur une page de texte, d'où 24, comme dans t_apercu_moteur
    seuil = 40 if logiciel() else min(40, max(24 if apercu_moteur.permis(S()) else 16, 1.2 * max(C.get("bruit") or [0])))      # sans carte graphique, 4 échantillons : deux photos de la même vue s'écartent déjà de 20 à 34. Jamais plus de 40 : un point de décalage donne 47 à 58, une autre image 78 et plus
    print("INFO ÉCART", q, "seuil", round(seuil, 1), "moyen", round(float(d.mean()), 3), "max", round(float(d.max())), "> 2 :", round(float((d > 2).mean() * 100), 3), "% > 16 :", round(part, 3), "% lissé", round(net, 1), flush=True); ok("gardée = vue, " + q, (part <= max_ or part < .5 and d.max() < 40 and d.mean() < 1.6 or bords and d.max() < 48 and d.mean() < 1.6 or net < seuil), (part, "moyen", round(float(d.mean()), 2), "max", round(float(d.max())), "lissé", round(net, 1), *[(z.mean((0, 1)) * 255).round().tolist() for z in (x, y)])); return part
def comparaison(f, q="", max_=.15):
    """Les étapes : la vue vivante à l'image f, bien lissée, puis l'image gardée pour elle"""
    n = f"{q or 'image'}_{f}".replace(" ", "_"); v = {}
    def va():
        pause(); sp = A("VIEW_3D").spaces.active; v["s"] = sp.overlay.show_overlays, sp.show_gizmo; sp.overlay.show_overlays = sp.show_gizmo = False; S().frame_set(f); A("VIEW_3D").spaces.active.region_3d.view_camera_zoom += 5; A("VIEW_3D").tag_redraw()       # une vue neuve : après un simple changement d'image, celle des modes de fusion garde des bords non lissés
    def vivante(): A("VIEW_3D").tag_redraw(); dessine(30); peinte("v_" + n)
    def gardee():
        K = carte(); t = AG.RESERVE.prend(K[f]) if K else None; ok(f"image {f} gardée ({q})", t is not None)
        if t is not None: C["montre"] = t, AI.cadre(S(), AI.place(S())); G("VIEW_3D", "WINDOW").tag_redraw(); dessine(2); photo("g_" + n); ecart("v_" + n, "g_" + n, f"{q} {f}", max_)
        C["montre"] = None; sp = A("VIEW_3D").spaces.active; sp.overlay.show_overlays, sp.show_gizmo = v["s"]
    return [va, rien, rien, rien, recadre, rien, rien, quand(lambda: not fusion_vue._view or fusion_vue._view.get("fine") and not fusion_vue._view.get("stale"), 2, 20), rien, vivante, gardee, reprend]

def chrono(m, n, k):
    """Compte le temps passé dans une fonction du kit"""
    f = getattr(m, n)
    def g(*a, **q):
        t = time.perf_counter()
        try: return f(*a, **q)
        finally: x = C.setdefault("chrono", {}).setdefault(k, [0, 0]); x[0] += 1; x[1] += time.perf_counter() - t
    setattr(m, n, g)
def memoire(q=""):
    """Ce que Blender tient en mémoire, en Mo : ce qui monte sans fin finit par l'arrêter"""
    import subprocess
    if sys.platform != "win32": print("INFO MÉMOIRE", q, int(subprocess.run(["ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True, text=True).stdout or 0) // 1024, "Mo", len(bpy.data.scenes), "scènes", len(bpy.data.objects), "objets", len(bpy.data.materials), "matières", len(bpy.data.images), "images", flush=True)
def chronos(): print("INFO CHRONO", {k: (n, round(t * 1000 / n, 1)) for k, (n, t) in C.get("chrono", {}).items()}, flush=True); C["chrono"] = {}
# ---------------------------------------------------------------- chercher une image fausse
def pixels(t):
    b = t.read(); b.dimensions = t.width * t.height * 4; return np.frombuffer(b, np.uint8).reshape(t.height, t.width, 4)[..., :3].astype(int)
def prises(F, n=16):
    """{image: ses points}, calculées à neuf, sans la réserve"""
    s = S(); q = AI.permis(s); out = {}
    if not q: return None
    with AI.ailleurs(s, q[0]):
        for f in F:
            r = AI.prend(s, q[0], f, n)
            if r: out[f] = pixels(r[0])
    return out
def ech(n=16):
    """Sans carte graphique, un échantillon par image : la comparaison reste juste, les deux côtés en ont autant"""
    return 1 if logiciel() else n
def remplis(n=16, F=None):
    """Garde toute la zone, tout de suite. F : sans carte graphique, seulement ces images-là ; les autres sont dites gardées, leur clé suffit au compte"""
    s = S(); p = AG.plan(s); n = ech(n); C.setdefault("dites", set())
    if not p: return 0
    with AI.ailleurs(s, p[0]):
        for f, k in p[1].items():
            if F and logiciel() and f not in F: C["dites"].add(k)
            elif k not in AG.RESERVE: AG.fait(s, p[0], f, k, n)
    return len(p[1])
def bonnes(p): return sum(k in AG.RESERVE or k in C.get("dites", ()) for k in p[1].values()) if p else 0
def calme():
    """Laisse finir ce que Blender et le kit ont à faire"""
    S().view_layers[0].update(); dessine(1)
def reduite(a, w=160, h=90):
    """Moyenne par grandes cases, au point près et à la fraction de point : deux images de la même compo prises à deux zooms y sont pareilles, une image fausse n'y est pas"""
    a = a.astype(np.float64)
    for n in (h, w):
        c = np.concatenate([np.zeros((1, *a.shape[1:])), np.cumsum(a, 0)]); e = np.linspace(0, len(a), n + 1); i = np.minimum(e.astype(int), len(a) - 1); t = (e - i)[:, None, None]
        q = c[i] * (1 - t) + c[i + 1] * t; a = ((q[1:] - q[:-1]) * n / len(a)).transpose(1, 0, 2)
    return a
def garde_image(n, a):
    i = bpy.data.images.new("essai", a.shape[1], a.shape[0]); i.pixels.foreach_set(np.dstack([a / 255, np.ones(a.shape[:2])]).astype(np.float32).ravel()); i.filepath_raw, i.file_format = OUT + "/" + n.replace(" ", "_").replace("'", "") + ".png", "PNG"; i.save(); bpy.data.images.remove(i)
def verdict(q, F, n=16):
    """Après un changement : parmi les images encore dites bonnes, une seule qui ne l'est plus est un échec"""
    s = S(); p = AG.plan(s)
    if not p: ok("pas d'aperçu, " + q, True, p); return None
    K = [f for f in F if p[1].get(f) in AG.RESERVE]; film_garde.RESERVE.vide(); vrai = prises(K, ech(n)) if K else {}; faux = []      # à neuf, les compos filmées aussi
    for f in vrai:
        g = pixels(AG.RESERVE.prend(p[1][f])); d = abs(g - vrai[f]).max(2) if g.shape == vrai[f].shape else abs(reduite(g) - reduite(vrai[f])).max(2)      # gardée à un autre zoom
        m = max(24, 255 * 160 / min(g.shape[1], vrai[f].shape[1])) if logiciel() and g.shape != vrai[f].shape else 24      # à un échantillon, un bord tombe sur un point entier : à deux zooms, il peut s'écarter d'un point dans sa case
        if (d > m).sum() > 12: faux.append((f, int((d > m).sum()), int(d.max()))); garde_image(f"{q}_{f}_neuve", vrai[f]); garde_image(f"{q}_{f}_gardee", g)
    bon = bonnes(p); ok("jamais fausse, " + q, not faux, f"gardées {bon}/{len(p[1])} {faux}"); return bon
