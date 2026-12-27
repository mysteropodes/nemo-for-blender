"""Les scripts : la question posée avant d'écrire, de lancer ou d'enregistrer ; refuser, une fois, toujours ; un rendu vers un fichier"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import scripts, renders
compo(320, 180); D = os.environ["AK_OUT"] + "/accords"; os.makedirs(D, exist_ok=True)
F = lambda n: f"{D}/{n}".replace("\\", "/")
for n in os.listdir(D): os.remove(F(n))
scripts.keep("scripts_accords.json", {})
vu = lambda: scripts.store("scripts_accords.json", {})[1]
def tous(L):
    for n in L: yield n; yield from tous(n.get("c", ()))
def boutons(r): return {n["s"]: n["id"] for n in tous(r.ui) if n["t"] == "button"}
def textes(r): return [n["s"] for n in tous(r.ui) if n["t"] == "statictext"]
def clic(r, k): B = list(boutons(r).values()); scripts.answer(r, B[k], "click")
ECRIT = "var f=new File('%s');f.open('w');f.write('ok');f.close();$.writeln('fini')"
def lance(n, nom="Bouton", plus=""): return scripts.launch(nom, code=ECRIT % F(n) + plus)
r = lance("a.txt")
ok("écrire se demande, et rien n'est écrit avant", len(boutons(r)) == 3 and r.wait and not os.path.exists(F("a.txt")) and F("a.txt") in textes(r)[-1], textes(r))
scripts.answer(r, 1, "click"); scripts.answer(r, r.wait, "close"); scripts.answer(r, list(boutons(r).values())[2], "text", "x")
ok("seuls les boutons de la question répondent", r.wait and not os.path.exists(F("a.txt")) and vu() == {})
clic(r, 0); ok("refuser : pas de fichier, et le script le sait", not os.path.exists(F("a.txt")) and not r.wait and vu() == {}, (r.err, r.log))
r = lance("a.txt"); clic(r, 1); ok("une fois : le fichier est écrit, rien n'est retenu", os.path.exists(F("a.txt")) and vu() == {} and r.log[-1:] == ["fini"], (r.err, r.log))
r = lance("a.txt"); ok("la fois d'après, la question revient", bool(r.wait)); clic(r, 2); ok("toujours : c'est retenu", list(vu().values()) == [["write"]], vu())
os.remove(F("a.txt")); r = lance("a.txt"); ok("puis le même code ne demande plus", not r.wait and os.path.exists(F("a.txt")), r.err)
r = lance("b.txt"); ok("un autre bouton du même nom demande", r.wait and not os.path.exists(F("b.txt"))); r.close(); r.thread.join(5)
ok("fermé pendant la question : le script s'arrête sans écrire", not r.thread.is_alive() and not os.path.exists(F("b.txt")))
p = F("s.jsx"); open(p, "w", encoding="utf-8").write(ECRIT % F("c.txt")); r = scripts.launch(p); clic(r, 2); r = scripts.launch(p)
ok("un fichier est retenu", [v for k, v in vu().items() if k.endswith(p)] == [["write"]] and not r.wait and os.path.exists(F("c.txt")), vu())
open(p, "a", encoding="utf-8").write(";$.writeln('en plus')"); r = scripts.launch(p); ok("modifié, il redemande", bool(r.wait)); r.close()
q = F("inclus.jsxinc"); open(q, "w", encoding="utf-8").write("var y=1;"); z = F("t.jsx"); open(z, "w", encoding="utf-8").write("#include \"inclus.jsxinc\"\n" + ECRIT % F("c.txt")); r = scripts.launch(z); clic(r, 2); r = scripts.launch(z); a = bool(r.wait); open(q, "w", encoding="utf-8").write("var y=2;"); r = scripts.launch(z)
ok("un fichier qu'il inclut aussi", not a and bool(r.wait), (a, r.err)); r.close()
scripts.keep("scripts_accords.json", {}); scripts.keep("scripts_autorisations.json", {p: ["write"], z: ["write"]}); r = scripts.launch(z); ok("les accords d'avant la 0.8.6 ne comptent plus", bool(r.wait)); r.close(); scripts.keep("scripts_autorisations.json", {})
r = scripts.launch("Dialogue", code="var w=new Window('dialog','Boîte');var b=w.add('button',undefined,'Écrire');b.onClick=function(){%s;w.close(1)};w.show();$.writeln('sorti')" % (ECRIT % F("d.txt")))
b = r.wait; ok("une boîte de dialogue s'ouvre", list(boutons(r)) == ["Écrire"]); clic(r, 0)
ok("la question passe devant la boîte", len(boutons(r)) == 3 and r.wait != b); clic(r, 1); ok("puis la boîte finit son travail", os.path.exists(F("d.txt")) and r.log[-1:] == ["sorti"] and not r.wait, (r.err, r.log))
r = scripts.launch("Long", code="system.callSystem('echo ' + new Array(900).join('x') + '\\n\\n\\n; echo fin')"); t = textes(r)[-1]
ok("une longue commande montre sa fin et sa taille", t.count("\n") == 0 and "echo fin" in t and "[…]" in t, t[-80:]); r.close()
fait = []; renders.script = lambda L: fait.extend((s.name, f) for s, f in L)
r = scripts.launch("Rendu", code="var i=app.project.renderQueue.items.add(app.project.activeItem);i.outputModule(1).file=new File('%s');app.project.renderQueue.render();$.writeln('fini')" % F("r.mov"))
ok("un rendu vers un fichier se demande", r.wait and not fait and "r.mov" in textes(r)[-1], textes(r)); clic(r, 1)
ok("accordé, le rendu part", [f for _s, f in fait] == [F("r.mov")] and r.log[-1:] == ["fini"], (fait, r.err, r.log))
r = scripts.launch("Menu", code="app.executeCommand(app.findMenuCommandId('Select All'));$.writeln('tout');app.executeCommand(app.findMenuCommandId('H.264'));$.writeln('fini')")
ok("une commande de menu ordinaire passe, un export se demande", r.wait and len(boutons(r)) == 3, (r.err, r.log)); clic(r, 0); ok("refusé, l'export ne part pas", r.log[-1:] == ["tout"] and r.err, (r.err, r.log))
