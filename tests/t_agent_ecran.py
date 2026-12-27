"""Avec fenêtre : le panneau de l'agent, joindre une image et une vidéo, écrire au clavier, envoyer, le regarder faire une compo et la regarder, annuler"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import json, subprocess, shutil
import numpy as np
import faux_ia as X
from bl_ext.user_default.nemo_kit import agent_choix as H, agent_connexion as C, agent_fil as fil, agent_services as A, agent_web as W0, docking, pixels
GARDE = "Titre"
F, D = fil.F, os.path.join(OUT, "agent"); os.makedirs(D, exist_ok=True)
COPIE = "  sk-ant-essai-0123456789abcdef\n"
def op(f):
    def g():
        with bpy.context.temp_override(window=W()): f()
    return g
def panneau():
    return next((a, r) for a in W().screen.areas if a.type == "NLA_EDITOR" for r in a.regions if r.type == "UI" and docking.panes.side_of(a) == docking._where.get("AK_PT_agent"))
def medias():
    a = np.zeros((300, 400, 4), np.uint8); a[...] = (250, 180, 40, 255); a[80:220, 120:280] = (40, 60, 160, 255); pixels.png(D + "/logo.png", a)
    subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=480x270:r=25:d=1", "-f", "lavfi", "-i", "color=blue:s=480x270:r=25:d=1", "-filter_complex", "[0][1]concat", "-pix_fmt", "yuv420p", D + "/film.mp4"], check=True)
def debut():
    W0.REGLAGES.put("service", ""); W0.REGLAGES.put("modeles", {}); [W0.garde(s, "") for s in A.SERVICES]; fil.neuf(); bpy.ops.nemo_kit.agent(do="OUVRE")
def page():
    """Le bouton de ChatGPT, sans ouvrir de navigateur"""
    p = C.Porte("chatgpt"); H.lance("chatgpt", C.relie(p)); H.E.update(etape="page", qui="chatgpt", url=p.url)
def etape(**k): bpy.ops.nemo_kit.agent_relie(do="STOP"); H.E.update(k); fil.redessine()
def ligne_ia(): etape(etape="liste"); W0.REGLAGES.put("service", "openai")
def branche():
    A.SERVICES["claude"] = (*A.SERVICES["claude"][:1], X.ICI, *A.SERVICES["claude"][2:]); etape(etape="cle", qui="claude"); W().id_data.clipboard = COPIE; bpy.ops.nemo_kit.agent_relie(do="PRISE")
CODE = '''var c = app.project.items.addComp("Annonce", 960, 540, 1, 3, 25); c.openInViewer();
c.layers.addSolid(couleur("#101A3C"), "Fond", 960, 540, 1);
var t = c.layers.addText("Portes ouvertes"); t.name = "Titre"; var d = t.property("Source Text").value; d.fontSize = 90; d.fillColor = couleur("#FFFFFF"); d.justification = ParagraphJustification.CENTER_JUSTIFY; t.property("Source Text").setValue(d); t.property("Position").setValue([480, 330]);'''
def scenario():
    X.RECU.clear()
    X.SUITE[:] = [X.claude("", ("projet", {})), X.claude("", ("script", {"titre": "Crée la compo, le fond et le titre", "code": CODE}), ("media", {"nom": "logo.png"})), X.claude("", ("script", {"titre": "Place le logo", "code": 'var l = app.project.activeItem.layer(1); l.name = "Logo"; l.property("Scale").setValue([40, 40]); l.property("Position").setValue([480, 150]);'}), ("texte_anime", {"sur": "Titre", "style": "UP", "par": "lettre", "image": 5})),
                  X.claude("", ("image", {"image": 45})), X.claude("C'est fait. La compo **Annonce** dure 3 secondes :\n\n- le logo reste en haut ;\n- le titre arrive lettre par lettre, à partir de l'image 5.\n\nJe n'ai pas entendu la vidéo : elle me vient sans le son.")]
def ecrit(t):
    def f():
        for c in t: W().event_simulate(type="SPACE" if c == " " else c.upper(), value="PRESS", unicode=c, x=PT[0], y=PT[1]); W().event_simulate(type="SPACE" if c == " " else c.upper(), value="RELEASE", x=PT[0], y=PT[1])
    return f
PT = [0, 0]
def champ(): a, r = panneau(); PT[:] = r.x + r.width // 2, r.y + r.height - 95; ev(*PT)
def compos(): return [s.name for s in bpy.data.scenes if "ak_compo" in s and "ak_effets" not in s]
COULEUR = []
def film():
    j = F["joints"][-1]; import base64
    for k in (0, -1):
        q = D + "/vue.jpg"; open(q, "wb").write(base64.b64decode(j["vues"][k][1][1])); i = bpy.data.images.load(q, check_existing=False); COULEUR.append([round(v) for v in i.pixels[:3]]); bpy.data.images.remove(i)
    return j
AV = []
Q = [esc, rien, medias, op(debut), rien, rien, rien, lambda: ok("le panneau s'ouvre", docking.en_vue("AK_PT_agent")), shot("agent_1_choisir"), op(page), rien, rien, shot("agent_2_page"), op(lambda: [etape(), W0.garde("chatgpt", "essai-essai"), W0.REGLAGES.put("service", "chatgpt"), W0.prend("chatgpt", "gpt-6.2-sol"), A.SERVICES.update(chatgpt=(A.SERVICES["chatgpt"][0], X.ICI, *A.SERVICES["chatgpt"][2:])), setattr(bpy.context.window_manager, "ak_agent_regle", False)]), rien, rien, shot("agent_2_abonnement"), op(lambda: [W0.garde("chatgpt", ""), W0.REGLAGES.put("service", "")]), op(lambda: etape(etape="cle", qui="claude")), rien, rien, shot("agent_2_coller"), op(ligne_ia), rien, rien, shot("agent_2_liste"), op(branche), quand(lambda: W0.modele("claude") and not H.E["travail"]),
     lambda: ok("la clé copiée se colle d'un clic, et le modèle se choisit tout seul", W0.modele("claude") == "claude-opus-5-6" and W0.pret(), (W0.modele("claude"), H.E)), rien, rien, shot("agent_3_pret"), op(lambda: bpy.ops.nemo_kit.agent(do="REGLE")), rien, rien, shot("agent_3_reglages"), op(lambda: bpy.ops.nemo_kit.agent(do="REGLE")),
     op(lambda: bpy.ops.nemo_kit.agent_joint("EXEC_DEFAULT", directory=D + "/", files=[{"name": "logo.png"}, {"name": "film.mp4"}])),
     lambda: ok("une image et une vidéo se joignent", [(j["nom"], len(j["vues"])) for j in F["joints"]] == [("logo.png", 1), ("film.mp4", 8)], [(j["nom"], len(j["vues"])) for j in F["joints"]]), lambda: film(), lambda: ok("la vidéo est vue du début à la fin", COULEUR == [[1, 0, 0], [0, 0, 1]], COULEUR),
     champ, rien, lambda: clic(*PT), rien, rien, ecrit("une annonce avec ce logo"), rien, rien, shot("agent_4_ecrit"), lambda: clic(900, 600), rien, rien, lambda: ok("on écrit au clavier dans le panneau", bpy.context.window_manager.ak_agent_texte == "une annonce avec ce logo", repr(bpy.context.window_manager.ak_agent_texte)),
     lambda: AV.append(compos()), scenario, op(lambda: setattr(bpy.context.window_manager, "ak_agent_texte", "Fais une annonce avec ce logo, dans l'esprit de la vidéo")), op(lambda: bpy.ops.nemo_kit.agent(do="ENVOIE")), rien, shot("agent_5_reflechit"), quand(lambda: not fil.occupe(), max=3000), rien, rien, shot("agent_6_fini"),
     lambda: ok("tout s'est fait", not F["mal"] and not any(q.get("rate") for q in F["vu"]) and "Annonce" in compos(), (F["mal"], [(q["texte"][:60], q.get("rate")) for q in F["vu"]])),
     lambda: ok("le message porte le logo et huit images de la vidéo", [c["type"] for c in X.RECU[0][2]["messages"][0]["content"]].count("image") == 9 and OUT not in json.dumps(X.RECU[0][2]), len(X.RECU)),
     lambda: ok("l'IA a reçu l'image rendue", X.RECU[-1][2]["messages"][-1]["content"][0]["content"][1]["type"] == "image" and open(D + "/rendu.jpg", "wb").write(__import__("base64").b64decode(X.RECU[-1][2]["messages"][-1]["content"][0]["content"][1]["source"]["data"])) > 3000),
     lambda: ok("les réglages du rendu n'ont pas bougé", (S().render.resolution_percentage, S().render.use_border, "nemo_agent" in S().render.filepath) == (100, False, False), (S().render.resolution_percentage, S().render.filepath)),
     lambda: ok("ni l'image affichée", S().frame_current == S().frame_start, S().frame_current),
     op(lambda: bpy.ops.ed.undo()), rien, rien, lambda: ok("Annuler défait la dernière action seulement", "Annonce" in compos() and any(o.name.startswith("Logo") for o in S().objects) and not any(json.loads(o.get("ak_fx", "[]")) for o in S().objects), [(o.name, o.get("ak_fx")) for o in S().objects]),
     *[op(lambda: bpy.ops.ed.undo()), rien, rien] * 3, lambda: ok("quatre fois : tout est défait", compos() == AV[0], compos()),
     op(lambda: bpy.ops.nemo_kit.agent(do="NEUF")), rien, rien, lambda: ok("nouvelle conversation", not F["fil"] and not F["vu"]), op(lambda: [W0.garde(s, "") for s in A.SERVICES] and W0.REGLAGES.put("service", ""))]
deroule(Q)
