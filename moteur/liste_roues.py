"""Écrit dans blender_manifest.toml la liste des roues présentes dans nemo_kit/wheels. À lancer avant de fabriquer le .zip. S'arrête si une phrase y est trop longue pour Blender : la fabrication du paquet la refuserait."""
import glob
import os
import re
import sys
import tomllib

K = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nemo_kit")
P = os.path.join(K, "blender_manifest.toml")
L = sorted(os.path.basename(p) for p in glob.glob(os.path.join(K, "wheels", "*.whl")))
with open(P, encoding="utf-8") as f:
    s = re.sub(r"\n# Le moteur JavaScript[^\n]*\nwheels = \[.*?\]\n", "\n", f.read(), flags=re.S)
if L:
    a, b = s.split("\n[permissions]")
    s = a.rstrip("\n") + "\n# Le moteur JavaScript, pour Windows et Linux. Le Mac a le sien\nwheels = [\n" + "".join(f'  "./wheels/{n}",\n' for n in L) + "]\n\n[permissions]" + b
with open(P, "w", encoding="utf-8", newline="\n") as f:
    f.write(s)
print(len(L), "roues")
M = tomllib.loads(s)
for nom, mot in {"tagline": M["tagline"], **M["permissions"]}.items():
    if not 0 < len(mot) <= 64 or not (mot[-1].isalnum() or mot[-1] in ")]}"):
        sys.exit(f"blender_manifest.toml, {nom} : {len(mot)} signes. Blender en veut 64 au plus, sans point final")
