"""Essaie les deux zips avec un Blender : le dépôt de mises à jour, l'installation à la main, la mise à jour du kit."""
import functools, glob, http.server, os, platform, subprocess, sys, sysconfig, threading, zipfile
B, D, O = sys.argv[1], os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=D)
S = http.server.ThreadingHTTPServer(("127.0.0.1", 8123), H); threading.Thread(target=S.serve_forever, daemon=True).start()
def go(nom, d, *a):
    env = {**os.environ, "BLENDER_USER_RESOURCES": f"{O}/{d}", "KEASE_USER_FOLDER": f"{O}/{d}_k", "PYTHONUTF8": "1"}
    os.makedirs(f"{O}/{d}", exist_ok=True)
    q = subprocess.run([B, *a], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    print(f"== {nom} : {q.returncode}\n" + q.stdout.decode("utf-8", "replace")[-2500:], flush=True)
T = '''import importlib, platform, sysconfig, tomllib, os, json, bpy
K = importlib.import_module("bl_ext.%s.nemo_kit"); js = importlib.import_module(K.__name__ + ".js"); u = importlib.import_module(K.__name__ + ".updates")
m = tomllib.load(open(os.path.dirname(K.__file__) + "/blender_manifest.toml", "rb"))
print("RESULTAT installé", m["version"], m["platforms"], [w[-20:] for w in m["wheels"]])
print("RESULTAT machine", platform.machine(), sysconfig.get_platform(), u.HERE)
e = js.Engine(lambda *a: None); print("RESULTAT moteur", js.lib()[1].__name__, e.run("6*7"))
i = json.load(open(%r, encoding="utf-8")); print("RESULTAT mise à jour depuis 0.8.5 :", u.newest(i, "0.8.5", bpy.app.version)["archive_url"], "| depuis 0.8.6 :", u.newest(i, "0.8.6", bpy.app.version))
'''
def verifie(nom, d, r):
    p = f"{O}/{d}.py"; open(p, "w", encoding="utf-8").write(T % (r, D.replace("\\", "/") + "/index.json")); go(nom, d, "--background", "--python", p)
go("ajoute le dépôt", "depot", "--online-mode", "--command", "extension", "repo-add", "--name", "Nemo", "--url", "http://127.0.0.1:8123/index.json", "nemo")
go("synchronise", "depot", "--online-mode", "--command", "extension", "sync")
go("liste", "depot", "--online-mode", "--command", "extension", "list")
go("installe du dépôt", "depot", "--online-mode", "--command", "extension", "install", "-s", "-e", "nemo.nemo_kit")
verifie("vérifie le dépôt", "depot", "nemo")
for k, z in (("principal", "nemo_kit-0.8.6.zip"), ("arm", "nemo_kit-0.8.6-windows-arm.zip")):
    go("pose à la main " + k, k, "--offline-mode", "--command", "extension", "install-file", "-r", "user_default", "-e", f"{D}/{z}")
    verifie("vérifie " + k, k, "user_default")
