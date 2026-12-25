"""Provisoire : occupe tous les cœurs, comme un gros rendu voisin, pendant que l'essai d'à côté mesure son temps"""
import bpy, os, subprocess, time
n = 2 * (os.cpu_count() or 4); q = "import time\nt = time.time()\nwhile time.time() - t < 75: pass"
P = [subprocess.Popen([bpy.app.binary_path, "--background", "--factory-startup", "--python-expr", q], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _ in range(n)]
[p.wait() for p in P]; print("DIAG charge :", n, "programmes sur", os.cpu_count(), "cœurs", flush=True); print("RESULTAT ok  charge")
