"""Tire de l'ancien zip public le zip principal, sans la roue Windows ARM, et l'index à deux entrées. deux_zips.py <ancien.zip> <index.json> <dossier>"""
import hashlib, json, os, re, shutil, sys, zipfile
old, index, out = sys.argv[1:]
V = "0.8.6"; A, B = f"nemo_kit-{V}-windows-x64-mac-linux.zip", f"nemo_kit-{V}-windows-arm.zip"
os.makedirs(out, exist_ok=True); shutil.copy(old, f"{out}/{B}")
with zipfile.ZipFile(old) as z, zipfile.ZipFile(f"{out}/{A}", "w", zipfile.ZIP_DEFLATED) as w:
    for i in z.infolist():
        if i.filename.endswith("win_arm64.whl"):
            continue
        b = z.read(i)
        if i.filename == "blender_manifest.toml":
            s = b.decode(); t = s.replace('"windows-arm64", ', ""); t = re.sub(r'  "[^"\n]*win_arm64\.whl",\n', "", t)
            assert s.count("\n") == t.count("\n") + 1 and "arm64.whl" not in t and "windows-arm64" not in t, t
            b = t.encode()
        w.writestr(i, b, i.compress_type, 9)
with open(index, encoding="utf-8") as f:
    d = json.load(f)
e = d["data"][0]
def entree(nom, plat):
    p = f"{out}/{nom}"
    return {**e, "platforms": plat, "archive_url": "./" + nom, "archive_size": os.path.getsize(p), "archive_hash": "sha256:" + hashlib.sha256(open(p, "rb").read()).hexdigest()}
d["data"] = [entree(A, ["macos-arm64", "windows-x64", "linux-x64"]), entree(B, ["windows-arm64"])]
with open(f"{out}/index.json", "w", encoding="utf-8", newline="\n") as f:
    json.dump(d, f, indent=2)
print(json.dumps([[x["archive_url"], x["archive_hash"], x["platforms"]] for x in d["data"]], indent=1))
