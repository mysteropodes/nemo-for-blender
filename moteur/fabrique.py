"""Fabrique la roue du moteur JavaScript pour cette machine : python moteur/fabrique.py [dossier de sortie]
Il faut un compilateur C : cc sous Linux et Mac, cl (Visual Studio) ou clang sous Windows. Aucune autre dépendance."""
import base64
import ctypes
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile

ICI = os.path.dirname(os.path.abspath(__file__))
V = "0.16.2"                                            # celle de QuickJS-ng ; .N à la fin si seule la porte change
SRC = [os.path.join(ICI, p) for p in ("nemo_js.c", "quickjs/quickjs.c", "quickjs/libregexp.c", "quickjs/libunicode.c", "quickjs/dtoa.c")]
ARM = platform.machine().lower() in ("arm64", "aarch64")


def cible():
    """(nom de la bibliothèque, étiquette de la roue)"""
    if sys.platform == "win32":
        return "nemo_js.dll", "win_arm64" if ARM else "win_amd64"
    if sys.platform == "darwin":
        return "libnemo_js.dylib", "macosx_11_0_" + ("arm64" if ARM else "x86_64")
    return "libnemo_js.so", "manylinux_2_28_" + ("aarch64" if ARM else "x86_64")


def compile_(out):
    if sys.platform == "win32" and shutil.which("cl"):
        # /MT : rien à installer à côté
        c = ["cl", "/nologo", "/O2", "/MT", "/LD", "/std:c11", "/experimental:c11atomics", "/J", "/utf-8", "/w", "/DNDEBUG", "/DWIN32_LEAN_AND_MEAN", "/D_WIN32_WINNT=0x0601", "/D_CRT_SECURE_NO_WARNINGS", "/D_CRT_NONSTDC_NO_DEPRECATE", *SRC, "/link", "/OUT:" + out]
    else:
        cc = os.environ.get("CC") or shutil.which("clang" if sys.platform != "linux" else "gcc") or "cc"
        c = [cc, "-O2", "-std=gnu11", "-DNDEBUG", "-D_GNU_SOURCE", "-fvisibility=hidden", "-fwrapv", "-funsigned-char", "-w", "-shared", "-o", out, *SRC]
        c += ["-static", "-DWIN32_LEAN_AND_MEAN", "-D_WIN32_WINNT=0x0601"] if sys.platform == "win32" else ["-fPIC", "-lm", "-lpthread", "-s"] if sys.platform == "linux" else ["-fPIC"]
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(c, cwd=t, check=True)


def essai(lib):
    """Une addition et un appel vers Python, avant d'emballer"""
    J = ctypes.CDLL(lib)
    CB = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_size_t)
    J.nj_new.restype, J.nj_new.argtypes = ctypes.c_void_p, [CB, ctypes.c_double]
    J.nj_run.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p]
    J.nj_reply.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
    J.nj_text.restype, J.nj_text.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t)]
    J.nj_free.argtypes = [ctypes.c_void_p]
    cb = CB(lambda p, n: J.nj_reply(e, ctypes.string_at(p, n)[::-1], n))
    e, n = J.nj_new(cb, 1.0), ctypes.c_size_t()
    for src, code, want in ((b"[1,2,3].map(x => x ** 2).reduce((a, b) => a + b) + __host0('omen')", 0, b"14nemo"), (b"while (1);", 2, b"")):
        assert J.nj_run(e, src, len(src), None) == code
        assert ctypes.string_at(J.nj_text(e, ctypes.byref(n)), n.value) == want
    J.nj_free(e)
    print("moteur essayé : bon")


def emballe(lib, nom, plat, dest):
    info = f"nemo_js-{V}.dist-info"
    with open(lib, "rb") as f, open(os.path.join(ICI, "quickjs", "LICENSE"), "rb") as g:
        dll, lic = f.read(), g.read()
    F = {"nemo_js/__init__.py": f'"""Moteur JavaScript de Nemo Kit : QuickJS-ng {V} (licence MIT)."""\nimport os\nLIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "{nom}")\n'.encode(), "nemo_js/" + nom: dll,
         info + "/licenses/LICENSE-quickjs.txt": lic,
         info + "/METADATA": f"Metadata-Version: 2.1\nName: nemo-js\nVersion: {V}\nSummary: JavaScript engine of Nemo Kit (QuickJS-ng behind a small C interface)\nLicense: MIT\n".encode(),
         info + "/WHEEL": f"Wheel-Version: 1.0\nGenerator: nemo-kit\nRoot-Is-Purelib: false\nTag: py3-none-{plat}\n".encode()}
    h = lambda b: "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(b).digest()).rstrip(b"=").decode()
    F[info + "/RECORD"] = ("".join(f"{k},{h(v)},{len(v)}\n" for k, v in F.items()) + info + "/RECORD,,\n").encode()
    os.makedirs(dest, exist_ok=True)
    out = os.path.join(dest, f"nemo_js-{V}-py3-none-{plat}.whl")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in F.items():
            i = zipfile.ZipInfo(k, (2026, 1, 1, 0, 0, 0))
            i.compress_type, i.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(i, v)
    print(out, os.path.getsize(out))


if __name__ == "__main__":
    nom, plat = cible()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:      # Windows garde la bibliothèque ouverte après l'essai
        lib = os.path.join(t, nom)
        compile_(lib)
        essai(lib)
        emballe(lib, nom, plat, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, "..", "nemo_kit", "wheels")))
