"""Lance les essais du kit sur n'importe quel système, sans zsh :
  python tests/partout.py --blender <programme> --zip <nemo_kit.zip> --out <dossier> [--ech <échantillons>] [--genre lot|ecran|tout] [--seul nom,nom] [--jobs 2] [--durs 1]
Un profil neuf est fait dans <out>/iso, le kit y est installé depuis son .zip comme chez quelqu'un. --ech : dossier contenant ech, snd, vid et src.
Sort avec 1 si un essai rate."""
import argparse
import concurrent.futures as cf
import os
import re
import shutil
import subprocess
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
P = argparse.ArgumentParser()
for a, d in (("blender", None), ("zip", None), ("out", None), ("ech", ""), ("genre", "tout"), ("seul", ""), ("jobs", "2"), ("lent", "1"), ("temps", "240"), ("tranche", "1/1")):
    P.add_argument("--" + a, default=d, required=d is None)
A = P.parse_args()
OUT, BL = os.path.abspath(A.out), A.blender
ISO, KEASE = os.path.join(OUT, "iso"), os.path.join(OUT, "kease")
for d in (ISO, KEASE, os.path.join(OUT, "journaux"), os.path.join(OUT, "out")):
    os.makedirs(d, exist_ok=True)
for n in ("ech", "snd", "vid"):
    if A.ech and not os.path.isdir(os.path.join(OUT, n)):
        shutil.copytree(os.path.join(A.ech, n), os.path.join(OUT, n))
BASE = {**os.environ, "BLENDER_USER_RESOURCES": ISO, "KEASE_USER_FOLDER": KEASE, "S": OUT, "R": os.path.dirname(ICI), "AK_TESTS": ICI, "LENT": A.lent, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
FENETRE = ["--no-window-focus", "--enable-event-simulate", "--window-geometry", "0", "0", "1800", "1100"]
# Pas ici : modules d'autres auteurs, scripts d'After installés chez l'auteur, titres de fenêtres lus par macOS, projet d'une vieille version fabriqué par ancien.py
SANS = {"vieux", "t_kease2d", "kease2d_ecran", "kbar_ecran", "scripts_ecran", "t_scripts", "t_scripts_tous", "volets"}
VOULUES = {"avis"}                                      # provoque une erreur exprès, pour voir si l'enregistreur la note


def lire(l):
    try:
        return l.decode("utf-8")
    except UnicodeDecodeError:
        return l.decode("cp1252", "replace")


def blender(args, env, log, temps):
    if os.name == "nt":                                 # les essais écrivent ces dossiers dans d'autres scripts : pas de barres inverses
        env = {k: v.replace("\\", "/") if k in {"S", "R", "AK_TESTS", "AK_OUT", "BLENDER_USER_RESOURCES", "KEASE_USER_FOLDER"} else v for k, v in env.items()}
    t = time.time()
    with open(log, "wb") as f:
        try:
            c = subprocess.run([BL, *args], env=env, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=temps).returncode
        except subprocess.TimeoutExpired:
            c = "TROP LONG"
    with open(log, "rb") as f:                          # Windows : Blender et Python n'écrivent pas dans le même encodage
        L = f.read().replace(b"\r", b"").split(b"\n")
    return c, "\n".join(lire(l) for l in L), time.time() - t


def erreurs(s):
    """Les erreurs Python entières et ce que dit la carte graphique, chacune une fois"""
    L, out, i = s.splitlines(), [], 0
    while i < len(L):
        if "Traceback (most recent" in L[i]:
            j = i + 1
            while j < len(L) and (L[j][:1] in " \t" or not L[j].strip()):
                j += 1
            b = "\n".join(x[:260] for x in L[i + 1:j + 1][-7:]); i = j
            if b not in out:
                out.append(b)
        elif re.search(r"shader|GLSL|Vulkan|OpenGL|EGL", L[i], re.I) and re.search(r"error|fail|warn", L[i], re.I) and L[i][-160:] not in [x[-160:] for x in out]:
            out.append("\n".join(x[:260] for x in L[i:i + 4] if "Traceback" not in x))
        i += 1
    return out


def essai(q):
    genre, nom, part = q
    ecran = genre in "fak"
    if genre == "a":
        nom, part = "anim2d", nom
    if genre == "k":
        nom, part = "touches", nom
    t = nom if nom.startswith("t_") else "t_" + nom
    cle = re.sub(r"[^\w-]+", "-", t[2:] + ("_" + part if part else ""))[:60]
    out = os.path.join(OUT, "out", cle)
    os.makedirs(out, exist_ok=True)
    if A.ech:
        shutil.copytree(os.path.join(A.ech, "src"), os.path.join(out, "src"), dirs_exist_ok=True)
    env = {**BASE, "AK_T": t, "AK_OUT": out, **({"PART": part} if genre in "ak" else {"PARTIE": part} if part else {})}
    args = [*FENETRE, "--python", os.path.join(ICI, "taille.py")] if ecran else ["--background"]
    c, s, d = blender([*args, "--python", os.path.join(ICI, t + ".py")], env, os.path.join(OUT, "journaux", cle + ".txt"), float(A.temps))
    ok = s.count("RESULTAT ok")
    bad = [l for l in s.splitlines() if re.search(r"ECHEC|Traceback|\bError\b", l) and "Add-on not loaded" not in l and not (cle in VOULUES and "RESULTAT" not in l)]
    fini = bool(re.search(r"^FIN", s, re.M)) or not ecran and "Blender quit" in s
    vert = fini and not bad and c != "TROP LONG" and (ok or fini)
    return vert, cle, ok, c, d, bad, s


def main():
    env = {**BASE, "AK_OUT": OUT}
    if os.path.isdir(os.path.join(ISO, "extensions", "user_default", "nemo_kit")):
        print("Attention : le kit déjà installé dans", ISO, "sert tel quel, pas le zip", flush=True)
    else:
        c, s, _d = blender(["--offline-mode", "--command", "extension", "install-file", "-r", "user_default", "-e", os.path.abspath(A.zip)], env, os.path.join(OUT, "journaux", "_installation.txt"), 300)
        print("installation :", c, flush=True)
        if c:
            sys.exit(s)
    # le profil est en français, comme les essais
    fr = os.path.join(OUT, "francais.py")
    with open(fr, "w", encoding="utf-8") as f:
        f.write("import bpy\nv = bpy.context.preferences.view\nv.language = 'fr_FR'\nv.show_splash = False\nv.use_translate_interface = v.use_translate_tooltips = True\nbpy.ops.wm.save_userpref()\n"
                "from bl_ext.user_default.nemo_kit import js, machine\nprint('SYSTEME', machine.KIND, '| moteur', js.lib() and js.lib()[1].__name__)\n")
    c, s, _d = blender(["--background", "--python", fr], env, os.path.join(OUT, "journaux", "_langue.txt"), 300)
    print(*[l for l in s.splitlines() if re.search("SYSTEME|Error|Trace", l)], flush=True)
    if A.genre != "lot":
        c, s, _d = blender([*FENETRE, "--python", os.path.join(ICI, "taille.py"), "--python", os.path.join(ICI, "..", "disposition.py"), "--", "--enregistrer"], {**env, "AK_SHOT": os.path.join(OUT, "depart.png")}, os.path.join(OUT, "journaux", "_depart.txt"), 300)
        print("espace de travail :", c, *[l for l in s.splitlines() if re.search("Error|Trace", l)], flush=True)
    for cas in ("fenetre", "bavard") if A.seul in ("diag",) else ():      # "nu", "kit", "compo" : la fermeture après un rendu, sans puis avec le kit
        fond = [*FENETRE, *(["--debug-events", "--debug-handlers"] if cas == "bavard" else [])] if cas in ("fenetre", "bavard") else ["--background"]
        c, s, d = blender([*fond, *(["--factory-startup"] if cas == "nu" else []), "--python", os.path.join(ICI, "diag_systeme.py")], {**env, "CAS": "fenetre" if cas == "bavard" else cas}, os.path.join(OUT, "journaux", "_diag_" + cas + ".txt"), 400)
        print(f"diagnostic {cas} : {c}, {d:.0f} s", *[l for l in s.splitlines() if re.search("^DIAG|Traceback|Error|EXCEPTION", l)], sep="\n   ", flush=True)
        if cas == "bavard":
            t = [l for l in s.splitlines() if "drawab" not in l or "DIAG" in l]; t = t[next((i for i, l in enumerate(t) if "avant | U" in l), 0):]; t = [q for q in "\n".join(t).split("\n\n") if re.search("type:\\d+/U,", q)]
            t = "\n--\n".join(t[:3]).splitlines()
            print(len(t), *t[:110], sep="\n   ", flush=True)
        for q in re.findall(r"[Ww]riting: (.*?crash\.txt)", s)[-1:]:
            if os.path.isfile(q.strip()):
                with open(q.strip(), encoding="utf-8", errors="replace") as f:
                    t = f.read()
                print("   " + t[t.find("Stack trace") if "Stack trace" in t else 0:][:3500].replace("\n", "\n   "), flush=True)
    L = []
    with open(os.path.join(ICI, "liste.txt"), encoding="utf-8") as f:
        for l in f:
            q = (l.split() + [""])[:3] if len(l.split()) < 3 else l.split()
            nom = {"a": "anim2d", "k": "touches"}.get(q[0], q[1])
            if nom in SANS or not os.path.isfile(os.path.join(ICI, (nom if nom.startswith("t_") else "t_" + nom) + ".py")):
                continue
            if A.genre == "lot" and q[0] in "fak" or A.genre == "ecran" and q[0] not in "fak":
                continue
            if not A.seul and "diag" in nom:
                continue
            if A.seul and nom.removeprefix("t_") not in A.seul.split(","):
                continue
            L.append(q)
    i, n = map(int, A.tranche.split("/"))
    L, R = L[i - 1::n], []
    with cf.ThreadPoolExecutor(int(A.jobs)) as ex:
        for r in ex.map(essai, L):
            vert, cle, ok, c, d, bad, s = r
            R.append(r)
            print(f"{'  ok ' if vert else 'RATE '} {cle:44} {ok:4} ok  {d:5.0f} s", "" if vert else c, flush=True)
            for l in [l for l in s.splitlines() if l.startswith("DIAG")][:120]:
                print("         " + l[:300], flush=True)
            for l in [l for l in bad if "Traceback" not in l][:12]:
                print("        ", l[:300], flush=True)
            for b in [] if vert else erreurs(s)[:10]:
                print("         | " + b.replace("\n", "\n         | "), flush=True)
            if not vert and not bad:
                print("        ", *s.splitlines()[-4:], sep="\n         ", flush=True)
    rate = [r[1] for r in R if not r[0]]
    print(f"\n{len(R) - len(rate)} séries sur {len(R)} sans échec, {sum(r[2] for r in R)} contrôles bons", "| ratées : " + ", ".join(rate) if rate else "")
    sys.exit(bool(rate))


main()
