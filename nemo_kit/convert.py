"""Formats que Blender ne sait pas lire : convertis par sips (Mac) ou par ffmpeg s'ils sont sur la machine. Le fichier d'origine n'est jamais touché."""
import os
import subprocess
import bpy
from . import machine

STILL = (".heic", ".heif", ".ppm", ".pgm", ".pbm", ".pnm", ".jxl", ".dng")
FILM = (".3gp", ".3g2", ".apng")
SHAKY = (".flv",)                                       # lus par Blender, mais mal d'une version à l'autre : convertis si possible
WAIT = 600                                              # secondes laissées à une conversion


def moving(path):
    """Un WebP animé : Blender n'en lirait que la première image"""
    if not path.lower().endswith(".webp"):
        return False
    try:
        with open(path, "rb") as f:
            d = f.read(64)
    except OSError:
        return False
    return d[:4] == b"RIFF" and d[12:16] == b"VP8X" and bool(d[20] & 2)


def needed(path):
    return path.lower().endswith(STILL + FILM) or moving(path) or path.lower().endswith(SHAKY) and machine.ffmpeg() is not None


def run(args):
    try:
        r = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, timeout=WAIT, check=False, **machine.HUSH)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def good(p):
    return os.path.isfile(p) and os.path.getsize(p) > 0


def convert(path, film=None):
    """→ chemin du fichier converti ; RuntimeError avec un message clair si c'est impossible"""
    from .pixels import Store
    ext, name = os.path.splitext(path)[1].lower(), os.path.basename(path)
    if not os.path.isfile(path):
        raise RuntimeError(f"Fichier introuvable : {name}")
    film = (ext in FILM + SHAKY or moving(path)) if film is None else film
    path, st, tool = os.path.abspath(path), Store(path), machine.ffmpeg()
    stem = os.path.splitext(name)[0]
    if not film:
        out = st.file(stem)
        if machine.MAC and run(["/usr/bin/sips", "-s", "format", "png", path, "--out", out]) and good(out):
            return out
        if tool and run([tool, "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file", "-i", "file:" + path, "-frames:v", "1", "-update", "1", "file:" + out]) and good(out):
            return out
    elif tool:
        if st.pack:                                     # une vidéo ne s'inclut pas dans le projet, et le dossier temporaire disparaît
            st.root = bpy.utils.extension_path_user(__package__, path="conversions", create=True)
        out = st.file(stem, ".mov")                     # ProRes 4444 : garde la transparence et se lit image par image
        if run([tool, "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file", "-i", "file:" + path, "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "prores_ks", "-profile:v", "4", "-pix_fmt", "yuva444p10le", "-c:a", "pcm_s16le", "file:" + out]) and good(out):
            return out
    if not tool:
        raise RuntimeError(f"Blender ne lit pas les fichiers {ext} : {name}. Avec ffmpeg installé sur cette machine, il serait converti tout seul ; sinon, l'exporter en {'ProRes ou H.264' if film else 'PNG'}")
    if moving(path):
        raise RuntimeError(f"Le ffmpeg de cette machine ne lit pas les WebP animés : {name}. Le mettre à jour, ou exporter en GIF, ProRes ou H.264")
    raise RuntimeError(f"La conversion de {name} a échoué. L'exporter en {'ProRes ou H.264' if film else 'PNG'} depuis son logiciel")
