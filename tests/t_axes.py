"""Police variable : le mélange fait par les nœuds donne le dessin exact de la police, pour tout le texte ou lettre par lettre, et le texte se retape sans rien casser"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import axes, axes_pose, axes_ui, fx, police_variable as V, text_lu, text_prets, units
C, D, N, T = bpy.context, bpy.data, bpy.ops.nemo_kit, units.T(); ICI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "police_variable.ttf")
compo(480, 270, (0, 0, 0)); B = open(ICI, "rb").read(); F = D.fonts.load(ICI)
def pts(o):
    """Les coins des lettres, dans l'unité de la police : 1000 par cadratin, I haut de 700"""
    C.view_layer.update(); g = C.evaluated_depsgraph_get(); e = o.evaluated_get(g); m = e.to_mesh(); P = [tuple(v.co[:2]) for v in m.vertices]; aire = sum(p.area for p in m.polygons); e.to_mesh_clear(); return P, aire
def texte(mots, aligne="LEFT"):
    N.add_layer(kind="TEXT"); o = C.object; o.data.body, o.data.font, o.data.align_x = mots, F, aligne; fx.rebuild(o); return o
def mesure(o, k=None):
    P, a = pts(o); X, Y = sorted({round(p[0] * k) for p in P}), sorted({round((p[1] - min(q[1] for q in P)) * k) for p in P}); return X, Y, a * k * k
def pres(a, b, e=1.5): return len(a) == len(b) and all(abs(p - q) <= e for p, q in zip(a, b))
# la lecture du fichier
A = V.axes(B); ok("les axes, leurs bornes et leur départ", [a[0] for a in A] == ["wght", "wdth", "JEU0"] and A[0][2:] == (100, 400, 900) and A[0][1] == V.MOTS["wght"], A); ok("un fichier qui n'est pas une police", V.axes(b"rien") == [] and V.axes(b"\0\1\0\0\0\2" + b"x" * 40) == [])
v = V.Variable(B, ["wght", "wdth"]); ok("une police fixe par zone", len(v.zones()) == 5, v.zones()); ok("un axe seul n'en demande que trois", len(V.Variable(B, ["wght"]).zones()) == 3)
# tout le texte
o = texte("I"); P, _a = pts(o); K = 700 / (max(p[1] for p in P) - min(p[1] for p in P)); axes.regle(o, ["wght", "wdth"]); fx.rebuild(o); ok("au départ : le dessin de la police", pres(mesure(o, K)[0], [50, 150]), mesure(o, K)[0]); ok("un réglage par axe, dans la timeline", len(axes.montres(o)) == 2 and all(p in T.base_props(o) for p in axes.montres(o)), axes.montres(o))
def va(o, w, l=100): o["ak_axe_wght"], o["ak_axe_wdth"] = float(w), float(l); o.update_tag()
for w, l, X in ((900, 100, [50, 250]), (250, 100, [50, 120]), (100, 100, [50, 90]), (700, 150, [75, 271]), (900, 200, [100, 340])): va(o, w, l); r = mesure(o, K)[0]; ok(f"graisse {w}, largeur {l}", pres(r, X), (r, X))
o.data.body = "T"; fx.rebuild(o); va(o, 700, 100); X, Y, _s = mesure(o, K); ok("deux zones qui se chevauchent", pres(X, [50, 168, 348, 450], 2) or pres(sorted({X[0], X[-1]}), [50, 450]) and pres(Y, [0, 532, 712] if len(Y) == 3 else [0, 532, 700, 712], 2), (X, Y))
s = mesure(o, K)[2]; ok("deux morceaux qui se recouvrent : pas de trou", abs(s - (180 * 532 + 400 * 180)) < 900, round(s)); o.data.body = "O"; va(o, 400); s = mesure(o, K)[2]; va(o, 900); ok("l'intérieur du O reste vide, et se resserre", 0 < s < mesure(o, K)[2] < 600 * 600 * .95, (round(s), round(mesure(o, K)[2])))
o.data.body = "i"; va(o, 900); X, Y, _s = mesure(o, K); ok("une lettre faite de deux autres", pres(X, [50, 100, 180, 250]) and pres(Y, [0, 700, 800, 880]), (X, Y))
# les lettres se poussent
va(o, 900); o.data.body = "I I"; X = mesure(o, K)[0]; ok("les lettres suivantes se poussent, l'espace aussi", pres(X, [50, 250, 710, 910], 3), X)
for al, X0 in (("RIGHT", -960), ("CENTER", -480)): o.data.align_x = al; C.view_layer.update(); axes_pose.suit(o, __import__("bl_ext.user_default.nemo_kit.text_range", fromlist=["x"]).facts(o)); X = mesure(o, K)[0]; ok(f"aligné {al}", pres(X, [X0 + 50, X0 + 250, X0 + 710, X0 + 910], 4), X)
o.data.align_x = "LEFT"; o.data.body = "I\nII"; fx.rebuild(o); X = mesure(o, K)[0]; ok("chaque ligne pour elle", pres(X, [50, 250, 350, 550], 3), X)
# lettre par lettre
p = texte("III"); axes.regle(p, ["wght"]); fx.rebuild(p); ok("animer la graisse d'un texte", text_prets.animate(C, p, "WEIGHT") is not None); i = fx.stack(p)[0][0]; [fc.keyframe_points.clear() for fc in T.curves_for(p, fx.path(i, "t_decalage"))]; p.animation_data_clear(); fx.rebuild(p)
p[f"fx{i}_shape"] = 0; fx.set_param(p, i, text_lu.SPEC["t_haut"], 0); fx.set_param(p, i, text_lu.SPEC["t_bas"], 0); fx.set_param(p, i, text_lu.SPEC["t_decalage"], 0); fx.set_param(p, i, text_lu.SPEC["t_debut"], 100 / 3); fx.set_param(p, i, text_lu.SPEC["t_fin"], 200 / 3); fx.rebuild(p)
X = mesure(p, K)[0]; ok("une seule lettre grasse, les autres au départ", pres(X, [50, 150, 250, 450, 550, 650], 3), X); p["ak_axe_wght"] = 100.0; p.update_tag(); X = mesure(p, K)[0]; ok("le réglage du calque vaut pour les autres lettres", pres(X, [50, 90, 190, 390, 490, 530], 4), X)
# la police change, l'axe s'en va
q = D.fonts.load(os.path.join(bpy.utils.system_resource("DATAFILES"), "fonts", "DejaVuSansMono.woff2")); p.data.font = q; C.view_layer.update(); fx.rebuild(p); ok("une autre police : plus de mélange", axes_pose.NOM not in p.modifiers and not axes.montres(p) and len(pts(p)[0]) > 0); ok("elle n'a pas d'axe : on le dit", bool(axes_ui.demande(p, "wght")))
p.data.font = F; fx.rebuild(p); ok("la police revient, son axe aussi", axes_pose.NOM in p.modifiers and len(axes.montres(p)) == 1); axes.regle(p, []); fx.save(p, []); X = mesure(p, K)[0] if p.modifiers else []; ok("plus d'axe ni d'effet : un texte ordinaire", not any(m.name.startswith("AK") for m in p.modifiers) and not any(k.startswith("ak_axe") for k in p.keys()), [m.name for m in p.modifiers])
# une famille de polices fixes, comme celles de Google Fonts
L = {n: v.police(z) for n, z in ((900, ((0, 0.0, 1.0, 1.0),)),)} if ((0, 0.0, 1.0, 1.0),) in v.zones() else {}; fixe = os.path.join(OUT, "fixe.ttf"); base = V.Variable(B, []); open(fixe, "wb").write(base.police(None)); g = D.fonts.load(fixe); g.pack(); axes.famille(g, 400, L)
o = texte("I"); o.data.font = g; fx.rebuild(o); axes.ajoute(o, "wght"); fx.rebuild(o); o["ak_axe_wght"] = 650.0; o.update_tag(); X = mesure(o, K)[0]; ok("deux graisses fixes se mélangent", axes.lus(g)[0][2:] == (400, 400, 900) and pres(X, [50, 200]), (X, axes.lus(g)))
try: axes.famille(q, 400, {900: open(ICI, "rb").read()}); bon = False
except V.Refus: bon = True
ok("des lettres faites autrement : refusé", bon)
o = texte("I"); o.data.font = q; fx.rebuild(o); T.pick(C, [o]); avant = dict(o.items()); N.animate_text(style="WEIGHT"); ok("la vague de graisse sur une police qui n'a pas d'axe : le texte reste comme il était", not fx.stack(o) and dict(o.items()).keys() == avant.keys() and not o.modifiers, list(fx.stack(o)))
o.data.font = F; fx.rebuild(o); N.animate_text(style="WEIGHT"); ok("sur une police variable, un clic suffit", axes.choix(o) == ["wght"] and len(fx.stack(o)) == 1 and axes_pose.NOM in o.modifiers)
N.add_layer(kind="NULL"); ok("un objet nul a ses propriétés, sans axe", axes.choix(C.object) == [] and T.base_props(C.object))
print("FIN")
