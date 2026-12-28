"""Mises à jour : quelle version proposer, et ce que Nemo Kit refuse d'installer"""
DIT = {"annoncé": ("announced", "公布"), "gros": ("large", "过大")}
import sys, os, json, hashlib, pathlib, bpy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import updates as U
v = lambda n, **k: {"id": "nemo_kit", "version": n, "blender_version_min": "5.2.0", **k}; new = lambda *L: (U.newest({"data": list(L)}, "0.6.0", (5, 3, 1)) or {}).get("version")
ok("rien de plus récent", new(v("0.6.0"), v("0.5.9")) is None); ok("la plus haute, pas la dernière écrite", new(v("0.10.0"), v("0.9.1")) == "0.10.0", new(v("0.10.0"), v("0.9.1")))
ok("Blender trop vieux", new(v("0.7.0", blender_version_min="6.0.0")) is None); ok("Blender trop récent", new(v("0.7.0", blender_version_max="5.3.0")) is None); ok("autre extension ignorée", new({**v("0.9.0"), "id": "autre"}) is None); ok("dépôt vide", new() is None); ok("version d'un autre système ignorée", new(v("0.9.0", platforms=["vms-vax"]), v("0.8.0", platforms=["vms-vax", U.HERE])) == "0.8.0" and U.HERE.count("-") == 1, U.HERE)
M, W = v("0.7.0", platforms=["macos-arm64", "windows-x64", "linux-x64"], archive_url="tous"), v("0.7.0", platforms=["windows-arm64"], archive_url="arm"); h0 = U.HERE
def pour(s): U.HERE = s; return (U.newest({"data": [M, W]}, "0.6.0", (5, 3, 1)) or {}).get("archive_url")
ok("chaque système reçoit son paquet", h0 in M["platforms"] + W["platforms"] and [pour(s) for s in M["platforms"] + W["platforms"]] == ["tous"] * 3 + ["arm"], h0); U.HERE = h0
p = os.path.join(OUT, "maj_src.zip"); open(p, "wb").write(b"contenu"); u = pathlib.Path(p).as_uri(); h = hashlib.sha256(b"contenu").hexdigest(); to = os.path.join(OUT, "maj_dst.zip")
os.path.exists(to) and os.remove(to)
def refuse(e, mot):
    try: U._fetch(e, u, to)
    except ValueError as x: return mot in str(x) and not os.path.exists(to)
    return False
ok("empreinte fausse refusée", refuse({"archive_url": "./maj_src.zip", "archive_hash": "sha256:" + "0" * 64}, "annoncé")); ok("empreinte absente refusée", refuse({"archive_url": "./maj_src.zip", "archive_hash": ""}, "annoncé"))
m, U.MAX = U.MAX, 3; ok("fichier trop gros refusé", refuse({"archive_url": "./maj_src.zip", "archive_hash": "sha256:" + h}, "gros")); U.MAX = m
U._fetch({"archive_url": "./maj_src.zip", "archive_hash": "sha256:" + h}, u, to); ok("bon fichier gardé", open(to, "rb").read() == b"contenu")
ok("rien ne part sans accès en ligne", bpy.app.online_access or (not U.allowed() and not U.check(False))); ok("adresse du dépôt", U.url().startswith("https://github.com/") and "{}" not in U.url(), U.url())
print("FIN")
