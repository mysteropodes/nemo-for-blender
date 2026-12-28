"""La liste des modes de fusion montre dans la compo le mode sous la souris, sans rien écrire dans le projet. Vrais gestes, vrai menu.
Le témoin est Blender lui-même : le mode qu'un clic donne doit être celui que la compo montrait.
PARTIE = liste (colonne Mode de la timeline), volet (le champ Mode des propriétés), calque (la ligne du menu Calque, deux calques choisis), dossier, ou basse (fenêtre trop basse : deux colonnes)"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import modes_survol as MS, panes
P = os.environ.get("PARTIE", "liste")
F = lambda: bpy.context.preferences.system.ui_scale
def pose():
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=480, height=270, fps=25, seconds=2, color=(.05, .06, .08), mode="2D")
    S().eevee.taa_samples = 4
    ajoute("SOLID", color=(.35, .12, .5)); b = ajoute("RECT", color=(.9, .45, .1)); b.name = "Fondu"; sel(b)
    if P == "dossier":
        with vue(): bpy.ops.nemo_kit.folder(do="NEW")
        ajoute("ELLIPSE", color=(.1, .7, .9)); sel(precomp.ctl(porte()))
    if P == "calque": [o.select_set(True) for o in S().objects if o.get("ak_calque")]
    if P == "basse": bpy.context.preferences.view.ui_scale = 1.5
def img(n): lisse(); C[n] = vu()[0]
def porte(): return next(k for k in S().collection.children_recursive if precomp.ctl(k)) if P == "dossier" else O("Fondu").active_material      # ce qui porte le mode
def etat(): m = porte(); return m.ak_mode, "ak_fusion" in m
def ecart(a, b): return float(np.abs(C[a] - C[b]).max() * 255)
def vus(): return set(fusion_vue.ESSAI.values())


# ---------------------------------------------------------------- ouvrir la liste, aller sur un mode
def champ():
    """Le champ Mode des propriétés : la souris le cherche autour de sa place habituelle, et Blender dit quel bouton est dessous"""
    C.setdefault("pas", 0)
    if C["pas"]:
        x, y = C["champ"]; a = next((a for a in W().screen.areas if a.x <= x < a.x + a.width and a.y <= y < a.y + a.height), None)
        d = next((d for q in ("UI", "WINDOW") if a for d in [dessous(a.type, q)] if "mode_liste" in d), "")
        if d: print("INFO champ Mode", C["champ"], C["pas"], flush=True); C["pas"] = 0; return
    n = C["pas"]; C["pas"] += 1
    if n > 80: ok("le champ Mode est dans les propriétés", False, n); shot("pas_de_champ")(); return
    C["champ"] = W().width - 124 * F(), W().height - (326 + 8 * ((n + 1) // 2) * (1 if n % 2 else -1)) * F(); ev(*C["champ"]); return ATTENDS
def ouvre():
    C["etat"] = etat()
    if P in ("liste", "basse"):
        r = G("DOPESHEET_EDITOR", "CHANNELS"); x0, y = ligne("Fondu"); C["ou"] = x0 + skin.cols(r)["mode"] + 20, y; clic(*C["ou"])
    elif P == "volet": C["ou"] = C["champ"]; clic(*C["ou"])
    else:
        C["ou"] = W().width * .5, W().height * .5; ev(*C["ou"])
        with vue(): bpy.ops.nemo_kit.mode_liste("INVOKE_DEFAULT")      # la ligne « Mode de fusion… » du menu Calque
def bouge(dx, dy): return lambda: ev(C["ou"][0] + dx, C["ou"][1] + dy)
def y_de(k):
    """Le milieu de la ligne de ce mode, trouvé en balayant le menu"""
    x, y, w, h = MS._m["rect"]; m = MS.mesures(); L = [(i, j) for i in (x + w * .25, x + w * .7) for j in range(y, y + h) if (MS.ligne(MS._m["rect"], MS._m["cols"], i, j, m) or ("",))[0] == k]
    return L[len(L) // 2] if L else None
def survole(k):
    def f():
        q = C["la"] = y_de(k) if MS._m.get("rect") else None; ok("le menu dit où est " + k, q, MS._m.get("rect"))
        if q: ev(q[0], q[1] - 1)
    def g(): ev(*C["la"]) if C["la"] else None
    def h(): ok("survolé, montré, " + k, vus() == {k}, fusion_vue.ESSAI); ok("rien n'est écrit dans le projet, " + k, etat() == C["etat"], etat())
    return [f, g, rien, h]
def clique(k): return [*entree, *survole(k), lambda: clic(*C["la"]), rien, lambda: ok("le clic donne le mode montré, " + k, etat() == (k, True) and not vus(), (etat(), vus()))]
def au_clavier(k): return lambda: [ev(*C["la"], k, "PRESS"), ev(*C["la"], k, "RELEASE")]
def montre(k): ok("la compo a changé, " + k, ecart("avant", k) > 5, ecart("avant", k))
def rendu_a(): ok("la compo revient comme avant", not vus() and ecart("avant", "apres") < 1 and etat() == C["etat"], (vus(), ecart("avant", "apres"), etat()))
def ferme(): L = [m.bl_idname for m in W().modal_operators if "mode_survol" in m.bl_idname]; ok("l'écoute est finie", not MS._m and not L, (MS._m, L))
def loin(n): return lambda: ev(C["la"][0] + n, C["la"][1])
def annule_un():
    with vue(): bpy.ops.ed.undo()
I = lambda n: (lambda: img(n))
arrive = [bouge(3, -2), bouge(3, -30), bouge(3, -60)]
debut_volet = [lambda: panes.show(bpy.context, "Propriétés", "R"), rien, rien] if P == "volet" else []         # un essai d'avant peut avoir laissé un autre onglet devant
approche = [champ] if P == "volet" else []
entree = [*approche, ouvre, rien, *arrive, rien]
debut_ = [pose, cadre, rien, rien, *debut_volet, *approche, shot("champ"), lambda: [bpy.ops.ed.undo_push(message="départ")], I("avant")]
if P == "liste":
    L = [*debut_, *entree, *survole("MULTIPLY"), I("MULTIPLY"), lambda: montre("MULTIPLY"), *survole("DIFFERENCE"), I("DIFFERENCE"), lambda: montre("DIFFERENCE"), shot("difference"), *survole("SILHOUETTE_LUMA"),
         au_clavier("UP_ARROW"), rien, lambda: ok("la flèche change aussi de mode", vus() == {"SILHOUETTE_ALPHA"}, vus()), au_clavier("ESC"), rien, I("apres"), rendu_a, ferme,
         *entree, *survole("SCREEN"), loin(700), rien, lambda: ok("la souris sort : plus d'essai", not vus(), vus()), loin(720), loin(760), loin(740), rien, I("apres"), rendu_a, ferme,
         *clique("DIFFERENCE"), I("choisi"), lambda: ok("choisi = montré", ecart("DIFFERENCE", "choisi") < 1, ecart("DIFFERENCE", "choisi")), lambda: ev(900, 800), rien, ferme, annule_un, rien, lambda: ok("une seule annulation", etat()[0] == "NORMAL", etat()),
         *clique("DISSOLVE"), *clique("SILHOUETTE_LUMA")]
elif P == "dossier":
    L = [*debut_, *entree, *survole("DIFFERENCE"), I("DIFFERENCE"), lambda: montre("DIFFERENCE"), lambda: clic(*C["la"]), rien, I("choisi"), lambda: ok("choisi = montré, un dossier", etat()[0] == "DIFFERENCE" and ecart("DIFFERENCE", "choisi") < 1, (etat(), ecart("DIFFERENCE", "choisi")))]
else:
    L = [*debut_, *entree, shot("ouvert"), *survole("SCREEN"), lambda: ok("tous les calques choisis", len(fusion_vue.ESSAI) == (2 if P == "calque" else 1), fusion_vue.ESSAI), shot("survol"), au_clavier("ESC"), rien, ferme, *clique("MULTIPLY"), *clique("LUMINOSITY")]
lance(L, .22)
