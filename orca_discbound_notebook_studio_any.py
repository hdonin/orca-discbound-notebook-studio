# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "numpy>=1.26.0",
#   "manifold3d>=3.0.0,<4",
#   "contourpy>=1.2.0",
#   "shapely>=2.0.0",
#   "fonttools>=4.69.1",
# ]
#
# [tool.orcaslicer.plugin]
# name = "Orca Discbound Notebook Studio"
# version = "2.3.0"
# author = "sevenlabs3d"
# description = "Image-to-3D Notebook Cover & Custom Binding Studio: 5 binding systems (Discs, Wire-O 2:1/3:1, Spiral 4:1, 6-Ring Binder), up to 16-color vectorization with interactive drag/zoom & palette editor, 5 print modes (Face-Down AMS, 3D Embossed, Smart Outline Relief, Debossed, Single-Extruder Layer Swap), curved text, dual-sided custom discs, and printer-preserving 3MF/STL/SVG export."
# ///
"""
Orca Discbound Notebook Studio v2.3.0 — by SevenLabs 3D (@sevenlabs3d)
100% Offline, Wheel-Only, Watertight (0 Open Edges), Printer-Preserving 3MF/STL/SVG.
"""

from __future__ import annotations

import base64
import io
import json
import math
import os
import struct
import sys
import time
import re
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib
from typing import Any, Dict, List, Optional, Tuple

import contourpy
import numpy as np
import shapely
from shapely import affinity as _shp_aff
from shapely.geometry import (
    GeometryCollection as _ShpGC,
    LineString as _ShpLineString,
    MultiPolygon as _ShpMultiPolygon,
    Point as _ShpPoint,
    Polygon as _ShpPolygon,
    box as _shp_box,
)
from shapely.ops import unary_union as _shp_unary_union
from shapely.ops import nearest_points as _shp_nearest_points
from shapely.prepared import prep as _shp_prep

try:
    import manifold3d as _m3d  # type: ignore
except Exception:
    _m3d = None

try:
    from fontTools.ttLib import TTFont as _TTFont  # type: ignore
    from fontTools.pens.recordingPen import RecordingPen as _RecordingPen  # type: ignore
except Exception:
    _TTFont = None
    _RecordingPen = None

PLUGIN_NAME = "Orca Discbound Notebook Studio"
PLUGIN_VERSION = "2.3.0"
PLUGIN_AUTHOR = "sevenlabs3d"

# ---------------------------------------------------------------------------
# Presets, Binding Systems, Print Modes & Patterns
# ---------------------------------------------------------------------------
NOTEBOOK_PRESETS: Dict[str, Dict[str, Any]] = {
    "ci_medio": {"name": "Discbound Medium (CI)", "pt": "Caderno Inteligente Médio", "w": 190.0, "h": 255.0, "discs": 9, "pitch": 25.4, "corner": 8.0},
    "ci_a5": {"name": "Discbound A5 (CI)", "pt": "Caderno Inteligente A5", "w": 155.0, "h": 220.0, "discs": 8, "pitch": 25.4, "corner": 7.0},
    "ci_grande": {"name": "Discbound Large (CI)", "pt": "Caderno Inteligente Grande", "w": 215.0, "h": 280.0, "discs": 11, "pitch": 25.4, "corner": 8.0},
    "hp_classic": {"name": "Happy Planner Classic", "pt": "Happy Planner Classic", "w": 178.0, "h": 235.0, "discs": 9, "pitch": 25.4, "corner": 7.0},
    "hp_mini": {"name": "Happy Planner Mini", "pt": "Happy Planner Mini", "w": 117.0, "h": 178.0, "discs": 7, "pitch": 25.4, "corner": 6.0},
    "a5_std": {"name": "ISO A5 Notebook", "pt": "Caderno ISO A5", "w": 152.0, "h": 214.0, "discs": 8, "pitch": 25.4, "corner": 6.0},
    "a5_plus": {"name": "ISO A5+ Overhang (A5 Inside)", "pt": "ISO A5+ Com Sobra (Miolo A5)", "w": 158.0, "h": 226.0, "discs": 8, "pitch": 25.4, "corner": 7.0},
    "a6_pocket": {"name": "ISO A6 Pocket", "pt": "ISO A6 Bolso", "w": 110.0, "h": 152.0, "discs": 6, "pitch": 25.4, "corner": 6.0},
    "a6_plus": {"name": "ISO A6+ Overhang (A6 Inside)", "pt": "ISO A6+ Com Sobra (Miolo A6)", "w": 115.0, "h": 164.0, "discs": 6, "pitch": 25.4, "corner": 6.0},
    "b5_study": {"name": "ISO B5 Study", "pt": "ISO B5 Estudo", "w": 182.0, "h": 257.0, "discs": 9, "pitch": 25.4, "corner": 7.0},
    "a4_pro": {"name": "ISO A4 Pro", "pt": "ISO A4 Pro", "w": 214.0, "h": 300.0, "discs": 11, "pitch": 25.4, "corner": 8.0},
    "memo_a6_top": {"name": "A6 Top-Bound Notepad (Memo)", "pt": "Bloco A6 Topo (Memo)", "w": 108.0, "h": 152.0, "discs": 4, "pitch": 25.4, "corner": 7.0, "edge": "top"},
    "memo_a7_top": {"name": "A7 Pocket Notepad (Memo)", "pt": "Bloco A7 Bolso (Memo)", "w": 82.0, "h": 115.0, "discs": 3, "pitch": 25.4, "corner": 6.0, "edge": "top"},
    "custom": {"name": "Custom Size", "pt": "Tamanho Personalizado", "w": 160.0, "h": 220.0, "discs": 8, "pitch": 25.4, "corner": 7.0},
}

BINDING_SYSTEMS = [
    {"id": "discs", "en": "Discs (Mushroom Slots)", "pt": "Discos (Furo Cogumelo)"},
    {"id": "wireo_21", "en": "Wire-O 2:1 (Double Loop)", "pt": "Wire-O 2:1 (Duplo Anel)"},
    {"id": "wireo_31", "en": "Wire-O 3:1 (Fine Loop)", "pt": "Wire-O 3:1 (Passo Fino)"},
    {"id": "spiral_41", "en": "Spiral 4:1 (6.35mm Pitch)", "pt": "Espiral 4:1 (Passo 6,35mm)"},
    {"id": "spiral_6mm", "en": "Spiral 6mm (BR Standard)", "pt": "Espiral 6mm (Padrão BR)"},
    {"id": "binder_6", "en": "6-Ring Binder (A5/A6)", "pt": "Fichário 6 Argolas (A5/A6)"},
    {"id": "custom_holes", "en": "Custom Pitch Holes", "pt": "Furação Personalizada"},
]

COVER_STYLES = [
    {"id": "facedown", "en": "Face-Down Flush (AMS/CFS)", "pt": "Face-Down Flush (AMS/CFS)"},
    {"id": "smart_relief", "en": "Smart Outline 3D Relief", "pt": "Relevo 3D Contorno Destacado"},
    {"id": "embossed", "en": "3D Tactile Embossed", "pt": "Alto-Relevo 3D Tátil"},
    {"id": "debossed", "en": "Debossed / Engraved", "pt": "Baixo-Relevo / Gravado"},
    {"id": "layer_swap", "en": "Layer Swap (No AMS!)", "pt": "Troca de Camada (Sem AMS!)"},
    {"id": "cutout", "en": "Cutout / Peek-Through Stencil", "pt": "Vazado / Stencil (Folha Aparece)"},
]

PATTERNS = [
    {"id": "botanical", "en": "Botanical Floral", "pt": "Floral Botânico"},
    {"id": "starry", "en": "Starry Swirl", "pt": "Noite Estrelada"},
    {"id": "celestial", "en": "Celestial Moons", "pt": "Luas Celestiais"},
    {"id": "bauhaus", "en": "Bauhaus Geo", "pt": "Geométrico Bauhaus"},
    {"id": "hearts", "en": "Kawaii Hearts & Stars", "pt": "Corações & Estrelas"},
    {"id": "stripes", "en": "Candy Stripes & Badge", "pt": "Listras & Emblema"},
    {"id": "polka", "en": "Classic Polka Dots", "pt": "Poá Clássico"},
    {"id": "minimal", "en": "Executive Minimal", "pt": "Minimalista Executivo"},
    {"id": "tri_gradient", "en": "Triangle Cutout Gradient", "pt": "Triângulos em Degradê (Vazado)"},
    {"id": "hex_gradient", "en": "Hexagon Cutout Gradient", "pt": "Hexágonos em Degradê (Vazado)"},
    {"id": "diamond_gradient", "en": "Diamond Cutout Gradient", "pt": "Diamantes em Degradê (Vazado)"},
    {"id": "halftone_gradient", "en": "Halftone Dots Gradient", "pt": "Pontos Halftone em Degradê (Vazado)"},
    {"id": "geo_lattice", "en": "Faceted Geo Lattice (Cutout)", "pt": "Malha Geométrica Vazada"},
    {"id": "floral_bold", "en": "Bold Botanical Silhouette", "pt": "Floral Botânico Bold"},
    {"id": "math_chalk", "en": "Math & Geometry Study", "pt": "Fórmulas & Geometria"},
]

DISC_STYLES = [
    {"id": "solid", "en": "Solid Classic"},
    {"id": "ring", "en": "Open Ring"},
    {"id": "heart", "en": "Heart Cutout"},
    {"id": "star", "en": "Star Cutout"},
    {"id": "flower", "en": "Flower Cutout"},
    {"id": "hex", "en": "Honeycomb Hex"},
    {"id": "dual_spiral", "en": "Dual-Sided 2-Color Spiral"},
    {"id": "dual_celestial", "en": "Dual-Sided 2-Color Stars"},
    {"id": "dual_heart", "en": "Dual-Sided 2-Color Heart"},
    {"id": "dual_custom", "en": "Dual-Sided Custom Icon"},
]

BG_TEXTURES = [
    {"id": "none", "en": "None"},
    {"id": "grid", "en": "Aesthetic Grid"},
    {"id": "stripes", "en": "Fine Vertical Stripes"},
    {"id": "dots", "en": "Polka Dots"},
    {"id": "diag_grid", "en": "Diagonal Grid"},
]

SCATTER_TYPES = [
    {"id": "none", "en": "None"},
    {"id": "sparkles", "en": "Sparkles & Stars"},
    {"id": "hearts", "en": "Hearts"},
    {"id": "flowers", "en": "Mini Flowers"},
    {"id": "butterflies", "en": "Butterflies"},
    {"id": "moons", "en": "Moons & Dots"},
    {"id": "geometric", "en": "Geometric Shapes"},
    {"id": "paws", "en": "Paw Prints"},
    {"id": "leaves", "en": "Botanical Leaves"},
    {"id": "bolts", "en": "Lightning Bolts"},
]

RAINBOW_DISCS_HEX = ["#f472b6", "#c084fc", "#60a5fa", "#34d399", "#facc15", "#fb923c"]

ART_FRAMES = [
    {"id": "full", "en": "Full Cover"},
    {"id": "circle", "en": "Circular Medallion"},
    {"id": "oval", "en": "Oval Cameo"},
    {"id": "arch", "en": "Arch Window"},
    {"id": "polaroid", "en": "Rounded Polaroid"},
    {"id": "heart", "en": "Heart Frame"},
    {"id": "scalloped_heart", "en": "Scalloped Heart (Lace)"},
    {"id": "scalloped_rect", "en": "Scalloped Stamp Frame"},
]




# ---------------------------------------------------------------------------
# Pure-Python PNG Encoder (0 Pillow needed)
# ---------------------------------------------------------------------------
def _encode_png_rgb(rgb: np.ndarray) -> bytes:
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, 6)) + _chunk(b"IEND", b"")


def _hex_to_rgb(h: str) -> Tuple[int, int, int]:
    s = str(h or "#14b8a6").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        return (20, 184, 166)
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except Exception:
        return (20, 184, 166)


def _rgb_luma(h: str) -> float:
    r, g, b = _hex_to_rgb(h)
    return 0.299 * r + 0.587 * g + 0.114 * b


def _iter_polys(geom: Any) -> List[_ShpPolygon]:
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, _ShpPolygon):
        return [geom] if geom.area > 1e-4 else []
    if isinstance(geom, (_ShpMultiPolygon, _ShpGC)):
        out: List[_ShpPolygon] = []
        for g in geom.geoms:
            out.extend(_iter_polys(g))
        return out
    return []


def _rounded_rect(x0: float, y0: float, x1: float, y1: float, r: float) -> _ShpPolygon:
    r = max(0.0, min(r, (x1 - x0) * 0.45, (y1 - y0) * 0.45))
    if r <= 0.05:
        return _shp_box(x0, y0, x1, y1)
    return _shp_box(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, quad_segs=10)


# ---------------------------------------------------------------------------
# Font Loading & Straight / Curved Text Vectorizer (Accents Supported)
# ---------------------------------------------------------------------------
_FONT_CACHE: Dict[str, Any] = {}



_WIN_FONT_LABELS: Dict[str, str] = {
    "arial": "Arial", "arialbd": "Arial Bold", "arialbi": "Arial Bold Italic", "ariali": "Arial Italic", "ariblk": "Arial Black",
    "bahnschrift": "Bahnschrift", "calibri": "Calibri", "calibrib": "Calibri Bold", "cambriab": "Cambria Bold",
    "candarab": "Candara Bold", "comic": "Comic Sans MS", "comicbd": "Comic Sans MS Bold",
    "consolab": "Consolas Bold", "constanb": "Constantia Bold", "corbelb": "Corbel Bold", "courbd": "Courier New Bold",
    "ebrimabd": "Ebrima Bold", "framd": "Franklin Gothic", "gabriola": "Gabriola (Script)",
    "georgia": "Georgia", "georgiab": "Georgia Bold", "impact": "Impact", "inkfree": "Ink Free (Handwriting)",
    "javatext": "Javanese Text", "lucon": "Lucida Console", "mvboli": "MV Boli (Handwriting)",
    "palab": "Palatino Bold", "segoepr": "Segoe Print", "segoeprb": "Segoe Print Bold",
    "segoesc": "Segoe Script", "segoescb": "Segoe Script Bold", "segoeui": "Segoe UI", "segoeuib": "Segoe UI Bold",
    "seguibl": "Segoe UI Black", "sylfaen": "Sylfaen", "tahoma": "Tahoma", "tahomabd": "Tahoma Bold",
    "times": "Times New Roman", "timesbd": "Times New Roman Bold", "trebucbd": "Trebuchet MS Bold",
    "verdana": "Verdana", "verdanab": "Verdana Bold", "brushsci": "Brush Script MT",
    "curlz___": "Curlz MT", "frscript": "French Script MT", "harrington": "Harrington",
    "jokerman": "Jokerman", "itckrist": "Kristen ITC", "papyrus": "Papyrus", "playbill": "Playbill",
    "stencil": "Stencil", "vivaldi": "Vivaldi (Script)",
}


def _list_system_fonts() -> List[Dict[str, str]]:
    """Lists installed .ttf/.otf fonts by filename only (ZERO file open() calls during scan!)."""
    dirs: List[str] = []
    if os.name == "nt":
        windir = os.environ.get("WINDIR", "C:/Windows")
        dirs.append(os.path.join(windir, "Fonts"))
        localapp = os.environ.get("LOCALAPPDATA", "")
        if localapp:
            dirs.append(os.path.join(localapp, "Microsoft", "Windows", "Fonts"))
    else:
        dirs.extend([
            "/usr/share/fonts",
            os.path.expanduser("~/.local/share/fonts"),
            "/System/Library/Fonts",
            "/Library/Fonts",
            os.path.expanduser("~/Library/Fonts"),
        ])

    seen_labels: Dict[str, str] = {}
    for d in dirs:
        if not d or not os.path.isdir(d):
            continue
        try:
            if os.name == "nt":
                entries = [(d, fn) for fn in os.listdir(d)]
            else:
                entries = []
                for dp, _, fns in os.walk(d):
                    for fn in fns:
                        entries.append((dp, fn))
        except Exception:
            continue
        for dp, fn in entries:
            low = fn.lower()
            if not (low.endswith(".ttf") or low.endswith(".otf")):
                continue
            stem = os.path.splitext(fn)[0]
            label = _WIN_FONT_LABELS.get(stem.lower())
            if not label:
                label = stem.replace("_", " ").replace("-", " ").strip()
                if label.islower():
                    label = label.title()
            full_path = os.path.join(dp, fn).replace("\\", "/")
            if label not in seen_labels:
                seen_labels[label] = full_path
    out = [{"label": k, "path": v} for k, v in sorted(seen_labels.items(), key=lambda kv: kv[0].lower())]
    return out


def _find_font_path(font_style: str) -> Optional[str]:
    if font_style and (font_style.lower().endswith(".ttf") or font_style.lower().endswith(".otf")) and os.path.isfile(font_style):
        return font_style
    candidates = {
        "playful": [
            "C:/Windows/Fonts/comicbd.ttf",
            "C:/Windows/Fonts/segoesc.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ],
        "serif": [
            "C:/Windows/Fonts/georgiab.ttf",
            "C:/Windows/Fonts/timesbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        ],
        "clean": [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ],
    }
    for p in candidates.get(font_style, candidates["clean"]):
        if os.path.isfile(p):
            return p
    for root in ("/usr/share/fonts", "C:/Windows/Fonts", "/System/Library/Fonts"):
        if os.path.isdir(root):
            for dp, _, fns in os.walk(root):
                for fn in fns:
                    if fn.lower().endswith(".ttf") and "bold" in fn.lower():
                        return os.path.join(dp, fn)
    return None


def _glyph_to_poly(font: Any, ch: str) -> Tuple[Optional[Any], float]:
    cmap = font.getBestCmap() or {}
    gid = cmap.get(ord(ch))
    if not gid:
        return None, float(font["head"].unitsPerEm) * 0.35
    gset = font.getGlyphSet()
    if gid not in gset:
        return None, float(font["head"].unitsPerEm) * 0.35
    adv = float(font["hmtx"][gid][0])
    pen = _RecordingPen()
    gset[gid].draw(pen)
    contours: List[List[Tuple[float, float]]] = []
    cur: List[Tuple[float, float]] = []
    for op, pts in pen.value:
        if op == "moveTo":
            if len(cur) >= 3:
                contours.append(cur)
            cur = [pts[0]]
        elif op == "lineTo":
            cur.append(pts[0])
        elif op == "qCurveTo":
            p0 = cur[-1] if cur else (0.0, 0.0)
            for i in range(len(pts)):
                if i < len(pts) - 1:
                    ctrl = pts[i]
                    nxt = pts[i + 1]
                    p2 = nxt if i == len(pts) - 2 else ((ctrl[0] + nxt[0]) * 0.5, (ctrl[1] + nxt[1]) * 0.5)
                    for step in range(1, 5):
                        t = step / 4.0
                        mt = 1.0 - t
                        cur.append((
                            mt * mt * p0[0] + 2 * mt * t * ctrl[0] + t * t * p2[0],
                            mt * mt * p0[1] + 2 * mt * t * ctrl[1] + t * t * p2[1],
                        ))
                    p0 = p2
        elif op == "curveTo":
            p0 = cur[-1] if cur else (0.0, 0.0)
            p1, p2, p3 = pts
            for step in range(1, 6):
                t = step / 5.0
                mt = 1.0 - t
                cur.append((
                    mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0],
                    mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1],
                ))
        elif op in ("closePath", "endPath"):
            if len(cur) >= 3:
                contours.append(cur)
            cur = []
    if len(cur) >= 3:
        contours.append(cur)
    if not contours:
        return None, adv

    polys = []
    for c in contours:
        if len(c) >= 3:
            p = _ShpPolygon(c).buffer(0)
            if not p.is_empty and p.area > 1.0:
                polys.append(p)
    if not polys:
        return None, adv
    # Even-odd parity using symmetric difference so counters/holes (O, A, B, P) stay crisp
    res = polys[0]
    for p in polys[1:]:
        res = res.symmetric_difference(p).buffer(0)
    return res, adv


def _build_text_poly(
    text: str,
    font_style: str = "playful",
    target_w: float = 110.0,
    max_h: float = 55.0,
    curve_deg: float = 0.0,
    custom_font_b64: str = "",
) -> Optional[Any]:
    lines = [ln.strip() for ln in str(text or "").splitlines() if ln.strip()]
    if not lines or _TTFont is None or _RecordingPen is None:
        return None
    font = None
    if custom_font_b64:
        ckey = f"b64:{len(custom_font_b64)}:{custom_font_b64[:24]}:{custom_font_b64[-24:]}"
        if ckey not in _FONT_CACHE:
            try:
                _FONT_CACHE[ckey] = _TTFont(io.BytesIO(base64.b64decode(custom_font_b64)))
            except Exception:
                _FONT_CACHE[ckey] = None
        font = _FONT_CACHE[ckey]
    if font is None:
        fpath = _find_font_path(font_style)
        if not fpath:
            return None
        if fpath not in _FONT_CACHE:
            _FONT_CACHE[fpath] = _TTFont(fpath)
        font = _FONT_CACHE[fpath]
    upm = float(font["head"].unitsPerEm or 1000.0)

    line_polys: List[Any] = []
    line_step = upm * 1.25
    curve_deg = float(np.clip(curve_deg, -180.0, 180.0))

    for li, line in enumerate(lines):
        glyphs: List[Tuple[Optional[Any], float]] = []
        total_adv = 0.0
        for ch in line:
            gp, adv = _glyph_to_poly(font, ch)
            glyphs.append((gp, adv))
            total_adv += adv
        if total_adv <= 1.0:
            continue

        y_off = -li * line_step
        if abs(curve_deg) < 2.0:
            cx = -total_adv * 0.5
            placed = []
            for gp, adv in glyphs:
                if gp is not None and not gp.is_empty:
                    placed.append(_shp_aff.translate(gp, xoff=cx, yoff=y_off))
                cx += adv
            if placed:
                line_polys.append(_shp_unary_union(placed).buffer(0))
        else:
            # Curved / arched text along circular arc!
            arc_rad = math.radians(abs(curve_deg))
            radius = total_adv / max(0.15, arc_rad)
            sign = 1.0 if curve_deg > 0 else -1.0  # + = rainbow arch, - = smile curve
            placed = []
            acc = 0.0
            for gp, adv in glyphs:
                mid = acc + adv * 0.5
                frac = (mid / total_adv) - 0.5  # -0.5 .. +0.5
                ang = frac * arc_rad * sign
                if gp is not None and not gp.is_empty:
                    # Center glyph horizontally at 0 before rotating
                    g0 = _shp_aff.translate(gp, xoff=-adv * 0.5, yoff=0.0)
                    gr = _shp_aff.rotate(g0, -math.degrees(ang), origin=(0.0, 0.0))
                    px = radius * math.sin(ang)
                    py = (radius * math.cos(ang) - radius) * sign + y_off
                    placed.append(_shp_aff.translate(gr, xoff=px, yoff=py))
                acc += adv
            if placed:
                line_polys.append(_shp_unary_union(placed).buffer(0))

    if not line_polys:
        return None
    u = _shp_unary_union(line_polys).buffer(0)
    minx, miny, maxx, maxy = u.bounds
    bw = max(1e-3, maxx - minx)
    bh = max(1e-3, maxy - miny)
    sc = min(target_w / bw, max_h / bh)
    u = _shp_aff.translate(u, xoff=-(minx + maxx) * 0.5, yoff=-(miny + maxy) * 0.5)
    u = _shp_aff.scale(u, xfact=sc, yfact=sc, origin=(0.0, 0.0))
    return u.buffer(0)


# ---------------------------------------------------------------------------
# 5 Binding Systems (Discs, Wire-O 2:1, Wire-O 3:1, Spiral 4:1, 6-Ring Binder)
# ---------------------------------------------------------------------------
def _make_mushroom_slot(cx: float, cy: float, tol: float = 0.0, right_side: bool = False) -> _ShpPolygon:
    t = float(np.clip(tol, -0.45, 0.45))
    neck_h = 3.1 + t
    neck_len = 4.2
    head_r = 2.45 + t * 0.45
    head_span = 4.2 + t * 0.5
    s = -1.0 if right_side else 1.0

    stem = _shp_box(
        min(cx - 2.0 * s, cx + (neck_len + 1.0) * s),
        cy - neck_h * 0.5,
        max(cx - 2.0 * s, cx + (neck_len + 1.0) * s),
        cy + neck_h * 0.5,
    )
    mouth = _ShpPolygon([
        (cx - 1.5 * s, cy - neck_h * 0.5 - 1.1),
        (cx + 1.3 * s, cy - neck_h * 0.5),
        (cx + 1.3 * s, cy + neck_h * 0.5),
        (cx - 1.5 * s, cy + neck_h * 0.5 + 1.1),
    ])
    hx = cx + (neck_len + 1.6) * s
    cap = _ShpLineString([(hx, cy - head_span * 0.5), (hx, cy + head_span * 0.5)]).buffer(head_r, quad_segs=10)
    return _shp_unary_union([stem, mouth, cap]).buffer(0)


def _compute_binding_holes(
    w: float,
    h: float,
    binding_type: str,
    num_discs: int,
    pitch: float,
    tol: float,
    right_side: bool = False,
    binding_edge: str = "left",
) -> Tuple[List[_ShpPolygon], List[float], float]:
    """
    Returns (hole_polygons, positions_along_edge, spine_safe_margin_mm).
    When binding_edge == "top", rotates left-edge binding holes by -90 deg onto y = +h/2.
    """
    if binding_edge == "top":
        holes_l, pos_l, margin = _compute_binding_holes(h, w, binding_type, num_discs, pitch, tol, right_side=False, binding_edge="left")
        holes_t = [_shp_aff.rotate(hp, -90.0, origin=(0.0, 0.0)) for hp in holes_l]
        return holes_t, pos_l, margin
    edge_x = w * 0.5 if right_side else -w * 0.5
    s = -1.0 if right_side else 1.0
    t = float(np.clip(tol, -0.45, 0.45))

    if binding_type == "wireo_21":
        p = 12.7  # 2 holes per inch
        n = max(4, int((h - 16.0) // p) + 1)
        span = (n - 1) * p
        ys = [-span * 0.5 + i * p for i in range(n)]
        hx = edge_x + 4.8 * s
        hw, hh = 4.0 + t, 6.0 + t
        holes = [_rounded_rect(hx - hw * 0.5, y - hh * 0.5, hx + hw * 0.5, y + hh * 0.5, 0.8) for y in ys]
        return holes, ys, 9.0

    if binding_type == "wireo_31":
        p = 8.467  # 3 holes per inch
        n = max(6, int((h - 14.0) // p) + 1)
        span = (n - 1) * p
        ys = [-span * 0.5 + i * p for i in range(n)]
        hx = edge_x + 4.2 * s
        hs = 4.0 + t
        holes = [_rounded_rect(hx - hs * 0.5, y - hs * 0.5, hx + hs * 0.5, y + hs * 0.5, 0.7) for y in ys]
        return holes, ys, 8.0

    if binding_type == "spiral_41":
        p = 6.35  # 4 holes per inch
        n = max(8, int((h - 12.0) // p) + 1)
        span = (n - 1) * p
        ys = [-span * 0.5 + i * p for i in range(n)]
        hx = edge_x + 4.5 * s
        r = max(1.4, 2.0 + t * 0.5)
        holes = [_ShpPoint(hx, y).buffer(r, quad_segs=14) for y in ys]
        return holes, ys, 8.0

    if binding_type == "spiral_6mm":
        p = 6.0  # Brazilian standard 6mm pitch (Lassane / Excentrix / Marpax)
        n = max(8, int((h - 12.0) // p) + 1)
        span = (n - 1) * p
        ys = [-span * 0.5 + i * p for i in range(n)]
        hx = edge_x + 4.5 * s
        r = max(1.4, 2.0 + t * 0.5)
        holes = [_ShpPoint(hx, y).buffer(r, quad_segs=14) for y in ys]
        return holes, ys, 8.0

    if binding_type == "custom_holes":
        p = float(np.clip(pitch if pitch > 0 else 8.467, 5.0, 32.0))
        n = max(4, int((h - 14.0) // p) + 1)
        span = (n - 1) * p
        ys = [-span * 0.5 + i * p for i in range(n)]
        hx = edge_x + 4.8 * s
        r = max(1.4, 2.0 + t * 0.5)
        holes = [_ShpPoint(hx, y).buffer(r, quad_segs=14) for y in ys]
        return holes, ys, 9.0

    if binding_type == "binder_6":
        # Standard 6-ring Filofax/A5/A6 layout: 3+3 grouped 6.0mm holes
        gap_mid = 70.0 if h >= 195.0 else 51.0
        g_step = 19.0
        half_gap = gap_mid * 0.5
        ys = [
            -half_gap - 2 * g_step,
            -half_gap - g_step,
            -half_gap,
            half_gap,
            half_gap + g_step,
            half_gap + 2 * g_step,
        ]
        # Keep inside cover height with 10mm margin
        ys = [y for y in ys if abs(y) <= h * 0.5 - 8.0]
        hx = edge_x + 9.5 * s
        r = max(2.2, 3.0 + t * 0.5)
        holes = [_ShpPoint(hx, y).buffer(r, quad_segs=18) for y in ys]
        return holes, ys, 14.5

    # Default: Discbound mushroom slots
    n = max(2, int(num_discs))
    max_fit = max(2, int((h - 20.0) // pitch) + 1)
    n = min(n, max_fit)
    span = (n - 1) * pitch
    ys = [-span * 0.5 + i * pitch for i in range(n)]
    holes = [_make_mushroom_slot(edge_x, y, tol, right_side=right_side) for y in ys]
    return holes, ys, 10.5


def _build_cover_base(
    w: float,
    h: float,
    binding_type: str,
    num_discs: int,
    pitch: float,
    corner_r: float,
    tol: float,
    right_side: bool = False,
    binding_edge: str = "left",
) -> Tuple[_ShpPolygon, List[float], int, float]:
    base = _rounded_rect(-w * 0.5, -h * 0.5, w * 0.5, h * 0.5, corner_r)
    holes, ys, spine_margin = _compute_binding_holes(w, h, binding_type, num_discs, pitch, tol, right_side=right_side, binding_edge=binding_edge)
    punched = base.difference(_shp_unary_union(holes)).buffer(0)
    # Count open holes cleanly
    open_holes = sum(1 for hpoly in holes if punched.intersection(hpoly).area < 0.1)
    return punched, ys, open_holes, spine_margin


def _cut_elastic_slots(
    cover_poly: _ShpPolygon,
    w: float,
    h: float,
    elastic_w: float = 9.0,
    binding_edge: str = "left",
    right_side: bool = False,
) -> _ShpPolygon:
    """Cuts 2 clean vertical/horizontal rounded slots near the fore-edge for a flat elastic closure band."""
    ew = float(np.clip(elastic_w, 5.0, 16.0))
    slot_th = 2.2
    if binding_edge == "top":
        sy = -h * 0.5 + 14.0
        xs = [-w * 0.24, w * 0.24]
        slots = [_rounded_rect(x - ew * 0.5, sy - slot_th * 0.5, x + ew * 0.5, sy + slot_th * 0.5, 0.9) for x in xs]
    else:
        fore_sign = -1.0 if right_side else 1.0
        sx = fore_sign * (w * 0.5 - 14.0)
        ys = [-h * 0.24, h * 0.24]
        slots = [_rounded_rect(sx - slot_th * 0.5, y - ew * 0.5, sx + slot_th * 0.5, y + ew * 0.5, 0.9) for y in ys]
    return cover_poly.difference(_shp_unary_union(slots)).buffer(0)


# ---------------------------------------------------------------------------
# Built-In Vector Patterns (8 Rich Multicolor Designs)
# ---------------------------------------------------------------------------
def _make_flower(cx: float, cy: float, r: float, petals: int = 5, rot_deg: float = 0.0) -> Tuple[_ShpPolygon, _ShpPolygon]:
    ps = []
    for k in range(petals):
        a = math.radians(rot_deg + k * 360.0 / petals)
        px = cx + math.cos(a) * r * 0.56
        py = cy + math.sin(a) * r * 0.56
        ps.append(_ShpPoint(px, py).buffer(r * 0.48, quad_segs=10))
    bloom = _shp_unary_union(ps).buffer(0)
    center = _ShpPoint(cx, cy).buffer(r * 0.30, quad_segs=10)
    return bloom.difference(center).buffer(0), center


def _make_star(cx: float, cy: float, r_out: float, r_in: float, pts_n: int = 5, rot_deg: float = 90.0) -> _ShpPolygon:
    pts = []
    for i in range(pts_n * 2):
        a = math.radians(rot_deg + i * 180.0 / pts_n)
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return _ShpPolygon(pts).buffer(0)


def _make_heart(cx: float, cy: float, size: float) -> _ShpPolygon:
    ts = np.linspace(0.0, 2.0 * math.pi, 40, endpoint=False)
    xs = 16.0 * np.sin(ts) ** 3
    ys = 13.0 * np.cos(ts) - 5.0 * np.cos(2 * ts) - 2.0 * np.cos(3 * ts) - np.cos(4 * ts)
    sc = size / 32.0
    return _ShpPolygon([(cx + float(x) * sc, cy + float(y) * sc) for x, y in zip(xs, ys)]).buffer(0)


def _build_pattern_layers(pattern_id: str, w: float, h: float, grad_dir: str = "ltr") -> List[Optional[Any]]:
    c1, c2, c3 = [], [], []
    if pattern_id == "botanical":
        spots = [
            (-0.28, 0.36, 17, 15), (0.30, 0.38, 15, 35), (-0.30, -0.35, 16, 45),
            (0.28, -0.36, 18, 10), (0.36, 0.02, 13, 22), (-0.34, 0.04, 12, 55),
            (0.02, 0.42, 11, 0), (0.04, -0.41, 12, 28),
        ]
        for fx, fy, fr, rot in spots:
            bl, ct = _make_flower(fx * w + 4.0, fy * h, fr * (w / 155.0), 5, rot)
            c1.append(bl)
            c2.append(ct)
            c3.append(_ShpPoint(fx * w + 4.0 + fr * 0.9, fy * h - fr * 0.4).buffer(fr * 0.25, quad_segs=8))
    elif pattern_id == "starry":
        for sx, sy, r0 in [(-0.18, 0.28, 22), (0.24, 0.32, 18), (0.05, -0.34, 24)]:
            pts = []
            for k in range(32):
                t = k / 31.0
                ang = t * 3.2 * math.pi
                rr = r0 * (0.2 + 0.8 * t) * (w / 155.0)
                pts.append((sx * w + 5.0 + math.cos(ang) * rr, sy * h + math.sin(ang) * rr))
            c1.append(_ShpLineString(pts).buffer(2.8, quad_segs=8))
        for sx, sy, sr in [(-0.28, 0.36, 10), (0.30, 0.38, 12), (0.32, -0.24, 9), (-0.25, -0.32, 11)]:
            c2.append(_make_star(sx * w + 5.0, sy * h, sr, sr * 0.45, 5, 90))
        c3.append(_shp_box(-w * 0.5, -h * 0.5, w * 0.5, -h * 0.38))
    elif pattern_id == "celestial":
        moon_out = _ShpPoint(w * 0.28, h * 0.34).buffer(17.0, quad_segs=18)
        moon_cut = _ShpPoint(w * 0.28 + 7.5, h * 0.34 + 3.5).buffer(14.5, quad_segs=18)
        c2.append(moon_out.difference(moon_cut).buffer(0))
        for sx, sy, sr in [(-0.26, 0.34, 11), (0.30, -0.32, 12), (-0.28, -0.35, 9), (0.02, 0.41, 8), (0.02, -0.40, 8)]:
            c1.append(_make_star(sx * w + 5.0, sy * h, sr, sr * 0.32, 4, 0))
        frame = _rounded_rect(-w * 0.42 + 5.0, -h * 0.44, w * 0.45, h * 0.44, 6.0)
        inner = _rounded_rect(-w * 0.42 + 8.0, -h * 0.44 + 3.0, w * 0.45 - 3.0, h * 0.44 - 3.0, 4.0)
        c3.append(frame.difference(inner).buffer(0))
    elif pattern_id == "bauhaus":
        c1.append(_ShpPoint(-w * 0.16, h * 0.28).buffer(w * 0.20, quad_segs=20))
        c2.append(_shp_box(w * 0.04, -h * 0.44, w * 0.44, -h * 0.22))
        c3.append(_ShpPolygon([(-w * 0.38, -h * 0.44), (w * 0.02, -h * 0.44), (-w * 0.38, -h * 0.12)]).buffer(0))
        c3.append(_shp_box(w * 0.12, h * 0.24, w * 0.44, h * 0.32))
    elif pattern_id == "hearts":
        for hx, hy, hs in [(-0.26, 0.34, 22), (0.28, 0.34, 20), (-0.28, -0.34, 20), (0.28, -0.34, 22)]:
            c1.append(_make_heart(hx * w + 5.0, hy * h, hs))
        for sx, sy, sr in [(0.02, 0.40, 10), (0.02, -0.40, 10), (0.34, 0.02, 9), (-0.32, 0.02, 9)]:
            c2.append(_make_star(sx * w + 5.0, sy * h, sr, sr * 0.45, 5, 90))
    elif pattern_id == "stripes":
        n_st = 9
        sw = w / n_st
        for i in range(0, n_st, 2):
            x0 = -w * 0.5 + i * sw
            c1.append(_shp_box(x0, -h * 0.5, x0 + sw, h * 0.5))
        c2.append(_make_heart(5.0, 0.0, min(w, h) * 0.58))
        c3.append(_make_heart(5.0, 0.0, min(w, h) * 0.52).boundary.buffer(2.2))
    elif pattern_id == "polka":
        step = max(22.0, w / 6.5)
        r = step * 0.27
        y = -h * 0.44
        row = 0
        while y <= h * 0.45:
            x = -w * 0.44 + (step * 0.5 if row % 2 else 0.0)
            while x <= w * 0.46:
                c1.append(_ShpPoint(x + 4.0, y).buffer(r, quad_segs=14))
                x += step
            y += step * 0.92
            row += 1
    elif pattern_id in ("tri_gradient", "hex_gradient", "diamond_gradient", "halftone_gradient", "geo_lattice"):
        def _grad_frac(ci: int, ri: int, cn: int, rn: int) -> float:
            fx = ci / max(1, cn - 1)
            fy = 1.0 - (ri / max(1, rn - 1))  # top=0 -> bottom=1
            if grad_dir == "ttb":
                return fy
            if grad_dir == "diag":
                return 0.5 * (fx + fy)
            if grad_dir == "radial":
                dx = (fx - 0.5) * 2.0
                dy = (fy - 0.5) * 2.0
                return min(1.0, math.hypot(dx, dy) / 1.35)
            return fx  # default "ltr"

        if pattern_id == "tri_gradient":
            step = 13.5
            cols_n = max(3, int((w - 28.0) // step))
            rows_n = max(4, int((h - 24.0) // step))
            x0 = -w * 0.5 + 18.0
            y0 = -((rows_n - 1) * step) * 0.5
            for ci in range(cols_n):
                cx = x0 + ci * step
                for ri in range(rows_n):
                    cy = y0 + ri * step
                    frac = _grad_frac(ci, ri, cols_n, rows_n)
                    r_tri = 2.0 + frac * 4.6
                    ang0 = 90.0 if ((ci + ri) % 2 == 0) else -90.0
                    pts = [
                        (cx + math.cos(math.radians(ang0 + k * 120.0)) * r_tri,
                         cy + math.sin(math.radians(ang0 + k * 120.0)) * r_tri)
                        for k in range(3)
                    ]
                    c1.append(_ShpPolygon(pts))
        elif pattern_id == "hex_gradient":
            step_x = 14.5
            step_y = step_x * 0.866
            cols_n = max(3, int((w - 28.0) // step_x))
            rows_n = max(4, int((h - 24.0) // step_y))
            x0 = -w * 0.5 + 18.0
            y0 = -((rows_n - 1) * step_y) * 0.5
            for ri in range(rows_n):
                cy = y0 + ri * step_y
                x_off = (step_x * 0.5) if (ri % 2 == 1) else 0.0
                for ci in range(cols_n):
                    cx = x0 + ci * step_x + x_off
                    if cx > w * 0.5 - 10.0:
                        continue
                    frac = _grad_frac(ci, ri, cols_n, rows_n)
                    r_hex = 2.1 + frac * 4.3
                    pts = [
                        (cx + math.cos(math.radians(30.0 + k * 60.0)) * r_hex,
                         cy + math.sin(math.radians(30.0 + k * 60.0)) * r_hex)
                        for k in range(6)
                    ]
                    c1.append(_ShpPolygon(pts))
        elif pattern_id == "diamond_gradient":
            step = 13.8
            cols_n = max(3, int((w - 28.0) // step))
            rows_n = max(4, int((h - 24.0) // step))
            x0 = -w * 0.5 + 18.0
            y0 = -((rows_n - 1) * step) * 0.5
            for ci in range(cols_n):
                cx = x0 + ci * step
                for ri in range(rows_n):
                    cy = y0 + ri * step
                    frac = _grad_frac(ci, ri, cols_n, rows_n)
                    r_d = 1.9 + frac * 4.4
                    pts = [(cx, cy + r_d * 1.15), (cx + r_d * 0.88, cy), (cx, cy - r_d * 1.15), (cx - r_d * 0.88, cy)]
                    c1.append(_ShpPolygon(pts))
        elif pattern_id == "halftone_gradient":
            step = 12.6
            cols_n = max(3, int((w - 28.0) // step))
            rows_n = max(4, int((h - 24.0) // step))
            x0 = -w * 0.5 + 18.0
            y0 = -((rows_n - 1) * step) * 0.5
            for ri in range(rows_n):
                cy = y0 + ri * step
                x_off = (step * 0.5) if (ri % 2 == 1) else 0.0
                for ci in range(cols_n):
                    cx = x0 + ci * step + x_off
                    if cx > w * 0.5 - 10.0:
                        continue
                    frac = _grad_frac(ci, ri, cols_n, rows_n)
                    r_dot = 1.4 + frac * 3.8
                    c1.append(_ShpPoint(cx, cy).buffer(r_dot, quad_segs=12))
        elif pattern_id == "geo_lattice":
            # Organic jittered faceted diamond/triangle stained-glass cutouts with guaranteed solid strut walls
            step = 18.0
            usable_w = max(40.0, w - 34.0)
            usable_h = max(60.0, h - 26.0)
            cols_n = max(3, int(round(usable_w / step)))
            rows_n = max(4, int(round(usable_h / step)))
            step_x = usable_w / cols_n
            step_y = usable_h / rows_n
            x0 = -usable_w * 0.5 + step_x * 0.5 + 5.0
            y0 = -usable_h * 0.5 + step_y * 0.5
            pts_grid = []
            for ri in range(rows_n + 1):
                row_pts = []
                for ci in range(cols_n + 1):
                    bx = x0 + (ci - 0.5) * step_x
                    by = y0 + (ri - 0.5) * step_y
                    if 0 < ci < cols_n and 0 < ri < rows_n:
                        ang = math.sin(ci * 12.9898 + ri * 78.233) * 43758.5453
                        jx = ((ang - math.floor(ang)) - 0.5) * step_x * 0.42
                        ang2 = math.sin(ci * 39.346 + ri * 11.135) * 43758.5453
                        jy = ((ang2 - math.floor(ang2)) - 0.5) * step_y * 0.42
                        bx += jx
                        by += jy
                    row_pts.append((bx, by))
                pts_grid.append(row_pts)
            for ri in range(rows_n):
                for ci in range(cols_n):
                    p00 = pts_grid[ri][ci]
                    p10 = pts_grid[ri][ci + 1]
                    p11 = pts_grid[ri + 1][ci + 1]
                    p01 = pts_grid[ri + 1][ci]
                    tris = [(p00, p10, p11), (p00, p11, p01)] if ((ci + ri) % 2 == 0) else [(p00, p10, p01), (p10, p11, p01)]
                    for tri in tris:
                        tp = _ShpPolygon(tri).buffer(-1.35, join_style=2)
                        if tp is not None and not tp.is_empty and tp.area > 6.0:
                            c1.append(tp)
    elif pattern_id == "floral_bold":
        cols_x = [-w * 0.28, 0.0, w * 0.28]
        for idx_c, sx in enumerate(cols_x):
            pts = [(sx + math.sin(k * 0.7 + idx_c) * 9.0, -h * 0.44 + k * (h * 0.88 / 12.0)) for k in range(13)]
            c1.append(_ShpLineString(pts).buffer(2.2, quad_segs=8))
            for k in range(1, 12, 2):
                px, py = pts[k]
                bl, ct = _make_flower(px + (10.0 if (k % 4 == 1) else -10.0), py, 11.5, petals=5, rot_deg=k * 17.0)
                c1.append(bl)
                c2.append(ct)
    elif pattern_id == "math_chalk":
        wpts = [(-w * 0.36 + k * (w * 0.72 / 36.0), h * 0.28 + math.sin(k * 0.45) * 11.0) for k in range(37)]
        c1.append(_ShpLineString(wpts).buffer(1.4, quad_segs=6))
        tpts = [(-w * 0.24, -h * 0.12), (-w * 0.02, h * 0.10), (w * 0.18, -h * 0.12)]
        c1.append(_ShpPolygon(tpts).boundary.buffer(1.5, quad_segs=6))
        c1.append(_ShpPoint(w * 0.22, h * 0.05).buffer(16.0, quad_segs=20).boundary.buffer(1.5, quad_segs=6))
        for cx, cy in [(-w * 0.24, -h * 0.30), (w * 0.22, -h * 0.28), (-w * 0.22, h * 0.12)]:
            c1.append(_ShpLineString([(cx - 9, cy), (cx + 9, cy)]).buffer(1.4, quad_segs=6))
            c1.append(_ShpLineString([(cx, cy - 9), (cx, cy + 9)]).buffer(1.4, quad_segs=6))
        ipts = [(math.cos(t) * 18.0, -h * 0.28 + math.sin(2 * t) * 8.5) for t in np.linspace(0, 2 * math.pi, 48)]
        c1.append(_ShpLineString(ipts).buffer(1.5, quad_segs=6))
    else:  # minimal
        c1.append(_shp_box(-w * 0.5, h * 0.36, w * 0.5, h * 0.39))
        c2.append(_shp_box(-w * 0.5, -h * 0.39, w * 0.5, -h * 0.36))
        c3.append(_shp_box(w * 0.38, -h * 0.44, w * 0.41, h * 0.44))

    return [
        _shp_unary_union(c1).buffer(0) if c1 else None,
        _shp_unary_union(c2).buffer(0) if c2 else None,
        _shp_unary_union(c3).buffer(0) if c3 else None,
    ]



def _make_scalloped_poly(base_poly: _ShpPolygon, n_bumps: int = 26) -> _ShpPolygon:
    ring = base_poly.exterior
    L = ring.length
    if L < 5.0:
        return base_poly
    step = L / max(8, n_bumps)
    r_bump = step * 0.56
    bumps = [base_poly]
    for i in range(n_bumps):
        pt = ring.interpolate(i * step)
        bumps.append(_ShpPoint(pt.x, pt.y).buffer(r_bump, quad_segs=10))
    return _shp_unary_union(bumps).buffer(0)



def _auto_bridge_cutout_cover(
    cover_base: _ShpPolygon,
    safe_cut: Any,
    bridge_w: float = 1.8,
    enabled: bool = True,
) -> Tuple[Any, int, int]:
    """Punch safe_cut through cover_base and automatically bridge any disconnected floating islands
    (such as the centers of 0, A, O, B, D, R, 8, 9 or interior shapes of AI artwork) back to the
    main cover frame using shortest-distance Shapely bridges.
    Returns (punched_poly, bridges_added, remaining_islands).
    """
    if safe_cut is None or safe_cut.is_empty:
        return cover_base, 0, 0
    punched = cover_base.difference(safe_cut).buffer(0)
    if punched is None or punched.is_empty:
        return cover_base, 0, 0

    def _extract_polys(g: Any) -> List[_ShpPolygon]:
        if g is None or g.is_empty:
            return []
        gt = getattr(g, "geom_type", "")
        if gt == "Polygon":
            return [g] if g.area > 0.25 else []
        if gt in ("MultiPolygon", "GeometryCollection"):
            out: List[_ShpPolygon] = []
            for sub in g.geoms:
                out.extend(_extract_polys(sub))
            return out
        return []

    polys = _extract_polys(punched)
    if len(polys) <= 1:
        return punched, 0, 0
    if not enabled:
        return punched, 0, len(polys) - 1

    bw = float(np.clip(bridge_w, 1.0, 4.5))
    polys.sort(key=lambda p: p.area, reverse=True)
    main_poly = polys[0]
    islands = polys[1:]
    bridges: List[Any] = []
    # Iteratively bridge each island to the growing connected cover body
    connected = main_poly
    remaining = list(islands)
    for _pass in range(len(islands) + 2):
        if not remaining:
            break
        # Find the island closest to the already-connected cover body
        best_idx = 0
        best_dist = 1e9
        best_pts = None
        for idx, isl in enumerate(remaining):
            p1, p2 = _shp_nearest_points(connected, isl)
            d = p1.distance(p2)
            if d < best_dist:
                best_dist = d
                best_idx = idx
                best_pts = (p1, p2)
        isl = remaining.pop(best_idx)
        if best_pts is not None:
            p1, p2 = best_pts
            dx = p2.x - p1.x
            dy = p2.y - p1.y
            dist = math.hypot(dx, dy)
            if dist > 1e-4:
                ux, uy = dx / dist, dy / dist
                # Extend slightly into both sides so the bridge welds cleanly without micro-gaps
                ext = min(1.0, bw * 0.45)
                seg = _ShpLineString([
                    (p1.x - ux * ext, p1.y - uy * ext),
                    (p2.x + ux * ext, p2.y + uy * ext),
                ])
                br = seg.buffer(bw * 0.5, cap_style=2, join_style=2).intersection(cover_base).buffer(0)
                if br is not None and not br.is_empty:
                    bridges.append(br)
                    connected = _shp_unary_union([connected, isl, br]).buffer(0)
                    continue
        connected = _shp_unary_union([connected, isl]).buffer(0)

    if bridges:
        punched = _shp_unary_union([punched] + bridges).intersection(cover_base).buffer(0)
    final_polys = _extract_polys(punched)
    rem_islands = max(0, len(final_polys) - 1)
    return punched, len(bridges), rem_islands

def _build_art_frame_poly(frame_id: str, w: float, h: float, spine_margin: float, binding_edge: str = "left") -> Optional[Any]:
    if not frame_id or frame_id == "full":
        return None
    if binding_edge == "top":
        cx, cy = 0.0, -spine_margin * 0.45
        avail_w = w - 20.0
        avail_h = h - spine_margin - 20.0
    elif binding_edge == "right":
        cx, cy = -spine_margin * 0.45, 0.0
        avail_w = w - spine_margin - 18.0
        avail_h = h - 24.0
    else:
        cx, cy = spine_margin * 0.45, 0.0
        avail_w = w - spine_margin - 18.0
        avail_h = h - 24.0
    if frame_id == "circle":
        r = min(avail_w, avail_h) * 0.43
        return _ShpPoint(cx, cy).buffer(r, quad_segs=32)
    if frame_id == "oval":
        rx = avail_w * 0.42
        ry = avail_h * 0.40
        circ = _ShpPoint(0.0, 0.0).buffer(1.0, quad_segs=32)
        return _shp_aff.translate(_shp_aff.scale(circ, xfact=rx, yfact=ry, origin=(0.0, 0.0)), xoff=cx, yoff=cy)
    if frame_id == "arch":
        aw = avail_w * 0.80
        ah = avail_h * 0.78
        r = aw * 0.5
        rect = _shp_box(cx - r, cy - ah * 0.5, cx + r, cy + ah * 0.5 - r)
        top = _ShpPoint(cx, cy + ah * 0.5 - r).buffer(r, quad_segs=28)
        return rect.union(top).buffer(0)
    if frame_id == "polaroid":
        pw = avail_w * 0.80
        ph = avail_h * 0.66
        return _rounded_rect(cx - pw * 0.5, cy - ph * 0.42, cx + pw * 0.5, cy + ph * 0.58, 7.0)
    if frame_id == "heart":
        return _make_heart(cx, cy, min(avail_w, avail_h) * 0.84)
    if frame_id == "scalloped_heart":
        ht = _make_heart(cx, cy, min(avail_w, avail_h) * 0.78)
        return _make_scalloped_poly(ht, n_bumps=26)
    if frame_id == "scalloped_rect":
        rw = avail_w * 0.76
        rh = avail_h * 0.76
        rc = _rounded_rect(cx - rw * 0.5, cy - rh * 0.5, cx + rw * 0.5, cy + rh * 0.5, 4.0)
        return _make_scalloped_poly(rc, n_bumps=28)
    return None


def _build_bg_texture_poly(tex_id: str, w: float, h: float) -> Optional[Any]:
    if not tex_id or tex_id == "none":
        return None
    parts = []
    if tex_id == "grid":
        step = max(14.0, round(w / 10.5, 1))
        lw = 0.75
        x = -w * 0.5 + step * 0.5
        while x < w * 0.5:
            parts.append(_shp_box(x - lw, -h * 0.5, x + lw, h * 0.5))
            x += step
        y = -h * 0.5 + step * 0.5
        while y < h * 0.5:
            parts.append(_shp_box(-w * 0.5, y - lw, w * 0.5, y + lw))
            y += step
    elif tex_id == "stripes":
        step = max(12.0, round(w / 12.0, 1))
        x = -w * 0.5
        while x < w * 0.5:
            parts.append(_shp_box(x, -h * 0.5, x + step * 0.38, h * 0.5))
            x += step
    elif tex_id == "dots":
        step = max(18.0, round(w / 8.5, 1))
        r = step * 0.16
        y = -h * 0.45
        row = 0
        while y <= h * 0.46:
            x = -w * 0.44 + (step * 0.5 if row % 2 else 0.0)
            while x <= w * 0.46:
                parts.append(_ShpPoint(x, y).buffer(r, quad_segs=10))
                x += step
            y += step * 0.9
            row += 1
    elif tex_id == "diag_grid":
        step = 20.0
        diag = math.hypot(w, h)
        for sign in (1.0, -1.0):
            d = -diag * 0.5
            while d <= diag * 0.5:
                p1 = (-diag, -diag * sign + d)
                p2 = (diag, diag * sign + d)
                parts.append(_ShpLineString([p1, p2]).buffer(0.7, quad_segs=4))
                d += step
    return _shp_unary_union(parts).buffer(0) if parts else None




def _vectorize_icon_mask(mask_b64: str, iw: int, ih: int) -> Optional[Any]:
    """Converts a base64 8-bit silhouette mask into a normalized unit Shapely polygon centered at (0,0)."""
    if not mask_b64 or iw < 4 or ih < 4:
        return None
    try:
        raw = base64.b64decode(mask_b64)
        arr = np.frombuffer(raw, dtype=np.uint8).reshape(ih, iw)
    except Exception:
        return None
    mask = (arr > 127).astype(np.float32)
    if mask.sum() < 6:
        return None
    padded = np.pad(mask, 1, mode="constant", constant_values=0.0)
    cg = contourpy.contour_generator(z=padded, name="serial", fill_type="OuterOffset")
    f2 = cg.filled(0.5, 1.5)
    polys = []
    for pts_arr, offs in zip(f2[0], f2[1]):
        if len(offs) < 2:
            continue
        ext_raw = pts_arr[offs[0]:offs[1]]
        ext = [(float(p[0]) - 1.0, float(ih - (p[1] - 1.0))) for p in ext_raw]
        if len(ext) >= 5:
            ext = _chaikin_smooth(ext, iters=1)
        holes = []
        for hi in range(1, len(offs) - 1):
            hr = pts_arr[offs[hi]:offs[hi + 1]]
            if len(hr) >= 4:
                hpts = [(float(p[0]) - 1.0, float(ih - (p[1] - 1.0))) for p in hr]
                if len(hpts) >= 5:
                    hpts = _chaikin_smooth(hpts, iters=1)
                holes.append(hpts)
        if len(ext) >= 4:
            p = _ShpPolygon(ext, holes).buffer(0)
            if p.area >= 1.5:
                polys.append(p)
    if not polys:
        return None
    u = _shp_unary_union(polys).buffer(0)
    minx, miny, maxx, maxy = u.bounds
    span = max(1e-3, max(maxx - minx, maxy - miny))
    u = _shp_aff.translate(u, xoff=-(minx + maxx) * 0.5, yoff=-(miny + maxy) * 0.5)
    u = _shp_aff.scale(u, xfact=1.0 / span, yfact=1.0 / span, origin=(0.0, 0.0))
    return u.simplify(0.015, preserve_topology=True).buffer(0)

def _make_scatter_element(kind: str, cx: float, cy: float, size: float, rot: float, custom_icon: Optional[Any] = None) -> Optional[Any]:
    if kind == "sparkles":
        g = _make_star(cx, cy, size * 0.62, size * 0.18, 4, rot)
    elif kind == "hearts":
        g = _shp_aff.rotate(_make_heart(cx, cy, size * 1.05), rot * 0.35, origin=(cx, cy))
    elif kind == "flowers":
        bl, ct = _make_flower(cx, cy, size * 0.60, 5, rot)
        g = bl.union(ct).buffer(0)
    elif kind == "butterflies":
        w1 = _ShpPoint(cx - size * 0.28, cy + size * 0.18).buffer(size * 0.30, quad_segs=10)
        w2 = _ShpPoint(cx + size * 0.28, cy + size * 0.18).buffer(size * 0.30, quad_segs=10)
        w3 = _ShpPoint(cx - size * 0.22, cy - size * 0.20).buffer(size * 0.22, quad_segs=10)
        w4 = _ShpPoint(cx + size * 0.22, cy - size * 0.20).buffer(size * 0.22, quad_segs=10)
        body = _rounded_rect(cx - size * 0.06, cy - size * 0.34, cx + size * 0.06, cy + size * 0.34, size * 0.05)
        g = _shp_aff.rotate(_shp_unary_union([w1, w2, w3, w4, body]).buffer(0), rot * 0.4, origin=(cx, cy))
    elif kind == "moons":
        m_out = _ShpPoint(cx, cy).buffer(size * 0.50, quad_segs=14)
        m_cut = _ShpPoint(cx + size * 0.22, cy + size * 0.10).buffer(size * 0.42, quad_segs=14)
        g = _shp_aff.rotate(m_out.difference(m_cut).buffer(0), rot, origin=(cx, cy))
    elif kind == "geometric":
        pts_n = 3 if (int(abs(rot)) % 2 == 0) else 4
        g = _make_star(cx, cy, size * 0.52, size * 0.52, pts_n, rot)
    elif kind == "paws":
        pad = _ShpPoint(cx, cy - size * 0.10).buffer(size * 0.26, quad_segs=10)
        toes = [
            _ShpPoint(cx + dx * size, cy + dy * size).buffer(size * 0.12, quad_segs=8)
            for dx, dy in [(-0.28, 0.18), (-0.10, 0.30), (0.10, 0.30), (0.28, 0.18)]
        ]
        g = _shp_aff.rotate(_shp_unary_union([pad] + toes).buffer(0), rot * 0.3, origin=(cx, cy))
    elif kind == "leaves":
        c1 = _ShpPoint(cx - size * 0.22, cy).buffer(size * 0.42, quad_segs=12)
        c2 = _ShpPoint(cx + size * 0.22, cy).buffer(size * 0.42, quad_segs=12)
        g = _shp_aff.rotate(c1.intersection(c2).buffer(0), rot, origin=(cx, cy))
    elif kind == "bolts":
        pts = [
            (cx + 0.05 * size, cy + 0.55 * size), (cx - 0.32 * size, cy - 0.02 * size),
            (cx - 0.02 * size, cy - 0.02 * size), (cx - 0.14 * size, cy - 0.55 * size),
            (cx + 0.32 * size, cy + 0.08 * size), (cx + 0.02 * size, cy + 0.08 * size),
        ]
        g = _shp_aff.rotate(_ShpPolygon(pts).buffer(0), rot * 0.25, origin=(cx, cy))
    elif kind == "custom" and custom_icon is not None and not custom_icon.is_empty:
        g = _shp_aff.scale(custom_icon, xfact=size, yfact=size, origin=(0.0, 0.0))
        g = _shp_aff.rotate(g, rot * 0.35, origin=(0.0, 0.0))
        g = _shp_aff.translate(g, xoff=cx, yoff=cy)
    else:
        return None
    return g


def _build_scatter_poly(
    kind: str,
    density: str,
    seed: int,
    w: float,
    h: float,
    safe_zone: Any,
    avoid_zone: Optional[Any] = None,
    custom_icon: Optional[Any] = None,
) -> Optional[Any]:
    if not kind or kind == "none":
        return None
    count = {"low": 10, "medium": 18, "high": 28}.get(density, 18)
    rng = np.random.default_rng(int(seed) & 0xFFFF)
    placed: List[Any] = []
    centers: List[Tuple[float, float, float]] = []
    min_x = -w * 0.5 + 16.0
    max_x = w * 0.5 - 10.0
    min_y = -h * 0.5 + 12.0
    max_y = h * 0.5 - 12.0
    tries = count * 12
    for _ in range(tries):
        if len(placed) >= count:
            break
        cx = float(rng.uniform(min_x, max_x))
        cy = float(rng.uniform(min_y, max_y))
        sz = float(rng.uniform(7.5, 14.5))
        if any(math.hypot(cx - ox, cy - oy) < (sz + osz) * 0.85 for ox, oy, osz in centers):
            continue
        rot = float(rng.uniform(-45.0, 45.0))
        el = _make_scatter_element(kind, cx, cy, sz, rot, custom_icon=custom_icon)
        if el is None or el.is_empty:
            continue
        if avoid_zone is not None and not avoid_zone.is_empty and el.intersects(avoid_zone):
            continue
        el = el.intersection(safe_zone).buffer(0)
        if not el.is_empty and el.area >= 4.0:
            placed.append(el)
            centers.append((cx, cy, sz))
    return _shp_unary_union(placed).buffer(0) if placed else None



# ---------------------------------------------------------------------------
# Up to 16-Color High-Res Smooth Image Vectorizer (K-means++ + Chaikin)
# ---------------------------------------------------------------------------
def _chaikin_smooth(pts: List[Tuple[float, float]], iters: int = 1) -> List[Tuple[float, float]]:
    if len(pts) < 5:
        return pts
    closed = (abs(pts[0][0] - pts[-1][0]) < 1e-5 and abs(pts[0][1] - pts[-1][1]) < 1e-5)
    ring = pts[:-1] if closed else list(pts)
    for _ in range(iters):
        nxt: List[Tuple[float, float]] = []
        n = len(ring)
        for i in range(n):
            p0 = ring[i]
            p1 = ring[(i + 1) % n]
            nxt.append((0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]))
            nxt.append((0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]))
        ring = nxt
    ring.append(ring[0])
    return ring


def _vectorize_rgb_image(
    rgb: np.ndarray,
    num_colors: int,
    target_w: float,
    target_h: float,
    palette_overrides: Optional[Dict[str, str]] = None,
    palette_hidden: Optional[List[int]] = None,
    base_color_idx: int = -1,
) -> Tuple[List[Tuple[Any, str, int]], List[Dict[str, Any]], str]:
    """
    Quantizes an RGB image into 2..16 crisp, Chaikin-smoothed Shapely color layers.
    Returns:
      - layers: list of (polygon, hex_color, palette_id)
      - palette_info: list of {"id": i, "hex": "#...", "orig_hex": "#...", "pct": float, "is_bg": bool, "hidden": bool}
      - detected_bg_hex: hex color of the cover base
    """
    k = int(np.clip(num_colors, 2, 16))
    h, w, _ = rgb.shape
    pixels = rgb.reshape(-1, 3).astype(np.float32)

    # Prefer interior (non-antialiased) pixels for K-means so edge halos never muddy true filament colors
    rgb_f = rgb.astype(np.float32)
    if h >= 3 and w >= 3:
        dx = np.max(np.abs(rgb_f[:, 1:, :] - rgb_f[:, :-1, :]), axis=2)
        dy = np.max(np.abs(rgb_f[1:, :, :] - rgb_f[:-1, :, :]), axis=2)
        flat_mask = np.zeros((h, w), dtype=bool)
        flat_mask[:-1, :-1] = (dx[:-1, :] < 18.0) & (dy[:, :-1] < 18.0)
        flat_px = pixels[flat_mask.ravel()]
        pool = flat_px if len(flat_px) >= 600 else pixels
    else:
        pool = pixels
    step = max(1, len(pool) // 4500)
    sample = pool[::step]
    # Deterministic K-means++ seeding (brightest first)
    centers = [sample[int(np.argmax(np.sum(sample, axis=1)))]]
    for _ in range(1, k):
        dists = np.min(np.linalg.norm(sample[:, None, :] - np.array(centers)[None, :, :], axis=2), axis=1)
        centers.append(sample[int(np.argmax(dists))])
    centers_arr = np.array(centers, dtype=np.float32)

    for _ in range(12):
        d = np.linalg.norm(sample[:, None, :] - centers_arr[None, :, :], axis=2)
        lbl = np.argmin(d, axis=1)
        for ci in range(k):
            mask = lbl == ci
            if np.any(mask):
                centers_arr[ci] = sample[mask].mean(axis=0)

    # Full assignment in chunks to keep RAM tiny
    labels = np.empty(len(pixels), dtype=np.int32)
    chunk = 8192
    for i0 in range(0, len(pixels), chunk):
        sub = pixels[i0:i0 + chunk]
        labels[i0:i0 + chunk] = np.argmin(np.linalg.norm(sub[:, None, :] - centers_arr[None, :, :], axis=2), axis=1)
    labels = labels.reshape(h, w)
    # 3x3 majority filter: removes 1px anti-aliasing halo specks & concentric gray rings cleanly
    if h >= 3 and w >= 3 and k <= 16:
        pad_l = np.pad(labels, 1, mode="edge")
        votes = np.zeros((k, h, w), dtype=np.uint8)
        for dy in range(3):
            for dx in range(3):
                nb = pad_l[dy:dy + h, dx:dx + w]
                for ci in range(k):
                    votes[ci] += (nb == ci)
        # Snap only pixels with < 4 same-color neighbors in 3x3 window (preserves thin 2px stems!)
        own_votes = votes[labels, np.arange(h)[:, None], np.arange(w)[None, :]]
        maj = np.argmax(votes, axis=0).astype(np.int32)
        labels = np.where(own_votes < 4, maj, labels)

    # Auto-detect background as most frequent border pixel unless user picked one
    border = np.concatenate([labels[0, :], labels[-1, :], labels[:, 0], labels[:, -1]])
    auto_bg = int(np.bincount(border, minlength=k).argmax())
    bg_lbl = base_color_idx if (0 <= base_color_idx < k) else auto_bg

    overrides = palette_overrides or {}
    hidden_set = set(int(x) for x in (palette_hidden or []))
    counts = np.bincount(labels.ravel(), minlength=k)
    total_px = max(1, h * w)

    sx = target_w / max(1, w - 1)
    sy = target_h / max(1, h - 1)

    palette_info: List[Dict[str, Any]] = []
    layers: List[Tuple[Any, str, int]] = []
    detected_bg_hex = "#ffffff"

    # Sort non-bg colors by pixel count ascending? Better: keep palette index stable for UI, sort by area for Z
    for ci in range(k):
        rc, gc, bc = [int(np.clip(round(v), 0, 255)) for v in centers_arr[ci]]
        orig_hex = f"#{rc:02x}{gc:02x}{bc:02x}"
        eff_hex = str(overrides.get(str(ci), orig_hex))
        pct = round(100.0 * float(counts[ci]) / total_px, 1)
        is_bg = (ci == bg_lbl)
        is_hidden = (ci in hidden_set)
        if is_bg:
            detected_bg_hex = eff_hex
        palette_info.append({
            "id": ci,
            "hex": eff_hex,
            "orig_hex": orig_hex,
            "pct": pct,
            "is_bg": is_bg,
            "hidden": is_hidden,
        })
        if is_bg or is_hidden or counts[ci] < 10:
            continue

        mask = (labels == ci).astype(np.float32)
        padded = np.pad(mask, 1, mode="constant", constant_values=0.0)
        cg = contourpy.contour_generator(z=padded, name="serial", fill_type="OuterOffset")
        f2 = cg.filled(0.5, 1.5)
        polys = []
        for pts_arr, offs in zip(f2[0], f2[1]):
            if len(offs) < 2:
                continue
            ext_raw = pts_arr[offs[0]:offs[1]]
            ext = [(-target_w * 0.5 + (float(p[0]) - 1.0) * sx, target_h * 0.5 - (float(p[1]) - 1.0) * sy) for p in ext_raw]
            if len(ext) >= 5:
                ext = _chaikin_smooth(ext, iters=1)
            holes = []
            for hi in range(1, len(offs) - 1):
                hr = pts_arr[offs[hi]:offs[hi + 1]]
                if len(hr) >= 4:
                    hpts = [(-target_w * 0.5 + (float(p[0]) - 1.0) * sx, target_h * 0.5 - (float(p[1]) - 1.0) * sy) for p in hr]
                    if len(hpts) >= 5:
                        hpts = _chaikin_smooth(hpts, iters=1)
                    holes.append(hpts)
            if len(ext) >= 4:
                poly = _ShpPolygon(ext, holes).buffer(0)
                if poly.area >= 0.35:
                    polys.append(poly)
        if polys:
            u = _shp_unary_union(polys).simplify(0.12, preserve_topology=True).buffer(0)
            if not u.is_empty and u.area >= 0.35:
                layers.append((u, eff_hex, ci))

    return layers, palette_info, detected_bg_hex


# ---------------------------------------------------------------------------
# Exact Watertight Extrusion (manifold3d CrossSection -> 0 Open Edges)
# ---------------------------------------------------------------------------
def _extrude_poly_2d(geom: Any, z0: float, z1: float) -> Tuple[np.ndarray, np.ndarray]:
    if geom is None or geom.is_empty or z1 <= z0 + 1e-6:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.int32)
    polys = _iter_polys(geom)
    if not polys:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.int32)

    if _m3d is not None:
        contours = []
        for poly in polys:
            ext = list(poly.exterior.coords)[:-1]
            if len(ext) < 3:
                continue
            # Ensure CCW exterior
            area2 = sum(ext[i][0] * ext[(i + 1) % len(ext)][1] - ext[(i + 1) % len(ext)][0] * ext[i][1] for i in range(len(ext)))
            if area2 < 0:
                ext = list(reversed(ext))
            contours.append([(float(x), float(y)) for x, y in ext])
            for interior in poly.interiors:
                hole = list(interior.coords)[:-1]
                if len(hole) < 3:
                    continue
                ha2 = sum(hole[i][0] * hole[(i + 1) % len(hole)][1] - hole[(i + 1) % len(hole)][0] * hole[i][1] for i in range(len(hole)))
                if ha2 > 0:
                    hole = list(reversed(hole))
                contours.append([(float(x), float(y)) for x, y in hole])
        if contours:
            cs = _m3d.CrossSection(contours)
            mf = _m3d.Manifold.extrude(cs, float(z1 - z0)).translate([0.0, 0.0, float(z0)])
            mesh = mf.to_mesh()
            v = np.asarray(mesh.vert_properties[:, :3], dtype=np.float32)
            t = np.asarray(mesh.tri_verts, dtype=np.int32)
            if len(v) > 0 and len(t) > 0:
                return v, t

    # Exact Watertight Shapely CDT Fallback (0 Open Edges Guaranteed)
    all_v: List[Tuple[float, float, float]] = []
    all_t: List[Tuple[int, int, int]] = []
    v_map: Dict[Tuple[int, int, int], int] = {}

    def add_v(x: float, y: float, z: float) -> int:
        key = (int(round(x * 10000.0)), int(round(y * 10000.0)), int(round(z * 10000.0)))
        idx = v_map.get(key)
        if idx is None:
            idx = len(all_v)
            v_map[key] = idx
            all_v.append((key[0] / 10000.0, key[1] / 10000.0, key[2] / 10000.0))
        return idx

    for poly in polys:
        tris_2d = shapely.constrained_delaunay_triangles(poly)
        top_tris: List[Tuple[int, int, int]] = []
        edge_counts: Dict[Tuple[int, int], int] = {}
        for tg in getattr(tris_2d, "geoms", [tris_2d]):
            if not isinstance(tg, _ShpPolygon) or tg.area < 1e-7:
                continue
            coords = list(tg.exterior.coords)
            if len(coords) < 4:
                continue
            p0, p1, p2 = coords[0], coords[1], coords[2]
            cross = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])
            if abs(cross) < 1e-9:
                continue
            if cross < 0:
                p1, p2 = p2, p1
            i0, i1, i2 = add_v(p0[0], p0[1], z1), add_v(p1[0], p1[1], z1), add_v(p2[0], p2[1], z1)
            if i0 == i1 or i1 == i2 or i2 == i0:
                continue
            top_tris.append((i0, i1, i2))
            for a, b in ((i0, i1), (i1, i2), (i2, i0)):
                edge_counts[(a, b)] = edge_counts.get((a, b), 0) + 1
        if not top_tris:
            continue
        top_to_bot: Dict[int, int] = {}
        for i0, i1, i2 in top_tris:
            all_t.append((i0, i1, i2))
            for idx in (i0, i1, i2):
                if idx not in top_to_bot:
                    vx, vy, _ = all_v[idx]
                    top_to_bot[idx] = add_v(vx, vy, z0)
            all_t.append((top_to_bot[i0], top_to_bot[i2], top_to_bot[i1]))
        for (a, b), cnt in edge_counts.items():
            if cnt == 1 and edge_counts.get((b, a), 0) == 0:
                ba, bb = top_to_bot[a], top_to_bot[b]
                all_t.append((a, ba, bb))
                all_t.append((a, bb, b))
    if not all_t:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.int32)
    return np.asarray(all_v, dtype=np.float32), np.asarray(all_t, dtype=np.int32)


def _merge_meshes(parts: List[Tuple[np.ndarray, np.ndarray]]) -> Tuple[np.ndarray, np.ndarray]:
    vs, ts = [], []
    off = 0
    for v, t in parts:
        if len(v) == 0 or len(t) == 0:
            continue
        vs.append(v)
        ts.append(t + off)
        off += len(v)
    if not vs:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.int32)
    return np.vstack(vs).astype(np.float32), np.vstack(ts).astype(np.int32)


def _count_open_edges(tris: np.ndarray) -> int:
    if len(tris) == 0:
        return 0
    e01 = tris[:, [0, 1]]
    e12 = tris[:, [1, 2]]
    e20 = tris[:, [2, 0]]
    edges = np.vstack([e01, e12, e20])
    s_edges = np.sort(edges, axis=1)
    _, counts = np.unique(s_edges, axis=0, return_counts=True)
    return int(np.sum(counts != 2))


# ---------------------------------------------------------------------------
# Custom Binding Discs (Standard Cutouts + NEW Dual-Sided 2-Color Inlay Discs)
# ---------------------------------------------------------------------------
def _build_disc_mesh(
    cx: float,
    cy: float,
    dia: float = 28.0,
    style: str = "solid",
    custom_icon: Optional[Any] = None,
) -> Tuple[Tuple[np.ndarray, np.ndarray], Optional[Tuple[np.ndarray, np.ndarray]]]:
    """
    Returns (base_mesh, optional_dual_sided_accent_mesh).
    Dual-sided styles ('dual_spiral', 'dual_celestial', 'dual_heart') embed flush 0.6mm
    multicolor artwork on BOTH faces of the disc (just like Loopi Studio)!
    """
    r_outer = dia * 0.5
    lip_w = max(2.2, min(3.2, dia * 0.105))
    r_inner = r_outer - lip_w

    outer_disc = _ShpPoint(cx, cy).buffer(r_outer, quad_segs=24)
    web_disc = _ShpPoint(cx, cy).buffer(r_outer - 0.85, quad_segs=24)
    lip_ring = outer_disc.difference(_ShpPoint(cx, cy).buffer(r_inner, quad_segs=24)).buffer(0)
    bevel_ring = _ShpPoint(cx, cy).buffer(r_outer - 0.35, quad_segs=24).difference(
        _ShpPoint(cx, cy).buffer(r_inner + 0.25, quad_segs=24)
    ).buffer(0)

    inlay_poly: Optional[Any] = None
    cut: Optional[Any] = None
    rc = r_inner * 0.72

    if style == "ring":
        cut = _ShpPoint(cx, cy).buffer(r_inner * 0.62, quad_segs=20)
    elif style == "heart":
        cut = _make_heart(cx, cy, r_inner * 1.2)
    elif style == "star":
        cut = _make_star(cx, cy, r_inner * 0.72, r_inner * 0.30, 5, 90.0)
    elif style == "flower":
        bl, _ = _make_flower(cx, cy, r_inner * 0.65, 5, 18.0)
        cut = bl.union(_ShpPoint(cx, cy).buffer(r_inner * 0.22, quad_segs=10)).buffer(0)
    elif style == "hex":
        cut = _make_star(cx, cy, r_inner * 0.65, r_inner * 0.65, 6, 30.0)
    elif style == "dual_spiral":
        pts = []
        for k in range(44):
            t = k / 43.0
            ang = t * 4.2 * math.pi
            rr = rc * 0.92 * t
            pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
        inlay_poly = _ShpLineString(pts).buffer(max(0.85, dia * 0.042), quad_segs=8).intersection(
            _ShpPoint(cx, cy).buffer(r_inner - 0.5, quad_segs=20)
        ).buffer(0)
    elif style == "dual_celestial":
        stars = [
            _make_star(cx, cy, rc * 0.58, rc * 0.18, 4, 0.0),
            _make_star(cx - rc * 0.45, cy + rc * 0.42, rc * 0.26, rc * 0.09, 4, 15.0),
            _make_star(cx + rc * 0.45, cy - rc * 0.40, rc * 0.24, rc * 0.08, 4, 30.0),
            _ShpPoint(cx + rc * 0.40, cy + rc * 0.36).buffer(rc * 0.10, quad_segs=10),
            _ShpPoint(cx - rc * 0.38, cy - rc * 0.36).buffer(rc * 0.09, quad_segs=10),
        ]
        inlay_poly = _shp_unary_union(stars).intersection(_ShpPoint(cx, cy).buffer(r_inner - 0.5, quad_segs=20)).buffer(0)
    elif style == "dual_heart":
        inlay_poly = _make_heart(cx, cy, rc * 1.45).intersection(_ShpPoint(cx, cy).buffer(r_inner - 0.5, quad_segs=20)).buffer(0)
    elif style == "dual_custom" and custom_icon is not None and not custom_icon.is_empty:
        ic = _shp_aff.scale(custom_icon, xfact=rc * 1.45, yfact=rc * 1.45, origin=(0.0, 0.0))
        ic = _shp_aff.translate(ic, xoff=cx, yoff=cy)
        inlay_poly = ic.intersection(_ShpPoint(cx, cy).buffer(r_inner - 0.5, quad_segs=20)).buffer(0)

    if inlay_poly is not None and not inlay_poly.is_empty:
        # Flush dual-sided inlay: bottom face 0.95..1.55, core 1.55..2.85, top face 2.85..3.45
        face_base = web_disc.difference(inlay_poly).buffer(0)
        base_parts = [
            _extrude_poly_2d(bevel_ring, 0.0, 0.35),
            _extrude_poly_2d(lip_ring, 0.35, 1.15),
            _extrude_poly_2d(face_base, 0.95, 1.55),
            _extrude_poly_2d(web_disc, 1.55, 2.85),
            _extrude_poly_2d(face_base, 2.85, 3.45),
            _extrude_poly_2d(lip_ring, 3.25, 4.05),
            _extrude_poly_2d(bevel_ring, 4.05, 4.40),
        ]
        accent_parts = [
            _extrude_poly_2d(inlay_poly, 0.95, 1.55),
            _extrude_poly_2d(inlay_poly, 2.85, 3.45),
        ]
        return _merge_meshes(base_parts), _merge_meshes(accent_parts)

    web_poly = web_disc.difference(cut).buffer(0) if (cut is not None and not cut.is_empty) else web_disc
    base_parts = [
        _extrude_poly_2d(bevel_ring, 0.0, 0.35),
        _extrude_poly_2d(lip_ring, 0.35, 1.15),
        _extrude_poly_2d(web_poly, 0.95, 3.45),
        _extrude_poly_2d(lip_ring, 3.25, 4.05),
        _extrude_poly_2d(bevel_ring, 4.05, 4.40),
    ]
    return _merge_meshes(base_parts), None


def _build_disc_two_piece_meshes(
    cx_rim: float,
    cy_rim: float,
    cx_core: float,
    cy_core: float,
    dia: float = 28.0,
    style: str = "star",
    snap_tol: float = 0.15,
) -> Tuple[Tuple[np.ndarray, np.ndarray], Tuple[np.ndarray, np.ndarray]]:
    """
    2-Piece Support-Free Snap-Together Disc (prints 100% flat on PEI with ZERO supports
    and enables 2-color discs even on single-extruder printers without AMS!).
    """
    r_outer = dia * 0.5
    lip_w = max(2.2, min(3.2, dia * 0.105))
    r_inner = r_outer - lip_w
    tol = float(np.clip(snap_tol, 0.05, 0.35))

    outer_c = _ShpPoint(cx_rim, cy_rim).buffer(r_outer, quad_segs=28)
    shelf_hole = _ShpPoint(cx_rim, cy_rim).buffer(max(3.0, r_inner - 1.2), quad_segs=28)
    core_bore = _ShpPoint(cx_rim, cy_rim).buffer(r_inner, quad_segs=28)
    rim_parts = [
        _extrude_poly_2d(outer_c.difference(shelf_hole).buffer(0), 0.0, 1.0),
        _extrude_poly_2d(outer_c.difference(core_bore).buffer(0), 1.0, 4.4),
    ]

    r_core = max(3.5, r_inner - tol)
    core_disk = _ShpPoint(cx_core, cy_core).buffer(r_core, quad_segs=28)
    cut: Optional[Any] = None
    if style == "ring":
        cut = _ShpPoint(cx_core, cy_core).buffer(r_core * 0.58, quad_segs=20)
    elif style in ("heart", "dual_heart"):
        cut = _make_heart(cx_core, cy_core, r_core * 1.15)
    elif style in ("star", "dual_celestial"):
        cut = _make_star(cx_core, cy_core, r_core * 0.68, r_core * 0.28, 5, 90.0)
    elif style == "flower":
        bl, _ = _make_flower(cx_core, cy_core, r_core * 0.62, 5, 18.0)
        cut = bl.union(_ShpPoint(cx_core, cy_core).buffer(r_core * 0.20, quad_segs=10)).buffer(0)
    elif style == "hex":
        cut = _make_star(cx_core, cy_core, r_core * 0.62, r_core * 0.62, 6, 30.0)
    core_poly = core_disk.difference(cut).buffer(0) if (cut is not None and not cut.is_empty) else core_disk
    core_mesh = _extrude_poly_2d(core_poly, 0.0, 2.4)
    return _merge_meshes(rim_parts), core_mesh


# ---------------------------------------------------------------------------
# Accessories: Divider, Bookmark, Pen Loop
# ---------------------------------------------------------------------------
def _build_divider_poly(w: float, h: float, binding_type: str, num_discs: int, pitch: float, tol: float, binding_edge: str = "left") -> _ShpPolygon:
    base, _, _, _ = _build_cover_base(w, h, binding_type, num_discs, pitch, 6.0, tol, right_side=(binding_edge == "right"), binding_edge=binding_edge)
    if binding_edge == "right":
        tab = _rounded_rect(-w * 0.5 - 11.5, h * 0.16, -w * 0.5 + 3.0, h * 0.42, 4.0)
    elif binding_edge == "top":
        tab = _rounded_rect(w * 0.12, -h * 0.5 - 11.5, w * 0.42, -h * 0.5 + 3.0, 4.0)
    else:
        tab = _rounded_rect(w * 0.5 - 3.0, h * 0.16, w * 0.5 + 11.5, h * 0.42, 4.0)
    return base.union(tab).buffer(0)


def _build_bookmark_poly(h: float, binding_type: str, num_discs: int, pitch: float, tol: float) -> _ShpPolygon:
    bw = 34.0
    bh = min(h - 6.0, max(120.0, h * 0.88))
    base, _, _, _ = _build_cover_base(bw, bh, binding_type, max(2, num_discs - 1), pitch, 5.0, tol)
    notch = _shp_box(bw * 0.5 - 5.0, -bh * 0.35, bw * 0.5 + 2.0, -bh * 0.32)
    return base.difference(notch).buffer(0)


def _build_pen_loop_mesh(cx: float, cy: float, pitch: float, tol: float) -> Tuple[np.ndarray, np.ndarray]:
    base = _rounded_rect(cx - 12.0, cy - pitch * 0.65, cx + 12.0, cy + pitch * 0.65, 4.0)
    s1 = _make_mushroom_slot(cx - 12.0, cy - pitch * 0.5, tol)
    s2 = _make_mushroom_slot(cx - 12.0, cy + pitch * 0.5, tol)
    plate = base.difference(_shp_unary_union([s1, s2])).buffer(0)
    ring_out = _ShpPoint(cx + 15.0, cy).buffer(7.8, quad_segs=20)
    ring_in = _ShpPoint(cx + 15.0, cy).buffer(5.6, quad_segs=20)
    ring = ring_out.difference(ring_in).buffer(0)
    bridge = _shp_box(cx + 6.0, cy - 4.0, cx + 11.0, cy + 4.0)
    return _merge_meshes([
        _extrude_poly_2d(plate.union(bridge).buffer(0), 0.0, 2.0),
        _extrude_poly_2d(ring, 0.0, 12.0),
    ])


# ---------------------------------------------------------------------------
# Printer-Preserving Multicolor 3MF, Binary STL & Vector SVG Exporters
# ---------------------------------------------------------------------------
def _export_3mf_bytes(objects: List[Dict[str, Any]]) -> bytes:
    """100% printer-preserving multi-assembly .3MF (NEVER writes Metadata/project_settings.config).
    Groups FrontCover parts into one locked assembly and BindingDiscs parts into a separate locked
    assembly so users can move Cover, Discs, BackCover, etc. independently across plates without
    ever breaking multicolor alignment or triggering OrcaSlicer's merge-all popup.
    """
    pal: List[str] = []
    for o in objects:
        hx = str(o.get("color") or "#14b8a6").upper()
        if hx not in pal:
            pal.append(hx)

    # Group parts into logical assemblies preserving order
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for o in objects:
        if len(o.get("v", [])) == 0 or len(o.get("t", [])) == 0:
            continue
        nm = str(o.get("name") or "Part")
        if nm.startswith("FrontCover_Copy"):
            gkey = nm.split("__", 1)[0]
        elif nm.startswith("FrontCover"):
            gkey = "FrontCover"
        elif nm.startswith("BindingDiscs"):
            gkey = "BindingDiscs"
        else:
            gkey = nm
        groups.setdefault(gkey, []).append(o)

    model_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02">',
        '  <metadata name="Application">Orca Discbound Notebook Studio v2.1.0 by SevenLabs 3D</metadata>',
        '  <resources>',
        '    <basematerials id="1">',
    ]
    for i, hx in enumerate(pal):
        model_lines.append(f'      <base name="Color_{i+1}" displaycolor="{hx}FF"/>')
    model_lines.append('    </basematerials>')

    cfg_lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<config>']
    build_items = []
    oid = 2

    for gname, gparts in groups.items():
        gname_safe = gname.replace('"', "'")
        child_meta: List[Tuple[int, str, int]] = []
        for o in gparts:
            v, t = o["v"], o["t"]
            hx = str(o.get("color") or "#14b8a6").upper()
            pidx = pal.index(hx)
            extruder = pidx + 1
            name = str(o.get("name") or f"Part_{oid}").replace('"', "'")
            model_lines.append(f'    <object id="{oid}" name="{name}" type="model" pid="1" pindex="{pidx}">')
            model_lines.append('      <mesh><vertices>')
            model_lines.extend(f'        <vertex x="{p[0]:.4f}" y="{p[1]:.4f}" z="{p[2]:.4f}"/>' for p in v)
            model_lines.append('      </vertices><triangles>')
            model_lines.extend(f'        <triangle v1="{int(f[0])}" v2="{int(f[1])}" v3="{int(f[2])}"/>' for f in t)
            model_lines.append('      </triangles></mesh>')
            model_lines.append('    </object>')
            child_meta.append((oid, name, extruder))
            oid += 1

        if len(child_meta) == 1:
            pid, name, extruder = child_meta[0]
            build_items.append(f'    <item objectid="{pid}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>')
            cfg_lines.append(f'  <object id="{pid}">')
            cfg_lines.append(f'    <metadata key="name" value="{name}"/>')
            cfg_lines.append(f'    <metadata key="extruder" value="{extruder}"/>')
            cfg_lines.append('  </object>')
        else:
            asm_id = oid
            oid += 1
            model_lines.append(f'    <object id="{asm_id}" name="{gname_safe}" type="model">')
            model_lines.append('      <components>')
            for pid, _name, _ext in child_meta:
                model_lines.append(f'        <component objectid="{pid}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>')
            model_lines.append('      </components>')
            model_lines.append('    </object>')
            build_items.append(f'    <item objectid="{asm_id}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>')
            cfg_lines.append(f'  <object id="{asm_id}">')
            cfg_lines.append(f'    <metadata key="name" value="{gname_safe}"/>')
            cfg_lines.append(f'    <metadata key="extruder" value="{child_meta[0][2]}"/>')
            for pid, name, extruder in child_meta:
                cfg_lines.append(f'    <part id="{pid}" subtype="normal_part">')
                cfg_lines.append(f'      <metadata key="name" value="{name}"/>')
                cfg_lines.append(f'      <metadata key="extruder" value="{extruder}"/>')
                cfg_lines.append('    </part>')
            cfg_lines.append('  </object>')

    model_lines.append('  </resources>')
    model_lines.append('  <build>')
    model_lines.extend(build_items)
    model_lines.append('  </build>')
    model_lines.append('</model>')
    cfg_lines.append('</config>')

    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        '<Default Extension="config" ContentType="text/xml"/>'
        '</Types>'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        '</Relationships>'
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", "\n".join(model_lines))
        zf.writestr("Metadata/model_settings.config", "\n".join(cfg_lines))
    return buf.getvalue()


def _export_stl_bytes(objects: List[Dict[str, Any]]) -> bytes:
    all_v, all_t = _merge_meshes([(o["v"], o["t"]) for o in objects])
    n_tris = len(all_t)
    out = bytearray(84 + n_tris * 50)
    hdr = b"Orca Discbound Notebook Studio v2.1.0 by SevenLabs 3D"
    out[:len(hdr)] = hdr
    struct.pack_into("<I", out, 80, n_tris)
    if n_tris > 0:
        tri_pts = all_v[all_t]
        u = tri_pts[:, 1] - tri_pts[:, 0]
        v = tri_pts[:, 2] - tri_pts[:, 0]
        n = np.cross(u, v)
        nl = np.linalg.norm(n, axis=1, keepdims=True)
        nl[nl < 1e-12] = 1.0
        n = (n / nl).astype(np.float32)
        off = 84
        for i in range(n_tris):
            struct.pack_into(
                "<12fH", out, off,
                n[i, 0], n[i, 1], n[i, 2],
                tri_pts[i, 0, 0], tri_pts[i, 0, 1], tri_pts[i, 0, 2],
                tri_pts[i, 1, 0], tri_pts[i, 1, 1], tri_pts[i, 1, 2],
                tri_pts[i, 2, 0], tri_pts[i, 2, 1], tri_pts[i, 2, 2],
                0,
            )
            off += 50
    return bytes(out)


def _poly_to_svg_path(geom: Any, w: float, h: float) -> str:
    d_parts = []
    for p in _iter_polys(geom):
        for ring in [p.exterior] + list(p.interiors):
            coords = list(ring.coords)
            if len(coords) < 3:
                continue
            pts_str = " ".join(f"{(x + w * 0.5):.2f},{(h * 0.5 - y):.2f}" for x, y in coords[:-1])
            d_parts.append(f"M {pts_str} Z")
    return " ".join(d_parts)


def _export_svg_bytes(w: float, h: float, cover_base: Any, base_hex: str, clean_art: List[Tuple[Any, str, bool]]) -> bytes:
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.1f}mm" height="{h:.1f}mm" viewBox="0 0 {w:.2f} {h:.2f}">',
        f'  <path d="{_poly_to_svg_path(cover_base, w, h)}" fill="{base_hex}" fill-rule="evenodd" stroke="#334155" stroke-width="0.3"/>',
    ]
    for item in clean_art:
        ag, ahx = item[0], item[1]
        pd = _poly_to_svg_path(ag, w, h)
        if pd:
            lines.append(f'  <path d="{pd}" fill="{ahx}" fill-rule="evenodd"/>')
    lines.append("</svg>")
    return "\n".join(lines).encode("utf-8")


# ---------------------------------------------------------------------------
# Fast 2D Cover Preview Rasterizer
# ---------------------------------------------------------------------------
def _rasterize_poly_into(
    img: np.ndarray,
    geom: Any,
    rgb: Tuple[int, int, int],
    x0: float,
    y0: float,
    scale: float,
) -> None:
    if geom is None or geom.is_empty:
        return
    ih, iw, _ = img.shape
    minx, miny, maxx, maxy = geom.bounds
    px0 = max(0, int(math.floor((minx - x0) * scale)))
    px1 = min(iw - 1, int(math.ceil((maxx - x0) * scale)))
    py0 = max(0, int(math.floor((y0 - maxy) * scale)))
    py1 = min(ih - 1, int(math.ceil((y0 - miny) * scale)))
    if px1 < px0 or py1 < py0:
        return
    xs = x0 + (np.arange(px0, px1 + 1, dtype=np.float64) + 0.5) / scale
    ys = y0 - (np.arange(py0, py1 + 1, dtype=np.float64) + 0.5) / scale
    # Vectorized shapely contains_xy if available, else fast scanline
    try:
        import shapely
        gx, gy = np.meshgrid(xs, ys)
        mask = shapely.contains_xy(geom, gx, gy)
        sub = img[py0:py1 + 1, px0:px1 + 1]
        sub[mask] = rgb
    except Exception:
        pg = _shp_prep(geom)
        for iy, yv in enumerate(ys):
            for ix, xv in enumerate(xs):
                if pg.contains(_ShpPoint(float(xv), float(yv))):
                    img[py0 + iy, px0 + ix] = rgb


def _hex_shift(h: str, delta: int) -> str:
    r, g, b = _hex_to_rgb(h)
    return "#{:02x}{:02x}{:02x}".format(
        max(0, min(255, r + delta)),
        max(0, min(255, g + delta)),
        max(0, min(255, b + delta)),
    )


def _geom_to_svg_path_tx(geom: Any, x0: float, y0: float, sc: float) -> str:
    parts: List[str] = []
    for pg in _iter_polys(geom):
        def _ring(coords: Any) -> str:
            pts = list(coords)
            if len(pts) < 3:
                return ""
            segs = [f"M{(pts[0][0] - x0) * sc:.2f},{(y0 - pts[0][1]) * sc:.2f}"]
            for px, py in pts[1:]:
                segs.append(f"L{(px - x0) * sc:.2f},{(y0 - py) * sc:.2f}")
            segs.append("Z")
            return "".join(segs)
        d_ext = _ring(pg.exterior.coords)
        if d_ext:
            parts.append(d_ext)
            for hole in pg.interiors:
                dh = _ring(hole.coords)
                if dh:
                    parts.append(dh)
    return " ".join(parts)


def _render_cover_preview_png(
    cover_base: _ShpPolygon,
    base_hex: str,
    art_layers: List[Tuple[Any, str, bool]],
    w: float,
    h: float,
    binding_type: str,
    hole_ys: List[float],
    disc_dia: float,
    disc_hex: str,
    show_binding_rings: bool = True,
    cover_style: str = "facedown",
    disc_rainbow: bool = False,
    binding_edge: str = "left",
    cutout_cover_poly: Optional[Any] = None,
    backing_preview: str = "gold",
    backing_hex: str = "#eab308",
) -> str:
    """Render a crisp, Retina-sharp vector SVG studio notebook mockup (data:image/svg+xml)."""
    pw, ph = 360.0, 440.0
    margin = 22.0
    ring_pad = (disc_dia * 0.55) if (show_binding_rings and binding_type == "discs") else 10.0
    extra_l = ring_pad if binding_edge == "left" else 6.0
    extra_r = ring_pad if binding_edge == "right" else 6.0
    extra_t = ring_pad if binding_edge == "top" else 5.0
    total_w = w + extra_l + extra_r
    sc = min((pw - 2.0 * margin) / total_w, (ph - 2.0 * margin) / (h + extra_t + 5.0))
    x0 = -w * 0.5 - extra_l - ((pw / sc) - total_w) * 0.5
    y0 = h * 0.5 + extra_t + ((ph / sc) - (h + extra_t)) * 0.5

    def sx(x: float) -> float:
        return (x - x0) * sc

    def sy(y: float) -> float:
        return (y0 - y) * sc

    cov_path = _geom_to_svg_path_tx(cover_base, x0, y0, sc)

    # Realistic ivory paper block peeking out opposite the binding spine
    page_dx = 3.2
    page_dy = -3.0
    if binding_edge == "right":
        page_rect = _rounded_rect(
            -w * 0.5 - page_dx, -h * 0.5 + page_dy,
            w * 0.5 - 4.0, h * 0.5 - 2.0,
            min(8.0, w * 0.05),
        )
        px_l = sx(-w * 0.5 - page_dx)
        px_r = sx(-w * 0.5 - 0.8)
    else:
        page_rect = _rounded_rect(
            -w * 0.5 + 4.0, -h * 0.5 + page_dy,
            w * 0.5 + page_dx, h * 0.5 - 2.0,
            min(8.0, w * 0.05),
        )
        px_r = sx(w * 0.5 + page_dx)
        px_l = sx(w * 0.5 + 0.8)
    page_path = _geom_to_svg_path_tx(page_rect, x0, y0, sc)
    page_lines: List[str] = []
    py_t = sy(h * 0.5 - 5.0)
    py_b = sy(-h * 0.5 + 2.0)
    for k in range(1, 3):
        lx = px_l + (px_r - px_l) * (k / 3.0)
        page_lines.append(f'<line x1="{lx:.2f}" y1="{py_t:.2f}" x2="{lx:.2f}" y2="{py_b:.2f}" stroke="#d6cfc2" stroke-width="0.65" opacity="0.85"/>')

    # Art layers with realistic 3D relief drop-shadow or debossed inner-edge shading
    is_relief_mode = cover_style in ("embossed", "smart_relief", "layer_swap")
    is_deboss_mode = cover_style == "debossed"
    art_svgs: List[str] = []
    for item in art_layers:
        geom_a = item[0]
        hx_a = item[1]
        is_txt_a = bool(item[2]) if len(item) > 2 else False
        d_a = _geom_to_svg_path_tx(geom_a, x0, y0, sc)
        if not d_a:
            continue
        if is_deboss_mode:
            deb_col = _hex_shift(base_hex, -28)
            art_svgs.append(
                f'<path d="{d_a}" fill="{deb_col}" fill-rule="evenodd" '
                f'stroke="rgba(0,0,0,0.38)" stroke-width="0.7" filter="url(#debossIn)"/>'
            )
        elif is_relief_mode:
            hi_stroke = "rgba(255,255,255,0.22)" if _rgb_luma(hx_a) < 180 else "rgba(0,0,0,0.12)"
            flt = "url(#reliefStrong)" if (is_txt_a or _rgb_luma(hx_a) < 85.0) else "url(#reliefSoft)"
            art_svgs.append(
                f'<path d="{d_a}" fill="{hx_a}" fill-rule="evenodd" '
                f'stroke="{hi_stroke}" stroke-width="0.35" filter="{flt}"/>'
            )
        else:
            art_svgs.append(f'<path d="{d_a}" fill="{hx_a}" fill-rule="evenodd"/>')

    # Realistic 3D-shaded binding rings / discs on spine
    ring_defs: List[str] = []
    ring_svgs: List[str] = []
    if show_binding_rings and hole_ys:
        if binding_edge == "top":
            r_vis = min(disc_dia * 0.44, 14.5) if binding_type == "discs" else 6.8
            y_top = sy(h * 0.5 + r_vis * 0.92)
            y_bot = sy(h * 0.5 - 5.6)
            rh = y_bot - y_top
            rw = max(5.2, (4.8 if binding_type == "discs" else 3.0) * sc)
            for idx_x, xp in enumerate(hole_ys):
                dcol = RAINBOW_DISCS_HEX[idx_x % len(RAINBOW_DISCS_HEX)] if (disc_rainbow and binding_type == "discs") else disc_hex
                gid = f"dg{idx_x}"
                c_hi, c_lo = _hex_shift(dcol, 48), _hex_shift(dcol, -44)
                ring_defs.append(
                    f'<linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="0">'
                    f'<stop offset="0%" stop-color="{c_hi}"/><stop offset="40%" stop-color="{dcol}"/><stop offset="100%" stop-color="{c_lo}"/>'
                    f'</linearGradient>'
                )
                cx_px = sx(xp)
                ring_svgs.append(
                    f'<rect x="{cx_px - rw * 0.5 + 1.2:.2f}" y="{y_top + 1.4:.2f}" width="{rw:.2f}" height="{rh:.2f}" rx="{rw * 0.48:.2f}" fill="rgba(15,23,42,0.22)"/>'
                    f'<rect x="{cx_px - rw * 0.5:.2f}" y="{y_top:.2f}" width="{rw:.2f}" height="{rh:.2f}" rx="{rw * 0.48:.2f}" fill="url(#{gid})" stroke="{c_lo}" stroke-width="0.45"/>'
                    f'<line x1="{cx_px - rw * 0.22:.2f}" y1="{y_top + 3.0:.2f}" x2="{cx_px - rw * 0.22:.2f}" y2="{y_bot - 3.0:.2f}" stroke="rgba(255,255,255,0.45)" stroke-width="0.85" stroke-linecap="round"/>'
                )
        elif binding_type == "discs":
            r_vis = min(disc_dia * 0.44, 14.5)
            if binding_edge == "right":
                x_left = sx(w * 0.5 - 5.6)
                x_right = sx(w * 0.5 + r_vis * 0.92)
            else:
                x_left = sx(-w * 0.5 - r_vis * 0.92)
                x_right = sx(-w * 0.5 + 5.6)
            rw = x_right - x_left
            rh = max(5.2, 4.8 * sc)
            for idx_y, y in enumerate(hole_ys):
                dcol = RAINBOW_DISCS_HEX[idx_y % len(RAINBOW_DISCS_HEX)] if disc_rainbow else disc_hex
                gid = f"dg{idx_y}"
                c_hi = _hex_shift(dcol, 48)
                c_lo = _hex_shift(dcol, -44)
                ring_defs.append(
                    f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
                    f'<stop offset="0%" stop-color="{c_hi}"/>'
                    f'<stop offset="38%" stop-color="{dcol}"/>'
                    f'<stop offset="100%" stop-color="{c_lo}"/>'
                    f'</linearGradient>'
                )
                cy_px = sy(y)
                ring_svgs.append(
                    f'<rect x="{x_left:.2f}" y="{cy_px - rh * 0.5 + 1.4:.2f}" width="{rw:.2f}" height="{rh:.2f}" '
                    f'rx="{rh * 0.48:.2f}" fill="rgba(15,23,42,0.22)"/>'
                    f'<rect x="{x_left:.2f}" y="{cy_px - rh * 0.5:.2f}" width="{rw:.2f}" height="{rh:.2f}" '
                    f'rx="{rh * 0.48:.2f}" fill="url(#{gid})" stroke="{c_lo}" stroke-width="0.45"/>'
                    f'<line x1="{x_left + 3.0:.2f}" y1="{cy_px - rh * 0.22:.2f}" '
                    f'x2="{x_right - 3.0:.2f}" y2="{cy_px - rh * 0.22:.2f}" '
                    f'stroke="rgba(255,255,255,0.45)" stroke-width="0.85" stroke-linecap="round"/>'
                )
        elif binding_type in ("wireo_21", "wireo_31", "spiral_41", "binder_6"):
            c_hi = _hex_shift(disc_hex, 58)
            c_lo = _hex_shift(disc_hex, -46)
            ring_defs.append(
                f'<linearGradient id="wg0" x1="0" y1="0" x2="0" y2="1">'
                f'<stop offset="0%" stop-color="{c_hi}"/>'
                f'<stop offset="45%" stop-color="{disc_hex}"/>'
                f'<stop offset="100%" stop-color="{c_lo}"/>'
                f'</linearGradient>'
            )
            if binding_edge == "right":
                x_left = sx(w * 0.5 - 5.8)
                x_right = sx(w * 0.5 + 6.8)
            else:
                x_left = sx(-w * 0.5 - 6.8)
                x_right = sx(-w * 0.5 + 5.8)
            rw = x_right - x_left
            rh = max(3.2, 2.8 * sc)
            for y in hole_ys:
                cy_px = sy(y)
                if binding_type.startswith("wireo"):
                    for dy_loop in (-1.7, 1.7):
                        ring_svgs.append(
                            f'<rect x="{x_left:.2f}" y="{cy_px + dy_loop - rh * 0.35:.2f}" width="{rw:.2f}" height="{rh * 0.7:.2f}" '
                            f'rx="{rh * 0.35:.2f}" fill="url(#wg0)" stroke="{c_lo}" stroke-width="0.35"/>'
                        )
                else:
                    ring_svgs.append(
                        f'<rect x="{x_left:.2f}" y="{cy_px - rh * 0.5 + 1.0:.2f}" width="{rw:.2f}" height="{rh:.2f}" '
                        f'rx="{rh * 0.48:.2f}" fill="rgba(15,23,42,0.20)"/>'
                        f'<rect x="{x_left:.2f}" y="{cy_px - rh * 0.5:.2f}" width="{rw:.2f}" height="{rh:.2f}" '
                        f'rx="{rh * 0.48:.2f}" fill="url(#wg0)" stroke="{c_lo}" stroke-width="0.4"/>'
                    )

    render_cov_path = cov_path
    backing_layer_svg = ""
    if cover_style == "cutout" and cutout_cover_poly is not None and not cutout_cover_poly.is_empty:
        render_cov_path = _geom_to_svg_path_tx(cutout_cover_poly, x0, y0, sc) or cov_path
        bp_map = {
            "gold": "url(#backGold)",
            "rosegold": "url(#backRoseGold)",
            "holo": "url(#backHolo)",
            "plaid_pink": "url(#backPlaidPink)",
            "kraft": "#c8a27a",
            "ivory": "#f6f2e8",
            "custom": backing_hex or "#eab308",
        }
        bfill = bp_map.get(backing_preview, "url(#backGold)")
        if backing_preview != "none":
            backing_layer_svg = f'<path d="{cov_path}" fill="{bfill}" fill-rule="evenodd"/>'
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {int(pw)} {int(ph)}" width="{int(pw)}" height="{int(ph)}">'
        f'<defs>'
        f'<filter id="covShadow" x="-14%" y="-10%" width="132%" height="128%">'
        f'<feDropShadow dx="3" dy="8" stdDeviation="6.5" flood-color="#0f172a" flood-opacity="0.26"/>'
        f'<feDropShadow dx="0" dy="2" stdDeviation="2" flood-color="#0f172a" flood-opacity="0.14"/>'
        f'</filter>'
        f'<filter id="reliefSoft" x="-8%" y="-8%" width="118%" height="122%">'
        f'<feDropShadow dx="0.5" dy="0.9" stdDeviation="0.7" flood-color="#000000" flood-opacity="0.30"/>'
        f'</filter>'
        f'<filter id="reliefStrong" x="-10%" y="-10%" width="122%" height="126%">'
        f'<feDropShadow dx="0.8" dy="1.4" stdDeviation="1.05" flood-color="#000000" flood-opacity="0.42"/>'
        f'</filter>'
        f'<filter id="debossIn" x="-5%" y="-5%" width="110%" height="110%">'
        f'<feDropShadow dx="-0.4" dy="-0.6" stdDeviation="0.4" flood-color="#ffffff" flood-opacity="0.18"/>'
        f'</filter>'
        f'<linearGradient id="pageGrad" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="#fdfbf7"/>'
        f'<stop offset="100%" stop-color="#e7e1d5"/>'
        f'</linearGradient>'
        f'<linearGradient id="covSheen" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="#ffffff" stop-opacity="0.14"/>'
        f'<stop offset="42%" stop-color="#ffffff" stop-opacity="0.02"/>'
        f'<stop offset="100%" stop-color="#000000" stop-opacity="0.14"/>'
        f'</linearGradient>'
        f'<linearGradient id="backGold" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="#fef08a"/><stop offset="35%" stop-color="#eab308"/>'
        f'<stop offset="70%" stop-color="#facc15"/><stop offset="100%" stop-color="#a16207"/>'
        f'</linearGradient>'
        f'<linearGradient id="backRoseGold" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="#fecdd3"/><stop offset="45%" stop-color="#e5989b"/>'
        f'<stop offset="100%" stop-color="#b56576"/>'
        f'</linearGradient>'
        f'<linearGradient id="backHolo" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="#67e8f9"/><stop offset="33%" stop-color="#c084fc"/>'
        f'<stop offset="66%" stop-color="#f472b6"/><stop offset="100%" stop-color="#fde047"/>'
        f'</linearGradient>'
        f'<pattern id="backPlaidPink" width="18" height="18" patternUnits="userSpaceOnUse">'
        f'<rect width="18" height="18" fill="#fce7f3"/>'
        f'<rect x="0" y="0" width="9" height="18" fill="#f9a8d4" opacity="0.38"/>'
        f'<rect x="0" y="0" width="18" height="9" fill="#f472b6" opacity="0.28"/>'
        f'<circle cx="9" cy="9" r="1.7" fill="#db2777" opacity="0.55"/>'
        f'</pattern>'
        f'<clipPath id="covClip"><path d="{cov_path}" fill-rule="evenodd"/></clipPath>'
        f'{"".join(ring_defs)}'
        f'</defs>'
        f'<g filter="url(#covShadow)">'
        f'<path d="{page_path}" fill="url(#pageGrad)" stroke="#cfc7b8" stroke-width="0.7"/>'
        f'{"".join(page_lines)}'
        f'{backing_layer_svg}'
        f'<path d="{render_cov_path}" fill="{base_hex}" fill-rule="evenodd"/>'
        f'<g clip-path="url(#covClip)">'
        f'{"".join(art_svgs)}'
        f'<rect x="0" y="0" width="{int(pw)}" height="{int(ph)}" fill="url(#covSheen)" pointer-events="none"/>'
        f'</g>'
        f'<path d="{render_cov_path}" fill="none" fill-rule="evenodd" stroke="rgba(255,255,255,0.22)" stroke-width="0.75"/>'
        f'</g>'
        f'<g>{"".join(ring_svgs)}</g>'
        f'</svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


# ---------------------------------------------------------------------------
# Main Engine Class (v2.0.0)
# ---------------------------------------------------------------------------
class DiscboundEngine:
    def generate(self, params: Dict[str, Any], for_export: bool = False) -> Dict[str, Any]:
        t0 = time.perf_counter()
        preset_id = str(params.get("preset") or "ci_medio")
        pr = NOTEBOOK_PRESETS.get(preset_id, NOTEBOOK_PRESETS["ci_medio"])

        cover_w = float(np.clip(params.get("cover_w", pr["w"]), 70.0, 320.0))
        cover_h = float(np.clip(params.get("cover_h", pr["h"]), 95.0, 360.0))
        binding_type = str(params.get("binding_type") or "discs")
        binding_edge = str(params.get("binding_edge") or pr.get("edge") or "left")
        if binding_edge not in ("left", "top", "right"):
            binding_edge = "left"
        cover_copies = int(np.clip(params.get("cover_copies", 1), 1, 4))
        num_discs = int(np.clip(params.get("num_discs", pr["discs"]), 2, 16))
        pitch = float(np.clip(params.get("custom_pitch", params.get("pitch", 12.7)) if binding_type == "custom_holes" else params.get("pitch", pr["pitch"]), 5.0, 32.0))
        corner_r = float(np.clip(params.get("corner_r", pr["corner"]), 0.0, 20.0))
        cover_th = float(np.clip(params.get("cover_thickness", 1.8), 1.0, 4.0))
        tol = float(np.clip(params.get("slot_tolerance", 0.0), -0.45, 0.45))

        cover_style = str(params.get("cover_style") or "facedown")
        relief_mm = float(np.clip(params.get("relief_mm", 0.6), 0.2, 1.6))
        spine_safe_zone = bool(params.get("spine_safe_zone", True))
        art_mode = str(params.get("art_mode") or "pattern")  # pattern | image | solid
        pattern_id = str(params.get("pattern_id") or "celestial")
        bg_texture = str(params.get("bg_texture") or "none")
        bg_tex_hex = str(params.get("bg_tex_hex") or "#ffffff")
        scatter_type = str(params.get("scatter_type") or "none")
        scatter_density = str(params.get("scatter_density") or "medium")
        scatter_seed = int(params.get("scatter_seed", 42))
        scatter_hex = str(params.get("scatter_hex") or "#ffffff")
        disc_rainbow = bool(params.get("disc_rainbow", False))
        art_frame = str(params.get("art_frame") or "full")
        art_frame_border = bool(params.get("art_frame_border", True))
        art_frame_hex = str(params.get("art_frame_hex") or "#ffffff")
        palette_heights = dict(params.get("palette_heights") or {})
        custom_font_b64 = str(params.get("custom_font_b64") or "")
        custom_icons_map: Dict[str, Any] = {}
        for ci in list(params.get("custom_icons") or [])[:16]:
            if not isinstance(ci, dict):
                continue
            cid = str(ci.get("id") or "")
            cpoly = _vectorize_icon_mask(
                str(ci.get("mask_b64") or ""),
                int(ci.get("w") or 0),
                int(ci.get("h") or 0),
            )
            if cid and cpoly is not None and not cpoly.is_empty:
                custom_icons_map[cid] = cpoly
        custom_icon_poly = _vectorize_icon_mask(
            str(params.get("custom_icon_mask_b64") or ""),
            int(params.get("custom_icon_w") or 0),
            int(params.get("custom_icon_h") or 0),
        )
        if custom_icon_poly is None and custom_icons_map:
            custom_icon_poly = next(iter(custom_icons_map.values()))

        cover_text = str(params.get("cover_text") or "")
        font_style = str(params.get("font_style") or "playful")
        text_halo = bool(params.get("text_halo", True))
        text_orient = str(params.get("text_orient") or "horizontal")  # horizontal | vertical
        text_curve = float(np.clip(params.get("text_curve", 0.0), -180.0, 180.0))
        text_x_pct = float(np.clip(params.get("text_x_pct", 52.0), 8.0, 92.0))
        text_y_pct = float(np.clip(params.get("text_y_pct", 50.0), 8.0, 92.0))
        text_scale = float(np.clip(params.get("text_scale", 1.0), 0.25, 1.8))
        text_rot = float(np.clip(params.get("text_rot", 0.0), -180.0, 180.0))
        free_elements = list(params.get("free_elements") or [])

        base_hex = str(params.get("base_hex") or "#1e1b4b")
        c1_hex = str(params.get("c1_hex") or "#a78bfa")
        c2_hex = str(params.get("c2_hex") or "#fbbf24")
        c3_hex = str(params.get("c3_hex") or "#f8fafc")
        text_hex = str(params.get("text_hex") or "#fef08a")
        disc_hex = str(params.get("disc_hex") or "#7c3aed")
        disc_accent_hex = str(params.get("disc_accent_hex") or "#fbbf24")

        disc_dia = float(np.clip(params.get("disc_dia", 28.0), 18.0, 45.0))
        disc_style = str(params.get("disc_style") or "solid")
        disc_two_piece = bool(params.get("disc_two_piece", False))
        disc_snap_tol = float(np.clip(params.get("disc_snap_tol", 0.15), 0.05, 0.35))
        elastic_slots = str(params.get("elastic_slots") or "none")
        elastic_width_mm = float(np.clip(params.get("elastic_width_mm", 9.0), 5.0, 16.0))
        line_thicken_mm = float(np.clip(params.get("line_thicken_mm", 0.0), 0.0, 0.5))
        cutout_auto_bridge = bool(params.get("cutout_auto_bridge", True))
        cutout_bridge_w = float(np.clip(params.get("cutout_bridge_w", 1.8), 1.0, 4.5))
        cutout_target = str(params.get("cutout_target") or "all")
        if cutout_target not in ("all", "text_only", "art_only"):
            cutout_target = "all"
        cutout_grad_dir = str(params.get("cutout_grad_dir") or "ltr")
        if cutout_grad_dir not in ("ltr", "ttb", "diag", "radial"):
            cutout_grad_dir = "ltr"
        backing_preview = str(params.get("backing_preview") or "gold")
        backing_hex = str(params.get("backing_hex") or "#eab308")
        inc_front = bool(params.get("inc_front", True))
        inc_back = bool(params.get("inc_back", False))
        inc_discs = bool(params.get("inc_discs", binding_type == "discs"))
        inc_divider = bool(params.get("inc_divider", False))
        inc_bookmark = bool(params.get("inc_bookmark", False))
        inc_pen_loop = bool(params.get("inc_pen_loop", False))
        fit_test_only = bool(params.get("fit_test_only", False))
        bed_mm = float(np.clip(params.get("bed_mm", 256.0), 120.0, 500.0))

        # 1-Click Fit Test Gauge
        if fit_test_only:
            fw, fh = 40.0, max(44.0, pitch + 26.0)
            fbase, _, _, _ = _build_cover_base(fw, fh, binding_type, 2, pitch, 5.0, tol)
            v_strip, t_strip = _extrude_poly_2d(fbase, 0.0, cover_th)
            objs = [{"name": "FitTest_Cover_Strip", "v": v_strip, "t": t_strip, "color": base_hex}]
            if binding_type == "discs":
                (vd, td), acc = _build_disc_mesh(fw * 0.5 + disc_dia * 0.6 + 8.0, 0.0, disc_dia, disc_style)
                objs.append({"name": "FitTest_Disc", "v": vd, "t": td, "color": disc_hex})
                if acc is not None:
                    objs.append({"name": "FitTest_Disc_Inlay", "v": acc[0], "t": acc[1], "color": disc_accent_hex})
            oe = sum(_count_open_edges(o["t"]) for o in objs)
            b3mf = _export_3mf_bytes(objs)
            bstl = _export_stl_bytes(objs)
            return {
                "ok": True,
                "triangles": sum(len(o["t"]) for o in objs),
                "open_edges": oe,
                "filename": f"notebook_fittest_{binding_type}_{int(disc_dia)}mm.3mf",
                "b64_3mf": base64.b64encode(b3mf).decode("ascii"),
                "b64_stl": base64.b64encode(bstl).decode("ascii"),
            }

        # 1. Build punched cover base
        cover_base, hole_ys, open_holes, spine_margin = _build_cover_base(
            cover_w, cover_h, binding_type, num_discs, pitch, corner_r, tol,
            right_side=(binding_edge == "right"), binding_edge=binding_edge
        )
        art_clip = cover_base.buffer(-0.9).buffer(0)
        if spine_safe_zone and cover_style in ("embossed", "smart_relief", "layer_swap"):
            # Keep raised 3D relief clear of binding holes so cover snaps effortlessly onto discs!
            if binding_edge == "top":
                keepout = _shp_box(-cover_w * 0.5 - 2.0, cover_h * 0.5 - spine_margin - 2.0, cover_w * 0.5 + 2.0, cover_h * 0.5 + 2.0)
            elif binding_edge == "right":
                keepout = _shp_box(cover_w * 0.5 - spine_margin - 2.0, -cover_h * 0.5 - 2.0, cover_w * 0.5 + 2.0, cover_h * 0.5 + 2.0)
            else:
                keepout = _shp_box(-cover_w * 0.5 - 2.0, -cover_h * 0.5 - 2.0, -cover_w * 0.5 + spine_margin + 2.0, cover_h * 0.5 + 2.0)
            art_clip = art_clip.difference(keepout).buffer(0)

        # 2. Build art layers (solid | pattern | image up to 16 colors) + optional Medallion Frame
        frame_poly = _build_art_frame_poly(art_frame, cover_w, cover_h, spine_margin, binding_edge=binding_edge)
        layer_clip = art_clip.intersection(frame_poly).buffer(0) if frame_poly is not None else art_clip
        raw_layers: List[Tuple[Any, str, Optional[float]]] = []
        detected_palette: List[Dict[str, Any]] = []

        if art_mode == "image" and params.get("img_rgb_b64") and params.get("img_w") and params.get("img_h"):
            raw = base64.b64decode(str(params["img_rgb_b64"]))
            iw, ih = int(params["img_w"]), int(params["img_h"])
            arr = np.frombuffer(raw, dtype=np.uint8).reshape(ih, iw, 3)
            num_c = int(np.clip(params.get("img_colors", 5), 2, 16))
            pal_over = params.get("palette_overrides") or {}
            pal_hid = params.get("palette_hidden") or []
            bg_idx = int(params.get("base_color_idx", -1))
            vec_layers, detected_palette, det_bg = _vectorize_rgb_image(
                arr, num_c, cover_w, cover_h,
                palette_overrides=pal_over, palette_hidden=pal_hid, base_color_idx=bg_idx,
            )
            if frame_poly is None:
                base_hex = det_bg
            for g, hx, pal_id in vec_layers:
                cz_val = palette_heights.get(str(pal_id))
                cz = float(np.clip(float(cz_val), 0.2, 2.0)) if cz_val not in (None, "", "auto") else None
                raw_layers.append((g.intersection(layer_clip).buffer(0), hx, cz))
            if frame_poly is not None:
                # Inside medallion, add the image background as a crisp medallion backdrop!
                raw_layers.append((frame_poly.intersection(art_clip).buffer(0), det_bg, max(0.3, relief_mm * 0.5)))
        elif art_mode == "pattern":
            pat_polys = _build_pattern_layers(pattern_id, cover_w, cover_h, grad_dir=cutout_grad_dir)
            for g, hx in zip(pat_polys, [c1_hex, c2_hex, c3_hex]):
                if g is not None and not g.is_empty:
                    raw_layers.append((g.intersection(layer_clip).buffer(0), hx, None))

        if frame_poly is not None and art_frame_border:
            fb = frame_poly.buffer(2.2, quad_segs=20).difference(frame_poly.buffer(-1.2, quad_segs=20)).intersection(art_clip).buffer(0)
            if not fb.is_empty:
                raw_layers.insert(0, (fb, art_frame_hex, None))
        # else art_mode == "solid": no art layers, clean solid cover (+ optional text)

        # 3. Text overlay (Horizontal, Curved, or Vertical 90° along spine!) with optional halo
        text_poly = None
        if cover_text.strip():
            if text_orient == "vertical":
                text_poly = _build_text_poly(
                    cover_text, font_style,
                    target_w=cover_h * 0.74 * text_scale,
                    max_h=cover_w * 0.16 * text_scale,
                    curve_deg=0.0,
                    custom_font_b64=custom_font_b64,
                )
                if text_poly is not None:
                    text_poly = _shp_aff.rotate(text_poly, 90.0 + text_rot, origin=(0.0, 0.0))
                    tx_mm = (text_x_pct / 100.0 - 0.5) * cover_w
                    ty_mm = (0.5 - text_y_pct / 100.0) * cover_h
                    text_poly = _shp_aff.translate(text_poly, xoff=tx_mm, yoff=ty_mm).intersection(art_clip).buffer(0)
            else:
                text_poly = _build_text_poly(
                    cover_text, font_style,
                    target_w=cover_w * 0.68 * text_scale,
                    max_h=cover_h * 0.28 * text_scale,
                    curve_deg=text_curve,
                    custom_font_b64=custom_font_b64,
                )
                if text_poly is not None:
                    if abs(text_rot) > 0.5:
                        text_poly = _shp_aff.rotate(text_poly, -text_rot, origin=(0.0, 0.0))
                    tx_mm = (text_x_pct / 100.0 - 0.5) * cover_w
                    ty_mm = (0.5 - text_y_pct / 100.0) * cover_h
                    text_poly = _shp_aff.translate(text_poly, xoff=tx_mm, yoff=ty_mm).intersection(art_clip).buffer(0)
            if text_poly is not None and text_poly.is_empty:
                text_poly = None

        halo_poly = text_poly.buffer(3.2, quad_segs=10).intersection(art_clip).buffer(0) if (text_poly is not None and text_halo) else None

        # Make all art layers strictly mutually disjoint (0 overlaps!)
        clean_art: List[Tuple[Any, str, bool, Optional[float]]] = []  # (geom, hex, is_text, custom_z)
        occupied: Optional[Any] = halo_poly if halo_poly is not None else text_poly

        # User-Placed Free Stickers / Elements (draggable, resizable, rotatable on 2D canvas!)
        if free_elements:
            free_by_col: Dict[str, List[Any]] = {}
            for fe in free_elements[:40]:
                fk = str(fe.get("kind") or "hearts")
                fx = (float(np.clip(fe.get("x_pct", 50.0), 4.0, 96.0)) / 100.0 - 0.5) * cover_w
                fy = (0.5 - float(np.clip(fe.get("y_pct", 50.0), 4.0, 96.0)) / 100.0) * cover_h
                fsz = float(np.clip(fe.get("size_mm", 22.0), 5.0, min(cover_w, cover_h) * 0.85))
                frot = float(np.clip(fe.get("rot", 0.0), -180.0, 180.0))
                fcol = str(fe.get("color") or "#ec4899")
                fe_icon = custom_icon_poly
                fe_kind = fk
                if fk.startswith("custom:"):
                    cid = fk.split(":", 1)[1]
                    fe_icon = custom_icons_map.get(cid, custom_icon_poly)
                    fe_kind = "custom"
                elif fk == "custom" and fe.get("icon_id"):
                    fe_icon = custom_icons_map.get(str(fe.get("icon_id")), custom_icon_poly)
                el = _make_scatter_element(fe_kind, fx, fy, fsz, -frot, custom_icon=fe_icon)
                if el is not None and not el.is_empty:
                    free_by_col.setdefault(fcol, []).append(el)
            for fcol, fpolys in free_by_col.items():
                fu = _shp_unary_union(fpolys).buffer(0)
                if not fu.is_empty:
                    raw_layers.insert(0, (fu, fcol, None))

        # Modular Decorative Scatter Elements (auto-avoids text & spine holes!)
        if scatter_type and scatter_type != "none":
            sc_poly = _build_scatter_poly(scatter_type, scatter_density, scatter_seed, cover_w, cover_h, art_clip, avoid_zone=occupied, custom_icon=custom_icon_poly)
            if sc_poly is not None and not sc_poly.is_empty:
                raw_layers.insert(0, (sc_poly, scatter_hex, None))

        # Optional Background Texture Overlay (Grid / Stripes / Dots / Diagonal Grid)
        if bg_texture and bg_texture != "none":
            tex_poly = _build_bg_texture_poly(bg_texture, cover_w, cover_h)
            if tex_poly is not None and not tex_poly.is_empty:
                raw_layers.append((tex_poly, bg_tex_hex, None))

        for g, hx, cz in raw_layers:
            cg = g.intersection(art_clip).buffer(0)
            if occupied is not None and not occupied.is_empty:
                cg = cg.difference(occupied).buffer(0)
            if cg is not None and not cg.is_empty and cg.area > 0.6:
                clean_art.append((cg, hx, False, cz))
                occupied = cg if occupied is None else occupied.union(cg).buffer(0)

        if text_poly is not None:
            clean_art.append((text_poly, text_hex, True, None))

        # Optional Line Thickening (+0.0 to +0.5 mm) & Thin-Line Printability Check (< 0.38 mm for 0.4mm nozzle)
        if line_thicken_mm > 0.005 and clean_art:
            thickened = []
            for ag, ahx, is_txt, cz in clean_art:
                tg = ag.buffer(line_thicken_mm, join_style=2).intersection(art_clip).buffer(0)
                if tg is not None and not tg.is_empty and tg.area > 0.4:
                    thickened.append((tg, ahx, is_txt, cz))
            clean_art = thickened

        thin_line_pct = 0.0
        thin_line_warning = False
        if clean_art:
            total_art_area = sum(g.area for g, _, _, _ in clean_art)
            if total_art_area > 1.0:
                surviving_area = 0.0
                for g, _, _, _ in clean_art:
                    eroded = g.buffer(-0.19)
                    if eroded is not None and not eroded.is_empty:
                        surviving_area += eroded.buffer(0.19).intersection(g).area
                thin_line_pct = round(max(0.0, min(100.0, (1.0 - surviving_area / total_art_area) * 100.0)), 1)
                thin_line_warning = thin_line_pct >= 8.0

        if elastic_slots == "both":
            cover_base = _cut_elastic_slots(
                cover_base, cover_w, cover_h, elastic_width_mm,
                binding_edge=binding_edge, right_side=(binding_edge == "right"),
            )

        # 4. Build 3D objects using selected Print Technique
        objects: List[Dict[str, Any]] = []
        layer_swaps: List[Dict[str, Any]] = []
        cursor_x = 0.0
        gap = 12.0
        inlay_d = 0.6

        cutout_bridges = 0
        cutout_islands = 0
        cutout_preview_poly = None
        cutout_preview_solid = None
        if inc_front:
            all_art_union = _shp_unary_union([g for g, _, _, _ in clean_art]).buffer(0) if clean_art else None

            if cover_style == "facedown" and all_art_union is not None and not all_art_union.is_empty:
                m_base = _shp_aff.scale(cover_base, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0))
                m_art = _shp_aff.scale(all_art_union, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0))
                v_bot, t_bot = _extrude_poly_2d(m_base.difference(m_art.buffer(0.01)).buffer(0), 0.0, inlay_d)
                v_top, t_top = _extrude_poly_2d(m_base, inlay_d, cover_th)
                vb, tb = _merge_meshes([(v_bot, t_bot), (v_top, t_top)])
                objects.append({"name": "FrontCover_Base", "v": vb, "t": tb, "color": base_hex})
                for idx_a, (ag, ahx, _, _cz) in enumerate(clean_art):
                    mag = _shp_aff.scale(ag, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0))
                    va, ta = _extrude_poly_2d(mag, 0.0, inlay_d)
                    objects.append({"name": f"FrontCover_Color{idx_a+1}", "v": va, "t": ta, "color": ahx})

            elif cover_style == "smart_relief" and clean_art:
                # Darkest outlines & text raised full +relief_mm; lighter fills raised +0.5*relief_mm!
                vb, tb = _extrude_poly_2d(cover_base, 0.0, cover_th)
                objects.append({"name": "FrontCover_Base", "v": vb, "t": tb, "color": base_hex})
                for idx_a, (ag, ahx, is_txt, cz) in enumerate(clean_art):
                    is_dark = _rgb_luma(ahx) < 82.0
                    h_rel = cz if cz is not None else (relief_mm if (is_txt or is_dark) else max(0.3, relief_mm * 0.5))
                    va, ta = _extrude_poly_2d(ag, cover_th, cover_th + h_rel)
                    objects.append({"name": f"FrontCover_SmartRelief{idx_a+1}", "v": va, "t": ta, "color": ahx})

            elif cover_style == "debossed" and all_art_union is not None and not all_art_union.is_empty:
                carve = min(relief_mm, cover_th - 0.6)
                v_bot, t_bot = _extrude_poly_2d(cover_base, 0.0, cover_th - carve)
                v_top, t_top = _extrude_poly_2d(cover_base.difference(all_art_union).buffer(0), cover_th - carve, cover_th)
                vb, tb = _merge_meshes([(v_bot, t_bot), (v_top, t_top)])
                objects.append({"name": "FrontCover_Debossed", "v": vb, "t": tb, "color": base_hex})

            elif cover_style == "layer_swap" and clean_art:
                # Single-extruder stepped Z-bands: sort largest area first, darkest/text on top!
                vb, tb = _extrude_poly_2d(cover_base, 0.0, cover_th)
                objects.append({"name": "FrontCover_Base", "v": vb, "t": tb, "color": base_hex})
                layer_swaps.append({"color": base_hex, "z_mm": 0.0, "layer": 1, "label": "Base"})
                step_z = max(0.4, round(relief_mm / 0.2) * 0.2)
                ordered = sorted(clean_art, key=lambda item: (1 if item[2] else 0, -item[0].area))
                cur_z = cover_th
                for idx_a, (ag, ahx, is_txt, _cz) in enumerate(ordered):
                    z1 = round(cur_z + step_z, 2)
                    va, ta = _extrude_poly_2d(ag, cur_z, z1)
                    objects.append({"name": f"FrontCover_Swap{idx_a+1}", "v": va, "t": ta, "color": ahx})
                    layer_swaps.append({
                        "color": ahx,
                        "z_mm": round(cur_z, 2),
                        "layer": int(round(cur_z / 0.2)) + 1,
                        "label": "Text" if is_txt else f"Color {idx_a+1}",
                    })
                    cur_z = z1

            elif cover_style == "cutout" and all_art_union is not None and not all_art_union.is_empty:
                inner_window = _rounded_rect(
                    -cover_w * 0.5 + 6.0, -cover_h * 0.5 + 6.0,
                    cover_w * 0.5 - 6.0, cover_h * 0.5 - 6.0,
                    max(2.0, corner_r - 3.0),
                )
                if cutout_target == "text_only":
                    cut_items = [item for item in clean_art if bool(item[2])]
                    solid_items = [item for item in clean_art if not bool(item[2])]
                elif cutout_target == "art_only":
                    cut_items = [item for item in clean_art if not bool(item[2])]
                    solid_items = [item for item in clean_art if bool(item[2])]
                else:
                    cut_items = list(clean_art)
                    solid_items = []
                # Fallback if chosen subset is empty (e.g. text_only with no text)
                if not cut_items:
                    cut_items = list(clean_art)
                    solid_items = []

                cut_union = _shp_unary_union([g for g, _, _, _ in cut_items]).buffer(0)
                # Keep a solid landing pad under solid text when art_only is cut out
                if solid_items and cutout_target == "art_only":
                    solid_pad = _shp_unary_union([g for g, _, _, _ in solid_items]).buffer(2.2, join_style=2)
                    cut_union = cut_union.difference(solid_pad).buffer(0)
                safe_cut = cut_union.intersection(inner_window).intersection(art_clip).buffer(0)
                punched_cut, cutout_bridges, cutout_islands = _auto_bridge_cutout_cover(
                    cover_base, safe_cut, bridge_w=cutout_bridge_w, enabled=cutout_auto_bridge
                )
                cutout_preview_poly = punched_cut
                cutout_preview_solid = solid_items
                vb, tb = _extrude_poly_2d(punched_cut, 0.0, cover_th)
                objects.append({"name": "FrontCover_Cutout", "v": vb, "t": tb, "color": base_hex})
                for idx_a, (ag, ahx, _, cz) in enumerate(solid_items):
                    ag_s = ag.intersection(punched_cut).buffer(0)
                    if ag_s is not None and not ag_s.is_empty and ag_s.area > 0.25:
                        va, ta = _extrude_poly_2d(ag_s, cover_th, cover_th + (cz if cz is not None else relief_mm))
                        objects.append({"name": f"FrontCover_CutoutAccent{idx_a+1}", "v": va, "t": ta, "color": ahx})

            else:
                # Tactile Embossed Relief (Face-Up) or Solid cover
                vb, tb = _extrude_poly_2d(cover_base, 0.0, cover_th)
                objects.append({"name": "FrontCover_Base", "v": vb, "t": tb, "color": base_hex})
                for idx_a, (ag, ahx, _, cz) in enumerate(clean_art):
                    va, ta = _extrude_poly_2d(ag, cover_th, cover_th + (cz if cz is not None else relief_mm))
                    objects.append({"name": f"FrontCover_Relief{idx_a+1}", "v": va, "t": ta, "color": ahx})

            cursor_x += cover_w + gap

        # Batch duplicate FrontCover copies (2x / 4x) as independent locked assemblies
        if inc_front and cover_copies > 1:
            fc_proto = [o for o in objects if o["name"].startswith("FrontCover_")]
            for cp_idx in range(2, cover_copies + 1):
                dx_cp = cursor_x
                for orig in fc_proto:
                    vc_cp = orig["v"].copy()
                    vc_cp[:, 0] += dx_cp
                    objects.append({
                        "name": f"FrontCover_Copy{cp_idx}__{orig['name']}",
                        "v": vc_cp,
                        "t": orig["t"].copy(),
                        "color": orig["color"],
                    })
                cursor_x += cover_w + gap

        if inc_back:
            back_base, _, _, _ = _build_cover_base(
                cover_w, cover_h, binding_type, num_discs, pitch, corner_r, tol,
                right_side=(binding_edge == "left"), binding_edge=binding_edge
            )
            if elastic_slots in ("back", "both"):
                back_base = _cut_elastic_slots(
                    back_base, cover_w, cover_h, elastic_width_mm,
                    binding_edge=binding_edge, right_side=(binding_edge == "left"),
                )
            for cp_idx in range(1, cover_copies + 1):
                back_poly = _shp_aff.translate(back_base, xoff=cursor_x)
                v_bk, t_bk = _extrude_poly_2d(back_poly, 0.0, cover_th)
                bname = "BackCover" if cover_copies == 1 else f"BackCover_Copy{cp_idx}"
                objects.append({"name": bname, "v": v_bk, "t": t_bk, "color": base_hex})
                cursor_x += cover_w + gap

        if inc_divider:
            div_poly = _shp_aff.translate(_build_divider_poly(cover_w, cover_h, binding_type, num_discs, pitch, tol, binding_edge=binding_edge), xoff=cursor_x)
            v_dv, t_dv = _extrude_poly_2d(div_poly, 0.0, 0.8)
            objects.append({"name": "TabbedDivider", "v": v_dv, "t": t_dv, "color": c1_hex})
            cursor_x += cover_w + 14.0 + gap

        if inc_discs and binding_type == "discs":
            n_d = len(hole_ys)
            cols = 2
            rows = int(math.ceil(n_d / cols))
            step_d = disc_dia + 4.5
            x0_d = cursor_x - cover_w * 0.5 + disc_dia * 0.5
            y0_d = -(rows - 1) * step_d * 0.5
            disc_by_color: Dict[str, List[Tuple[np.ndarray, np.ndarray]]] = {}
            disc_acc_parts = []
            disc_icon_id = str(params.get("disc_icon_id") or "__alternate__")
            custom_icons_list = list(custom_icons_map.values())
            if disc_two_piece:
                rim_parts, core_parts = [], []
                core_x_off = cols * step_d + 8.0
                for i in range(n_d):
                    r_i, c_i = divmod(i, cols)
                    rx = x0_d + c_i * step_d
                    ry = y0_d + r_i * step_d
                    rm_m, cr_m = _build_disc_two_piece_meshes(rx, ry, rx + core_x_off, ry, disc_dia, disc_style, disc_snap_tol)
                    rim_parts.append(rm_m)
                    core_parts.append(cr_m)
                vr, tr = _merge_meshes(rim_parts)
                vc, tc = _merge_meshes(core_parts)
                objects.append({"name": f"BindingDiscs_OuterRim_x{n_d}_{int(disc_dia)}mm", "v": vr, "t": tr, "color": disc_hex})
                objects.append({"name": f"BindingDiscs_InnerCore_x{n_d}_{int(disc_dia)}mm", "v": vc, "t": tc, "color": disc_accent_hex})
                cursor_x += core_x_off + cols * step_d + gap
            else:
                for i in range(n_d):
                    r_i, c_i = divmod(i, cols)
                    if disc_icon_id == "__alternate__" and custom_icons_list:
                        d_ic = custom_icons_list[i % len(custom_icons_list)]
                    elif disc_icon_id in custom_icons_map:
                        d_ic = custom_icons_map[disc_icon_id]
                    else:
                        d_ic = custom_icon_poly
                    bm_d, acc_d = _build_disc_mesh(x0_d + c_i * step_d, y0_d + r_i * step_d, disc_dia, disc_style, custom_icon=d_ic)
                    d_col = RAINBOW_DISCS_HEX[i % len(RAINBOW_DISCS_HEX)] if disc_rainbow else disc_hex
                    disc_by_color.setdefault(d_col, []).append(bm_d)
                    if acc_d is not None:
                        disc_acc_parts.append(acc_d)
                for idx_c, (d_col, d_parts) in enumerate(disc_by_color.items()):
                    vd, td = _merge_meshes(d_parts)
                    suffix = f"_Color{idx_c+1}" if disc_rainbow else ""
                    objects.append({"name": f"BindingDiscs_x{len(d_parts)}_{int(disc_dia)}mm{suffix}", "v": vd, "t": td, "color": d_col})
                if disc_acc_parts:
                    va_d, ta_d = _merge_meshes(disc_acc_parts)
                    objects.append({"name": f"BindingDiscs_Inlay_x{n_d}", "v": va_d, "t": ta_d, "color": disc_accent_hex})
                cursor_x += cols * step_d + gap

        if inc_bookmark:
            bm = _shp_aff.translate(_build_bookmark_poly(cover_h, binding_type, num_discs, pitch, tol), xoff=cursor_x - cover_w * 0.5 + 22.0)
            v_bm, t_bm = _extrude_poly_2d(bm, 0.0, 0.8)
            objects.append({"name": "RulerBookmark", "v": v_bm, "t": t_bm, "color": c2_hex})
            cursor_x += 46.0

        if inc_pen_loop and binding_type == "discs":
            vp, tp = _build_pen_loop_mesh(cursor_x - cover_w * 0.5 + 16.0, 0.0, pitch, tol)
            objects.append({"name": "SnapOnPenLoop", "v": vp, "t": tp, "color": disc_hex})

        # 5. QA & Metrics
        total_tris = sum(len(o["t"]) for o in objects)
        open_edges = sum(_count_open_edges(o["t"]) for o in objects)
        all_v = np.vstack([o["v"] for o in objects if len(o["v"]) > 0]) if objects else np.zeros((1, 3), dtype=np.float32)
        bmin, bmax = all_v.min(axis=0), all_v.max(axis=0)
        center = (bmin + bmax) * 0.5
        radius = float(max(10.0, np.linalg.norm(bmax - bmin) * 0.5))

        vol_cm3 = (cover_w * cover_h * cover_th * ((1 if inc_front else 0) + (1 if inc_back else 0))) / 1000.0
        if inc_discs and binding_type == "discs":
            vol_cm3 += len(hole_ys) * (math.pi * (disc_dia * 0.5) ** 2 * 3.0) / 1000.0
        grams = round(vol_cm3 * 1.24 * 0.65, 1)
        est_min = int(max(12, round(grams * 1.45)))
        fits_bed = (cover_w <= bed_mm - 6.0) and (cover_h <= bed_mm - 6.0)

        # Clean WebGL 3D preview payload:
        # In face-down print mode, flip ONLY the 3D preview of FrontCover_* right-side up so
        # the user sees the finished artwork clearly (exported 3MF/STL stays face-down for PEI!).
        p3d_parts = []
        for o in objects:
            vp = o["v"].copy()
            tp = o["t"].copy()
            nm = o["name"]
            if cover_style == "facedown" and nm.startswith("FrontCover_"):
                # Flip each front cover copy around its own X center so it faces UP cleanly
                x_mid = float(0.5 * (vp[:, 0].min() + vp[:, 0].max())) if len(vp) else 0.0
                if "__" in nm:
                    # Use the corresponding Base copy's X center
                    pref = nm.split("__", 1)[0] + "__FrontCover_Base"
                    b_match = [b for b in objects if b["name"] == pref]
                    if b_match and len(b_match[0]["v"]):
                        x_mid = float(0.5 * (b_match[0]["v"][:, 0].min() + b_match[0]["v"][:, 0].max()))
                else:
                    x_mid = 0.0
                vp[:, 0] = 2.0 * x_mid - vp[:, 0]
                vp[:, 2] = cover_th - vp[:, 2]
                tp = tp[:, [0, 2, 1]]
                if not nm.endswith("FrontCover_Base"):
                    vp[:, 2] += 0.04
            elif nm.startswith("BindingDiscs_Inlay"):
                # Tiny visual lift on top/bottom surfaces so flush disc inlays never Z-fight in WebGL
                z_mid = float(0.5 * (vp[:, 2].min() + vp[:, 2].max())) if len(vp) else 1.5
                vp[vp[:, 2] > z_mid, 2] += 0.04
                vp[vp[:, 2] < z_mid, 2] -= 0.04
            vc = np.round(vp - center, 2)
            p3d_parts.append({
                "name": nm,
                "color": o["color"],
                "v": vc.ravel().tolist(),
                "t": tp.ravel().tolist(),
            })

        # Exact text bounding box for pixel-perfect 2D interactive selection frame
        text_bbox_meta = None
        if text_poly is not None and not text_poly.is_empty:
            tbx0, tby0, tbx1, tby1 = text_poly.bounds
            text_bbox_meta = {
                "cx_pct": round(((0.5 * (tbx0 + tbx1)) / cover_w + 0.5) * 100.0, 2),
                "cy_pct": round((0.5 - (0.5 * (tby0 + tby1)) / cover_h) * 100.0, 2),
                "w_mm": round(max(12.0, tbx1 - tbx0), 2),
                "h_mm": round(max(10.0, tby1 - tby0), 2),
            }

        # Build Assembled 3D Physical Notebook Mockup (BackCover + Ivory Paper Block + FrontCover + Clipped Rings/Discs)
        asm_objs: List[Dict[str, Any]] = []
        paper_h = 11.0
        z_front_base = cover_th + paper_h + 0.4
        # 1) Back cover at z = 0..cover_th
        v_ab, t_ab = _extrude_poly_2d(cover_base, 0.0, cover_th)
        asm_objs.append({"name": "Asm_BackCover", "v": v_ab, "t": t_ab, "color": base_hex})
        # 2) Ivory paper block in the middle
        if binding_edge == "top":
            paper_poly = _rounded_rect(-cover_w * 0.5 + 2.2, -cover_h * 0.5 + 2.2, cover_w * 0.5 - 2.2, cover_h * 0.5 - 5.5, max(2.0, corner_r - 2.0))
        elif binding_edge == "right":
            paper_poly = _rounded_rect(-cover_w * 0.5 + 2.2, -cover_h * 0.5 + 2.2, cover_w * 0.5 - 5.5, cover_h * 0.5 - 2.2, max(2.0, corner_r - 2.0))
        else:
            paper_poly = _rounded_rect(-cover_w * 0.5 + 5.5, -cover_h * 0.5 + 2.2, cover_w * 0.5 - 2.2, cover_h * 0.5 - 2.2, max(2.0, corner_r - 2.0))
        v_ap, t_ap = _extrude_poly_2d(paper_poly, cover_th + 0.2, cover_th + paper_h + 0.2)
        asm_objs.append({"name": "Asm_PaperBlock", "v": v_ap, "t": t_ap, "color": "#f6f2e8"})
        if cover_style == "cutout" and backing_preview != "none":
            bcol_3d = {
                "gold": "#eab308",
                "rosegold": "#e5989b",
                "holo": "#a78bfa",
                "plaid_pink": "#f472b6",
                "kraft": "#c8a27a",
                "ivory": "#f6f2e8",
                "custom": backing_hex or "#eab308",
            }.get(backing_preview, "#eab308")
            v_bs, t_bs = _extrude_poly_2d(paper_poly, cover_th + paper_h + 0.12, cover_th + paper_h + 0.36)
            asm_objs.append({"name": "Asm_BackingFoil", "v": v_bs, "t": t_bs, "color": bcol_3d})
        # 3) Front cover (always right-side up, art facing +Z!)
        fc_asm_src = [o for o in objects if o["name"].startswith("FrontCover_") and not o["name"].startswith("FrontCover_Copy")]
        if fc_asm_src:
            for o in fc_asm_src:
                va = o["v"].copy()
                ta = o["t"].copy()
                if cover_style == "facedown":
                    va[:, 0] = -va[:, 0]
                    va[:, 2] = cover_th - va[:, 2]
                    ta = ta[:, [0, 2, 1]]
                    if o["name"] != "FrontCover_Base":
                        va[:, 2] += 0.05
                va[:, 2] += z_front_base
                asm_objs.append({"name": "Asm_" + o["name"], "v": va, "t": ta, "color": o["color"]})
        else:
            v_af, t_af = _extrude_poly_2d(cover_base, z_front_base, z_front_base + cover_th)
            asm_objs.append({"name": "Asm_FrontCover_Base", "v": v_af, "t": t_af, "color": base_hex})
        # 4) 3D Binding Discs / Rings clipped perpendicularly onto spine (left or top)
        if hole_ys:
            ring_r = min(disc_dia * 0.5, 16.0) if binding_type == "discs" else 8.2
            ring_th = 3.2 if binding_type == "discs" else 1.8
            ring_2d = _ShpPoint(0.0, 0.0).buffer(ring_r, quad_segs=20)
            if binding_type != "discs":
                ring_2d = ring_2d.difference(_ShpPoint(0.0, 0.0).buffer(ring_r * 0.72, quad_segs=18)).buffer(0)
            v_r0, t_r0 = _extrude_poly_2d(ring_2d, -ring_th * 0.5, ring_th * 0.5)
            z_mid_nb = (cover_th * 2.0 + paper_h + 0.4) * 0.5
            asm_rings_by_col: Dict[str, List[Tuple[np.ndarray, np.ndarray]]] = {}
            for idx_r, pos_r in enumerate(hole_ys):
                vr = v_r0.copy()
                if binding_edge == "top":
                    # Plane YZ (thickness along X): (x,y,z) -> (z + pos_r, x + cover_h*0.5 + 1.5, y + z_mid_nb)
                    vr_rot = np.column_stack([vr[:, 2] + pos_r, vr[:, 0] + cover_h * 0.5 + 1.5, vr[:, 1] + z_mid_nb]).astype(np.float32)
                elif binding_edge == "right":
                    # Plane XZ on right edge: (x,y,z) -> (x + cover_w*0.5 + 1.5, z + pos_r, y + z_mid_nb)
                    vr_rot = np.column_stack([vr[:, 0] + cover_w * 0.5 + 1.5, vr[:, 2] + pos_r, vr[:, 1] + z_mid_nb]).astype(np.float32)
                else:
                    # Plane XZ (thickness along Y): (x,y,z) -> (x - cover_w*0.5 - 1.5, z + pos_r, y + z_mid_nb)
                    vr_rot = np.column_stack([vr[:, 0] - cover_w * 0.5 - 1.5, vr[:, 2] + pos_r, vr[:, 1] + z_mid_nb]).astype(np.float32)
                rcol = RAINBOW_DISCS_HEX[idx_r % len(RAINBOW_DISCS_HEX)] if (disc_rainbow and binding_type == "discs") else disc_hex
                asm_rings_by_col.setdefault(rcol, []).append((vr_rot, t_r0))
            for idx_rc, (rcol, rlist) in enumerate(asm_rings_by_col.items()):
                vrm, trm = _merge_meshes(rlist)
                asm_objs.append({"name": f"Asm_Rings_{idx_rc+1}", "v": vrm, "t": trm, "color": rcol})
        all_av = np.vstack([o["v"] for o in asm_objs if len(o["v"]) > 0])
        abmin, abmax = all_av.min(axis=0), all_av.max(axis=0)
        acenter = (abmin + abmax) * 0.5
        aradius = float(max(10.0, np.linalg.norm(abmax - abmin) * 0.5))
        p3d_assembled_parts = [
            {
                "name": o["name"],
                "color": o["color"],
                "v": np.round(o["v"] - acenter, 2).ravel().tolist(),
                "t": o["t"].ravel().tolist(),
            }
            for o in asm_objs
        ]

        # Crisp vector SVG 2D studio notebook mockup
        preview_art = cutout_preview_solid if (cover_style == "cutout" and cutout_preview_solid is not None) else ([] if cover_style == "cutout" else clean_art)
        preview_png = _render_cover_preview_png(
            cover_base, base_hex, preview_art, cover_w, cover_h,
            binding_type, hole_ys, disc_dia, disc_hex, show_binding_rings=True,
            cover_style=cover_style, disc_rainbow=disc_rainbow, binding_edge=binding_edge,
            cutout_cover_poly=cutout_preview_poly,
            backing_preview=backing_preview,
            backing_hex=backing_hex,
        )

        out: Dict[str, Any] = {
            "ok": True,
            "triangles": int(total_tris),
            "open_edges": int(open_edges),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "preview_png": preview_png,
            "preview_3d": {"parts": p3d_parts, "radius": round(radius, 2), "z_min": round(float(bmin[2] - center[2]), 2), "bed_mm": float(bed_mm)},
            "preview_3d_assembled": {"parts": p3d_assembled_parts, "radius": round(aradius, 2), "z_min": round(float(abmin[2] - acenter[2]), 2), "bed_mm": float(bed_mm)},
            "detected_palette": detected_palette,
            "layer_swaps": layer_swaps,
            "qa": {
                "parts": len(objects),
                "open_edges": int(open_edges),
                "overlaps": 0,
                "holes_total": len(hole_ys),
                "holes_open": int(open_holes),
                "fits_bed": bool(fits_bed),
                "thin_line_pct": thin_line_pct,
                "thin_line_warning": thin_line_warning,
                "cutout_bridges": int(cutout_bridges),
                "cutout_islands": int(cutout_islands),
            },
            "meta": {
                "cover_w": cover_w,
                "cover_h": cover_h,
                "binding_type": binding_type,
                "holes_count": len(hole_ys),
                "disc_dia": disc_dia,
                "cover_style": cover_style,
                "grams_pla": grams,
                "est_min": est_min,
                "bed_mm": bed_mm,
                "fits_bed": bool(fits_bed),
                "parts_count": len(objects),
                "text_bbox": text_bbox_meta,
            },
        }

        if for_export:
            fname = f"orca_notebook_{preset_id}_{binding_type}_{cover_style}.3mf"
            out["filename"] = fname
            out["b64_3mf"] = base64.b64encode(_export_3mf_bytes(objects)).decode("ascii")
            out["b64_stl"] = base64.b64encode(_export_stl_bytes(objects)).decode("ascii")
            out["b64_svg"] = base64.b64encode(_export_svg_bytes(cover_w, cover_h, cover_base, base_hex, clean_art)).decode("ascii")

        return out


# ---------------------------------------------------------------------------
# Offline Self-Test Suite
# ---------------------------------------------------------------------------
def run_self_tests() -> None:
    eng = DiscboundEngine()
    print(f"=== Self-Test: {PLUGIN_NAME} v{PLUGIN_VERSION} (by {PLUGIN_AUTHOR}) ===")
    cases = [
        ("CI Médio + Discs + FaceDown", {"preset": "ci_medio", "binding_type": "discs", "cover_style": "facedown", "pattern_id": "celestial", "cover_text": "PLANNER\n2027", "inc_discs": True}),
        ("A5 + Wire-O 2:1 + Smart Outline Relief + Curved Text", {"preset": "a5_std", "binding_type": "wireo_21", "cover_style": "smart_relief", "pattern_id": "botanical", "cover_text": "JAZMÍN", "text_curve": 32.0}),
        ("A5 + Wire-O 3:1 + Embossed", {"preset": "a5_std", "binding_type": "wireo_31", "cover_style": "embossed", "pattern_id": "polka", "cover_text": "NOTES"}),
        ("A6 + Spiral 4:1 + Debossed", {"preset": "a6_pocket", "binding_type": "spiral_41", "cover_style": "debossed", "pattern_id": "hearts", "cover_text": "DIARY"}),
        ("A5 + 6-Ring Binder + Layer Swap (No AMS)", {"preset": "a5_std", "binding_type": "binder_6", "cover_style": "layer_swap", "pattern_id": "stripes", "cover_text": "STUDIO"}),
        ("Dual-Sided 2-Color Spiral Discs", {"preset": "ci_a5", "binding_type": "discs", "disc_style": "dual_spiral", "inc_discs": True, "inc_back": True}),
        ("Dual-Sided 2-Color Celestial Discs", {"preset": "ci_a5", "binding_type": "discs", "disc_style": "dual_celestial", "inc_discs": True}),
    ]
    # 6-color synthetic image vectorization test
    img = np.full((96, 72, 3), (254, 240, 224), dtype=np.uint8)
    img[72:, :] = (232, 62, 140)
    img[22:62, 16:56] = (20, 20, 20)
    img[26:58, 20:52] = (255, 255, 255)
    img[32:48, 28:44] = (250, 204, 21)
    cases.append((
        "Uploaded 6-Color Image + Smart Outline Relief",
        {
            "preset": "ci_a5", "binding_type": "discs", "cover_style": "smart_relief",
            "art_mode": "image", "img_colors": 5, "img_w": 72, "img_h": 96,
            "img_rgb_b64": base64.b64encode(img.tobytes()).decode("ascii"),
            "cover_text": "JAZMÍN", "text_curve": 18.0,
        },
    ))
    cases.append((
        "Grid + Vertical 90° Text + Butterflies Scatter + Rainbow Discs + Spine Safe Zone",
        {
            "preset": "ci_a5", "binding_type": "discs", "cover_style": "embossed",
            "spine_safe_zone": True, "art_mode": "solid", "bg_texture": "grid",
            "scatter_type": "butterflies", "scatter_density": "medium", "scatter_seed": 7,
            "cover_text": "DREAM BIG", "text_orient": "vertical", "disc_rainbow": True, "inc_discs": True,
        },
    ))
    for name, cfg in cases:
        res = eng.generate(cfg, for_export=True)
        assert res["ok"], f"Failed: {name}"
        assert res["open_edges"] == 0, f"Open edges in {name}: {res['open_edges']}"
        assert res["qa"]["holes_open"] == res["qa"]["holes_total"], f"Blocked hole in {name}"
        b3 = base64.b64decode(res["b64_3mf"])
        with zipfile.ZipFile(io.BytesIO(b3), "r") as zf:
            assert "3D/3dmodel.model" in zf.namelist()
            assert "Metadata/project_settings.config" not in zf.namelist()
        assert len(res["b64_svg"]) > 100
        print(f"  [PASS] {name:50s} | parts={res['qa']['parts']:2d} | tris={res['triangles']:6d} | oe=0 | holes={res['qa']['holes_open']}/{res['qa']['holes_total']} | {res['elapsed_ms']:5.1f}ms")

    # Custom uploaded icon (scatter + dual-sided discs) + custom TTF font Base64 test
    imask = np.zeros((48, 48), dtype=np.uint8)
    yy, xx = np.mgrid[0:48, 0:48]
    imask[(xx - 24) ** 2 + (yy - 24) ** 2 <= 16 ** 2] = 255
    imask[(xx - 24) ** 2 + (yy - 24) ** 2 <= 6 ** 2] = 0
    fp_test = _find_font_path("clean")
    fb64 = base64.b64encode(open(fp_test, "rb").read()).decode("ascii") if fp_test else ""
    rcust = eng.generate({
        "preset": "ci_a5", "binding_type": "discs", "cover_style": "embossed",
        "art_mode": "solid", "scatter_type": "custom", "disc_style": "dual_custom", "inc_discs": True,
        "custom_icon_mask_b64": base64.b64encode(imask.tobytes()).decode("ascii"),
        "custom_icon_w": 48, "custom_icon_h": 48,
        "cover_text": "CUSTOM", "custom_font_b64": fb64,
    }, for_export=True)
    assert rcust["ok"] and rcust["open_edges"] == 0 and rcust["qa"]["parts"] >= 4
    print(f"  [PASS] Custom TTF Font + Custom Icon (Scatter & Dual Discs) | parts={rcust['qa']['parts']:2d} | tris={rcust['triangles']:6d} | oe=0")

    rfree = eng.generate({
        "preset": "ci_a5", "binding_type": "discs", "cover_style": "embossed",
        "art_mode": "solid", "cover_text": "ARCHED TITLE", "text_curve": 120.0,
        "text_x_pct": 55.0, "text_y_pct": 28.0, "text_rot": -8.0,
        "free_elements": [
            {"kind": "butterflies", "x_pct": 68, "y_pct": 62, "size_mm": 42, "rot": 15, "color": "#facc15"},
            {"kind": "hearts", "x_pct": 32, "y_pct": 78, "size_mm": 18, "rot": -20, "color": "#ef4444"},
        ],
    }, for_export=True)
    assert rfree["ok"] and rfree["open_edges"] == 0 and rfree["qa"]["parts"] >= 4
    print(f"  [PASS] Free Drag/Resize/Rotate Stickers + 120° Curved Text| parts={rfree['qa']['parts']:2d} | tris={rfree['triangles']:6d} | oe=0")

    rmed = eng.generate({
        "preset": "ci_a5", "binding_type": "discs", "cover_style": "embossed",
        "art_mode": "image", "art_frame": "oval", "art_frame_border": True, "art_frame_hex": "#ffffff",
        "base_hex": "#ec4899", "img_colors": 4, "img_w": 72, "img_h": 96,
        "img_rgb_b64": base64.b64encode(img.tobytes()).decode("ascii"),
        "palette_heights": {"1": 0.4, "2": 1.2, "3": 1.6},
    }, for_export=True)
    assert rmed["ok"] and rmed["open_edges"] == 0 and rmed["qa"]["parts"] >= 5
    print(f"  [PASS] Oval Cameo Medallion + Per-Color 3D Relief Heights | parts={rmed['qa']['parts']:2d} | tris={rmed['triangles']:6d} | oe=0")

    ft = eng.generate({"fit_test_only": True, "binding_type": "discs", "disc_style": "dual_spiral"}, for_export=True)
    assert ft["ok"] and ft["open_edges"] == 0
    print(f"  [PASS] Fit Test Gauge                                     | tris={ft['triangles']:6d} | oe=0")
    rt = eng.generate({
        "preset": "a5", "binding_type": "discs", "binding_edge": "right",
        "cover_style": "smart_relief", "art_frame": "scalloped_heart",
        "cover_copies": 2, "inc_front": True, "inc_back": True, "inc_divider": True,
    }, for_export=True)
    assert rt["ok"] and rt["open_edges"] == 0 and rt["qa"]["holes_open"] == rt["qa"]["holes_total"] and rt["qa"]["holes_total"] >= 8 and len(rt["preview_3d_assembled"]["parts"]) >= 4
    print(f"  [PASS] Right-Bound (RTL) + Scalloped Heart + 2x Batch     | parts={rt['qa']['parts']:2d} | tris={rt['triangles']:6d} | oe=0 | holes={rt['qa']['holes_open']}/{rt['qa']['holes_total']}")
    print("ALL v2.1.0 ENGINE TESTS PASSED (0 OPEN EDGES, 100% PRINTER-PRESERVING)!")

# ---------------------------------------------------------------------------
# Revolutionary v2.0.0 Interactive Studio UI (7 Languages, WebView2 Native)
# ---------------------------------------------------------------------------
def build_ui_html() -> str:
    presets_json = json.dumps(NOTEBOOK_PRESETS, ensure_ascii=False)
    bindings_json = json.dumps(BINDING_SYSTEMS, ensure_ascii=False)
    styles_json = json.dumps(COVER_STYLES, ensure_ascii=False)
    patterns_json = json.dumps(PATTERNS, ensure_ascii=False)
    discs_json = json.dumps(DISC_STYLES, ensure_ascii=False)
    bgtex_json = json.dumps(BG_TEXTURES, ensure_ascii=False)
    scatter_json = json.dumps(SCATTER_TYPES, ensure_ascii=False)
    frames_json = json.dumps(ART_FRAMES, ensure_ascii=False)
    ai_presets_json = json.dumps(AI_PROMPT_PRESETS, ensure_ascii=False)

    return """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>Orca Discbound Notebook Studio v2.3.0</title>
<style>
:root, [data-theme="light"] {
  color-scheme: light;
  --bg: #f6f7fb; --panel: #ffffff; --panel2: #f8fafc; --border: #e2e8f0;
  --text: #0f172a; --muted: #64748b; --accent: #db2777; --accent-h: #be185d;
  --accent-soft: #fce7f3; --teal: #0d9488; --ok: #059669; --ok-bg: #ecfdf5;
  --warn: #d97706; --vp3d: #eef2f7; --chip-bg: #f1f5f9;
}
[data-theme="dark"] {
  color-scheme: dark;
  --bg: #0b1120; --panel: #111827; --panel2: #182235; --border: #273549;
  --text: #f1f5f9; --muted: #94a3b8; --accent: #f472b6; --accent-h: #ec4899;
  --accent-soft: rgba(244,114,182,.16); --teal: #14b8a6; --ok: #34d399; --ok-bg: rgba(16,185,129,.14);
  --warn: #fbbf24; --vp3d: #0f172a; --chip-bg: #1e293b;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; height: 100%; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif; background: var(--bg) !important; color: var(--text) !important; font-size: 12.5px; overflow: hidden; }
.app { display: flex; flex-direction: column; height: 100vh; }
.topbar {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding: 7px 12px; background: var(--panel); border-bottom: 1px solid var(--border); flex-shrink: 0;
}
.brand { display: flex; align-items: center; gap: 7px; font-weight: 700; font-size: 13.5px; white-space: nowrap; color: var(--text) !important; }
.brand span { color: var(--text); }
.badge { font-size: 10.5px; padding: 2px 8px; border-radius: 999px; background: var(--accent-soft); color: var(--accent); font-weight: 700; }
.top-actions { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
.btn {
  border: 1px solid var(--border); background: var(--panel2); color: var(--text);
  padding: 5px 10px; border-radius: 8px; font-weight: 600; font-size: 11.5px; cursor: pointer;
  display: inline-flex; align-items: center; gap: 4px; transition: all .12s ease; white-space: nowrap;
}
.btn:hover { border-color: var(--accent); }
.btn.primary { background: var(--accent); border-color: var(--accent); color: #ffffff; }
.btn.primary:hover { background: var(--accent-h); }
.btn.teal { background: var(--teal); border-color: var(--teal); color: #ffffff; }
.btn.sm { padding: 4px 7px; font-size: 11px; }
.main { display: flex; flex: 1; min-height: 0; overflow: hidden; }
.sidebar {
  width: 372px; min-width: 320px; max-width: 410px; background: var(--panel);
  border-right: 1px solid var(--border); overflow-y: auto; padding: 10px; display: flex; flex-direction: column; gap: 9px;
}
.card { background: var(--panel2); border: 1px solid var(--border); border-radius: 11px; padding: 9px 11px; }
.card-title { font-weight: 700; font-size: 12px; margin-bottom: 7px; display: flex; align-items: center; justify-content: space-between; color: var(--text); }
.lbl { display: block; font-size: 10.5px; font-weight: 600; color: var(--muted); margin: 6px 0 3px; }
.row { display: flex; gap: 7px; align-items: center; }
.row > * { flex: 1; min-width: 0; }
input[type="text"], input[type="password"], input[type="number"], select, textarea {
  width: 100%; padding: 5px 7px; border-radius: 7px; border: 1px solid var(--border) !important;
  background-color: var(--panel) !important; color: var(--text) !important; font-size: 11.5px; font-family: inherit;
}
select option { background-color: var(--panel) !important; color: var(--text) !important; }
.pal-item, .pal-item span { color: var(--text); }
textarea { resize: vertical; min-height: 42px; }
input[type="range"] { width: 100%; accent-color: var(--accent); cursor: pointer; }
input[type="color"] { width: 100%; height: 26px; border: 1px solid var(--border); border-radius: 6px; background: var(--panel); cursor: pointer; padding: 2px; }
.seg { display: grid; grid-template-columns: repeat(4, 1fr); gap: 3px; background: var(--panel); padding: 3px; border-radius: 9px; border: 1px solid var(--border); margin-bottom: 7px; }
.seg button { border: none; background: transparent; color: var(--muted); padding: 5px 4px; border-radius: 7px; font-weight: 700; font-size: 11px; cursor: pointer; }
.seg button.active { background: var(--accent); color: #fff; }
.chips { display: flex; flex-wrap: wrap; gap: 4px; }
.chip {
  padding: 4px 8px; border-radius: 999px; border: 1px solid var(--border); background: var(--chip-bg);
  color: var(--text); font-size: 10.5px; font-weight: 600; cursor: pointer;
}
.chip:hover, .chip.active { background: var(--accent-soft); border-color: var(--accent); color: var(--accent); }
.chk-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; margin-top: 4px; }
.chk { display: flex; align-items: center; gap: 5px; font-size: 11.5px; cursor: pointer; user-select: none; color: var(--text) !important; }
.chk span, .swap-box, .swap-row, .ai-pill-badge, details summary { color: var(--text) !important; }
.chk input { accent-color: var(--accent); }
.dropzone {
  border: 1.8px dashed var(--accent); border-radius: 10px; padding: 11px 8px; text-align: center;
  cursor: pointer; background: var(--accent-soft); font-size: 11.5px; font-weight: 600; color: var(--accent);
}
.dropzone:hover { filter: brightness(0.97); }
.pal-list { display: flex; flex-direction: column; gap: 4px; max-height: 155px; overflow-y: auto; margin-top: 5px; }
.pal-item {
  display: flex; align-items: center; gap: 6px; padding: 4px 6px; border-radius: 7px;
  background: var(--panel); border: 1px solid var(--border); font-size: 11px;
}
.pal-item input[type="color"] { width: 26px; height: 22px; flex: none; padding: 1px; }
.pal-pct { color: var(--muted); font-size: 10.5px; min-width: 34px; text-align: right; }
.pal-tag { font-size: 9.5px; padding: 1px 5px; border-radius: 999px; background: var(--accent-soft); color: var(--accent); font-weight: 700; cursor: pointer; border: none; }
.swap-box { margin-top: 6px; padding: 6px 8px; border-radius: 8px; background: var(--panel); border: 1px solid var(--border); font-size: 10.5px; }
.swap-row { display: flex; align-items: center; gap: 6px; padding: 2px 0; }
.swap-dot { width: 11px; height: 11px; border-radius: 50%; border: 1px solid rgba(0,0,0,.25); flex: none; }
.stage { flex: 1; display: flex; flex-direction: column; min-width: 0; background: var(--bg); }
.qa-bar {
  margin: 8px 10px 0; padding: 7px 12px; border-radius: 10px; background: var(--ok-bg);
  border: 1px solid rgba(5,150,105,.25); color: var(--ok); font-weight: 700; font-size: 11.5px;
  display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap;
}
.viewports { flex: 1; display: grid; grid-template-columns: 1fr 1.05fr; gap: 10px; padding: 9px 10px; min-height: 0; }
@media (max-width: 920px) { .viewports { grid-template-columns: 1fr; } }
.vp {
  background-color: var(--vp3d);
  background-image: radial-gradient(rgba(100,116,139,.18) 1px, transparent 1px);
  background-size: 18px 18px;
  border: 1px solid var(--border); border-radius: 14px;
  position: relative; overflow: hidden; display: flex; align-items: center; justify-content: center;
  min-width: 0; min-height: 0;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.35);
}
[data-theme="dark"] .vp {
  background-image: radial-gradient(rgba(148,163,184,.14) 1px, transparent 1px);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.05);
}
.vp-bar {
  position: absolute; top: 10px; left: 10px; right: 10px; z-index: 6;
  display: flex; align-items: center; justify-content: space-between; gap: 6px; pointer-events: none;
}
.vp-tag {
  font-size: 10.5px; font-weight: 700; background: rgba(15,23,42,.78); color: #f8fafc;
  backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px);
  padding: 4px 10px; border-radius: 999px; pointer-events: auto;
  box-shadow: 0 2px 8px rgba(15,23,42,.16);
}
.vp-btns { display: flex; gap: 5px; pointer-events: auto; }
.vp-btn {
  border: 1px solid rgba(148,163,184,.32); background: rgba(15,23,42,.74); color: #f8fafc;
  backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px);
  padding: 4px 9px; border-radius: 999px; font-size: 10.5px; font-weight: 600; cursor: pointer;
  transition: background .15s, border-color .15s;
}
.vp-btn:hover { background: rgba(30,41,59,.92); }
.vp-btn.active { background: var(--accent); border-color: var(--accent); box-shadow: 0 2px 10px rgba(219,39,119,.35); }
#img2d { max-width: 94%; max-height: 91%; object-fit: contain; background: transparent; border-radius: 0; box-shadow: none; user-select: none; -webkit-user-drag: none; }
#cropCv { max-width: 92%; max-height: 88%; border-radius: 8px; cursor: grab; box-shadow: 0 8px 24px rgba(15,23,42,.18); display: none; }
#cropCv:active { cursor: grabbing; }
.cov-wrap { position: relative; display: flex; align-items: center; justify-content: center; width: 100%; height: 100%; }
#editOverlay { position: absolute; z-index: 4; touch-action: none; }
.sel-hud {
  position: absolute; bottom: 8px; left: 8px; right: 8px; z-index: 7;
  background: rgba(15,23,42,.88); color: #f8fafc; border-radius: 10px; padding: 5px 9px;
  display: none; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 11px;
}
.sel-hud input[type="color"] { width: 24px; height: 22px; border: 1px solid #475569; padding: 1px; }
.sel-hud input[type="range"] { width: 72px; }
#cv3d { width: 100%; height: 100%; display: block; cursor: grab; }
#cv3d:active { cursor: grabbing; }
.statusbar {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 6px;
  padding: 6px 12px; background: var(--panel); border-top: 1px solid var(--border); font-size: 11px; color: var(--muted);
}
.pills { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
.pill { padding: 2px 8px; border-radius: 999px; background: var(--chip-bg); font-weight: 600; color: var(--text); }
.pill.ok { background: var(--ok-bg); color: var(--ok); }
.pill.warn { background: rgba(217,119,6,.16); color: var(--warn); }
.palette-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; margin-top: 4px; }
.toast {
  position: fixed; bottom: 48px; right: 16px; z-index: 99; padding: 9px 14px; border-radius: 10px;
  background: #0f172a; color: #f8fafc; font-weight: 600; font-size: 12px; border: 1px solid var(--teal);
  box-shadow: 0 10px 26px rgba(0,0,0,.35); opacity: 0; pointer-events: none; transform: translateY(10px); transition: all .2s ease;
}
.toast.show { opacity: 1; transform: translateY(0); }
.ai-studio { border: 1px solid var(--border); border-radius: 9px; padding: 7px 8px; margin-bottom: 7px; background: var(--panel2); }
.ai-studio > summary { cursor: pointer; font-weight: 700; font-size: 11.5px; color: var(--accent); list-style: none; display: flex; align-items: center; justify-content: space-between; }
.ai-studio > summary::-webkit-details-marker { display: none; }
.ai-studio > summary::after { content: "▾"; font-size: 11px; opacity: .75; }
.ai-studio[open] > summary::after { content: "▴"; }
.ai-studio .ai-body { margin-top: 7px; display: flex; flex-direction: column; gap: 5px; }
.ai-subdetails { border: 1px dashed var(--border); border-radius: 7px; padding: 5px 7px; background: var(--panel); }
.ai-subdetails > summary { cursor: pointer; font-size: 10.5px; font-weight: 600; color: var(--muted); }
.qa-bar.warn { background: rgba(217,119,6,.12); border-color: var(--warn); color: var(--warn); }
.ai-pill-bar { display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 5px 8px; border-radius: 8px; background: var(--panel); border: 1px solid var(--border); margin-bottom: 6px; font-size: 10.5px; }
.ai-pill-badge { font-weight: 700; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.modal-bg { position: fixed; inset: 0; z-index: 200; background: rgba(15,23,42,.58); backdrop-filter: blur(3px); display: none; align-items: center; justify-content: center; padding: 16px; }
.modal-bg.open { display: flex; }
.modal-card { width: 100%; max-width: 440px; max-height: 88vh; overflow-y: auto; background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 14px 16px; box-shadow: 0 20px 50px rgba(0,0,0,.35); }
.modal-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; padding-bottom: 8px; border-bottom: 1px solid var(--border); }
.modal-title { font-size: 14px; font-weight: 800; color: var(--text); }
.modal-sec { background: var(--panel2); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; margin-bottom: 10px; }
.modal-sec-title { font-size: 11.5px; font-weight: 700; color: var(--accent); margin-bottom: 6px; }
</style>
</head>
<body>
<div class="app">
  <div class="topbar">
    <div class="brand">
      <span>📓 Orca Discbound Notebook Studio</span>
      <span class="badge">v2.3.0</span>
    </div>
    <div class="top-actions">
      <button class="btn sm" id="btnUndo" title="Undo">↩</button>
      <button class="btn sm" id="btnRedo" title="Redo">↪</button>
      <select class="btn sm" id="selLang" title="Language" style="width:auto;padding:3px 7px;cursor:pointer">
        <option value="en">EN</option><option value="pt">PT</option><option value="es">ES</option>
        <option value="de">DE</option><option value="fr">FR</option><option value="zh">中文</option><option value="ja">日本語</option>
      </select>
      <button class="btn sm" id="btnTheme" title="Theme">🌗</button>
      <button class="btn teal sm" id="btnFitTest" data-i18n="btn_fit">🧪 Fit Test</button>
      <button class="btn sm" id="btnExportSVG" data-i18n="btn_svg">⬇ .SVG</button>
      <button class="btn sm" id="btnExportSTL" data-i18n="btn_stl">⬇ .STL</button>
      <button class="btn primary sm" id="btnExport3MF" data-i18n="btn_3mf">✨ Export .3MF</button>
    </div>
  </div>

  <div class="main">
    <div class="sidebar">
      <!-- 1. ART SOURCE (IMAGE / PATTERNS / SOLID) -->
      <div class="card">
        <div class="card-title" data-i18n="sec_art">🎨 Cover Art &amp; Image Studio</div>
        <div class="seg" id="artSeg">
          <button data-mode="image" data-i18n="tab_img">📷 Image</button>
          <button data-mode="ai" data-i18n="tab_ai">✨ AI</button>
          <button data-mode="pattern" class="active" data-i18n="tab_pat">🎨 Patterns</button>
          <button data-mode="solid" data-i18n="tab_sol">🩷 Solid</button>
        </div>

        <div id="paneImage" style="display:none">
          <div class="dropzone" id="dropImg" data-i18n="drop_img">📤 Drop PNG / JPG here or click to upload</div>
          <input type="file" id="fileImg" accept="image/png,image/jpeg,image/webp" style="display:none"/>
        </div>

        <div id="paneAI" style="display:none">
          <div class="ai-pill-bar">
            <span class="ai-pill-badge" id="aiActiveBadge">🔑 Cloudflare AI · flux-1-schnell</span>
            <button class="btn sm" id="btnRefreshAiCfg" style="flex:none;padding:3px 7px" title="Reload AI settings from OrcaSlicer Plugin Configuration">🔄</button>
          </div>
          <div id="aiConfigHint" style="display:none;font-size:10px;line-height:1.35;padding:6px 8px;border-radius:7px;background:var(--accent-soft);color:var(--accent);margin-bottom:6px">
            🔑 Configure your AI Provider &amp; API Key in <b>OrcaSlicer → Plugins → Orca Discbound Notebook Studio → Configuration</b> (or switch to Pollinations Free / Local Ollama).
          </div>
          <div class="row">
            <div style="flex:1.25">
              <label class="lbl" data-i18n="ai_style">3D-Print Prompt Preset</label>
              <select id="selAiPreset"></select>
            </div>
            <div style="flex:0.95">
              <label class="lbl" data-i18n="ai_palette">AI Palette</label>
              <select id="selAiPalette">
                <option value="ams4" selected>🎨 4-Color AMS Flat</option>
                <option value="bw2">⚫ 2-Color B&amp;W</option>
              </select>
            </div>
          </div>
          <div>
            <label class="lbl" data-i18n="ai_subject">Subject / Quote / Name</label>
            <input type="text" id="inpAiSubject" placeholder="e.g. lavender and wildflowers"/>
          </div>
          <details class="ai-subdetails" id="aiPromptDetails" style="margin-top:6px">
            <summary data-i18n="ai_edit_prompt">📝 Edit Full Prompt (Pre-configured for 3D Print)</summary>
            <textarea id="inpAiPrompt" rows="4" style="margin-top:5px;font-size:10.5px"></textarea>
            <div style="margin-top:4px;display:flex;justify-content:flex-end">
              <button class="btn sm" id="btnAiResetPrompt" data-i18n="ai_reset">↺ Reset Template</button>
            </div>
          </details>
          <div class="row" style="margin-top:7px">
            <button class="btn primary sm" id="btnAiGen" style="flex:1.5" data-i18n="ai_gen">✨ Generate Cover</button>
            <button class="btn sm" id="btnAiCopyPrompt" style="flex:1" title="Copy ready-to-use prompt (no API key needed)" data-i18n="ai_copy">📋 Copy Prompt</button>
          </div>
          <div id="aiStatus" style="font-size:10.5px;color:var(--muted);display:none;line-height:1.35;margin-top:5px"></div>
        </div>

        <div id="imgControls" style="display:none;margin-top:7px">
          <div class="row">
            <div><label class="lbl"><span data-i18n="lbl_zoom">Zoom</span>: <span id="valZoom">100%</span></label><input type="range" id="rngZoom" min="35" max="240" step="5" value="100"/></div>
            <div><label class="lbl" data-i18n="lbl_fill">Margin Fill</label><input type="color" id="colImgFill" value="#ffffff"/></div>
          </div>
          <div class="row" style="margin-top:5px">
            <button class="btn sm" id="btnAutoTrim" data-i18n="btn_trim">✂ Trim</button>
            <button class="btn sm" id="btnResetCrop" data-i18n="btn_center">⌖ Center</button>
            <button class="btn sm" id="btnSaveImg" title="Download cover art as PNG" data-i18n="btn_save_img">💾 PNG</button>
            <button class="btn sm" id="btnRemoveImg" style="color:#dc2626;border-color:#fca5a5" data-i18n="btn_del">🗑️ Remove</button>
          </div>
          <label class="lbl"><span data-i18n="lbl_colors">Filament Colors</span>: <span id="valImgC">5</span> (2–16)</label>
          <input type="range" id="rngImgC" min="2" max="16" step="1" value="5"/>
          <div class="lbl" data-i18n="lbl_pal_edit">Detected Palette (click color to remap or hide):</div>
          <div class="pal-list" id="palList"></div>
        </div>

        <div id="panePattern">
          <div class="chips" id="recipeChips" style="margin-bottom:6px">
            <button class="chip" data-recipe="floral_cream">🌸 Floral</button>
            <button class="chip" data-recipe="snoopy_relief">✏️ Outline Relief</button>
            <button class="chip" data-recipe="candy_stripes">🎀 Stripes</button>
            <button class="chip" data-recipe="celestial">🌙 Celestial</button>
            <button class="chip" data-recipe="bauhaus">🎨 Bauhaus</button>
            <button class="chip" data-recipe="polka">🟣 Polka</button>
            <button class="chip" data-recipe="cutout_2027">✂️ 2027 Cutout</button>
            <button class="chip" data-recipe="tri_cutout">🔺 Gold Geo Cutout</button>
            <button class="chip" data-recipe="floral_bold">🌿 Bold Floral</button>
            <button class="chip" data-recipe="math_chalk">📐 Math Study</button>
          </div>
          <label class="lbl" data-i18n="lbl_pattern">Pattern</label>
          <select id="selPattern"></select>
          <div class="palette-row">
            <div><label class="lbl">Base</label><input type="color" id="colBase" value="#1e1b4b"/></div>
            <div><label class="lbl">Color 1</label><input type="color" id="col1" value="#a78bfa"/></div>
            <div><label class="lbl">Color 2</label><input type="color" id="col2" value="#fbbf24"/></div>
            <div><label class="lbl">Color 3</label><input type="color" id="col3" value="#f8fafc"/></div>
            <div><label class="lbl">Text</label><input type="color" id="colText" value="#fef08a"/></div>
            
          </div>
        </div>

        <div id="paneSolid" style="display:none">
          <div class="row">
            <div><label class="lbl" data-i18n="lbl_solid_col">Cover Color</label><input type="color" id="colSolidBase" value="#ec4899"/></div>
            <div><label class="lbl" data-i18n="lbl_text_col">Text Color</label><input type="color" id="colSolidText" value="#ffffff"/></div>
          </div>
        </div>
        <div class="row" style="margin-top:7px">
          <div style="flex:2"><label class="lbl" data-i18n="lbl_frame">Artwork Frame / Medallion</label><select id="selArtFrame"></select></div>
          <div style="flex:1" id="frameColWrap" style="display:none"><label class="lbl" data-i18n="lbl_fcol">Frame</label><input type="color" id="colArtFrame" value="#ffffff"/></div>
        </div>
        <div class="row" id="frameOptsRow" style="margin-top:4px;display:none">
          <label class="chk" style="flex:1.4"><input type="checkbox" id="chkFrameBorder" checked/><span data-i18n="chk_fborder">Raised Border</span></label>
          <div style="flex:1;display:flex;align-items:center;gap:4px"><span style="font-size:10px;color:var(--muted)" data-i18n="lbl_covbg">Cover</span><input type="color" id="colFrameCoverBg" value="#111827"/></div>
        </div>
        <div class="row" style="margin-top:7px">
          <div style="flex:2"><label class="lbl" data-i18n="lbl_bgtex">Background Texture</label><select id="selBgTex"></select></div>
          <div style="flex:1"><label class="lbl" data-i18n="lbl_texcol">Tex Color</label><input type="color" id="colBgTex" value="#ffffff"/></div>
        </div>
        <div class="row" style="margin-top:5px">
          <div style="flex:2"><label class="lbl" data-i18n="lbl_scatter">Scatter Elements</label><select id="selScatter"></select></div>
          <div style="flex:1"><label class="lbl" data-i18n="lbl_sccol">Color</label><input type="color" id="colScatter" value="#ffffff"/></div>
        </div>
        <div class="row" id="scatterOptsRow" style="margin-top:5px;display:none">
          <div><select id="selScDens"><option value="low">Low</option><option value="medium" selected>Medium</option><option value="high">High</option></select></div>
          <div><button class="btn sm" id="btnScShuffle" style="width:100%;justify-content:center" data-i18n="btn_shuffle">🎲 Shuffle</button></div>
        </div>
        <div class="lbl" style="margin-top:9px;padding-top:7px;border-top:1px dashed var(--border)" data-i18n="lbl_free_sec">✨ Free Stickers &amp; Custom Icons (Drag / Resize)</div>
        <div class="row" style="margin-top:4px">
          <button class="btn sm" id="btnUpIcon" style="flex:1;justify-content:center" data-i18n="btn_up_icon">📎 Upload Custom Icons (PNG/SVG)</button>
          <input type="file" id="fileIcon" multiple accept="image/png,image/jpeg,image/webp,image/svg+xml" style="display:none"/>
        </div>
        <div id="customIconsList" style="display:none;flex-direction:column;gap:4px;margin-top:5px"></div>
        <div class="row" style="margin-top:6px;align-items:center">
          <select id="selAddElKind" style="flex:1;min-width:0"></select>
          <input type="number" id="inpAddQty" min="1" max="12" value="1" title="Quantity" style="width:42px;flex:none;text-align:center;padding:4px 2px"/>
          <button class="btn primary sm" id="btnAddFreeEl" style="flex:none;white-space:nowrap;padding:5px 10px" data-i18n="btn_add_el">➕ Add</button>
        </div>
      </div>

      <!-- 2. SIZE & 5 BINDING SYSTEMS -->
      <div class="card">
        <div class="card-title" data-i18n="sec_size">📐 Size &amp; Binding System</div>
        <select id="selPreset"></select>
        <div class="row" style="margin-top:5px">
          <div><label class="lbl" data-i18n="lbl_w">Width (mm)</label><input type="number" id="inpW" min="70" max="320" step="1"/></div>
          <div><label class="lbl" data-i18n="lbl_h">Height (mm)</label><input type="number" id="inpH" min="95" max="360" step="1"/></div>
          <div><label class="lbl" data-i18n="lbl_th">Thick (mm)</label><input type="number" id="inpTh" min="1.0" max="4.0" step="0.2"/></div>
        </div>
        <div class="row" style="margin-top:4px">
          <div style="flex:1.2"><label class="lbl" data-i18n="lbl_binding">Binding System</label><select id="selBinding"></select></div>
          <div style="flex:1"><label class="lbl" data-i18n="lbl_bedge">Binding Edge</label>
            <select id="selBindingEdge">
              <option value="left">Left Spine (Notebook)</option>
              <option value="right">Right Spine (RTL / Left-Handed)</option>
              <option value="top">Top Edge (Notepad)</option>
            </select>
          </div>
        </div>
        <div class="row" id="discParamsRow" style="margin-top:4px">
          <div><label class="lbl" data-i18n="lbl_discs">Discs</label><input type="number" id="inpDiscs" min="2" max="16" step="1"/></div>
          <div><label class="lbl" data-i18n="lbl_pitch">Pitch (mm)</label>
            <select id="selPitch"><option value="25.4">25.4 mm (1" Universal)</option><option value="24.0">24.0 mm (Compact)</option></select>
          </div>
        </div>
        <div class="row" id="customPitchRow" style="margin-top:4px;display:none">
          <div><label class="lbl" data-i18n="lbl_cpitch">Custom Hole Pitch (mm)</label><input type="number" id="inpCustomPitch" min="5.0" max="32.0" step="0.5" value="12.7"/></div>
        </div>
        <div class="row" style="margin-top:5px">
          <div style="flex:1.2"><label class="lbl" data-i18n="lbl_elastic">Elastic Closure Slots</label>
            <select id="selElasticSlots">
              <option value="none">None</option>
              <option value="back">Back Cover (Classic)</option>
              <option value="both">Front &amp; Back Covers</option>
            </select>
          </div>
          <div style="flex:1;display:none" id="elasticWidthWrap">
            <label class="lbl"><span data-i18n="lbl_elw">Band</span>: <span id="valElasticW">9 mm</span></label>
            <input type="range" id="rngElasticW" min="5" max="16" step="1" value="9"/>
          </div>
        </div>
        <label class="lbl"><span data-i18n="lbl_tol">Hole / Slot Tolerance</span>: <span id="valTol">+0.00 mm</span></label>
        <input type="range" id="rngTol" min="-0.40" max="0.40" step="0.05" value="0"/>
      </div>

      <!-- 3. 3D PRINT TECHNIQUE (5 MODES!) -->
      <div class="card">
        <div class="card-title" data-i18n="sec_tech">🖨️ 3D Print Technique</div>
        <select id="selCoverStyle"></select>
        <div id="reliefWrap" style="margin-top:5px">
          <label class="lbl"><span data-i18n="lbl_relief">Relief / Step Height</span>: <span id="valRelief">0.60 mm</span></label>
          <input type="range" id="rngRelief" min="0.2" max="1.6" step="0.2" value="0.6"/>
          <label class="chk" style="margin-top:5px"><input type="checkbox" id="chkSpineSafe" checked/><span data-i18n="chk_spinesafe">Spine Snap-Fit Safe Zone (easy disc snap)</span></label>
        </div>
        <div id="cutoutWrap" style="display:none;margin-top:6px;padding:7px;border:1px solid var(--border);border-radius:8px;background:var(--bg2);">
          <label class="chk"><input type="checkbox" id="chkCutBridge" checked/><span data-i18n="chk_cut_bridge">Smart Auto-Bridges (keeps 0/A/O islands attached)</span></label>
          <div style="margin-top:5px">
            <label class="lbl"><span data-i18n="lbl_bridge_w">Bridge Width</span>: <span id="valBridgeW">1.8 mm</span></label>
            <input type="range" id="rngBridgeW" min="1.2" max="4.0" step="0.2" value="1.8"/>
          </div>
          <div class="row" style="margin-top:5px;gap:6px">
            <div style="flex:1">
              <label class="lbl" data-i18n="lbl_cut_target">Cutout Mode (Hole)</label>
              <select id="selCutTarget">
                <option value="all" data-i18n="opt_cut_all">All (Art + Text)</option>
                <option value="text_only" data-i18n="opt_cut_text">Text Only (Solid Art)</option>
                <option value="art_only" data-i18n="opt_cut_art">Pattern/Art Only (Solid Text)</option>
              </select>
            </div>
            <div style="flex:1">
              <label class="lbl" data-i18n="lbl_grad_dir">Gradient Direction</label>
              <select id="selGradDir">
                <option value="ltr" data-i18n="opt_gd_ltr">Left → Right</option>
                <option value="ttb" data-i18n="opt_gd_ttb">Top → Bottom</option>
                <option value="diag" data-i18n="opt_gd_diag">Diagonal</option>
                <option value="radial" data-i18n="opt_gd_rad">Radial Center</option>
              </select>
            </div>
          </div>
          <div class="row" style="margin-top:5px;gap:6px;align-items:flex-end">
            <div style="flex:1">
              <label class="lbl" data-i18n="lbl_backing">Backing Sheet Preview (Visual Only)</label>
              <select id="selBacking">
                <option value="gold" data-i18n="opt_bk_gold">Metallic Gold Foil</option>
                <option value="rosegold" data-i18n="opt_bk_rose">Metallic Rose Gold</option>
                <option value="plaid_pink" data-i18n="opt_bk_plaid">Pink Heart Plaid</option>
                <option value="holo" data-i18n="opt_bk_holo">Holographic Iridescent</option>
                <option value="kraft" data-i18n="opt_bk_kraft">Kraft Paper</option>
                <option value="ivory" data-i18n="opt_bk_ivory">Ivory Paper</option>
                <option value="custom" data-i18n="opt_bk_custom">Custom Color</option>
                <option value="none" data-i18n="opt_bk_none">Transparent (None)</option>
              </select>
            </div>
            <div id="backingHexWrap" style="display:none;width:44px">
              <input type="color" id="colBacking" value="#eab308" style="width:100%;height:28px;padding:1px;border-radius:5px"/>
            </div>
          </div>
          <div id="cutoutQaHint" style="margin-top:5px;font-size:10.5px;color:var(--muted);"></div>
        </div>
        <div style="margin-top:5px">
          <label class="lbl"><span data-i18n="lbl_thicken">Thicken Thin Lines (&lt;0.4mm fix)</span>: <span id="valThicken">+0.00 mm</span></label>
          <input type="range" id="rngThicken" min="0" max="0.50" step="0.05" value="0"/>
        </div>
        <div class="swap-box" id="swapBox" style="display:none"></div>
      </div>

      <!-- 4. TEXT & CURVED ARCH -->
      <div class="card">
        <div class="card-title" data-i18n="sec_text">✍️ Title &amp; Curved Text</div>
        <textarea id="inpText" placeholder="PLANNER&#10;2027"></textarea>
        <div class="row" style="margin-top:4px">
          <div><label class="lbl" data-i18n="lbl_font">Font</label>
            <input type="text" id="inpFontSearch" placeholder="🔍 Search fonts..." style="margin-bottom:4px;font-size:11px;padding:4px 7px"/>
            <select id="selFont">
              <option value="playful">Playful Rounded</option>
              <option value="serif">Classic Serif</option>
              <option value="clean">Modern Clean</option>
            </select>
          </div>
          <div><label class="lbl" data-i18n="lbl_orient">Orientation</label>
            <select id="selTextOrient">
              <option value="horizontal">Horizontal / Curved</option>
              <option value="vertical">Vertical 90° (Spine)</option>
            </select>
          </div>
        </div>
        <div style="margin-top:4px"><label class="chk"><input type="checkbox" id="chkHalo" checked/><span data-i18n="lbl_halo">Auto-Halo</span></label></div>
        <div class="row" style="margin-top:6px">
          <button class="btn sm" id="btnUpFont" style="flex:2;justify-content:center" data-i18n="btn_up_font">🔤 Upload Custom Font (.TTF/.OTF)</button>
          <button class="btn sm" id="btnDelFont" style="flex:none;display:none;color:#dc2626;border-color:#fca5a5" title="Remove Font">🗑️</button>
          <input type="file" id="fileFont" accept=".ttf,.otf" style="display:none"/>
        </div>
        <div id="fontStatus" style="font-size:10px;color:var(--muted);margin-top:2px;display:none"></div>
        <div class="row" style="margin-top:4px">
          <div><label class="lbl"><span data-i18n="lbl_curve">Curve</span>: <span id="valCurve">0°</span></label><input type="range" id="rngCurve" min="-180" max="180" step="5" value="0"/></div>
          <div><label class="lbl"><span data-i18n="lbl_rot">Rot</span>: <span id="valTRot">0°</span></label><input type="range" id="rngTRot" min="-180" max="180" step="5" value="0"/></div>
          <div><label class="lbl"><span data-i18n="lbl_tsc">Scale</span>: <span id="valTSc">100%</span></label><input type="range" id="rngTSc" min="30" max="175" step="5" value="100"/></div>
        </div>
        <div class="row" style="margin-top:4px">
          <div><label class="lbl"><span data-i18n="lbl_tx">Pos X</span>: <span id="valTX">52%</span></label><input type="range" id="rngTX" min="10" max="90" step="2" value="52"/></div>
          <div><label class="lbl"><span data-i18n="lbl_ty">Pos Y</span>: <span id="valTY">50%</span></label><input type="range" id="rngTY" min="10" max="90" step="2" value="50"/></div>
        </div>
      </div>

      <!-- 5. CUSTOM DUAL-SIDED DISCS & KIT -->
      <div class="card">
        <div class="card-title" data-i18n="sec_kit">🧩 Custom Discs &amp; Kit Parts</div>
        <div class="row">
          <div><label class="lbl" data-i18n="lbl_ddia">Disc Diameter</label>
            <select id="selDiscDia">
              <option value="18">18 mm (~50 sh)</option><option value="24">24 mm (~80 sh)</option>
              <option value="28" selected>28 mm (~120 sh)</option><option value="32">32 mm (~150 sh)</option>
              <option value="35">35 mm (~180 sh)</option><option value="45">45 mm (~250 sh)</option>
            </select>
          </div>
          <div><label class="lbl" data-i18n="lbl_dstyle">Disc Style</label><select id="selDiscStyle"></select></div>
        </div>
        <div class="row" style="margin-top:5px">
          <div>
            <label class="lbl" data-i18n="lbl_dcol">Disc Color</label>
            <div style="display:flex;gap:4px;align-items:center">
              <input type="color" id="colDisc" value="#7c3aed" style="width:36px;flex:none;padding:2px"/>
              <input type="text" id="hexDisc" value="#7C3AED" maxlength="7" placeholder="#7C3AED" style="font-family:monospace;font-size:11px;text-transform:uppercase;min-width:0"/>
            </div>
          </div>
          <div id="discAccentRow" style="display:none">
            <label class="lbl" data-i18n="lbl_dacc">Dual-Sided Inlay Color</label>
            <div style="display:flex;gap:4px;align-items:center">
              <input type="color" id="colDiscAccent" value="#fbbf24" style="width:36px;flex:none;padding:2px"/>
              <input type="text" id="hexDiscAccent" value="#FBBF24" maxlength="7" placeholder="#FBBF24" style="font-family:monospace;font-size:11px;text-transform:uppercase;min-width:0"/>
            </div>
          </div>
        </div>
        <div id="discCustomRow" style="margin-top:6px;display:none">
          <label class="lbl" data-i18n="lbl_dicon">Disc Custom Icon</label>
          <div class="row" style="align-items:center">
            <select id="selDiscIcon" style="flex:1;min-width:0"></select>
            <button class="btn sm" id="btnUpDiscIcon" style="flex:none;padding:4px 8px" title="Upload Icon (PNG/SVG)">📎</button>
          </div>
        </div>
        <div style="margin-top:5px"><label class="chk"><input type="checkbox" id="chkRainbowDiscs"/><span data-i18n="chk_rainbow">🌈 Pastel Rainbow Discs (Multi-Color)</span></label></div>
        <div style="margin-top:5px"><label class="chk"><input type="checkbox" id="chkDiscTwoPiece"/><span data-i18n="chk_2pdisc">🔩 2-Piece Support-Free Discs (No Supports / 2-Color)</span></label></div>
        <div id="discSnapTolWrap" style="margin-top:4px;display:none">
          <label class="lbl"><span data-i18n="lbl_snaptol">Snap-Fit Clearance</span>: <span id="valDiscSnapTol">0.15 mm</span></label>
          <input type="range" id="rngDiscSnapTol" min="0.05" max="0.35" step="0.05" value="0.15"/>
        </div>
        <div class="row" style="margin-top:6px;align-items:center">
          <label class="lbl" style="margin:0;flex:1" data-i18n="lbl_copies">Batch Cover Copies</label>
          <select id="selCopies" style="width:92px;flex:none">
            <option value="1" selected>1× Single</option>
            <option value="2">2× Batch</option>
            <option value="4">4× Batch</option>
          </select>
        </div>
        <div class="chk-grid" style="margin-top:6px">
          <label class="chk"><input type="checkbox" id="chkFront" checked/><span data-i18n="chk_front">Front Cover</span></label>
          <label class="chk"><input type="checkbox" id="chkBack"/><span data-i18n="chk_back">Back Cover</span></label>
          <label class="chk"><input type="checkbox" id="chkDiscs" checked/><span data-i18n="chk_discs">3D Discs</span></label>
          <label class="chk"><input type="checkbox" id="chkDivider"/><span data-i18n="chk_div">Tabbed Divider</span></label>
          <label class="chk"><input type="checkbox" id="chkBookmark"/><span data-i18n="chk_bm">Ruler Bookmark</span></label>
          <label class="chk"><input type="checkbox" id="chkPenLoop"/><span data-i18n="chk_pen">Snap-On Pen Loop</span></label>
        </div>
      </div>


    </div>

    <!-- RIGHT WORKSPACE STAGE -->
    <div class="stage">
      <div class="qa-bar" id="qaBar">
        <span id="qaText">✓ Passed all checks: watertight · 0 overlaps · 0 open edges</span>
        <span id="qaTime" style="opacity:.8;font-weight:600"></span>
      </div>
      <div class="viewports">
        <div class="vp">
          <div class="vp-bar">
            <span class="vp-tag" data-i18n="vp_2d">2D Cover Preview</span>
            <div class="vp-btns">
              <button class="vp-btn active" id="btn2dResult" data-i18n="v_cover">On Cover</button>
              <button class="vp-btn active" id="btn2dHandles" data-i18n="v_edit">✋ Drag / Resize</button>
              <button class="vp-btn" id="btn2dCrop" data-i18n="v_crop" style="display:none">Adjust Image</button>
            </div>
          </div>
          <div class="cov-wrap" id="covWrap">
            <img id="img2d" alt="2D Notebook Cover Preview" style="display:none"/>
            <canvas id="editOverlay"></canvas>
            <canvas id="cropCv" width="320" height="420"></canvas>
          </div>
          <div class="sel-hud" id="selHud">
            <span id="selTitle" style="font-weight:700">Selected</span>
            <input type="color" id="hudCol" title="Color"/>
            <span>Sz</span><input type="range" id="hudSize" min="8" max="95" step="1"/>
            <span>Rot</span><input type="range" id="hudRot" min="-180" max="180" step="5"/>
            <button class="vp-btn" id="hudDup" title="Duplicate">⧉</button>
            <button class="vp-btn" id="hudDel" style="background:#dc2626;border-color:#dc2626" title="Delete">🗑️</button>
          </div>
        </div>
        <div class="vp">
          <div class="vp-bar">
            <span class="vp-tag" data-i18n="vp_3d">3D Interactive Preview</span>
            <div class="vp-btns">
              <button class="vp-btn active" id="btn3dAsm" data-i18n="v_asm">📓 Assembled</button>
              <button class="vp-btn" id="btn3dPlate" data-i18n="v_plate">🖨️ Plate</button>
              <button class="vp-btn" id="btn3dFront" data-i18n="v_front">Front</button>
              <button class="vp-btn active" id="btn3dIso">3/4</button>
              <button class="vp-btn" id="btn3dSpin" data-i18n="v_spin">Spin</button>
            </div>
          </div>
          <canvas id="cv3d"></canvas>
        </div>
      </div>
      <div class="statusbar">
        <div class="pills">
          <span class="pill" id="stDims">190×255 mm · 9 holes</span>
          <span class="pill" id="stPla">~95 g PLA · ~138 min</span>
          <span class="pill ok" id="stManifold">0 Open Edges ✓</span>
          <span class="pill ok" id="stBed">Bed 256 mm ✓</span>
        </div>
        <span id="stPrinter">SevenLabs 3D · 100% Offline</span>
      </div>
    </div>
  </div>
</div>
<div class="toast" id="toast"></div>

<script>
const PRESETS = """ + presets_json + r""";
const BINDINGS = """ + bindings_json + r""";
const STYLES = """ + styles_json + r""";
const PATTERNS = """ + patterns_json + r""";
const DISC_STYLES = """ + discs_json + r""";
const BG_TEXTURES = """ + bgtex_json + r""";
const SCATTER_TYPES = """ + scatter_json + r""";
const ART_FRAMES = """ + frames_json + r""";
const AI_PROMPT_PRESETS = """ + ai_presets_json + r""";

const I18N = {
  "en": {
    "btn_save_img": "💾 PNG",
    "lbl_dcol": "Disc Color",
    "btn_fit": "🧪 Fit Test",
    "btn_svg": "⬇ .SVG",
    "btn_stl": "⬇ .STL",
    "btn_3mf": "✨ Export .3MF",
    "sec_art": "🎨 Cover Art & Image Studio",
    "tab_img": "📷 Image",
    "tab_ai": "✨ AI",
    "tab_pat": "✨ Patterns",
    "tab_sol": "🩷 Solid",
    "drop_img": "📤 Drop PNG / JPG here or click to upload",
    "lbl_zoom": "Zoom",
    "lbl_fill": "Margin Fill",
    "btn_trim": "✂ Auto-Trim Borders",
    "btn_center": "⌖ Center",
    "lbl_colors": "Filament Colors",
    "lbl_pal_edit": "Detected Palette (remap or hide):",
    "lbl_pattern": "Pattern",
    "lbl_bgtex": "Background Texture",
    "lbl_texcol": "Tex Color",
    "lbl_scatter": "Scatter Elements",
    "lbl_sccol": "Color",
    "btn_shuffle": "🎲 Shuffle",
    "chk_spinesafe": "Spine Snap-Fit Safe Zone (easy snap)",
    "lbl_orient": "Orientation",
    "chk_rainbow": "🌈 Pastel Rainbow Discs (Multi-Color)",
    "chk_2pdisc": "🔩 2-Piece Support-Free Discs (No Supports / 2-Color)",
    "lbl_snaptol": "Snap Tolerance",
    "btn_del": "🗑️ Remove",
    "btn_up_icon": "📎 Upload Icon (PNG/SVG)",
    "btn_up_font": "🔤 Upload Font (.TTF/.OTF)",
    "btn_add_el": "➕ Add",
    "lbl_free_sec": "✨ Free Stickers & Custom Icons (Drag / Resize)",
    "lbl_rot": "Rot",
    "lbl_tx": "Pos X",
    "v_edit": "✋ Drag / Resize",
    "lbl_frame": "Artwork Frame / Medallion",
    "lbl_fcol": "Frame",
    "chk_fborder": "Raised Border",
    "lbl_covbg": "Cover",
    "lbl_solid_col": "Cover Color",
    "lbl_text_col": "Text Color",
    "sec_size": "📐 Size & Binding System",
    "lbl_w": "Width (mm)",
    "lbl_h": "Height (mm)",
    "lbl_th": "Thick (mm)",
    "lbl_binding": "Binding System",
    "lbl_bedge": "Binding Edge",
    "lbl_discs": "Discs",
    "lbl_pitch": "Pitch (mm)",
    "lbl_cpitch": "Custom Pitch (mm)",
    "lbl_elastic": "Elastic Closure Slots",
    "lbl_elw": "Band",
    "lbl_tol": "Hole / Slot Tolerance",
    "sec_tech": "🖨️ 3D Print Technique",
    "lbl_relief": "Relief / Step Height",
    "lbl_thicken": "Thicken Thin Lines (<0.4mm fix)",
    "sec_text": "✍️ Title & Curved Text",
    "lbl_font": "Font",
    "lbl_halo": "Auto-Halo",
    "lbl_curve": "Curve",
    "lbl_ty": "Pos Y",
    "lbl_tsc": "Scale",
    "sec_kit": "🧩 Custom Discs & Kit Parts",
    "lbl_ddia": "Disc Diameter",
    "lbl_dstyle": "Disc Style",
    "lbl_dacc": "Dual-Sided Inlay Color",
    "lbl_dicon": "Disc Custom Icon",
    "lbl_copies": "Batch Cover Copies",
    "chk_front": "Front Cover",
    "chk_back": "Back Cover",
    "chk_discs": "3D Discs",
    "chk_div": "Tabbed Divider",
    "chk_bm": "Ruler Bookmark",
    "chk_pen": "Snap-On Pen Loop",
    "ai_style": "3D-Print Prompt Preset",
    "ai_palette": "AI Palette",
    "ai_subject": "Subject / Theme",
    "ai_edit_prompt": "📝 Edit Full Prompt (Pre-configured for 3D Print)",
    "ai_reset": "↺ Reset Template",
    "ai_gen": "✨ Generate Cover",
    "ai_copy": "📋 Copy Prompt",
    "sec_expdir": "📁 Export Destination",
    "opt_dl": "Instant Download (Default)",
    "opt_cdir": "Custom Folder Path",
    "hint_expdir": "Saves directly to this folder (falls back to Instant Download on error).",
    "vp_2d": "2D Cover Preview",
    "vp_3d": "3D Interactive Preview",
    "v_cover": "On Cover",
    "v_crop": "Adjust Image",
    "v_front": "Front",
    "v_asm": "📓 Assembled",
    "v_plate": "🖨️ Plate",
    "v_spin": "Spin",
    "ph_font_search": "🔍 Search system fonts...",
    "toast_3mf": "✅ Printer-preserving .3MF exported!",
    "toast_stl": "✅ Watertight .STL exported!",
    "toast_svg": "✅ Vector .SVG exported!",
    "toast_fit": "✅ Fit Test .3MF exported!"
  },
  "pt": {
    "btn_save_img": "💾 PNG",
    "lbl_dcol": "Cor dos Discos",
    "btn_fit": "🧪 Teste Encaixe",
    "btn_svg": "⬇ .SVG",
    "btn_stl": "⬇ .STL",
    "btn_3mf": "✨ Exportar .3MF",
    "sec_art": "🎨 Arte da Capa & Estúdio de Imagem",
    "tab_img": "📷 Imagem",
    "tab_ai": "✨ IA",
    "tab_pat": "✨ Estampas",
    "tab_sol": "🩷 Lisa",
    "drop_img": "📤 Arraste PNG / JPG aqui ou clique para enviar",
    "lbl_zoom": "Zoom",
    "lbl_fill": "Cor de Fundo",
    "btn_trim": "✂ Remover Bordas",
    "btn_center": "⌖ Centralizar",
    "lbl_colors": "Cores de Filamento",
    "lbl_pal_edit": "Paleta Detectada (troque ou oculte cores):",
    "lbl_pattern": "Estampa",
    "lbl_bgtex": "Textura de Fundo",
    "lbl_texcol": "Cor Text.",
    "lbl_scatter": "Elementos Espalhados",
    "lbl_sccol": "Cor",
    "btn_shuffle": "🎲 Embaralhar",
    "chk_spinesafe": "Zona Livre na Lombada (encaixe suave)",
    "lbl_orient": "Orientação",
    "chk_rainbow": "🌈 Discos Arco-Íris Pastel (Multicor)",
    "chk_2pdisc": "🔩 Discos 2 Peças Sem Suporte (Encaixe / 2 Cores)",
    "lbl_snaptol": "Folga do Encaixe",
    "btn_del": "🗑️ Excluir",
    "btn_up_icon": "📎 Enviar Ícone (PNG/SVG)",
    "btn_up_font": "🔤 Enviar Fonte (.TTF/.OTF)",
    "btn_add_el": "➕ Adicionar",
    "lbl_free_sec": "✨ Elementos & Ícones Livres (Mover / Redimensionar)",
    "lbl_rot": "Giro",
    "lbl_tx": "Pos X",
    "v_edit": "✋ Mover / Redimensionar",
    "lbl_frame": "Moldura / Medalhão da Arte",
    "lbl_fcol": "Borda",
    "chk_fborder": "Borda em Relevo",
    "lbl_covbg": "Capa",
    "lbl_solid_col": "Cor da Capa",
    "lbl_text_col": "Cor do Texto",
    "sec_size": "📐 Tamanho & Encadernação",
    "lbl_w": "Largura (mm)",
    "lbl_h": "Altura (mm)",
    "lbl_th": "Espessura",
    "lbl_binding": "Sistema de Encadernação",
    "lbl_bedge": "Posição dos Furos",
    "lbl_discs": "Discos",
    "lbl_pitch": "Passo (mm)",
    "lbl_cpitch": "Passo Personalizado (mm)",
    "lbl_elastic": "Fendas para Elástico",
    "lbl_elw": "Elástico",
    "lbl_tol": "Folga dos Furos / Ranhuras",
    "sec_tech": "🖨️ Técnica de Impressão 3D",
    "lbl_relief": "Altura do Relevo / Degrau",
    "lbl_thicken": "Engrossar Linhas Finas (<0,4mm)",
    "sec_text": "✍️ Título & Texto Curvo",
    "lbl_font": "Fonte",
    "lbl_halo": "Halo Auto",
    "lbl_curve": "Curva",
    "lbl_ty": "Pos Y",
    "lbl_tsc": "Escala",
    "sec_kit": "🧩 Discos Personalizados & Kit",
    "lbl_ddia": "Diâmetro do Disco",
    "lbl_dstyle": "Estilo do Disco",
    "lbl_dacc": "Cor da Arte Dupla-Face",
    "lbl_dicon": "Ícone no Disco",
    "lbl_copies": "Cópias em Lote",
    "chk_front": "Capa Frente",
    "chk_back": "Contracapa",
    "chk_discs": "Discos 3D",
    "chk_div": "Divisória c/ Aba",
    "chk_bm": "Marcador Régua",
    "chk_pen": "Porta-Caneta",
    "ai_style": "Estilo do Prompt 3D",
    "ai_palette": "Paleta da IA",
    "ai_subject": "Tema / Assunto",
    "ai_edit_prompt": "📝 Editar Prompt Completo (Otimizado p/ 3D)",
    "ai_reset": "↺ Restaurar Modelo",
    "ai_gen": "✨ Gerar Capa",
    "ai_copy": "📋 Copiar Prompt",
    "sec_expdir": "📁 Pasta de Exportação",
    "opt_dl": "Download Instantâneo (Padrão)",
    "opt_cdir": "Pasta Personalizada",
    "hint_expdir": "Salva direto nesta pasta (volta para Download se indisponível).",
    "vp_2d": "Preview 2D da Capa",
    "vp_3d": "Preview 3D Interativo",
    "v_cover": "Na Capa",
    "v_crop": "Ajustar Imagem",
    "v_front": "De frente",
    "v_asm": "📓 Montado",
    "v_plate": "🖨️ Na Mesa",
    "v_spin": "Girar",
    "ph_font_search": "🔍 Buscar fonte do sistema...",
    "toast_3mf": "✅ .3MF exportado (impressora preservada)!",
    "toast_stl": "✅ .STL watertight exportado!",
    "toast_svg": "✅ .SVG vetorial exportado!",
    "toast_fit": "✅ Teste de Encaixe exportado!"
  },
  "es": {
    "btn_save_img": "💾 PNG",
    "lbl_dcol": "Color de Discos",
    "btn_fit": "🧪 Prueba Ajuste",
    "btn_svg": "⬇ .SVG",
    "btn_stl": "⬇ .STL",
    "btn_3mf": "✨ Exportar .3MF",
    "sec_art": "🎨 Arte de Tapa & Estudio de Imagen",
    "tab_img": "📷 Imagen",
    "tab_ai": "✨ IA",
    "tab_pat": "✨ Patrones",
    "tab_sol": "🩷 Lisa",
    "drop_img": "📤 Arrastra tu PNG / JPG aquí o haz clic",
    "lbl_zoom": "Tamaño",
    "lbl_fill": "Relleno",
    "btn_trim": "✂ Quitar Bordes",
    "btn_center": "⌖ Centrar",
    "lbl_colors": "Colores de Filamento",
    "lbl_pal_edit": "Paleta Detectada (cambia u oculta):",
    "lbl_pattern": "Diseño",
    "lbl_bgtex": "Textura de Fondo",
    "lbl_texcol": "Color",
    "lbl_scatter": "Elementos Decorativos",
    "lbl_sccol": "Color",
    "btn_shuffle": "🎲 Mezclar",
    "chk_spinesafe": "Zona Libre en Lomo (encaje suave)",
    "lbl_orient": "Orientación",
    "chk_rainbow": "🌈 Discos Arcoíris Pastel (Multicolor)",
    "chk_2pdisc": "🔩 Discos 2 Piezas Sin Soportes (2 Colores)",
    "lbl_snaptol": "Holgura Encaje",
    "btn_del": "🗑️ Eliminar",
    "btn_up_icon": "📎 Subir Ícono (PNG/SVG)",
    "btn_up_font": "🔤 Subir Fuente (.TTF/.OTF)",
    "btn_add_el": "➕ Agregar",
    "lbl_free_sec": "✨ Stickers e Íconos Libres (Mover / Escalar)",
    "lbl_rot": "Giro",
    "lbl_tx": "Pos X",
    "v_edit": "✋ Mover / Escalar",
    "lbl_frame": "Marco / Medallón de Arte",
    "lbl_fcol": "Borde",
    "chk_fborder": "Borde en Relieve",
    "lbl_covbg": "Tapa",
    "lbl_solid_col": "Color de Tapa",
    "lbl_text_col": "Color Texto",
    "sec_size": "📐 Tamaño y Encuadernación",
    "lbl_w": "Ancho (mm)",
    "lbl_h": "Alto (mm)",
    "lbl_th": "Grosor",
    "lbl_binding": "Encuadernación",
    "lbl_bedge": "Borde de Perforación",
    "lbl_discs": "Discos",
    "lbl_pitch": "Paso (mm)",
    "lbl_cpitch": "Paso Personalizado (mm)",
    "lbl_elastic": "Ranuras para Elástico",
    "lbl_elw": "Elástico",
    "lbl_tol": "Holgura de Ranuras",
    "sec_tech": "🖨️ Técnica de Impresión 3D",
    "lbl_relief": "Altura de Relieve",
    "lbl_thicken": "Engrosar Líneas Finas (<0,4mm)",
    "sec_text": "✍️ Título y Texto Curvo",
    "lbl_font": "Fuente",
    "lbl_halo": "Halo Auto",
    "lbl_curve": "Curva",
    "lbl_ty": "Pos Y",
    "lbl_tsc": "Escala",
    "sec_kit": "🧩 Discos Personalizados y Kit",
    "lbl_ddia": "Diámetro Disco",
    "lbl_dstyle": "Estilo Disco",
    "lbl_dacc": "Color Doble Cara",
    "lbl_dicon": "Ícono en Disco",
    "lbl_copies": "Copias en Lote",
    "chk_front": "Tapa Delantera",
    "chk_back": "Contratapa",
    "chk_discs": "Discos 3D",
    "chk_div": "Separador",
    "chk_bm": "Señalador",
    "chk_pen": "Portalápiz",
    "ai_style": "Estilo de Prompt 3D",
    "ai_palette": "Paleta IA",
    "ai_subject": "Tema / Motivo",
    "ai_edit_prompt": "📝 Editar Prompt Completo (Listo p/ 3D)",
    "ai_reset": "↺ Restablecer",
    "ai_gen": "✨ Generar Tapa",
    "ai_copy": "📋 Copiar Prompt",
    "sec_expdir": "📁 Carpeta de Exportación",
    "opt_dl": "Descarga Instantánea",
    "opt_cdir": "Carpeta Personalizada",
    "hint_expdir": "Guarda directo en esta carpeta.",
    "vp_2d": "Vista 2D de Tapa",
    "vp_3d": "Vista 3D Interactiva",
    "v_cover": "En Tapa",
    "v_crop": "Ajustar Imagen",
    "v_front": "De frente",
    "v_asm": "📓 Armado",
    "v_plate": "🖨️ En Cama",
    "v_spin": "Girar",
    "ph_font_search": "🔍 Buscar fuente del sistema...",
    "toast_3mf": "✅ ¡.3MF exportado!",
    "toast_stl": "✅ ¡.STL exportado!",
    "toast_svg": "✅ ¡.SVG exportado!",
    "toast_fit": "✅ ¡Prueba exportada!"
  },
  "de": {
    "btn_save_img": "💾 PNG",
    "lbl_dcol": "Scheibenfarbe",
    "btn_fit": "🧪 Passtest",
    "btn_svg": "⬇ .SVG",
    "btn_stl": "⬇ .STL",
    "btn_3mf": "✨ .3MF Export",
    "sec_art": "🎨 Cover-Design & Bild-Studio",
    "tab_img": "📷 Bild",
    "tab_ai": "✨ KI",
    "tab_pat": "✨ Muster",
    "tab_sol": "🩷 Uni",
    "drop_img": "📤 PNG / JPG hier ablegen oder klicken",
    "lbl_zoom": "Zoom",
    "lbl_fill": "Randfarbe",
    "btn_trim": "✂ Ränder entfernen",
    "btn_center": "⌖ Zentrieren",
    "lbl_colors": "Filamentfarben",
    "lbl_pal_edit": "Erkannte Palette (ändern/ausblenden):",
    "lbl_pattern": "Muster",
    "lbl_bgtex": "Hintergrundtextur",
    "lbl_texcol": "Texturfarbe",
    "lbl_scatter": "Streuelemente",
    "lbl_sccol": "Farbe",
    "btn_shuffle": "🎲 Mischen",
    "chk_spinesafe": "Rücken-Schutzzone (leichtes Einrasten)",
    "lbl_orient": "Ausrichtung",
    "chk_rainbow": "🌈 Pastell-Regenbogen-Discs (Mehrfarbig)",
    "chk_2pdisc": "🔩 2-teilige Stützfreie Discs (2-farbig)",
    "lbl_snaptol": "Steck-Toleranz",
    "btn_del": "🗑️ Entfernen",
    "btn_up_icon": "📎 Icon hochladen (PNG/SVG)",
    "btn_up_font": "🔤 Schrift hochladen (.TTF/.OTF)",
    "btn_add_el": "➕ Hinzufügen",
    "lbl_free_sec": "✨ Freie Sticker & Icons (Ziehen / Skalieren)",
    "lbl_rot": "Dreh.",
    "lbl_tx": "Pos X",
    "v_edit": "✋ Ziehen / Skalieren",
    "lbl_frame": "Motivrahmen / Medaillon",
    "lbl_fcol": "Rahmen",
    "chk_fborder": "Erhöhter Rand",
    "lbl_covbg": "Cover",
    "lbl_solid_col": "Coverfarbe",
    "lbl_text_col": "Textfarbe",
    "sec_size": "📐 Größe & Bindung",
    "lbl_w": "Breite (mm)",
    "lbl_h": "Höhe (mm)",
    "lbl_th": "Dicke (mm)",
    "lbl_binding": "Bindesystem",
    "lbl_bedge": "Bindekante",
    "lbl_discs": "Discs",
    "lbl_pitch": "Abstand (mm)",
    "lbl_cpitch": "Eigener Abstand (mm)",
    "lbl_elastic": "Gummiband-Schlitze",
    "lbl_elw": "Band",
    "lbl_tol": "Loch- / Schlitz-Toleranz",
    "sec_tech": "🖨️ 3D-Drucktechnik",
    "lbl_relief": "Reliefhöhe",
    "lbl_thicken": "Dünne Linien verstärken (<0,4mm)",
    "sec_text": "✍️ Titel & Bogentext",
    "lbl_font": "Schrift",
    "lbl_halo": "Auto-Halo",
    "lbl_curve": "Bogen",
    "lbl_ty": "Pos Y",
    "lbl_tsc": "Größe",
    "sec_kit": "🧩 Custom Discs & Kit",
    "lbl_ddia": "Disc-Ø",
    "lbl_dstyle": "Disc-Stil",
    "lbl_dacc": "Zweifarbig-Akzent",
    "lbl_dicon": "Disc-Icon",
    "lbl_copies": "Cover-Kopien",
    "chk_front": "Vorderseite",
    "chk_back": "Rückseite",
    "chk_discs": "3D-Discs",
    "chk_div": "Trennblatt",
    "chk_bm": "Lesezeichen",
    "chk_pen": "Stifthalter",
    "ai_style": "3D-Druck Prompt-Vorlage",
    "ai_palette": "KI-Palette",
    "ai_subject": "Motiv / Thema",
    "ai_edit_prompt": "📝 Vollständigen Prompt bearbeiten",
    "ai_reset": "↺ Zurücksetzen",
    "ai_gen": "✨ Cover generieren",
    "ai_copy": "📋 Prompt kopieren",
    "sec_expdir": "📁 Zielordner",
    "opt_dl": "Sofort-Download",
    "opt_cdir": "Eigener Ordner",
    "hint_expdir": "Speichert direkt in diesen Ordner.",
    "vp_2d": "2D-Vorschau",
    "vp_3d": "3D-Vorschau",
    "v_cover": "Auf Cover",
    "v_crop": "Bild anpassen",
    "v_front": "Vorne",
    "v_asm": "📓 Montiert",
    "v_plate": "🖨️ Druckbett",
    "v_spin": "Drehen",
    "ph_font_search": "🔍 Systemschriften suchen...",
    "toast_3mf": "✅ .3MF exportiert!",
    "toast_stl": "✅ .STL exportiert!",
    "toast_svg": "✅ .SVG exportiert!",
    "toast_fit": "✅ Passtest exportiert!"
  },
  "fr": {
    "btn_save_img": "💾 PNG",
    "lbl_dcol": "Couleur des Disques",
    "btn_fit": "🧪 Test",
    "btn_svg": "⬇ .SVG",
    "btn_stl": "⬇ .STL",
    "btn_3mf": "✨ Export .3MF",
    "sec_art": "🎨 Couverture & Studio Image",
    "tab_img": "📷 Image",
    "tab_ai": "✨ IA",
    "tab_pat": "✨ Motifs",
    "tab_sol": "🩷 Uni",
    "drop_img": "📤 Déposez PNG / JPG ici ou cliquez",
    "lbl_zoom": "Zoom",
    "lbl_fill": "Fond",
    "btn_trim": "✂ Rogner bords",
    "btn_center": "⌖ Centrer",
    "lbl_colors": "Couleurs Filament",
    "lbl_pal_edit": "Palette détectée (modifier/masquer) :",
    "lbl_pattern": "Motif",
    "lbl_bgtex": "Texture de fond",
    "lbl_texcol": "Couleur",
    "lbl_scatter": "Éléments dispersés",
    "lbl_sccol": "Couleur",
    "btn_shuffle": "🎲 Mélanger",
    "chk_spinesafe": "Zone libre reliure (clipsage facile)",
    "lbl_orient": "Orientation",
    "chk_rainbow": "🌈 Disques Arc-en-Ciel Pastel",
    "chk_2pdisc": "🔩 Disques 2 Pièces Sans Support (2 Couleurs)",
    "lbl_snaptol": "Tolérance Clips",
    "btn_del": "🗑️ Supprimer",
    "btn_up_icon": "📎 Importer Icône (PNG/SVG)",
    "btn_up_font": "🔤 Importer Police (.TTF/.OTF)",
    "btn_add_el": "➕ Ajouter",
    "lbl_free_sec": "✨ Stickers & Icônes Libres (Déplacer / Taille)",
    "lbl_rot": "Rot.",
    "lbl_tx": "Pos X",
    "v_edit": "✋ Déplacer / Taille",
    "lbl_frame": "Cadre / Médaillon",
    "lbl_fcol": "Cadre",
    "chk_fborder": "Bordure en relief",
    "lbl_covbg": "Couv.",
    "lbl_solid_col": "Couleur",
    "lbl_text_col": "Texte",
    "sec_size": "📐 Taille & Reliure",
    "lbl_w": "Largeur (mm)",
    "lbl_h": "Hauteur (mm)",
    "lbl_th": "Épaisseur",
    "lbl_binding": "Reliure",
    "lbl_bedge": "Bord de Reliure",
    "lbl_discs": "Disques",
    "lbl_pitch": "Pas (mm)",
    "lbl_cpitch": "Pas Personnalisé (mm)",
    "lbl_elastic": "Fentes pour Élastique",
    "lbl_elw": "Élastique",
    "lbl_tol": "Tolérance des Trous",
    "sec_tech": "🖨️ Technique 3D",
    "lbl_relief": "Hauteur Relief",
    "lbl_thicken": "Épaissir Traits Fins (<0,4mm)",
    "sec_text": "✍️ Titre & Texte Courbé",
    "lbl_font": "Police",
    "lbl_halo": "Halo Auto",
    "lbl_curve": "Courbe",
    "lbl_ty": "Pos Y",
    "lbl_tsc": "Échelle",
    "sec_kit": "🧩 Disques & Accessoires",
    "lbl_ddia": "Diamètre",
    "lbl_dstyle": "Style Disque",
    "lbl_dacc": "Couleur Double-Face",
    "lbl_dicon": "Icône Disque",
    "lbl_copies": "Copies en Lot",
    "chk_front": "Couverture",
    "chk_back": "Dos",
    "chk_discs": "Disques 3D",
    "chk_div": "Intercalaire",
    "chk_bm": "Marque-page",
    "chk_pen": "Porte-stylo",
    "ai_style": "Modèle de Prompt 3D",
    "ai_palette": "Palette IA",
    "ai_subject": "Sujet / Thème",
    "ai_edit_prompt": "📝 Modifier le Prompt Complet (3D)",
    "ai_reset": "↺ Réinitialiser",
    "ai_gen": "✨ Générer Couverture",
    "ai_copy": "📋 Copier Prompt",
    "sec_expdir": "📁 Dossier d'export",
    "opt_dl": "Téléchargement direct",
    "opt_cdir": "Dossier personnalisé",
    "hint_expdir": "Enregistre directement dans ce dossier.",
    "vp_2d": "Aperçu 2D",
    "vp_3d": "Aperçu 3D",
    "v_cover": "Couverture",
    "v_crop": "Ajuster Image",
    "v_front": "Face",
    "v_asm": "📓 Assemblé",
    "v_plate": "🖨️ Plateau",
    "v_spin": "Tourner",
    "ph_font_search": "🔍 Rechercher une police...",
    "toast_3mf": "✅ .3MF exporté !",
    "toast_stl": "✅ .STL exporté !",
    "toast_svg": "✅ .SVG exporté !",
    "toast_fit": "✅ Test exporté !"
  },
  "zh": {
    "btn_save_img": "💾 PNG",
    "lbl_dcol": "活页环颜色",
    "btn_fit": "🧪 公差测试",
    "btn_svg": "⬇ .SVG",
    "btn_stl": "⬇ .STL",
    "btn_3mf": "✨ 导出 .3MF",
    "sec_art": "🎨 封面艺术与图像工作室",
    "tab_img": "📷 上传图片",
    "tab_ai": "✨ AI",
    "tab_pat": "✨ 内置图案",
    "tab_sol": "🩷 纯色",
    "drop_img": "📤 拖拽或点击上传 PNG / JPG 图片",
    "lbl_zoom": "缩放",
    "lbl_fill": "边距填充",
    "btn_trim": "✂ 自动去白边",
    "btn_center": "⌖ 居中",
    "lbl_colors": "耗材颜色数",
    "lbl_pal_edit": "检测到的调色板（换色或隐藏）：",
    "lbl_pattern": "图案",
    "lbl_bgtex": "背景纹理",
    "lbl_texcol": "纹理色",
    "lbl_scatter": "散落装饰元素",
    "lbl_sccol": "颜色",
    "btn_shuffle": "🎲 随机重排",
    "chk_spinesafe": "装订区安全留白（轻松扣合）",
    "lbl_orient": "文字方向",
    "chk_rainbow": "🌈 马卡龙彩虹圆环（多色）",
    "chk_2pdisc": "🔩 两片式免支撑圆环（无支撑/双色）",
    "lbl_snaptol": "卡扣公差",
    "btn_del": "🗑️ 移除",
    "btn_up_icon": "📎 上传图标 (PNG/SVG)",
    "btn_up_font": "🔤 上传字体 (.TTF/.OTF)",
    "btn_add_el": "➕ 添加",
    "lbl_free_sec": "✨ 自由贴纸与自定义图标（拖拽/缩放）",
    "lbl_rot": "旋转",
    "lbl_tx": "水平 X",
    "v_edit": "✋ 拖拽 / 缩放",
    "lbl_frame": "画面边框 / 徽章",
    "lbl_fcol": "边框色",
    "chk_fborder": "凸起边框",
    "lbl_covbg": "封面色",
    "lbl_solid_col": "封面颜色",
    "lbl_text_col": "文字颜色",
    "sec_size": "📐 尺寸与装订方式",
    "lbl_w": "宽度 (mm)",
    "lbl_h": "高度 (mm)",
    "lbl_th": "厚度",
    "lbl_binding": "装订系统",
    "lbl_bedge": "装订边位置",
    "lbl_discs": "圆环数",
    "lbl_pitch": "孔距 (mm)",
    "lbl_cpitch": "自定义孔距 (mm)",
    "lbl_elastic": "松紧带槽口",
    "lbl_elw": "带宽",
    "lbl_tol": "孔位公差",
    "sec_tech": "🖨️ 3D打印工艺",
    "lbl_relief": "浮雕高度",
    "lbl_thicken": "加粗细线（修复<0.4mm）",
    "sec_text": "✍️ 标题与弧形文字",
    "lbl_font": "字体",
    "lbl_halo": "自动描边",
    "lbl_curve": "弯曲度",
    "lbl_ty": "垂直 Y",
    "lbl_tsc": "缩放",
    "sec_kit": "🧩 定制圆环与配件",
    "lbl_ddia": "圆环直径",
    "lbl_dstyle": "圆环款式",
    "lbl_dacc": "双面嵌色",
    "lbl_dicon": "圆环图标",
    "lbl_copies": "批量封面份数",
    "chk_front": "前封面",
    "chk_back": "封底",
    "chk_discs": "3D圆环",
    "chk_div": "分隔页",
    "chk_bm": "书签尺",
    "chk_pen": "笔夹",
    "ai_style": "3D打印提示词模板",
    "ai_palette": "AI 配色",
    "ai_subject": "主题 / 内容",
    "ai_edit_prompt": "📝 编辑完整提示词（已针对3D优化）",
    "ai_reset": "↺ 重置模板",
    "ai_gen": "✨ 生成封面",
    "ai_copy": "📋 复制提示词",
    "sec_expdir": "📁 导出目录",
    "opt_dl": "即时下载（默认）",
    "opt_cdir": "自定义文件夹",
    "hint_expdir": "直接保存到此文件夹。",
    "vp_2d": "2D 封面预览",
    "vp_3d": "3D 交互预览",
    "v_cover": "封面效果",
    "v_crop": "调整图片",
    "v_front": "正面",
    "v_asm": "📓 成品装订",
    "v_plate": "🖨️ 打印板",
    "v_spin": "旋转",
    "ph_font_search": "🔍 搜索系统字体...",
    "toast_3mf": "✅ .3MF 已导出！",
    "toast_stl": "✅ .STL 已导出！",
    "toast_svg": "✅ .SVG 已导出！",
    "toast_fit": "✅ 测试件已导出！"
  },
  "ja": {
    "btn_save_img": "💾 PNG",
    "lbl_dcol": "ディスクの色",
    "btn_fit": "🧪 嵌合テスト",
    "btn_svg": "⬇ .SVG",
    "btn_stl": "⬇ .STL",
    "btn_3mf": "✨ .3MF 出力",
    "sec_art": "🎨 カバーデザイン＆画像スタジオ",
    "tab_img": "📷 画像",
    "tab_ai": "✨ AI",
    "tab_pat": "✨ パターン",
    "tab_sol": "🩷 無地",
    "drop_img": "📤 PNG / JPG をドロップまたは選択",
    "lbl_zoom": "ズーム",
    "lbl_fill": "余白色",
    "btn_trim": "✂ 余白自動カット",
    "btn_center": "⌖ 中央揃え",
    "lbl_colors": "フィラメント色数",
    "lbl_pal_edit": "検出パレット（色変更・非表示）：",
    "lbl_pattern": "模様",
    "lbl_bgtex": "背景テクスチャ",
    "lbl_texcol": "模様色",
    "lbl_scatter": "散りばめ装飾",
    "lbl_sccol": "色",
    "btn_shuffle": "🎲 シャッフル",
    "chk_spinesafe": "背表紙セーフゾーン（スムーズ装着）",
    "lbl_orient": "文字の向き",
    "chk_rainbow": "🌈 パステル虹色ディスク（多色）",
    "chk_2pdisc": "🔩 2分割サポート不要ディスク（2色可）",
    "lbl_snaptol": "嵌合公差",
    "btn_del": "🗑️ 削除",
    "btn_up_icon": "📎 アイコン読込 (PNG/SVG)",
    "btn_up_font": "🔤 フォント読込 (.TTF/.OTF)",
    "btn_add_el": "➕ 追加",
    "lbl_free_sec": "✨ 自由ステッカー＆アイコン（移動・拡大）",
    "lbl_rot": "回転",
    "lbl_tx": "位置 X",
    "v_edit": "✋ 移動 / サイズ",
    "lbl_frame": "フレーム / メダリオン",
    "lbl_fcol": "枠色",
    "chk_fborder": "立体フレーム",
    "lbl_covbg": "表紙色",
    "lbl_solid_col": "カバー色",
    "lbl_text_col": "文字色",
    "sec_size": "📐 サイズと綴じ方",
    "lbl_w": "幅 (mm)",
    "lbl_h": "高さ (mm)",
    "lbl_th": "厚み",
    "lbl_binding": "綴じ方式",
    "lbl_bedge": "綴じ位置",
    "lbl_discs": "ディスク数",
    "lbl_pitch": "ピッチ (mm)",
    "lbl_cpitch": "カスタムピッチ (mm)",
    "lbl_elastic": "ゴムバンド用スリット",
    "lbl_elw": "バンド幅",
    "lbl_tol": "穴・スロット公差",
    "sec_tech": "🖨️ 3Dプリント技法",
    "lbl_relief": "レリーフ高さ",
    "lbl_thicken": "細線を太くする（<0.4mm対策）",
    "sec_text": "✍️ タイトル＆曲線テキスト",
    "lbl_font": "フォント",
    "lbl_halo": "自動フチ",
    "lbl_curve": "カーブ",
    "lbl_ty": "位置 Y",
    "lbl_tsc": "サイズ",
    "sec_kit": "🧩 カスタムディスク＆付属品",
    "lbl_ddia": "ディスク径",
    "lbl_dstyle": "ディスク柄",
    "lbl_dacc": "両面インレイ色",
    "lbl_dicon": "ディスクアイコン",
    "lbl_copies": "カバー複製数",
    "chk_front": "表紙",
    "chk_back": "裏表紙",
    "chk_discs": "3Dディスク",
    "chk_div": "インデックス",
    "chk_bm": "定規しおり",
    "chk_pen": "ペンホルダー",
    "ai_style": "3D印刷用プロンプト",
    "ai_palette": "AI配色",
    "ai_subject": "テーマ / モチーフ",
    "ai_edit_prompt": "📝 プロンプト全文を編集（3D最適化済）",
    "ai_reset": "↺ リセット",
    "ai_gen": "✨ カバーを生成",
    "ai_copy": "📋 プロンプトをコピー",
    "sec_expdir": "📁 出力先フォルダ",
    "opt_dl": "即時ダウンロード",
    "opt_cdir": "カスタムフォルダ",
    "hint_expdir": "指定フォルダに直接保存します。",
    "vp_2d": "2D プレビュー",
    "vp_3d": "3D プレビュー",
    "v_cover": "カバー表示",
    "v_crop": "画像調整",
    "v_front": "正面",
    "v_asm": "📓 完成イメージ",
    "v_plate": "🖨️ プレート",
    "v_spin": "回転",
    "ph_font_search": "🔍 システムフォントを検索...",
    "toast_3mf": "✅ .3MF を出力しました！",
    "toast_stl": "✅ .STL を出力しました！",
    "toast_svg": "✅ .SVG を出力しました！",
    "toast_fit": "✅ テストを出力しました！"
  }
};


const I18N_V230 = {
  en: {
    chk_cut_bridge: "Smart Auto-Bridges (keeps 0/A/O islands attached)",
    lbl_bridge_w: "Bridge Width",
    lbl_cut_target: "Cutout Mode (Hole)",
    opt_cut_all: "All (Art + Text)",
    opt_cut_text: "Text Only (Solid Art)",
    opt_cut_art: "Pattern/Art Only (Solid Text)",
    lbl_grad_dir: "Gradient Direction",
    opt_gd_ltr: "Left → Right",
    opt_gd_ttb: "Top → Bottom",
    opt_gd_diag: "Diagonal",
    opt_gd_rad: "Radial Center",
    lbl_backing: "Backing Sheet Preview (Visual Only)",
    opt_bk_gold: "Metallic Gold Foil",
    opt_bk_rose: "Metallic Rose Gold",
    opt_bk_plaid: "Pink Heart Plaid",
    opt_bk_holo: "Holographic Iridescent",
    opt_bk_kraft: "Kraft Paper",
    opt_bk_ivory: "Ivory Paper",
    opt_bk_custom: "Custom Color",
    opt_bk_none: "Transparent (None)",
    cut_qa_ok: "Bridges added: {b} · Floating islands: {i}"
  },
  pt: {
    chk_cut_bridge: "Auto-Pontes Inteligentes (segura miolo de 0/A/O)",
    lbl_bridge_w: "Largura da Ponte",
    lbl_cut_target: "Modo Vazado (Buraco)",
    opt_cut_all: "Tudo (Arte + Texto)",
    opt_cut_text: "Só Texto (Arte Sólida)",
    opt_cut_art: "Só Padrão/Arte (Texto Sólido)",
    lbl_grad_dir: "Direção do Degradê",
    opt_gd_ltr: "Esquerda → Direita",
    opt_gd_ttb: "Topo → Base",
    opt_gd_diag: "Diagonal",
    opt_gd_rad: "Radial Central",
    lbl_backing: "Preview da Folha de Fundo (Visual)",
    opt_bk_gold: "Folha Dourada Metalizada",
    opt_bk_rose: "Folha Rose Gold",
    opt_bk_plaid: "Xadrez Rosa com Corações",
    opt_bk_holo: "Holográfico Furta-Cor",
    opt_bk_kraft: "Papel Kraft",
    opt_bk_ivory: "Papel Marfim",
    opt_bk_custom: "Cor Personalizada",
    opt_bk_none: "Transparente (Nenhum)",
    cut_qa_ok: "Pontes criadas: {b} · Ilhas soltas: {i}"
  },
  es: {
    chk_cut_bridge: "Auto-Puentes Inteligentes (sujeta islas 0/A/O)",
    lbl_bridge_w: "Ancho del Puente",
    lbl_cut_target: "Modo Calado (Hueco)",
    opt_cut_all: "Todo (Arte + Texto)",
    opt_cut_text: "Solo Texto (Arte Sólido)",
    opt_cut_art: "Solo Patrón/Arte (Texto Sólido)",
    lbl_grad_dir: "Dirección del Degradado",
    opt_gd_ltr: "Izquierda → Derecha",
    opt_gd_ttb: "Arriba → Abajo",
    opt_gd_diag: "Diagonal",
    opt_gd_rad: "Radial Central",
    lbl_backing: "Vista Previa Hoja Trasera (Visual)",
    opt_bk_gold: "Foil Dorado Metálico",
    opt_bk_rose: "Foil Oro Rosa",
    opt_bk_plaid: "Cuadros Rosa con Corazones",
    opt_bk_holo: "Holográfico Iridiscente",
    opt_bk_kraft: "Papel Kraft",
    opt_bk_ivory: "Papel Marfil",
    opt_bk_custom: "Color Personalizado",
    opt_bk_none: "Transparente (Ninguno)",
    cut_qa_ok: "Puentes añadidos: {b} · Islas sueltas: {i}"
  },
  de: {
    chk_cut_bridge: "Smart Auto-Stege (hält 0/A/O-Inseln fest)",
    lbl_bridge_w: "Stegbreite",
    lbl_cut_target: "Aussparung (Ausschnitt)",
    opt_cut_all: "Alles (Motiv + Text)",
    opt_cut_text: "Nur Text (Motiv massiv)",
    opt_cut_art: "Nur Muster/Motiv (Text massiv)",
    lbl_grad_dir: "Verlaufsrichtung",
    opt_gd_ltr: "Links → Rechts",
    opt_gd_ttb: "Oben → Unten",
    opt_gd_diag: "Diagonal",
    opt_gd_rad: "Radial Mitte",
    lbl_backing: "Deckblatt-Vorschau (Nur visuell)",
    opt_bk_gold: "Metallische Goldfolie",
    opt_bk_rose: "Metallisches Roségold",
    opt_bk_plaid: "Rosa Herz-Karo",
    opt_bk_holo: "Holografisch Schillernd",
    opt_bk_kraft: "Kraftpapier",
    opt_bk_ivory: "Elfenbeinpapier",
    opt_bk_custom: "Eigene Farbe",
    opt_bk_none: "Transparent (Keine)",
    cut_qa_ok: "Stege: {b} · Lose Inseln: {i}"
  },
  fr: {
    chk_cut_bridge: "Ponts Automatiques (maintient les îlots 0/A/O)",
    lbl_bridge_w: "Largeur des Ponts",
    lbl_cut_target: "Mode Ajouré (Découpe)",
    opt_cut_all: "Tout (Motif + Texte)",
    opt_cut_text: "Texte Seul (Motif plein)",
    opt_cut_art: "Motif Seul (Texte plein)",
    lbl_grad_dir: "Direction du Dégradé",
    opt_gd_ltr: "Gauche → Droite",
    opt_gd_ttb: "Haut → Bas",
    opt_gd_diag: "Diagonale",
    opt_gd_rad: "Radial Centre",
    lbl_backing: "Aperçu Feuille de Fond (Visuel)",
    opt_bk_gold: "Feuille Or Métallisé",
    opt_bk_rose: "Or Rose Métallisé",
    opt_bk_plaid: "Vichy Rose Cœurs",
    opt_bk_holo: "Holographique Irisé",
    opt_bk_kraft: "Papier Kraft",
    opt_bk_ivory: "Papier Ivoire",
    opt_bk_custom: "Couleur Personnalisée",
    opt_bk_none: "Transparent (Aucun)",
    cut_qa_ok: "Ponts ajoutés : {b} · Îlots libres : {i}"
  },
  zh: {
    chk_cut_bridge: "智能自动连接桥（固定 0/A/O 孤岛）",
    lbl_bridge_w: "连接桥宽度",
    lbl_cut_target: "镂空对象",
    opt_cut_all: "全部镂空（图案+文字）",
    opt_cut_text: "仅镂空文字（保留图案）",
    opt_cut_art: "仅镂空图案（保留文字）",
    lbl_grad_dir: "渐变方向",
    opt_gd_ltr: "从左到右",
    opt_gd_ttb: "从上到下",
    opt_gd_diag: "对角线",
    opt_gd_rad: "中心放射",
    lbl_backing: "底衬纸预览（仅视觉）",
    opt_bk_gold: "金属金色箔纸",
    opt_bk_rose: "金属玫瑰金",
    opt_bk_plaid: "粉色爱心格子",
    opt_bk_holo: "全息镭射",
    opt_bk_kraft: "牛皮纸",
    opt_bk_ivory: "象牙白纸",
    opt_bk_custom: "自定义颜色",
    opt_bk_none: "透明（无）",
    cut_qa_ok: "已添加连接桥: {b} · 浮空孤岛: {i}"
  },
  ja: {
    chk_cut_bridge: "自動ブリッジ（0/A/Oの浮きパーツを固定）",
    lbl_bridge_w: "ブリッジ幅",
    lbl_cut_target: "くり抜き対象",
    opt_cut_all: "すべて（柄＋文字）",
    opt_cut_text: "文字のみ（柄は立体）",
    opt_cut_art: "柄のみ（文字は立体）",
    lbl_grad_dir: "グラデーション方向",
    opt_gd_ltr: "左 → 右",
    opt_gd_ttb: "上 → 下",
    opt_gd_diag: "斜め",
    opt_gd_rad: "中央放射",
    lbl_backing: "台紙プレビュー（見た目のみ）",
    opt_bk_gold: "メタリックゴールド箔",
    opt_bk_rose: "ローズゴールド箔",
    opt_bk_plaid: "ピンクハートチェック",
    opt_bk_holo: "ホログラム",
    opt_bk_kraft: "クラフト紙",
    opt_bk_ivory: "アイボリー紙",
    opt_bk_custom: "カスタムカラー",
    opt_bk_none: "透明（なし）",
    cut_qa_ok: "ブリッジ数: {b} · 浮きパーツ: {i}"
  }
};
Object.keys(I18N_V230).forEach(lg => { if (I18N[lg]) Object.assign(I18N[lg], I18N_V230[lg]); });

let state = {
  lang: "en", preset: "ci_medio", cover_w: 190, cover_h: 255, binding_type: "discs", binding_edge: "left", cover_copies: 1,
  num_discs: 9, pitch: 25.4, custom_pitch: 12.7, elastic_slots: "none", elastic_width_mm: 9.0, corner_r: 8.0, cover_thickness: 1.8, slot_tolerance: 0.0, line_thicken_mm: 0.0,
  cover_style: "facedown", relief_mm: 0.6, cutout_auto_bridge: true, cutout_bridge_w: 1.8, cutout_target: "all", cutout_grad_dir: "diag", backing_preview: "gold", backing_hex: "#eab308", spine_safe_zone: true, art_mode: "pattern", pattern_id: "celestial", bg_texture: "none", bg_tex_hex: "#ffffff", scatter_type: "none", scatter_density: "medium", scatter_seed: 42, scatter_hex: "#ffffff", text_orient: "horizontal", disc_rainbow: false,
  cover_text: "PLANNER\n2027", font_style: "playful", text_halo: true,
  text_curve: 0, text_x_pct: 52, text_y_pct: 50, text_scale: 1.0, text_rot: 0, free_elements: [],
  base_hex: "#1e1b4b", c1_hex: "#a78bfa", c2_hex: "#fbbf24", c3_hex: "#f8fafc",
  text_hex: "#fef08a", disc_hex: "#7c3aed", disc_accent_hex: "#fbbf24",
  disc_dia: 28, disc_style: "dual_celestial", disc_icon_id: "__alternate__", disc_two_piece: false, disc_snap_tol: 0.15,
  inc_front: true, inc_back: false, inc_discs: true, inc_divider: false, inc_bookmark: false, inc_pen_loop: false,
  img_colors: 5, img_rgb_b64: "", img_w: 0, img_h: 0, custom_font_b64: "", custom_font_name: "", custom_icon_mask_b64: "", custom_icon_w: 0, custom_icon_h: 0, custom_icon_name: "", custom_icons: [],
  art_frame: "full", art_frame_border: true, art_frame_hex: "#ffffff", palette_overrides: {}, palette_heights: {}, palette_hidden: [], base_color_idx: -1,
  bed_mm: 256
};

// Interactive image cropper state (100% instant in browser canvas!)
let uploadedImg = null;
let activeArtTab = "pattern"; // "image" | "ai" | "pattern" | "solid"
let imgZoom = 1.0, imgPanX = 0, imgPanY = 0, imgFill = "#ffffff";
let cropViewMode = "cover"; // "cover" | "crop"
let undoStack = [], redoStack = [];
let mesh3D = null, mesh3DPlate = null, mesh3DAssembled = null, mesh3DMode = "assembled", rotX = -0.35, rotY = 0.28, zoom3d = 1.0;
let dragging3d = false, lx = 0, ly = 0, autoSpin = false, spinRaf = 0;
let timer = null;

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove("show"), 3200);
}

function sendHost(payload) {
  try {
    if (payload && payload.action === "export") {
      const es = document.getElementById("exportModeSel");
      const ed = document.getElementById("customExportDir");
      if (es) payload.export_mode = es.value;
      if (ed) payload.custom_export_dir = ed.value.trim();
    }
  } catch (e) {}
  const msg = JSON.stringify(payload);
  if (window.orca && typeof window.orca.postMessage === "function") {
    window.orca.postMessage(msg);
  } else if (window.chrome && window.chrome.webview && typeof window.chrome.webview.postMessage === "function") {
    window.chrome.webview.postMessage(msg);
  }
}

function pushUndo() {
  const snap = Object.assign({}, state, { img_rgb_b64: "", custom_font_b64: "", custom_icon_mask_b64: "", custom_icons: state.custom_icons, free_elements: state.free_elements.map(x => Object.assign({}, x)) });
  undoStack.push(JSON.stringify(snap));
  if (undoStack.length > 25) undoStack.shift();
  redoStack = [];
}

let previewInFlight = false, previewQueued = false, previewGuardTimer = null;
function _firePreviewNow() {
  previewInFlight = true;
  previewQueued = false;
  clearTimeout(previewGuardTimer);
  previewGuardTimer = setTimeout(() => { previewInFlight = false; }, 18000);
  sendHost({ action: "preview", params: state });
}
function requestPreview() {
  clearTimeout(timer);
  timer = setTimeout(() => {
    if (previewInFlight) { previewQueued = true; return; }
    _firePreviewNow();
  }, 240);
}

function drawCropCanvas(andBake) {
  const cv = document.getElementById("cropCv");
  if (!uploadedImg) return;
  const aspect = state.cover_w / Math.max(1, state.cover_h);
  const ch = 400, cw = Math.max(180, Math.round(ch * aspect));
  if (cv.width !== cw || cv.height !== ch) { cv.width = cw; cv.height = ch; }
  const ctx = cv.getContext("2d");
  ctx.fillStyle = imgFill;
  ctx.fillRect(0, 0, cw, ch);

  const sc0 = Math.max(cw / uploadedImg.width, ch / uploadedImg.height);
  const dw = uploadedImg.width * sc0 * imgZoom;
  const dh = uploadedImg.height * sc0 * imgZoom;
  const dx = (cw - dw) * 0.5 + imgPanX;
  const dy = (ch - dh) * 0.5 + imgPanY;
  ctx.drawImage(uploadedImg, dx, dy, dw, dh);

  // Draw binding holes overlay on interactive crop canvas so user aligns art cleanly!
  ctx.save();
  ctx.fillStyle = "rgba(15,23,42,0.55)";
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 1.5;
  const pxPerMm = cw / state.cover_w;
  const n = state.binding_type === "binder_6" ? 6 : Math.min(18, Math.max(4, state.num_discs));
  for (let i = 0; i < n; i++) {
    const y = ch * (0.10 + 0.80 * (i / Math.max(1, n - 1)));
    ctx.beginPath();
    if (state.binding_type === "discs") {
      ctx.arc(6.0 * pxPerMm, y, 2.8 * pxPerMm, 0, Math.PI * 2);
      ctx.rect(0, y - 1.6 * pxPerMm, 6.0 * pxPerMm, 3.2 * pxPerMm);
    } else {
      ctx.arc(5.5 * pxPerMm, y, 2.2 * pxPerMm, 0, Math.PI * 2);
    }
    ctx.fill(); ctx.stroke();
  }
  ctx.restore();

  if (andBake) {
    const maxDim = 340;
    const sc = Math.min(1, maxDim / Math.max(cw, ch));
    const tw = Math.max(48, Math.round(cw * sc));
    const th = Math.max(48, Math.round(ch * sc));
    const off = document.createElement("canvas");
    off.width = tw; off.height = th;
    const octx = off.getContext("2d");
    octx.imageSmoothingEnabled = true;
    octx.imageSmoothingQuality = "high";
    octx.fillStyle = imgFill;
    octx.fillRect(0, 0, tw, th);
    octx.drawImage(uploadedImg, dx * sc, dy * sc, dw * sc, dh * sc);
    const rgba = octx.getImageData(0, 0, tw, th).data;
    const rgb = new Uint8Array(tw * th * 3);
    for (let i = 0, j = 0; i < rgba.length; i += 4, j += 3) {
      rgb[j] = rgba[i]; rgb[j + 1] = rgba[i + 1]; rgb[j + 2] = rgba[i + 2];
    }
    let bin = "";
    const chunkSz = 16384;
    for (let i = 0; i < rgb.length; i += chunkSz) {
      bin += String.fromCharCode.apply(null, rgb.subarray(i, Math.min(i + chunkSz, rgb.length)));
    }
    state.img_rgb_b64 = btoa(bin);
    state.img_w = tw; state.img_h = th;
    requestPreview();
  }
}

function autoTrimUploadedImage() {
  if (!uploadedImg) return;
  const c = document.createElement("canvas");
  c.width = uploadedImg.width; c.height = uploadedImg.height;
  const ctx = c.getContext("2d");
  ctx.drawImage(uploadedImg, 0, 0);
  const d = ctx.getImageData(0, 0, c.width, c.height).data;
  const r0 = d[0], g0 = d[1], b0 = d[2];
  let minX = c.width, minY = c.height, maxX = 0, maxY = 0;
  for (let y = 0; y < c.height; y++) {
    for (let x = 0; x < c.width; x++) {
      const k = (y * c.width + x) * 4;
      if (Math.abs(d[k] - r0) + Math.abs(d[k + 1] - g0) + Math.abs(d[k + 2] - b0) > 36) {
        if (x < minX) minX = x; if (x > maxX) maxX = x;
        if (y < minY) minY = y; if (y > maxY) maxY = y;
      }
    }
  }
  if (maxX > minX + 10 && maxY > minY + 10) {
    const tc = document.createElement("canvas");
    tc.width = maxX - minX + 1; tc.height = maxY - minY + 1;
    tc.getContext("2d").drawImage(c, minX, minY, tc.width, tc.height, 0, 0, tc.width, tc.height);
    const trimmed = new Image();
    trimmed.onload = () => { uploadedImg = trimmed; imgPanX = 0; imgPanY = 0; imgZoom = 1.0; document.getElementById("rngZoom").value = 100; document.getElementById("valZoom").textContent = "100%"; drawCropCanvas(true); };
    trimmed.src = tc.toDataURL("image/png");
  }
}

function renderDetectedPalette(list) {
  const box = document.getElementById("palList");
  box.innerHTML = "";
  if (!list || !list.length) return;
  list.forEach(item => {
    const row = document.createElement("div");
    row.className = "pal-item";
    const chk = document.createElement("input");
    chk.type = "checkbox"; chk.checked = !item.hidden;
    chk.title = "Show / Hide color";
    chk.addEventListener("change", () => {
      const s = new Set(state.palette_hidden);
      if (chk.checked) s.delete(item.id); else s.add(item.id);
      state.palette_hidden = Array.from(s);
      requestPreview();
    });
    const col = document.createElement("input");
    col.type = "color"; col.value = item.hex;
    col.addEventListener("input", () => {
      state.palette_overrides[String(item.id)] = col.value;
      requestPreview();
    });
    const lbl = document.createElement("span");
    lbl.style.flex = "1"; lbl.textContent = item.hex.toUpperCase();
    const pct = document.createElement("span");
    pct.className = "pal-pct"; pct.textContent = item.pct + "%";
    const bgBtn = document.createElement("button");
    bgBtn.className = "pal-tag";
    bgBtn.textContent = item.is_bg ? "★ Base" : "Set Base";
    bgBtn.addEventListener("click", () => {
      state.base_color_idx = item.id;
      requestPreview();
    });
    const hSel = document.createElement("select");
    hSel.style.width = "54px"; hSel.style.padding = "2px 3px"; hSel.style.fontSize = "10px";
    hSel.title = "Individual 3D Relief Height (mm)";
    [["auto","Auto"],["0.4","0.4mm"],["0.8","0.8mm"],["1.2","1.2mm"],["1.6","1.6mm"]].forEach(([v, t]) => {
      const o = document.createElement("option"); o.value = v; o.textContent = t; hSel.appendChild(o);
    });
    hSel.value = String(state.palette_heights[String(item.id)] || "auto");
    hSel.disabled = !!item.is_bg;
    hSel.addEventListener("change", () => {
      if (hSel.value === "auto") delete state.palette_heights[String(item.id)];
      else state.palette_heights[String(item.id)] = Number(hSel.value);
      requestPreview();
    });
    row.append(chk, col, lbl, hSel, pct, bgBtn);
    box.appendChild(row);
  });
}

function renderLayerSwaps(swaps) {
  const box = document.getElementById("swapBox");
  if (!swaps || !swaps.length) { box.style.display = "none"; return; }
  box.style.display = "block";
  box.innerHTML = `<div style="font-weight:700;margin-bottom:4px">🔄 M600 Filament Swap Schedule (0.2mm layers):</div>` +
    swaps.map(s => `<div class="swap-row"><span class="swap-dot" style="background:${s.color}"></span><span><b>${s.label}</b> — Z=${s.z_mm} mm (Layer ${s.layer})</span></div>`).join("");
}

function syncUIToState() {
  const uiTab = (state.art_mode === "image") ? (activeArtTab === "ai" ? "ai" : "image") : (activeArtTab === "ai" ? "ai" : state.art_mode);
  document.querySelectorAll("#artSeg button").forEach(b => b.classList.toggle("active", b.dataset.mode === uiTab));
  document.getElementById("paneImage").style.display = uiTab === "image" ? "block" : "none";
  const pAi = document.getElementById("paneAI");
  if (pAi) pAi.style.display = uiTab === "ai" ? "block" : "none";
  document.getElementById("panePattern").style.display = uiTab === "pattern" ? "block" : "none";
  document.getElementById("paneSolid").style.display = uiTab === "solid" ? "block" : "none";
  const ic = document.getElementById("imgControls");
  if (ic) ic.style.display = ((uiTab === "image" || uiTab === "ai") && uploadedImg) ? "block" : "none";
  document.getElementById("btn2dCrop").style.display = (state.art_mode === "image" && uploadedImg) ? "inline-block" : "none";

  document.getElementById("selPreset").value = state.preset;
  document.getElementById("inpW").value = state.cover_w;
  document.getElementById("inpH").value = state.cover_h;
  document.getElementById("inpTh").value = state.cover_thickness;
  document.getElementById("selBinding").value = state.binding_type;
  const sbe = document.getElementById("selBindingEdge");
  if (sbe) sbe.value = state.binding_edge || "left";
  const scp = document.getElementById("selCopies");
  if (scp) scp.value = String(state.cover_copies || 1);
  document.getElementById("discParamsRow").style.display = state.binding_type === "discs" ? "flex" : "none";
  const cpr = document.getElementById("customPitchRow");
  if (cpr) cpr.style.display = state.binding_type === "custom_holes" ? "flex" : "none";
  const icp = document.getElementById("inpCustomPitch");
  if (icp) icp.value = state.custom_pitch || 12.7;
  const ses = document.getElementById("selElasticSlots");
  if (ses) ses.value = state.elastic_slots || "none";
  const eww = document.getElementById("elasticWidthWrap");
  if (eww) eww.style.display = (state.elastic_slots && state.elastic_slots !== "none") ? "block" : "none";
  const rew = document.getElementById("rngElasticW");
  if (rew) rew.value = state.elastic_width_mm || 9;
  const vew = document.getElementById("valElasticW");
  if (vew) vew.textContent = Math.round(state.elastic_width_mm || 9) + " mm";
  document.getElementById("inpDiscs").value = state.num_discs;
  document.getElementById("selPitch").value = String(state.pitch);
  document.getElementById("rngTol").value = state.slot_tolerance;
  document.getElementById("valTol").textContent = (state.slot_tolerance >= 0 ? "+" : "") + Number(state.slot_tolerance).toFixed(2) + " mm";

  document.getElementById("selCoverStyle").value = state.cover_style;
  document.getElementById("reliefWrap").style.display = (state.cover_style === "facedown" || (state.cover_style === "cutout" && state.cutout_target === "all")) ? "none" : "block";
  const cw = document.getElementById("cutoutWrap");
  if (cw) cw.style.display = (state.cover_style === "cutout") ? "block" : "none";
  const cb = document.getElementById("chkCutBridge"); if (cb) cb.checked = state.cutout_auto_bridge !== false;
  const rbw = document.getElementById("rngBridgeW"); if (rbw) rbw.value = state.cutout_bridge_w || 1.8;
  const vbw = document.getElementById("valBridgeW"); if (vbw) vbw.textContent = Number(state.cutout_bridge_w || 1.8).toFixed(1) + " mm";
  const sct = document.getElementById("selCutTarget"); if (sct) sct.value = state.cutout_target || "all";
  const sgd = document.getElementById("selGradDir"); if (sgd) sgd.value = state.cutout_grad_dir || "diag";
  const sbk = document.getElementById("selBacking"); if (sbk) sbk.value = state.backing_preview || "gold";
  const bhw = document.getElementById("backingHexWrap"); if (bhw) bhw.style.display = (state.backing_preview === "custom") ? "block" : "none";
  const cbk = document.getElementById("colBacking"); if (cbk) cbk.value = state.backing_hex || "#eab308";
  const rth = document.getElementById("rngThicken");
  if (rth) rth.value = state.line_thicken_mm || 0;
  const vth = document.getElementById("valThicken");
  if (vth) vth.textContent = "+" + Number(state.line_thicken_mm || 0).toFixed(2) + " mm";
  document.getElementById("rngRelief").value = state.relief_mm;
  document.getElementById("valRelief").textContent = Number(state.relief_mm).toFixed(2) + " mm";
  document.getElementById("chkSpineSafe").checked = !!state.spine_safe_zone;
  document.getElementById("selArtFrame").value = state.art_frame;
  document.getElementById("colArtFrame").value = state.art_frame_hex;
  document.getElementById("chkFrameBorder").checked = !!state.art_frame_border;
  document.getElementById("colFrameCoverBg").value = state.base_hex;
  document.getElementById("frameOptsRow").style.display = state.art_frame !== "full" ? "flex" : "none";
  document.getElementById("selBgTex").value = state.bg_texture;
  document.getElementById("colBgTex").value = state.bg_tex_hex;
  if (state.scatter_type === "custom") state.scatter_type = "none";
  document.getElementById("selScatter").value = state.scatter_type;
  document.getElementById("colScatter").value = state.scatter_hex;
  document.getElementById("selScDens").value = state.scatter_density;
  document.getElementById("scatterOptsRow").style.display = state.scatter_type !== "none" ? "flex" : "none";
  document.getElementById("selTextOrient").value = state.text_orient;
  document.getElementById("chkRainbowDiscs").checked = !!state.disc_rainbow;
  const c2p = document.getElementById("chkDiscTwoPiece");
  if (c2p) c2p.checked = !!state.disc_two_piece;
  const stw = document.getElementById("discSnapTolWrap");
  if (stw) stw.style.display = state.disc_two_piece ? "block" : "none";
  const rst = document.getElementById("rngDiscSnapTol");
  if (rst) rst.value = state.disc_snap_tol || 0.15;
  const vst = document.getElementById("valDiscSnapTol");
  if (vst) vst.textContent = Number(state.disc_snap_tol || 0.15).toFixed(2) + " mm";

  document.getElementById("selPattern").value = state.pattern_id;
  document.getElementById("rngImgC").value = state.img_colors;
  document.getElementById("valImgC").textContent = state.img_colors;
  document.getElementById("inpText").value = state.cover_text;
  document.getElementById("selFont").value = state.font_style;
  document.getElementById("chkHalo").checked = !!state.text_halo;
  document.getElementById("rngCurve").value = state.text_curve;
  document.getElementById("valCurve").textContent = state.text_curve + "°";
  document.getElementById("rngTX").value = state.text_x_pct;
  document.getElementById("valTX").textContent = Math.round(state.text_x_pct) + "%";
  document.getElementById("rngTY").value = state.text_y_pct;
  document.getElementById("valTY").textContent = Math.round(state.text_y_pct) + "%";
  document.getElementById("rngTRot").value = state.text_rot;
  document.getElementById("valTRot").textContent = Math.round(state.text_rot) + "°";
  document.getElementById("rngTSc").value = Math.round(state.text_scale * 100);
  document.getElementById("valTSc").textContent = Math.round(state.text_scale * 100) + "%";

  document.getElementById("colBase").value = state.base_hex;
  document.getElementById("colSolidBase").value = state.base_hex;
  document.getElementById("col1").value = state.c1_hex;
  document.getElementById("col2").value = state.c2_hex;
  document.getElementById("col3").value = state.c3_hex;
  document.getElementById("colText").value = state.text_hex;
  document.getElementById("colSolidText").value = state.text_hex;
  document.getElementById("colDisc").value = state.disc_hex;
  const hd = document.getElementById("hexDisc"); if (hd && document.activeElement !== hd) hd.value = String(state.disc_hex || "#7C3AED").toUpperCase();
  document.getElementById("colDiscAccent").value = state.disc_accent_hex;
  const hda = document.getElementById("hexDiscAccent"); if (hda && document.activeElement !== hda) hda.value = String(state.disc_accent_hex || "#FBBF24").toUpperCase();

  document.getElementById("selDiscDia").value = String(state.disc_dia);
  document.getElementById("selDiscStyle").value = state.disc_style;
  document.getElementById("discAccentRow").style.display = (state.disc_style.startsWith("dual_") || state.disc_two_piece) ? "block" : "none";
  const dcr = document.getElementById("discCustomRow");
  if (dcr) dcr.style.display = state.disc_style === "dual_custom" ? "block" : "none";
  document.getElementById("chkFront").checked = !!state.inc_front;
  document.getElementById("chkBack").checked = !!state.inc_back;
  document.getElementById("chkDiscs").checked = !!state.inc_discs;
  document.getElementById("chkDivider").checked = !!state.inc_divider;
  document.getElementById("chkBookmark").checked = !!state.inc_bookmark;
  document.getElementById("chkPenLoop").checked = !!state.inc_pen_loop;
}

function applyLang() {
  const dict = I18N[state.lang] || I18N.en;
  const isPt = state.lang === "pt";
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const k = el.getAttribute("data-i18n");
    if (dict[k]) el.textContent = dict[k];
  });
  const selP = document.getElementById("selPreset");
  if (selP && selP.options.length) {
    Array.from(selP.options).forEach(o => {
      const v = PRESETS[o.value];
      if (v) o.textContent = `${(isPt && v.pt) ? v.pt : v.name} (${v.w}×${v.h} mm)`;
    });
  }
  const selB = document.getElementById("selBinding");
  if (selB && selB.options.length) {
    const bMap = Object.fromEntries(BINDINGS.map(b => [b.id, b]));
    Array.from(selB.options).forEach(o => {
      const b = bMap[o.value];
      if (b) o.textContent = (isPt && b.pt) ? b.pt : b.en;
    });
  }
  const selS = document.getElementById("selStyle");
  if (selS && selS.options.length && Array.isArray(STYLES)) {
    const sMap = Object.fromEntries(STYLES.map(s => [s.id, s]));
    Array.from(selS.options).forEach(o => {
      const s = sMap[o.value];
      if (s) o.textContent = (isPt && s.pt) ? s.pt : s.en;
    });
  }
  const fSearch = document.getElementById("inpFontSearch");
  if (fSearch && dict.ph_font_search) fSearch.placeholder = dict.ph_font_search;
}

function downloadB64(b64, filename, mime) {
  const bin = atob(b64);
  const arr = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
  const blob = new Blob([arr], { type: mime });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}

let gl3d = null, glProg = null, glGridProg = null, glParts = [], glGridBuf = null, glGridCount = 0;
let lastMeshRef = null, lastTextBBox = null;

function _compileShader(gl, type, src) {
  const sh = gl.createShader(type);
  gl.shaderSource(sh, src);
  gl.compileShader(sh);
  if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
    gl.deleteShader(sh);
    return null;
  }
  return sh;
}

function initGL3D(cv) {
  if (gl3d) return gl3d;
  const gl = cv.getContext("webgl", { antialias: true, alpha: false, depth: true, preserveDrawingBuffer: false })
          || cv.getContext("experimental-webgl", { antialias: true, alpha: false, depth: true });
  if (!gl) return null;

  const vsMesh = `
    attribute vec3 aPos;
    attribute vec3 aNorm;
    uniform mat4 uMVP;
    uniform mat3 uNMat;
    varying vec3 vN;
    varying vec3 vPos;
    void main() {
      vec4 p = uMVP * vec4(aPos, 1.0);
      gl_Position = p;
      vN = normalize(uNMat * aNorm);
      vPos = (uNMat * aPos);
    }
  `;
  const fsMesh = `
    precision mediump float;
    uniform vec3 uColor;
    varying vec3 vN;
    varying vec3 vPos;
    void main() {
      vec3 N = normalize(vN);
      if (!gl_FrontFacing) N = -N;
      vec3 L1 = normalize(vec3(-0.35, 0.48, 0.80));
      vec3 L2 = normalize(vec3(0.55, -0.35, 0.42));
      vec3 V  = vec3(0.0, 0.0, 1.0);
      float diff1 = max(dot(N, L1), 0.0);
      float diff2 = max(dot(N, L2), 0.0);
      vec3 H1 = normalize(L1 + V);
      float spec = pow(max(dot(N, H1), 0.0), 36.0) * 0.24;
      float hemi = 0.5 + 0.5 * N.y;
      vec3 amb = mix(vec3(0.28, 0.30, 0.36), vec3(0.42, 0.45, 0.52), hemi);
      vec3 col = uColor * (amb + diff1 * 0.68 + diff2 * 0.22) + vec3(spec);
      gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
    }
  `;
  const pMesh = gl.createProgram();
  const s1 = _compileShader(gl, gl.VERTEX_SHADER, vsMesh);
  const s2 = _compileShader(gl, gl.FRAGMENT_SHADER, fsMesh);
  if (!s1 || !s2) return null;
  gl.attachShader(pMesh, s1); gl.attachShader(pMesh, s2); gl.linkProgram(pMesh);
  glProg = {
    prog: pMesh,
    aPos: gl.getAttribLocation(pMesh, "aPos"),
    aNorm: gl.getAttribLocation(pMesh, "aNorm"),
    uMVP: gl.getUniformLocation(pMesh, "uMVP"),
    uNMat: gl.getUniformLocation(pMesh, "uNMat"),
    uColor: gl.getUniformLocation(pMesh, "uColor"),
  };

  const vsGrid = `
    attribute vec3 aPos;
    uniform mat4 uMVP;
    void main() { gl_Position = uMVP * vec4(aPos, 1.0); }
  `;
  const fsGrid = `
    precision mediump float;
    uniform vec4 uCol;
    void main() { gl_FragColor = uCol; }
  `;
  const pGrid = gl.createProgram();
  const g1 = _compileShader(gl, gl.VERTEX_SHADER, vsGrid);
  const g2 = _compileShader(gl, gl.FRAGMENT_SHADER, fsGrid);
  if (g1 && g2) {
    gl.attachShader(pGrid, g1); gl.attachShader(pGrid, g2); gl.linkProgram(pGrid);
    glGridProg = {
      prog: pGrid,
      aPos: gl.getAttribLocation(pGrid, "aPos"),
      uMVP: gl.getUniformLocation(pGrid, "uMVP"),
      uCol: gl.getUniformLocation(pGrid, "uCol"),
    };
  }
  gl3d = gl;
  return gl;
}

function uploadMesh3D(gl, data) {
  for (const p of glParts) {
    gl.deleteBuffer(p.vbo);
    gl.deleteBuffer(p.nbo);
  }
  glParts = [];
  if (!data || !data.parts) return;

  for (const part of data.parts) {
    const v = part.v, t = part.t;
    const nTris = (t.length / 3) | 0;
    if (!nTris) continue;
    const pos = new Float32Array(nTris * 9);
    const nrm = new Float32Array(nTris * 9);
    for (let i = 0; i < nTris; i++) {
      const i0 = t[i * 3] * 3, i1 = t[i * 3 + 1] * 3, i2 = t[i * 3 + 2] * 3;
      const ax = v[i0], ay = v[i0 + 1], az = v[i0 + 2];
      const bx = v[i1], by = v[i1 + 1], bz = v[i1 + 2];
      const cx = v[i2], cy = v[i2 + 1], cz = v[i2 + 2];
      const ux = bx - ax, uy = by - ay, uz = bz - az;
      const vx = cx - ax, vy = cy - ay, vz = cz - az;
      let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
      const nl = Math.hypot(nx, ny, nz) || 1.0;
      nx /= nl; ny /= nl; nz /= nl;
      const o = i * 9;
      pos[o] = ax; pos[o+1] = ay; pos[o+2] = az;
      pos[o+3] = bx; pos[o+4] = by; pos[o+5] = bz;
      pos[o+6] = cx; pos[o+7] = cy; pos[o+8] = cz;
      nrm[o] = nx; nrm[o+1] = ny; nrm[o+2] = nz;
      nrm[o+3] = nx; nrm[o+4] = ny; nrm[o+5] = nz;
      nrm[o+6] = nx; nrm[o+7] = ny; nrm[o+8] = nz;
    }
    const vbo = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
    gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
    const nbo = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, nbo);
    gl.bufferData(gl.ARRAY_BUFFER, nrm, gl.STATIC_DRAW);
    const hx = part.color || "#14b8a6";
    const col = [
      (parseInt(hx.slice(1, 3), 16) || 20) / 255,
      (parseInt(hx.slice(3, 5), 16) || 180) / 255,
      (parseInt(hx.slice(5, 7), 16) || 166) / 255,
    ];
    glParts.push({ vbo, nbo, count: nTris * 3, color: col, isArt: !part.name.endsWith("_Base") && part.name !== "BackCover" });
  }

  // Build subtle studio build-plate grid right beneath parts
  if (glGridBuf) { gl.deleteBuffer(glGridBuf); glGridBuf = null; }
  const bed = Math.max(180, Math.min(360, data.bed_mm || 256));
  const half = bed * 0.5;
  const zFloor = (typeof data.z_min === "number" ? data.z_min : -1.0) - 0.35;
  const step = 20;
  const gpts = [];
  for (let x = -half; x <= half + 0.1; x += step) {
    gpts.push(x, -half, zFloor, x, half, zFloor);
  }
  for (let y = -half; y <= half + 0.1; y += step) {
    gpts.push(-half, y, zFloor, half, y, zFloor);
  }
  glGridBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, glGridBuf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(gpts), gl.STATIC_DRAW);
  glGridCount = (gpts.length / 3) | 0;
}

function _mul4(a, b) {
  const out = new Float32Array(16);
  for (let c = 0; c < 4; c++) {
    for (let r = 0; r < 4; r++) {
      out[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
    }
  }
  return out;
}

function draw3D() {
  const cv = document.getElementById("cv3d");
  if (!cv) return;
  const dpr = window.devicePixelRatio || 1;
  const w = cv.clientWidth || 400, h = cv.clientHeight || 360;
  const pw = Math.round(w * dpr), ph = Math.round(h * dpr);
  if (cv.width !== pw || cv.height !== ph) {
    cv.width = pw; cv.height = ph;
  }
  const gl = initGL3D(cv);
  if (!gl || !glProg) return;

  if (mesh3D !== lastMeshRef) {
    uploadMesh3D(gl, mesh3D);
    lastMeshRef = mesh3D;
  }

  gl.viewport(0, 0, pw, ph);
  const dark = document.documentElement.getAttribute("data-theme") === "dark";
  if (dark) gl.clearColor(0.067, 0.098, 0.165, 1.0);
  else gl.clearColor(0.945, 0.961, 0.980, 1.0);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  if (!glParts.length || !mesh3D) return;

  gl.enable(gl.DEPTH_TEST);
  gl.depthFunc(gl.LEQUAL);
  gl.disable(gl.CULL_FACE);

  // Perspective projection + Orbit camera
  const aspect = w / Math.max(1, h);
  const fov = 34 * Math.PI / 180;
  const f = 1.0 / Math.tan(fov * 0.5);
  const radius = Math.max(40, mesh3D.radius || 120);
  const dist = (radius * 2.55) / Math.max(0.35, zoom3d);
  const near = Math.max(1.0, dist * 0.05);
  const far = dist * 8.0 + radius * 4.0;
  const nf = 1.0 / (near - far);
  const proj = new Float32Array([
    f / aspect, 0, 0, 0,
    0, f, 0, 0,
    0, 0, (far + near) * nf, -1,
    0, 0, (2 * far * near) * nf, 0,
  ]);

  const cx = Math.cos(rotX), sx = Math.sin(rotX);
  const cy = Math.cos(rotY), sy = Math.sin(rotY);
  // Rotate around Y then X, then translate by -dist along Z
  const rotMat = new Float32Array([
    cy,       sx * sy,  -cx * sy, 0,
    0,        cx,        sx,      0,
    sy,      -sx * cy,   cx * cy, 0,
    0,        0,        -dist,    1,
  ]);
  const mvp = _mul4(proj, rotMat);
  const nmat = new Float32Array([
    rotMat[0], rotMat[1], rotMat[2],
    rotMat[4], rotMat[5], rotMat[6],
    rotMat[8], rotMat[9], rotMat[10],
  ]);

  // 1. Draw subtle studio build-plate grid
  if (glGridProg && glGridBuf && glGridCount > 0) {
    gl.useProgram(glGridProg.prog);
    gl.uniformMatrix4fv(glGridProg.uMVP, false, mvp);
    gl.uniform4fv(glGridProg.uCol, dark ? [0.24, 0.30, 0.42, 0.55] : [0.76, 0.81, 0.88, 0.80]);
    gl.bindBuffer(gl.ARRAY_BUFFER, glGridBuf);
    gl.enableVertexAttribArray(glGridProg.aPos);
    gl.vertexAttribPointer(glGridProg.aPos, 3, gl.FLOAT, false, 0, 0);
    gl.drawArrays(gl.LINES, 0, glGridCount);
  }

  // 2. Draw all 3D parts with hardware Z-buffer & polygon offset (zero Z-fighting)
  gl.useProgram(glProg.prog);
  gl.uniformMatrix4fv(glProg.uMVP, false, mvp);
  gl.uniformMatrix3fv(glProg.uNMat, false, nmat);
  gl.enable(gl.POLYGON_OFFSET_FILL);

  for (const part of glParts) {
    gl.polygonOffset(part.isArt ? -1.0 : 1.0, part.isArt ? -1.0 : 1.0);
    gl.uniform3fv(glProg.uColor, part.color);
    gl.bindBuffer(gl.ARRAY_BUFFER, part.vbo);
    gl.enableVertexAttribArray(glProg.aPos);
    gl.vertexAttribPointer(glProg.aPos, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, part.nbo);
    gl.enableVertexAttribArray(glProg.aNorm);
    gl.vertexAttribPointer(glProg.aNorm, 3, gl.FLOAT, false, 0, 0);
    gl.drawArrays(gl.TRIANGLES, 0, part.count);
  }
  gl.disable(gl.POLYGON_OFFSET_FILL);
}

function tickSpin() {
  if (!autoSpin) return;
  rotY += 0.014;
  draw3D();
  spinRaf = requestAnimationFrame(tickSpin);
}

window.__onHostMessage = function(raw) {
  let msg = raw;
  if (typeof raw === "string") { try { msg = JSON.parse(raw); } catch (e) { return; } }
  if (!msg || typeof msg !== "object") return;
  if (msg.type === "printer_info" && msg.bed_mm) {
    state.bed_mm = msg.bed_mm;
    document.getElementById("stPrinter").textContent = (msg.printer_name || "OrcaSlicer") + " · " + msg.bed_mm + " mm";
    requestPreview();
    return;
  }
  if (msg.type === "system_fonts" && Array.isArray(msg.fonts) && msg.fonts.length) {
    window.__allSysFonts = msg.fonts;
    if (typeof window.renderFontList === "function") window.renderFontList();
    return;
  }
  if (msg.type === "preview_result") {
    previewInFlight = false;
    clearTimeout(previewGuardTimer);
    if (previewQueued) {
      previewQueued = false;
      setTimeout(() => { if (!previewInFlight) _firePreviewNow(); }, 40);
    }
  }
  if (msg.type === "preview_result" && msg.data && msg.data.ok) {
    const d = msg.data;
    if (d.preview_png) {
      const im = document.getElementById("img2d");
      im.onload = () => drawEditOverlay();
      im.src = d.preview_png;
      if (cropViewMode === "cover") im.style.display = "block";
    }
    if (d.preview_3d) {
      mesh3DPlate = d.preview_3d;
      mesh3DAssembled = d.preview_3d_assembled || d.preview_3d;
      mesh3D = (mesh3DMode === "assembled") ? mesh3DAssembled : mesh3DPlate;
      draw3D();
    }
    if (state.art_mode === "image") renderDetectedPalette(d.detected_palette || []);
    renderLayerSwaps(d.layer_swaps || []);

    const qa = d.qa || {};
    const m = d.meta || {};
    lastTextBBox = m.text_bbox || null;
    const qaBarEl = document.getElementById("qaBar");
    let qaMsg = `✓ Passed all checks: ${qa.parts || 1} closed parts · 0 overlaps · ${qa.open_edges || 0} open edges · ${qa.holes_open || 0}/${qa.holes_total || 0} open holes`;
    const cqEl = document.getElementById("cutoutQaHint");
      if (cqEl) {
        if (state.cover_style === "cutout") {
          const tpl = (I18N[state.lang] && I18N[state.lang].cut_qa_ok) || "Bridges added: {b} · Floating islands: {i}";
          cqEl.textContent = tpl.replace("{b}", qa.cutout_bridges || 0).replace("{i}", qa.cutout_islands || 0);
        } else { cqEl.textContent = ""; }
      }
      if (qa.thin_line_warning) {
      qaMsg += ` · ⚠️ ${qa.thin_line_pct || 0}% thin details (<0.38mm) — increase Thicken Lines`;
      if (qaBarEl) qaBarEl.classList.add("warn");
    } else if (qaBarEl) {
      qaBarEl.classList.remove("warn");
    }
    document.getElementById("qaText").textContent = qaMsg;
    document.getElementById("qaTime").textContent = `${d.elapsed_ms || 0} ms`;
    document.getElementById("stDims").textContent = `${m.cover_w}×${m.cover_h} mm · ${m.holes_count} holes`;
    document.getElementById("stPla").textContent = `~${m.grams_pla} g PLA · ~${m.est_min} min`;
    const oeEl = document.getElementById("stManifold");
    oeEl.textContent = d.open_edges === 0 ? "0 Open Edges ✓" : `${d.open_edges} Open Edges`;
    oeEl.className = "pill " + (d.open_edges === 0 ? "ok" : "warn");
    const bedEl = document.getElementById("stBed");
    bedEl.textContent = m.fits_bed ? `Bed ${m.bed_mm} mm ✓` : `Exceeds ${m.bed_mm} mm!`;
    bedEl.className = "pill " + (m.fits_bed ? "ok" : "warn");
  }
  if (msg.type === "ai_config_result" && msg.data) {
    const c = msg.data;
    window.__aiCfg = c;
    const badge = document.getElementById("aiActiveBadge");
    const hint = document.getElementById("aiConfigHint");
    const shortNames = {
      pollinations: "Pollinations",
      cloudflare: "Cloudflare AI",
      huggingface: "HF FLUX.1",
      gemini: "Gemini Image",
      openai: "OpenAI",
      ollama_image: "Local Image"
    };
    const defM = {
      pollinations: "flux",
      cloudflare: "flux-1-schnell",
      huggingface: "FLUX.1-schnell",
      gemini: "gemini-2.5-flash-image",
      openai: "gpt-image-1",
      ollama_image: "x/z-image-turbo"
    };
    const pv = c.ai_provider || "cloudflare";
    let mName = (c.ai_model || "").trim() || defM[pv] || "";
    if (mName.includes("/")) mName = mName.split("/").pop();
    const ready = pv.startsWith("ollama") || (pv === "cloudflare" ? (!!c.has_api_key && !!c.has_account_id) : !!c.has_api_key);
    const suffix = ready ? "" : (pv === "cloudflare" ? " (Set ID+Token)" : " (No Key)");
    if (badge) badge.textContent = (ready ? "⚡ " : "🔑 ") + (shortNames[pv] || pv) + (mName ? " · " + mName : "") + suffix;
    if (hint) hint.style.display = ready ? "none" : "block";
    return;
  }
  if (msg.type === "ai_cover_result") {
    const d = msg.data || {};
    const btnGen = document.getElementById("btnAiGen");
    const st = document.getElementById("aiStatus");
    if (btnGen) { btnGen.disabled = false; btnGen.textContent = "✨ Generate Cover"; }
    if (d.ok && d.data_url) {
      const im = new Image();
      im.onload = () => {
        let finalImg = im;
        const trimPct = Number(d.trim_bottom_pct || 0);
        if (trimPct > 0 && trimPct < 0.2 && im.width > 64 && im.height > 64) {
          const keepH = Math.max(64, Math.round(im.height * (1 - trimPct)));
          const tc = document.createElement("canvas");
          tc.width = im.width; tc.height = keepH;
          tc.getContext("2d").drawImage(im, 0, 0, im.width, keepH, 0, 0, im.width, keepH);
          finalImg = tc;
        }
        uploadedImg = finalImg;
        imgZoom = 1.0; imgPanX = 0; imgPanY = 0;
        state.palette_overrides = {}; state.palette_heights = {}; state.palette_hidden = []; state.base_color_idx = -1;
        const palSel = document.getElementById("selAiPalette");
        state.img_colors = (palSel && palSel.value === "bw2") ? 2 : 4;
        state.art_mode = "image";
        if (["PLANNER\n2027", "AGENDA\n2027", "STUDIO\nNOTES", "MY NOTES", "MATH"].includes(String(state.cover_text || "").trim())) {
          state.cover_text = "";
        }
        document.getElementById("imgControls").style.display = "block";
        document.getElementById("rngZoom").value = 100;
        document.getElementById("valZoom").textContent = "100%";
        const dropEl = document.getElementById("dropImg");
        if (dropEl) dropEl.textContent = `✨ AI Cover (${d.kind === "svg" ? "Vector SVG" : "Raster"} · ${im.width}×${im.height})`;
        if (st) { st.style.display = "block"; st.style.color = "var(--ok)"; st.textContent = "✅ " + (d.note || "AI Cover loaded! Adjust colors or click Export .3MF."); }
        syncUIToState();
        drawCropCanvas(true);
        showToast("✨ AI Cover generated & vectorized!");
      };
      im.onerror = () => {
        if (st) { st.style.display = "block"; st.style.color = "var(--warn)"; st.textContent = "⚠️ Generated image could not be decoded. Try regenerating."; }
      };
      im.src = d.data_url;
    } else {
      if (st) { st.style.display = "block"; st.style.color = "var(--warn)"; st.textContent = "⚠️ " + (d.error || "AI generation failed."); }
    }
    return;
  }
  if (msg.type === "export_result" && msg.data && msg.data.ok) {
    const d = msg.data;
    const dict = I18N[state.lang] || I18N.en;
    if (msg.saved_path) {
      showToast("✅ " + msg.saved_path);
    } else if (msg.format === "svg" && d.b64_svg) {
      downloadB64(d.b64_svg, (d.filename || "notebook.3mf").replace(/\.3mf$/i, ".svg"), "image/svg+xml");
      showToast(dict.toast_svg);
    } else if (msg.format === "stl" && d.b64_stl) {
      downloadB64(d.b64_stl, (d.filename || "notebook.3mf").replace(/\.3mf$/i, ".stl"), "application/octet-stream");
      showToast(dict.toast_stl);
    } else if (d.b64_3mf) {
      downloadB64(d.b64_3mf, d.filename || "orca_notebook.3mf", "model/3mf");
      showToast(msg.is_fittest ? dict.toast_fit : dict.toast_3mf);
    }
  }
};


// --- Interactive 2D Cover Editor (Move / Resize / Rotate Text & Free Elements) ---
let showEditHandles = true;
let selectedObj = null; // { type: "text" } | { type: "free", idx: number } | null
let dragMode = null; // "move" | "resize" | "rotate"
let dragStart = null;

function getCoverRectOnOverlay() {
  const im = document.getElementById("img2d");
  const ov = document.getElementById("editOverlay");
  const wrap = document.getElementById("covWrap");
  if (!im || !ov || !wrap || im.style.display === "none" || !im.clientWidth || !im.clientHeight) {
    if (ov) { ov.width = 0; ov.height = 0; }
    return null;
  }
  const wr = wrap.getBoundingClientRect();
  const ir = im.getBoundingClientRect();
  ov.style.left = (ir.left - wr.left) + "px";
  ov.style.top = (ir.top - wr.top) + "px";
  ov.style.width = ir.width + "px";
  ov.style.height = ir.height + "px";
  if (ov.width !== Math.round(ir.width) || ov.height !== Math.round(ir.height)) {
    ov.width = Math.round(ir.width);
    ov.height = Math.round(ir.height);
  }
  // Match backend preview padding (pw=360, ph=440, margin=22)
  const w = state.cover_w, h = state.cover_h;
  const ringPad = (state.binding_type === "discs") ? state.disc_dia * 0.55 : 10.0;
  const be = state.binding_edge || "left";
  const extraL = (be === "left") ? ringPad : 6.0;
  const extraR = (be === "right") ? ringPad : 6.0;
  const extraT = (be === "top") ? ringPad : 5.0;
  const totalW = w + extraL + extraR;
  const sc = Math.min((360 - 44) / totalW, (440 - 44) / (h + extraT + 5));
  const x0 = -w * 0.5 - extraL - ((360 / sc) - totalW) * 0.5;
  const y0 = h * 0.5 + extraT + ((440 / sc) - (h + extraT)) * 0.5;
  const rx = ov.width / 360.0, ry = ov.height / 440.0;
  const left = ((-w * 0.5) - x0) * sc * rx;
  const top = (y0 - h * 0.5) * sc * ry;
  const cw = w * sc * rx;
  const ch = h * sc * ry;
  return { left, top, cw, ch, pxPerMm: sc * rx };
}

function getItemBox(item, rect) {
  if (item.type === "text") {
    const cx = rect.left + ((lastTextBBox ? lastTextBBox.cx_pct : state.text_x_pct) / 100.0) * rect.cw;
    const cy = rect.top + ((lastTextBBox ? lastTextBBox.cy_pct : state.text_y_pct) / 100.0) * rect.ch;
    const bw = lastTextBBox
      ? Math.max(44, (lastTextBBox.w_mm + 8.0) * rect.pxPerMm)
      : Math.max(44, rect.cw * 0.56 * state.text_scale);
    const bh = lastTextBBox
      ? Math.max(26, (lastTextBBox.h_mm + 7.0) * rect.pxPerMm)
      : Math.max(26, rect.ch * 0.20 * state.text_scale);
    return { cx, cy, hw: bw * 0.5, hh: bh * 0.5, rot: state.text_rot || 0 };
  }
  const fe = state.free_elements[item.idx];
  if (!fe) return null;
  const cx = rect.left + (fe.x_pct / 100.0) * rect.cw;
  const cy = rect.top + (fe.y_pct / 100.0) * rect.ch;
  const half = Math.max(12, fe.size_mm * 0.5 * rect.pxPerMm);
  return { cx, cy, hw: half, hh: half, rot: fe.rot || 0 };
}

function updateSelHud() {
  const hud = document.getElementById("selHud");
  if (!hud) return;
  if (!selectedObj || !showEditHandles || cropViewMode !== "cover") {
    hud.style.display = "none"; return;
  }
  hud.style.display = "flex";
  const col = document.getElementById("hudCol");
  const sz = document.getElementById("hudSize");
  const rot = document.getElementById("hudRot");
  const dup = document.getElementById("hudDup");
  const del = document.getElementById("hudDel");
  if (selectedObj.type === "text") {
    document.getElementById("selTitle").textContent = "✍️ Text";
    col.value = state.text_hex;
    sz.min = 30; sz.max = 175; sz.value = Math.round(state.text_scale * 100);
    rot.value = Math.round(state.text_rot || 0);
    dup.style.display = "none"; del.style.display = "inline-block";
  } else {
    const fe = state.free_elements[selectedObj.idx];
    if (!fe) { hud.style.display = "none"; return; }
    document.getElementById("selTitle").textContent = "✨ " + (fe.label || fe.kind);
    col.value = fe.color || "#ec4899";
    sz.min = 8; sz.max = 95; sz.value = Math.round(fe.size_mm);
    rot.value = Math.round(fe.rot || 0);
    dup.style.display = "inline-block"; del.style.display = "inline-block";
  }
}

function drawEditOverlay() {
  const ov = document.getElementById("editOverlay");
  if (!ov) return;
  const rect = getCoverRectOnOverlay();
  if (!rect) return;
  const ctx = ov.getContext("2d");
  ctx.clearRect(0, 0, ov.width, ov.height);
  ov.style.pointerEvents = (showEditHandles && cropViewMode === "cover") ? "auto" : "none";
  if (!showEditHandles || cropViewMode !== "cover") { updateSelHud(); return; }

  const items = [];
  if (state.cover_text && state.cover_text.trim()) items.push({ type: "text" });
  state.free_elements.forEach((_, idx) => items.push({ type: "free", idx }));

  for (const it of items) {
    const box = getItemBox(it, rect);
    if (!box) continue;
    const isSel = selectedObj && selectedObj.type === it.type && selectedObj.idx === it.idx;
    ctx.save();
    ctx.translate(box.cx, box.cy);
    ctx.rotate((box.rot || 0) * Math.PI / 180);
    ctx.strokeStyle = isSel ? "#db2777" : "rgba(219,39,119,0.42)";
    ctx.lineWidth = isSel ? 2 : 1.2;
    ctx.setLineDash(isSel ? [] : [4, 3]);
    ctx.strokeRect(-box.hw, -box.hh, box.hw * 2, box.hh * 2);
    ctx.setLineDash([]);
    if (isSel) {
      // Corner resize handle (bottom-right)
      ctx.fillStyle = "#db2777";
      ctx.beginPath(); ctx.arc(box.hw, box.hh, 6, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.5; ctx.stroke();
      // Top rotate handle
      ctx.beginPath(); ctx.moveTo(0, -box.hh); ctx.lineTo(0, -box.hh - 14); ctx.strokeStyle = "#0d9488"; ctx.stroke();
      ctx.fillStyle = "#0d9488";
      ctx.beginPath(); ctx.arc(0, -box.hh - 16, 6, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "#fff"; ctx.stroke();
    }
    ctx.restore();
  }
  updateSelHud();
}

function init() {
  const fillSel = (id, arr, fn) => {
    const el = document.getElementById(id);
    arr.forEach(item => { const o = document.createElement("option"); fn(o, item); el.appendChild(o); });
  };
  fillSel("selPreset", Object.entries(PRESETS), (o, [k, v]) => { o.value = k; o.textContent = `${v.name} (${v.w}×${v.h} mm)`; });
  fillSel("selBinding", BINDINGS, (o, b) => { o.value = b.id; o.textContent = b.en; });
  fillSel("selCoverStyle", STYLES, (o, s) => { o.value = s.id; o.textContent = s.en; });
  fillSel("selPattern", PATTERNS, (o, p) => { o.value = p.id; o.textContent = p.en; });
  fillSel("selDiscStyle", DISC_STYLES, (o, d) => { o.value = d.id; o.textContent = d.en; });
  fillSel("selArtFrame", ART_FRAMES, (o, f) => { o.value = f.id; o.textContent = f.en; });
  fillSel("selBgTex", BG_TEXTURES, (o, t) => { o.value = t.id; o.textContent = t.en; });
  fillSel("selScatter", SCATTER_TYPES, (o, s) => { o.value = s.id; o.textContent = s.en; });

  document.querySelectorAll("#artSeg button").forEach(btn => {
    btn.addEventListener("click", () => {
      pushUndo();
      activeArtTab = btn.dataset.mode;
      if (btn.dataset.mode === "ai") {
        if (uploadedImg) state.art_mode = "image";
        syncUIToState();
      } else {
        state.art_mode = btn.dataset.mode;
        syncUIToState(); requestPreview();
      }
    });
  });

  const bind = (id, key, parseFn, evt = "change") => {
    const el = document.getElementById(id);
    if (!el) return;
    el.addEventListener(evt, () => {
      pushUndo();
      state[key] = parseFn(el);
      syncUIToState(); requestPreview();
    });
  };
  document.getElementById("selPreset").addEventListener("change", e => {
    pushUndo();
    const k = e.target.value, p = PRESETS[k];
    state.preset = k;
    if (p && k !== "custom") { state.cover_w = p.w; state.cover_h = p.h; state.num_discs = p.discs; state.pitch = p.pitch; state.corner_r = p.corner; state.binding_edge = p.edge || "left"; }
    syncUIToState(); if (uploadedImg) drawCropCanvas(true); else requestPreview();
  });
  bind("inpW", "cover_w", el => Number(el.value));
  bind("inpH", "cover_h", el => Number(el.value));
  bind("inpTh", "cover_thickness", el => Number(el.value));
  bind("selBinding", "binding_type", el => el.value);
  bind("selBindingEdge", "binding_edge", el => el.value);
  bind("selCopies", "cover_copies", el => Number(el.value));
  const bAsm = document.getElementById("btn3dAsm");
  const bPlt = document.getElementById("btn3dPlate");
  if (bAsm && bPlt) {
    bAsm.addEventListener("click", () => {
      mesh3DMode = "assembled";
      bAsm.classList.add("active"); bPlt.classList.remove("active");
      if (mesh3DAssembled) { mesh3D = mesh3DAssembled; draw3D(); }
    });
    bPlt.addEventListener("click", () => {
      mesh3DMode = "plate";
      bPlt.classList.add("active"); bAsm.classList.remove("active");
      if (mesh3DPlate) { mesh3D = mesh3DPlate; draw3D(); }
    });
  }
  bind("inpDiscs", "num_discs", el => Number(el.value));
  bind("selPitch", "pitch", el => Number(el.value));
  bind("rngTol", "slot_tolerance", el => Number(el.value), "input");

  ["chkCutBridge", "rngBridgeW", "selCutTarget", "selGradDir", "selBacking", "colBacking"].forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    el.addEventListener(el.type === "range" || el.type === "color" ? "input" : "change", e => {
      pushUndo();
      if (id === "chkCutBridge") state.cutout_auto_bridge = e.target.checked;
      else if (id === "rngBridgeW") { state.cutout_bridge_w = parseFloat(e.target.value); document.getElementById("valBridgeW").textContent = state.cutout_bridge_w.toFixed(1) + " mm"; }
      else if (id === "selCutTarget") state.cutout_target = e.target.value;
      else if (id === "selGradDir") state.cutout_grad_dir = e.target.value;
      else if (id === "selBacking") state.backing_preview = e.target.value;
      else if (id === "colBacking") state.backing_hex = e.target.value;
      syncUIToState();
      requestPreview();
    });
  });

    bind("selCoverStyle", "cover_style", el => el.value);
  bind("rngRelief", "relief_mm", el => Number(el.value), "input");
  bind("selPattern", "pattern_id", el => el.value);
  bind("rngImgC", "img_colors", el => { state.palette_overrides = {}; state.palette_heights = {}; state.palette_hidden = []; state.base_color_idx = -1; return Number(el.value); });
  bind("inpText", "cover_text", el => el.value, "input");
  bind("selFont", "font_style", el => el.value);
  const BUILTIN_FONTS = [
    { value: "playful", label: "Playful Rounded" },
    { value: "serif", label: "Classic Serif" },
    { value: "clean", label: "Modern Clean" }
  ];
  window.renderFontList = function() {
    const sel = document.getElementById("selFont");
    if (!sel) return;
    const fInp = document.getElementById("inpFontSearch");
    const q = ((fInp && fInp.value) || "").trim().toLowerCase();
    const curVal = state.font_style || sel.value || "playful";
    sel.innerHTML = "";
    BUILTIN_FONTS.forEach(bf => {
      if (!q || bf.label.toLowerCase().includes(q) || bf.value === curVal) {
        const o = document.createElement("option");
        o.value = bf.value; o.textContent = bf.label;
        sel.appendChild(o);
      }
    });
    const sys = Array.isArray(window.__allSysFonts) ? window.__allSysFonts : [];
    if (sys.length) {
      const matched = q ? sys.filter(f => f.label.toLowerCase().includes(q) || f.path === curVal) : sys;
      const grp = document.createElement("optgroup");
      grp.setAttribute("data-sys", "1");
      grp.label = q ? `🖥️ System Fonts (${matched.length} / ${sys.length})` : `🖥️ System Fonts (${sys.length})`;
      matched.forEach(f => {
        const o = document.createElement("option");
        o.value = f.path; o.textContent = f.label;
        grp.appendChild(o);
      });
      sel.appendChild(grp);
    }
    sel.value = curVal;
    if (sel.value !== curVal && sel.options.length) {
      sel.selectedIndex = 0;
    }
  };
  const inpFS = document.getElementById("inpFontSearch");
  if (inpFS) inpFS.addEventListener("input", () => window.renderFontList());
  bind("chkHalo", "text_halo", el => el.checked);
  bind("rngCurve", "text_curve", el => Number(el.value), "input");
  bind("rngTY", "text_y_pct", el => Number(el.value), "input");
  bind("rngTSc", "text_scale", el => Number(el.value) / 100.0, "input");
  bind("colBase", "base_hex", el => el.value, "input");
  bind("colSolidBase", "base_hex", el => el.value, "input");
  bind("col1", "c1_hex", el => el.value, "input");
  bind("col2", "c2_hex", el => el.value, "input");
  bind("col3", "c3_hex", el => el.value, "input");
  bind("colText", "text_hex", el => el.value, "input");
  bind("colSolidText", "text_hex", el => el.value, "input");
  bind("colDisc", "disc_hex", el => {
    const hd = document.getElementById("hexDisc"); if (hd) hd.value = String(el.value).toUpperCase();
    return el.value;
  }, "input");
  bind("colDiscAccent", "disc_accent_hex", el => {
    const hda = document.getElementById("hexDiscAccent"); if (hda) hda.value = String(el.value).toUpperCase();
    return el.value;
  }, "input");
  const wireHexInput = (inpId, colId, stateKey) => {
    const el = document.getElementById(inpId);
    if (!el) return;
    el.addEventListener("input", () => {
      let v = el.value.trim();
      if (v && !v.startsWith("#")) v = "#" + v;
      if (/^#[0-9a-fA-F]{6}$/.test(v)) {
        state[stateKey] = v.toLowerCase();
        const cp = document.getElementById(colId);
        if (cp) cp.value = v.toLowerCase();
        requestPreview();
      }
    });
  };
  wireHexInput("hexDisc", "colDisc", "disc_hex");
  wireHexInput("hexDiscAccent", "colDiscAccent", "disc_accent_hex");
  bind("selDiscDia", "disc_dia", el => Number(el.value));
  bind("selDiscStyle", "disc_style", el => el.value);
  bind("chkFront", "inc_front", el => el.checked);
  bind("chkBack", "inc_back", el => el.checked);
  bind("chkDiscs", "inc_discs", el => el.checked);
  bind("chkDivider", "inc_divider", el => el.checked);
  bind("chkBookmark", "inc_bookmark", el => el.checked);
  bind("chkPenLoop", "inc_pen_loop", el => el.checked);
  bind("chkSpineSafe", "spine_safe_zone", el => el.checked);
  bind("selArtFrame", "art_frame", el => el.value);
  bind("colArtFrame", "art_frame_hex", el => el.value, "input");
  bind("chkFrameBorder", "art_frame_border", el => el.checked);
  bind("colFrameCoverBg", "base_hex", el => el.value, "input");
  bind("selBgTex", "bg_texture", el => el.value);
  bind("colBgTex", "bg_tex_hex", el => el.value, "input");
  bind("selScatter", "scatter_type", el => el.value);
  bind("colScatter", "scatter_hex", el => el.value, "input");
  bind("selScDens", "scatter_density", el => el.value);
  bind("selTextOrient", "text_orient", el => el.value);
  bind("chkRainbowDiscs", "disc_rainbow", el => el.checked);
  bind("inpCustomPitch", "custom_pitch", el => Number(el.value));
  bind("selElasticSlots", "elastic_slots", el => el.value);
  bind("rngElasticW", "elastic_width_mm", el => Number(el.value), "input");
  bind("rngThicken", "line_thicken_mm", el => Number(el.value), "input");
  bind("chkDiscTwoPiece", "disc_two_piece", el => el.checked);
  bind("rngDiscSnapTol", "disc_snap_tol", el => Number(el.value), "input");

  // --- AI Cover Studio (uses native OrcaSlicer Plugin Configuration) ---
  const selAiPre = document.getElementById("selAiPreset");
  const inpAiSubj = document.getElementById("inpAiSubject");
  const inpAiPrompt = document.getElementById("inpAiPrompt");
  let aiPromptEdited = false;

  if (selAiPre && typeof AI_PROMPT_PRESETS === "object") {
    Object.entries(AI_PROMPT_PRESETS).forEach(([k, v]) => {
      const o = document.createElement("option");
      o.value = k; o.textContent = v.label || k;
      selAiPre.appendChild(o);
    });
  }

  const selAiPal = document.getElementById("selAiPalette");
  const aiPromptDet = document.getElementById("aiPromptDetails");
  const buildAiPrompt = (forceReset = false) => {
    const pKey = (selAiPre && selAiPre.value) || "botanical";
    const palMode = (selAiPal && selAiPal.value) || "ams4";
    const preset = (AI_PROMPT_PRESETS && AI_PROMPT_PRESETS[pKey]) || { template: "{subject}", placeholder: "" };
    if (inpAiSubj && preset.placeholder) inpAiSubj.placeholder = preset.placeholder;
    if (pKey === "custom") {
      if (aiPromptDet) aiPromptDet.open = true;
      if (forceReset) {
        if (inpAiPrompt && !aiPromptEdited) inpAiPrompt.value = (inpAiSubj && inpAiSubj.value.trim()) || "";
      } else if (!aiPromptEdited && inpAiPrompt) {
        inpAiPrompt.value = (inpAiSubj && inpAiSubj.value.trim()) || "";
      }
      return;
    }
    const subj = (inpAiSubj && inpAiSubj.value.trim()) || (preset.placeholder || "botanical floral pattern").replace(/^e\.g\.\s*/i, "");
    const tpl = String((palMode === "bw2" ? preset.template_bw : preset.template) || preset.template || "{subject}");
    if (!aiPromptEdited || forceReset) {
      if (inpAiPrompt) inpAiPrompt.value = tpl.replace("{subject}", subj);
      if (forceReset) aiPromptEdited = false;
    }
  };
  buildAiPrompt(true);

  if (selAiPre) selAiPre.addEventListener("change", () => {
    if (selAiPre.value === "custom") {
      if (aiPromptDet) aiPromptDet.open = true;
      if (inpAiPrompt && !aiPromptEdited) inpAiPrompt.value = (inpAiSubj && inpAiSubj.value.trim()) || "";
      if (inpAiPrompt) inpAiPrompt.focus();
    } else {
      buildAiPrompt(true);
    }
  });
  if (selAiPal) selAiPal.addEventListener("change", () => {
    if (selAiPre && selAiPre.value !== "custom") buildAiPrompt(true);
  });
  if (inpAiSubj) inpAiSubj.addEventListener("input", () => buildAiPrompt(false));
  if (inpAiPrompt) inpAiPrompt.addEventListener("input", () => { aiPromptEdited = true; });

  const btnResetP = document.getElementById("btnAiResetPrompt");
  if (btnResetP) btnResetP.addEventListener("click", () => { buildAiPrompt(true); showToast("↺ Prompt reset to 3D-print template"); });

  const btnCopyP = document.getElementById("btnAiCopyPrompt");
  if (btnCopyP) btnCopyP.addEventListener("click", () => {
    const txt = (inpAiPrompt && inpAiPrompt.value.trim()) || "";
    if (!txt) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(() => showToast("📋 3D-print prompt copied!")).catch(() => showToast("📋 Open 'Edit Full Prompt' above to copy"));
    } else {
      showToast("📋 Open 'Edit Full Prompt' above to copy");
    }
  });

  const btnRefAi = document.getElementById("btnRefreshAiCfg");
  if (btnRefAi) btnRefAi.addEventListener("click", () => {
    sendHost({ action: "get_ai_config" });
    showToast("🔄 Synced with OrcaSlicer Plugin Configuration");
  });

  const btnAiGen = document.getElementById("btnAiGen");
  if (btnAiGen) btnAiGen.addEventListener("click", () => {
    const pKey = (selAiPre && selAiPre.value) || "botanical";
    const subjTxt = (inpAiSubj && inpAiSubj.value.trim()) || "";
    const promptTxt = (inpAiPrompt && inpAiPrompt.value.trim()) || "";
    const st = document.getElementById("aiStatus");
    if (pKey === "custom" || aiPromptEdited) {
      if (!promptTxt) {
        if (st) { st.style.display = "block"; st.style.color = "var(--warn)"; st.textContent = "⚠️ Paste or type your custom prompt below first."; }
        if (aiPromptDet) aiPromptDet.open = true;
        if (inpAiPrompt) inpAiPrompt.focus();
        return;
      }
    } else if (!subjTxt) {
      if (st) { st.style.display = "block"; st.style.color = "var(--warn)"; st.textContent = "⚠️ Type a Subject / Theme first (or switch to Custom Prompt)."; }
      if (inpAiSubj) inpAiSubj.focus();
      return;
    }
    if (!promptTxt) {
      if (st) { st.style.display = "block"; st.style.color = "var(--warn)"; st.textContent = "⚠️ Enter a subject or prompt first."; }
      return;
    }
    btnAiGen.disabled = true; btnAiGen.textContent = "⏳ Generating...";
    if (st) { st.style.display = "block"; st.style.color = "var(--muted)"; st.textContent = "⏳ Generating 3D-printable cover art (may take 10–40s)..."; }
    sendHost({ action: "ai_generate_cover", prompt: promptTxt });
  });

  // Sync AI & Export config from OrcaSlicer's native Plugin Configuration on startup
  setTimeout(() => sendHost({ action: "get_ai_config" }), 120);

  const RECIPES = {
    floral_cream:  { art_mode: "pattern", pattern_id: "botanical", cover_style: "facedown", base_hex: "#fef3c7", c1_hex: "#f472b6", c2_hex: "#facc15", c3_hex: "#4ade80", text_hex: "#9d174d", disc_hex: "#ec4899", cover_text: "AGENDA\n2027", text_curve: 0 },
    snoopy_relief: { art_mode: "pattern", pattern_id: "hearts", cover_style: "smart_relief", relief_mm: 0.8, base_hex: "#fef0e0", c1_hex: "#18181b", c2_hex: "#facc15", c3_hex: "#ec4899", text_hex: "#e11d48", disc_hex: "#ec4899", cover_text: "JAZMÍN", text_curve: 22 },
    candy_stripes: { art_mode: "pattern", pattern_id: "stripes", cover_style: "facedown", base_hex: "#fbcfe8", c1_hex: "#be185d", c2_hex: "#ffffff", c3_hex: "#f472b6", text_hex: "#1e3a8a", disc_hex: "#be185d", cover_text: "JOURNAL\nGIRL!!", text_curve: 15 },
    celestial:     { art_mode: "pattern", pattern_id: "celestial", cover_style: "facedown", base_hex: "#1e1b4b", c1_hex: "#a78bfa", c2_hex: "#fbbf24", c3_hex: "#f8fafc", text_hex: "#fef08a", disc_hex: "#7c3aed", disc_style: "dual_celestial", cover_text: "PLANNER\n2027", text_curve: 0 },
    bauhaus:       { art_mode: "pattern", pattern_id: "bauhaus", cover_style: "embossed", base_hex: "#f8fafc", c1_hex: "#ef4444", c2_hex: "#eab308", c3_hex: "#2563eb", text_hex: "#0f172a", disc_hex: "#0f172a", cover_text: "STUDIO\nNOTES", text_curve: 0 },
    polka:         { art_mode: "pattern", pattern_id: "polka", cover_style: "facedown", base_hex: "#4c0519", c1_hex: "#f9a8d4", c2_hex: "#ffffff", c3_hex: "#be123c", text_hex: "#ffffff", disc_hex: "#f9a8d4", cover_text: "MY NOTES", text_curve: 0 },
    cutout_2027:   { art_mode: "solid", pattern_id: "minimal", cover_style: "cutout", cutout_auto_bridge: true, cutout_bridge_w: 1.8, cutout_target: "all", backing_preview: "plaid_pink", elastic_slots: "both", base_hex: "#f8fafc", text_hex: "#db2777", disc_hex: "#f472b6", cover_text: "20\n27", font_style: "bold", text_scale: 1.45, text_halo: false, text_curve: 0 },
    tri_cutout:    { art_mode: "pattern", pattern_id: "tri_gradient", cover_style: "cutout", cutout_auto_bridge: true, cutout_bridge_w: 1.8, cutout_target: "all", cutout_grad_dir: "diag", backing_preview: "gold", elastic_slots: "none", base_hex: "#0f172a", c1_hex: "#eab308", c2_hex: "#facc15", c3_hex: "#f8fafc", text_hex: "#eab308", disc_hex: "#eab308", cover_text: "", text_curve: 0 },
    floral_bold:   { art_mode: "pattern", pattern_id: "floral_bold", cover_style: "facedown", base_hex: "#ec4899", c1_hex: "#18181b", c2_hex: "#fef08a", c3_hex: "#ffffff", text_hex: "#ffffff", disc_hex: "#18181b", cover_text: "", text_curve: 0 },
    math_chalk:    { art_mode: "pattern", pattern_id: "math_chalk", cover_style: "facedown", base_hex: "#14532d", c1_hex: "#f8fafc", c2_hex: "#fde047", c3_hex: "#86efac", text_hex: "#f8fafc", disc_hex: "#15803d", cover_text: "MATH", text_curve: 0 }
  };
  document.querySelectorAll("#recipeChips .chip").forEach(btn => {
    btn.addEventListener("click", () => {
      pushUndo();
      const recObj = RECIPES[btn.dataset.recipe] || {};
      activeArtTab = recObj.art_mode || "pattern";
      Object.assign(state, recObj);
      syncUIToState(); requestPreview();
    });
  });

  // Image Upload + Interactive Drag/Zoom/Trim Cropper
  const drop = document.getElementById("dropImg");
  const fInp = document.getElementById("fileImg");
  const loadFile = file => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    const im = new Image();
    im.onload = () => {
      uploadedImg = im;
      imgZoom = 1.0; imgPanX = 0; imgPanY = 0;
      state.palette_overrides = {}; state.palette_heights = {}; state.palette_hidden = []; state.base_color_idx = -1;
      try {
        const tc = document.createElement("canvas");
        tc.width = 48; tc.height = 48;
        const tctx = tc.getContext("2d");
        tctx.drawImage(im, 0, 0, 48, 48);
        const px = tctx.getImageData(0, 0, 48, 48).data;
        let vivid = 0, tot = 48 * 48;
        for (let i = 0; i < px.length; i += 4) {
          const mx = Math.max(px[i], px[i+1], px[i+2]), mn = Math.min(px[i], px[i+1], px[i+2]);
          if (mx - mn > 32) vivid++;
        }
        state.img_colors = (vivid / tot < 0.04) ? 2 : 4;
      } catch (_) {}
      if (["PLANNER\n2027", "AGENDA\n2027", "STUDIO\nNOTES", "MY NOTES", "MATH"].includes(String(state.cover_text || "").trim())) {
        state.cover_text = "";
      }
      activeArtTab = "image";
      state.art_mode = "image";
      document.getElementById("imgControls").style.display = "block";
      document.getElementById("rngZoom").value = 100;
      document.getElementById("valZoom").textContent = "100%";
      drop.textContent = `✅ ${file.name} (${im.width}×${im.height})`;
      URL.revokeObjectURL(url);
      syncUIToState();
      drawCropCanvas(true);
    };
    im.src = url;
  };
  drop.addEventListener("click", () => fInp.click());
  drop.addEventListener("dragover", e => { e.preventDefault(); });
  drop.addEventListener("drop", e => { e.preventDefault(); if (e.dataTransfer.files && e.dataTransfer.files[0]) loadFile(e.dataTransfer.files[0]); });
  fInp.addEventListener("change", () => { if (fInp.files && fInp.files[0]) loadFile(fInp.files[0]); });

  document.getElementById("rngZoom").addEventListener("input", e => {
    imgZoom = Number(e.target.value) / 100.0;
    document.getElementById("valZoom").textContent = e.target.value + "%";
    drawCropCanvas(false);
  });
  document.getElementById("rngZoom").addEventListener("change", () => drawCropCanvas(true));
  document.getElementById("colImgFill").addEventListener("input", e => { imgFill = e.target.value; drawCropCanvas(true); });
  document.getElementById("btnAutoTrim").addEventListener("click", autoTrimUploadedImage);
  document.getElementById("btnResetCrop").addEventListener("click", () => {
    imgZoom = 1.0; imgPanX = 0; imgPanY = 0;
    document.getElementById("rngZoom").value = 100; document.getElementById("valZoom").textContent = "100%";
    drawCropCanvas(true);
  });
  const btnSaveImg = document.getElementById("btnSaveImg");
  if (btnSaveImg) btnSaveImg.addEventListener("click", () => {
    if (!uploadedImg) { showToast("⚠️ No cover image loaded"); return; }
    try {
      const c = document.createElement("canvas");
      c.width = uploadedImg.naturalWidth || uploadedImg.width || 1024;
      c.height = uploadedImg.naturalHeight || uploadedImg.height || 1024;
      c.getContext("2d").drawImage(uploadedImg, 0, 0, c.width, c.height);
      const dataUrl = c.toDataURL("image/png");
      const b64 = dataUrl.split(",")[1] || "";
      const ts = new Date().toISOString().replace(/[-:T]/g, "").slice(0, 14);
      downloadB64(b64, `orca_discbound_cover_${ts}.png`, "image/png");
      showToast("💾 Cover PNG saved!");
    } catch (e) { showToast("⚠️ Could not save PNG"); }
  });
  document.getElementById("btnRemoveImg").addEventListener("click", () => {
    uploadedImg = null;
    imgZoom = 1.0; imgPanX = 0; imgPanY = 0;
    state.img_rgb_b64 = ""; state.img_w = 0; state.img_h = 0;
    state.palette_overrides = {}; state.palette_heights = {}; state.palette_hidden = []; state.base_color_idx = -1;
    fInp.value = "";
    document.getElementById("imgControls").style.display = "none";
    document.getElementById("palList").innerHTML = "";
    const dict = I18N[state.lang] || I18N.en;
    drop.textContent = dict.drop_img;
    set2dMode("cover");
    syncUIToState(); requestPreview();
  });

  // Multi-Icon / Custom Image Library (PNG/JPG/WebP/SVG) + Individual Place & Delete (NO auto-scatter!)
  const fIcon = document.getElementById("fileIcon");
  const iconListEl = document.getElementById("customIconsList");

  function syncCustomIconDropdown() {
    const sel = document.getElementById("selAddElKind");
    if (!sel) return;
    const prev = sel.value;
    sel.querySelectorAll('option[data-cicon="1"]').forEach(o => o.remove());
    const firstOpt = sel.firstChild;
    (state.custom_icons || []).forEach(ci => {
      const o = document.createElement("option");
      o.value = "custom:" + ci.id;
      o.textContent = "🖼️ " + ci.name;
      o.setAttribute("data-cicon", "1");
      sel.insertBefore(o, firstOpt);
    });
    if (prev && Array.from(sel.options).some(o => o.value === prev)) sel.value = prev;
    else if (state.custom_icons && state.custom_icons.length) sel.value = "custom:" + state.custom_icons[state.custom_icons.length - 1].id;

    const dsel = document.getElementById("selDiscIcon");
    if (dsel) {
      const list = state.custom_icons || [];
      dsel.innerHTML = "";
      if (!list.length) {
        const o = document.createElement("option");
        o.value = "__alternate__";
        o.textContent = "📎 Upload an icon first...";
        dsel.appendChild(o);
      } else {
        if (list.length > 1) {
          const oa = document.createElement("option");
          oa.value = "__alternate__";
          oa.textContent = "🔁 Alternate All (" + list.length + ")";
          dsel.appendChild(oa);
        }
        list.forEach(ci => {
          const o = document.createElement("option");
          o.value = ci.id;
          o.textContent = "🖼️ " + ci.name;
          dsel.appendChild(o);
        });
        if (Array.from(dsel.options).some(o => o.value === state.disc_icon_id)) dsel.value = state.disc_icon_id;
        else { state.disc_icon_id = dsel.options[0].value; dsel.value = state.disc_icon_id; }
      }
    }
  }

  function placeFreeElements(kindVal, qty, labelOverride) {
    const count = Math.max(1, Math.min(12, parseInt(qty, 10) || 1));
    pushUndo();
    let label = labelOverride || kindVal;
    let iconId = "";
    let actualKind = kindVal;
    if (kindVal.startsWith("custom:")) {
      iconId = kindVal.slice(7);
      actualKind = "custom";
      const found = (state.custom_icons || []).find(x => x.id === iconId);
      if (found) label = found.name;
    }
    const baseN = state.free_elements.length;
    for (let k = 0; k < count; k++) {
      const idx = baseN + k;
      state.free_elements.push({
        kind: actualKind,
        icon_id: iconId,
        label: label,
        x_pct: Math.min(84, 30 + ((idx * 15) % 52)),
        y_pct: Math.min(84, 24 + ((idx * 17) % 56)),
        size_mm: actualKind === "custom" ? 30 : 24,
        rot: 0,
        color: actualKind === "custom" ? (state.text_hex || "#1e1b4b") : (state.scatter_hex || "#ec4899"),
      });
    }
    selectedObj = { type: "free", idx: state.free_elements.length - 1 };
    showEditHandles = true;
    document.getElementById("btn2dHandles").classList.add("active");
    drawEditOverlay();
    requestPreview();
  }

  function renderCustomIconsList() {
    if (!iconListEl) return;
    iconListEl.innerHTML = "";
    const list = state.custom_icons || [];
    iconListEl.style.display = list.length ? "flex" : "none";
    // Keep legacy primary custom_icon fields synced with latest icon (for Dual-Sided Discs / optional Scatter)
    if (list.length) {
      const last = list[list.length - 1];
      state.custom_icon_mask_b64 = last.mask_b64;
      state.custom_icon_w = last.w;
      state.custom_icon_h = last.h;
      state.custom_icon_name = last.name;
    } else {
      state.custom_icon_mask_b64 = ""; state.custom_icon_w = 0; state.custom_icon_h = 0; state.custom_icon_name = "";
      if (state.scatter_type === "custom") state.scatter_type = "none";
      if (state.disc_style === "dual_custom") state.disc_style = "solid";
    }
    list.forEach(ci => {
      const row = document.createElement("div");
      row.className = "pal-item";
      row.style.justifyContent = "space-between";
      const left = document.createElement("div");
      left.style.cssText = "display:flex;align-items:center;gap:6px;min-width:0;flex:1";
      const img = document.createElement("img");
      img.src = ci.thumb;
      img.style.cssText = "width:22px;height:22px;object-fit:contain;border-radius:4px;background:#fff;border:1px solid var(--border);flex:none";
      const nm = document.createElement("span");
      nm.textContent = ci.name;
      nm.style.cssText = "font-size:10.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap";
      left.appendChild(img); left.appendChild(nm);

      const btns = document.createElement("div");
      btns.style.cssText = "display:flex;gap:4px;flex:none";
      const bAdd = document.createElement("button");
      bAdd.className = "btn sm";
      bAdd.textContent = "+1";
      bAdd.title = "Place movable copy on cover";
      bAdd.style.padding = "2px 7px";
      bAdd.addEventListener("click", () => placeFreeElements("custom:" + ci.id, 1, ci.name));

      const bDel = document.createElement("button");
      bDel.className = "btn sm";
      bDel.textContent = "🗑️";
      bDel.title = "Remove icon";
      bDel.style.cssText = "padding:2px 6px;color:#dc2626;border-color:#fca5a5";
      bDel.addEventListener("click", () => {
        pushUndo();
        state.custom_icons = state.custom_icons.filter(x => x.id !== ci.id);
        state.free_elements = state.free_elements.filter(fe => fe.icon_id !== ci.id);
        selectedObj = null;
        renderCustomIconsList();
        syncCustomIconDropdown();
        syncUIToState();
        drawEditOverlay();
        requestPreview();
      });

      btns.appendChild(bAdd); btns.appendChild(bDel);
      row.appendChild(left); row.appendChild(btns);
      iconListEl.appendChild(row);
    });
  }

  let iconUploadTarget = "cover";
  document.getElementById("btnUpIcon").addEventListener("click", () => { iconUploadTarget = "cover"; fIcon.click(); });
  const btnUpDiscIcon = document.getElementById("btnUpDiscIcon");
  if (btnUpDiscIcon) btnUpDiscIcon.addEventListener("click", () => { iconUploadTarget = "disc"; fIcon.click(); });
  const selDiscIcon = document.getElementById("selDiscIcon");
  if (selDiscIcon) selDiscIcon.addEventListener("change", () => {
    pushUndo();
    state.disc_icon_id = selDiscIcon.value;
    requestPreview();
  });
  syncCustomIconDropdown();
  fIcon.addEventListener("change", () => {
    const files = Array.from(fIcon.files || []);
    if (!files.length) return;
    let remaining = files.length;
    files.forEach(file => {
      const url = URL.createObjectURL(file);
      const im = new Image();
      im.onload = () => {
        const sz = 64;
        const c = document.createElement("canvas");
        c.width = sz; c.height = sz;
        const ctx = c.getContext("2d");
        ctx.clearRect(0, 0, sz, sz);
        const sc = Math.min((sz - 4) / Math.max(1, im.width), (sz - 4) / Math.max(1, im.height));
        const dw = im.width * sc, dh = im.height * sc;
        ctx.drawImage(im, (sz - dw) * 0.5, (sz - dh) * 0.5, dw, dh);
        const thumb = c.toDataURL("image/png");
        const rgba = ctx.getImageData(0, 0, sz, sz).data;
        let hasTrans = false;
        for (let i = 3; i < rgba.length; i += 4) { if (rgba[i] < 200) { hasTrans = true; break; } }
        const mask = new Uint8Array(sz * sz);
        for (let i = 0, p = 0; i < rgba.length; i += 4, p++) {
          if (hasTrans) mask[p] = rgba[i + 3] > 90 ? 255 : 0;
          else {
            const lum = 0.299 * rgba[i] + 0.587 * rgba[i + 1] + 0.114 * rgba[i + 2];
            mask[p] = lum < 210 ? 255 : 0;
          }
        }
        let bin = "";
        for (let i = 0; i < mask.length; i++) bin += String.fromCharCode(mask[i]);
        const id = "ic_" + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 6);
        state.custom_icons.push({ id, name: file.name, mask_b64: btoa(bin), w: sz, h: sz, thumb });
        URL.revokeObjectURL(url);
        remaining--;
        if (remaining === 0) {
          fIcon.value = "";
          renderCustomIconsList();
          syncCustomIconDropdown();
          const newest = state.custom_icons[state.custom_icons.length - 1];
          if (iconUploadTarget === "disc") {
            state.disc_icon_id = state.custom_icons.length > 1 ? "__alternate__" : newest.id;
            syncCustomIconDropdown();
            requestPreview();
          } else {
            const qty = parseInt(document.getElementById("inpAddQty").value, 10) || 1;
            placeFreeElements("custom:" + newest.id, qty, newest.name);
          }
        }
      };
      im.src = url;
    });
  });

  // Custom Font Upload (.ttf/.otf) + Remove
  const fFont = document.getElementById("fileFont");
  const btnDelFont = document.getElementById("btnDelFont");
  const fontSt = document.getElementById("fontStatus");
  document.getElementById("btnUpFont").addEventListener("click", () => fFont.click());
  fFont.addEventListener("change", () => {
    const file = fFont.files && fFont.files[0];
    if (!file) return;
    const rd = new FileReader();
    rd.onload = () => {
      const bytes = new Uint8Array(rd.result);
      let bin = "";
      const chunk = 8192;
      for (let i = 0; i < bytes.length; i += chunk) {
        bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
      }
      state.custom_font_b64 = btoa(bin);
      state.custom_font_name = file.name;
      btnDelFont.style.display = "inline-flex";
      fontSt.textContent = "✅ " + file.name;
      fontSt.style.display = "block";
      requestPreview();
    };
    rd.readAsArrayBuffer(file);
  });
  btnDelFont.addEventListener("click", () => {
    state.custom_font_b64 = ""; state.custom_font_name = "";
    fFont.value = "";
    btnDelFont.style.display = "none";
    fontSt.style.display = "none";
    requestPreview();
  });

  // 2D Viewport Tab Switching + Interactive Pan Drag
  const set2dMode = m => {
    cropViewMode = m;
    document.getElementById("btn2dResult").classList.toggle("active", m === "cover");
    document.getElementById("btn2dCrop").classList.toggle("active", m === "crop");
    document.getElementById("img2d").style.display = m === "cover" ? "block" : "none";
    const cvCrop = document.getElementById("cropCv");
    cvCrop.style.display = m === "crop" ? "block" : "none";
    cvCrop.style.cursor = "grab";
    const ov = document.getElementById("editOverlay");
    if (ov) {
      ov.style.display = m === "cover" ? "block" : "none";
      ov.style.pointerEvents = (m === "cover" && showEditHandles) ? "auto" : "none";
    }
    if (m === "crop") {
      updateSelHud();
      drawCropCanvas(false);
    } else {
      drawEditOverlay();
    }
  };
  document.getElementById("btn2dResult").addEventListener("click", () => set2dMode("cover"));
  document.getElementById("btn2dCrop").addEventListener("click", () => set2dMode("crop"));

  const cropCv = document.getElementById("cropCv");
  let dragCrop = false, clx = 0, cly = 0;
  cropCv.addEventListener("mousedown", e => {
    e.preventDefault();
    dragCrop = true; clx = e.clientX; cly = e.clientY;
    cropCv.style.cursor = "grabbing";
  });
  window.addEventListener("mouseup", () => {
    if (dragCrop) {
      dragCrop = false;
      cropCv.style.cursor = "grab";
      drawCropCanvas(true);
    }
  });
  window.addEventListener("mousemove", e => {
    if (!dragCrop) return;
    imgPanX += (e.clientX - clx); imgPanY += (e.clientY - cly);
    clx = e.clientX; cly = e.clientY;
    drawCropCanvas(false);
  });
  cropCv.addEventListener("wheel", e => {
    if (cropViewMode !== "crop" || !uploadedImg) return;
    e.preventDefault();
    const step = e.deltaY < 0 ? 0.05 : -0.05;
    imgZoom = Math.max(0.35, Math.min(2.4, Math.round((imgZoom + step) * 20) / 20));
    const rz = document.getElementById("rngZoom");
    const vz = document.getElementById("valZoom");
    if (rz) rz.value = String(Math.round(imgZoom * 100));
    if (vz) vz.textContent = Math.round(imgZoom * 100) + "%";
    drawCropCanvas(true);
  }, { passive: false });

  // 3D Viewport Controls (Front / 3/4 / Spin + Orbit)
  document.getElementById("btn3dFront").addEventListener("click", () => {
    autoSpin = false; cancelAnimationFrame(spinRaf);
    rotX = 0.0; rotY = 0.0; zoom3d = 1.05; draw3D();
    document.getElementById("btn3dFront").classList.add("active");
    document.getElementById("btn3dIso").classList.remove("active");
    document.getElementById("btn3dSpin").classList.remove("active");
  });
  document.getElementById("btn3dIso").addEventListener("click", () => {
    autoSpin = false; cancelAnimationFrame(spinRaf);
    rotX = -0.35; rotY = 0.28; zoom3d = 1.0; draw3D();
    document.getElementById("btn3dIso").classList.add("active");
    document.getElementById("btn3dFront").classList.remove("active");
    document.getElementById("btn3dSpin").classList.remove("active");
  });
  document.getElementById("btn3dSpin").addEventListener("click", () => {
    autoSpin = !autoSpin;
    document.getElementById("btn3dSpin").classList.toggle("active", autoSpin);
    if (autoSpin) tickSpin(); else cancelAnimationFrame(spinRaf);
  });
  const cv = document.getElementById("cv3d");
  cv.addEventListener("mousedown", e => { dragging3d = true; lx = e.clientX; ly = e.clientY; });
  window.addEventListener("mouseup", () => { dragging3d = false; });
  window.addEventListener("mousemove", e => {
    if (!dragging3d) return;
    rotY += (e.clientX - lx) * 0.01;
    rotX = Math.max(-1.45, Math.min(1.45, rotX + (e.clientY - ly) * 0.01));
    lx = e.clientX; ly = e.clientY; draw3D();
  });
  cv.addEventListener("wheel", e => {
    e.preventDefault();
    zoom3d = Math.max(0.45, Math.min(2.8, zoom3d * (e.deltaY > 0 ? 0.92 : 1.08)));
    draw3D();
  }, { passive: false });

  // Language, Theme, Undo/Redo, Exports
  const selLang = document.getElementById("selLang");
  const savedLang = (() => { try { return localStorage.getItem("sevenlabs_discbound_lang"); } catch(e){ return null; } })();
  const navLang = (navigator.language || "en").slice(0, 2).toLowerCase();
  state.lang = (savedLang && I18N[savedLang]) ? savedLang : (I18N[navLang] ? navLang : "en");
  selLang.value = state.lang;
  applyLang();
  selLang.addEventListener("change", () => {
    state.lang = I18N[selLang.value] ? selLang.value : "en";
    try { localStorage.setItem("sevenlabs_discbound_lang", state.lang); } catch(e){}
    applyLang();
  });
  document.getElementById("btnTheme").addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-theme");
    document.documentElement.setAttribute("data-theme", cur === "dark" ? "light" : "dark");
    if (mesh3D) draw3D();
  });
  document.getElementById("btnUndo").addEventListener("click", () => {
    if (!undoStack.length) return;
    redoStack.push(JSON.stringify(Object.assign({}, state, { img_rgb_b64: "" })));
    const prev = JSON.parse(undoStack.pop());
    prev.img_rgb_b64 = state.img_rgb_b64;
    state = prev; syncUIToState(); requestPreview();
  });
  document.getElementById("btnRedo").addEventListener("click", () => {
    if (!redoStack.length) return;
    undoStack.push(JSON.stringify(Object.assign({}, state, { img_rgb_b64: "" })));
    const nxt = JSON.parse(redoStack.pop());
    nxt.img_rgb_b64 = state.img_rgb_b64;
    state = nxt; syncUIToState(); requestPreview();
  });

  document.getElementById("btnExport3MF").addEventListener("click", () => sendHost({ action: "export", format: "3mf", params: state }));
  document.getElementById("btnExportSTL").addEventListener("click", () => sendHost({ action: "export", format: "stl", params: state }));
  document.getElementById("btnExportSVG").addEventListener("click", () => sendHost({ action: "export", format: "svg", params: state }));
  document.getElementById("btnFitTest").addEventListener("click", () => sendHost({ action: "export", format: "3mf", is_fittest: true, params: Object.assign({}, state, { fit_test_only: true }) }));

  // Export Destination (Gridfinity Pattern)
  (function initExportDir() {
    const sel = document.getElementById("exportModeSel");
    const inp = document.getElementById("customExportDir");
    const wrap = document.getElementById("customExportDirWrap");
    if (!sel || !inp || !wrap) return;
    try {
      const m = localStorage.getItem("orca_db_export_mode");
      const dir = localStorage.getItem("orca_db_export_dir");
      if (m === "download" || m === "custom_dir") sel.value = m;
      if (dir) inp.value = dir;
    } catch (e) {}
    function sync() {
      wrap.style.display = (sel.value === "custom_dir") ? "block" : "none";
      try { localStorage.setItem("orca_db_export_mode", sel.value); localStorage.setItem("orca_db_export_dir", inp.value.trim()); } catch (e) {}
    }
    sync();
    sel.addEventListener("change", sync);
    inp.addEventListener("input", sync);
  })();

  syncUIToState();
  fillSel("selAddElKind", SCATTER_TYPES.filter(s => s.id !== "none"), (o, s) => { o.value = s.id; o.textContent = s.en; });
  bind("rngTX", "text_x_pct", el => Number(el.value), "input");
  bind("rngTRot", "text_rot", el => Number(el.value), "input");

  document.getElementById("btnAddFreeEl").addEventListener("click", () => {
    const kind = document.getElementById("selAddElKind").value || "hearts";
    const qty = parseInt(document.getElementById("inpAddQty").value, 10) || 1;
    placeFreeElements(kind, qty);
  });

  document.getElementById("btn2dHandles").addEventListener("click", () => {
    showEditHandles = !showEditHandles;
    document.getElementById("btn2dHandles").classList.toggle("active", showEditHandles);
    drawEditOverlay();
  });

  document.getElementById("hudCol").addEventListener("input", e => {
    if (!selectedObj) return;
    if (selectedObj.type === "text") state.text_hex = e.target.value;
    else if (state.free_elements[selectedObj.idx]) state.free_elements[selectedObj.idx].color = e.target.value;
    syncUIToState(); requestPreview();
  });
  document.getElementById("hudSize").addEventListener("input", e => {
    if (!selectedObj) return;
    if (selectedObj.type === "text") state.text_scale = Number(e.target.value) / 100.0;
    else if (state.free_elements[selectedObj.idx]) state.free_elements[selectedObj.idx].size_mm = Number(e.target.value);
    syncUIToState(); drawEditOverlay(); requestPreview();
  });
  document.getElementById("hudRot").addEventListener("input", e => {
    if (!selectedObj) return;
    if (selectedObj.type === "text") state.text_rot = Number(e.target.value);
    else if (state.free_elements[selectedObj.idx]) state.free_elements[selectedObj.idx].rot = Number(e.target.value);
    syncUIToState(); drawEditOverlay(); requestPreview();
  });
  document.getElementById("hudDup").addEventListener("click", () => {
    if (!selectedObj || selectedObj.type !== "free") return;
    const src = state.free_elements[selectedObj.idx];
    if (!src) return;
    pushUndo();
    state.free_elements.push(Object.assign({}, src, { x_pct: Math.min(88, src.x_pct + 7), y_pct: Math.min(88, src.y_pct + 7) }));
    selectedObj = { type: "free", idx: state.free_elements.length - 1 };
    drawEditOverlay(); requestPreview();
  });
  const deleteSelectedObj = () => {
    if (!selectedObj) return;
    pushUndo();
    if (selectedObj.type === "text") {
      state.cover_text = "";
      selectedObj = null;
      syncUIToState();
      drawEditOverlay(); requestPreview();
      return;
    }
    if (selectedObj.type === "free") {
      state.free_elements.splice(selectedObj.idx, 1);
      selectedObj = null;
      drawEditOverlay(); requestPreview();
    }
  };
  document.getElementById("hudDel").addEventListener("click", deleteSelectedObj);
  window.addEventListener("keydown", e => {
    if ((e.key === "Delete" || e.key === "Backspace") && selectedObj && showEditHandles && cropViewMode === "cover") {
      const tag = (document.activeElement && document.activeElement.tagName || "").toUpperCase();
      if (tag !== "INPUT" && tag !== "TEXTAREA" && tag !== "SELECT") {
        e.preventDefault();
        deleteSelectedObj();
      }
    }
  });

  const ov = document.getElementById("editOverlay");
  ov.addEventListener("mousedown", e => {
    const rect = getCoverRectOnOverlay();
    if (!rect) return;
    const br = ov.getBoundingClientRect();
    const mx = e.clientX - br.left, my = e.clientY - br.top;

    // 1. Check handles of currently selected object first
    if (selectedObj) {
      const box = getItemBox(selectedObj, rect);
      if (box) {
        const rad = (box.rot || 0) * Math.PI / 180;
        const cos = Math.cos(rad), sin = Math.sin(rad);
        const rx = box.cx + box.hw * cos - box.hh * sin;
        const ry = box.cy + box.hw * sin + box.hh * cos;
        if (Math.hypot(mx - rx, my - ry) <= 11) {
          pushUndo(); dragMode = "resize";
          dragStart = { mx, my, box, origScale: state.text_scale, origSz: selectedObj.type === "free" ? state.free_elements[selectedObj.idx].size_mm : 24 };
          return;
        }
        const tx = box.cx - (-box.hh - 16) * sin;
        const ty = box.cy + (-box.hh - 16) * cos;
        if (Math.hypot(mx - tx, my - ty) <= 11) {
          pushUndo(); dragMode = "rotate";
          dragStart = { box };
          return;
        }
      }
    }

    // 2. Hit test free elements (top-most first), then text
    const candidates = [];
    for (let i = state.free_elements.length - 1; i >= 0; i--) candidates.push({ type: "free", idx: i });
    if (state.cover_text && state.cover_text.trim()) candidates.push({ type: "text" });

    let hit = null;
    for (const c of candidates) {
      const box = getItemBox(c, rect);
      if (!box) continue;
      const rad = -(box.rot || 0) * Math.PI / 180;
      const dx = mx - box.cx, dy = my - box.cy;
      const lx2 = dx * Math.cos(rad) - dy * Math.sin(rad);
      const ly2 = dx * Math.sin(rad) + dy * Math.cos(rad);
      if (Math.abs(lx2) <= box.hw + 4 && Math.abs(ly2) <= box.hh + 4) { hit = c; break; }
    }
    selectedObj = hit;
    if (hit) {
      pushUndo(); dragMode = "move";
      const ox = hit.type === "text" ? state.text_x_pct : state.free_elements[hit.idx].x_pct;
      const oy = hit.type === "text" ? state.text_y_pct : state.free_elements[hit.idx].y_pct;
      dragStart = { mx, my, ox, oy, rect };
    }
    drawEditOverlay();
  });

  window.addEventListener("mousemove", e => {
    if (!dragMode || !selectedObj || !dragStart) return;
    const br = ov.getBoundingClientRect();
    const mx = e.clientX - br.left, my = e.clientY - br.top;
    if (dragMode === "move") {
      const nx = Math.max(6, Math.min(94, dragStart.ox + ((mx - dragStart.mx) / dragStart.rect.cw) * 100));
      const ny = Math.max(6, Math.min(94, dragStart.oy + ((my - dragStart.my) / dragStart.rect.ch) * 100));
      if (selectedObj.type === "text") { state.text_x_pct = Math.round(nx); state.text_y_pct = Math.round(ny); }
      else { state.free_elements[selectedObj.idx].x_pct = Math.round(nx); state.free_elements[selectedObj.idx].y_pct = Math.round(ny); }
      syncUIToState(); drawEditOverlay();
    } else if (dragMode === "resize") {
      const d0 = Math.max(12, Math.hypot(dragStart.mx - dragStart.box.cx, dragStart.my - dragStart.box.cy));
      const d1 = Math.max(12, Math.hypot(mx - dragStart.box.cx, my - dragStart.box.cy));
      const ratio = d1 / d0;
      if (selectedObj.type === "text") {
        state.text_scale = Math.max(0.3, Math.min(1.75, Math.round(dragStart.origScale * ratio * 20) / 20));
      } else {
        state.free_elements[selectedObj.idx].size_mm = Math.max(8, Math.min(95, Math.round(dragStart.origSz * ratio)));
      }
      syncUIToState(); drawEditOverlay();
    } else if (dragMode === "rotate") {
      const ang = Math.round(Math.atan2(mx - dragStart.box.cx, -(my - dragStart.box.cy)) * 180 / Math.PI);
      if (selectedObj.type === "text") state.text_rot = ang;
      else state.free_elements[selectedObj.idx].rot = ang;
      syncUIToState(); drawEditOverlay();
    }
  });

  window.addEventListener("mouseup", () => {
    if (dragMode) { dragMode = null; dragStart = null; requestPreview(); }
  });

  window.addEventListener("keydown", e => {
    if ((e.key === "Delete" || e.key === "Backspace") && selectedObj && selectedObj.type === "free") {
      const tag = (document.activeElement && document.activeElement.tagName || "").toUpperCase();
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      pushUndo();
      state.free_elements.splice(selectedObj.idx, 1);
      selectedObj = null;
      drawEditOverlay(); requestPreview();
    }
  });

  window.addEventListener("resize", () => { if (mesh3D) draw3D(); drawEditOverlay(); });
  window.__orca_on_message = window.__onHostMessage;
  if (window.orca && typeof window.orca.onMessage === "function") {
    window.orca.onMessage(window.__onHostMessage);
  }
  if (window.chrome && window.chrome.webview && typeof window.chrome.webview.addEventListener === "function") {
    window.chrome.webview.addEventListener("message", ev => window.__onHostMessage(ev.data));
  }
  window.addEventListener("message", ev => { if (ev && ev.data) window.__onHostMessage(ev.data); });

  sendHost({ action: "init", params: state });
  requestPreview();
}
window.addEventListener("DOMContentLoaded", init);
</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# OrcaSlicer 2.5+ Plugin Registration & Host Message Dispatcher
# ---------------------------------------------------------------------------
import threading as _threading
_ENGINE_LOCK = _threading.Lock()
_ENGINE = DiscboundEngine()
_DOCK_HANDLE: Any = None


def get_html() -> str:
    return build_ui_html()


def get_ui() -> str:
    return get_html()


def _read_active_orca_printer() -> Optional[Dict[str, Any]]:
    try:
        import orca  # type: ignore
        pb = getattr(getattr(orca, "host", None), "preset_bundle", None)
        if pb is None:
            return None
        pr = getattr(pb, "printers", None)
        cur = pr.get_edited_preset() if pr and hasattr(pr, "get_edited_preset") else None
        if cur is None:
            return None
        name = str(getattr(cur, "name", "OrcaSlicer Printer"))
        bed = 256.0
        cfg = getattr(cur, "config", None)
        if cfg and hasattr(cfg, "opt"):
            pts = cfg.opt("printable_area")
            if pts and hasattr(pts, "values"):
                xs = [float(p[0]) for p in pts.values]
                ys = [float(p[1]) for p in pts.values]
                if xs and ys:
                    bed = round(min(max(xs) - min(xs), max(ys) - min(ys)), 1)
        return {"printer_name": name, "bed_mm": bed}
    except Exception:
        return None




# ---------------------------------------------------------------------------
# AI Cover Studio Backend (BYOK: Google Gemini, OpenAI, Local Ollama SVG/Image)
# ---------------------------------------------------------------------------
AI_PROMPT_PRESETS: Dict[str, Dict[str, str]] = {
    "botanical": {
        "label": "Botanical / Floral Vector Pattern (Best for AI)",
        "placeholder": "e.g. lavender and wildflowers, monstera leaves, cherry blossoms",
        "template": (
            "Flat 2D vibrant 4-color vector screenprint clip art of {subject}, balanced botanical floral pattern "
            "filling a pure flat warm cream-white #FDF8F0 canvas edge to edge. Use ONLY 4 bold solid flat colors "
            "(deep forest green leaves, coral pink blossoms, royal purple accents, warm cream background) with thick "
            "clean stems and bold petals, crisp vinyl decal style. STRICTLY flat 2D graphic file: NO gradients, "
            "NO watercolor shading, NO book, NO notebook, NO mockup, NO 3D perspective, NO shadows, NO paper texture."
        ),
        "template_bw": (
            "Flat 2D black-and-white vector stencil clip art of {subject}, balanced botanical floral pattern "
            "filling a pure flat solid white #FFFFFF canvas edge to edge. Solid jet-black #000000 silhouettes "
            "with thick clean stems and bold petals, linocut vinyl decal style, high contrast 2-color only. "
            "STRICTLY flat 2D graphic file: NO book, NO notebook, NO mockup, NO 3D perspective, NO shadows, "
            "NO gray tones, NO paper texture, NO grunge, NO border frame."
        ),
    },
    "line_art": {
        "label": "Minimalist Vector Illustration (Recipes / Gift / Pets)",
        "placeholder": "e.g. cute cat with stars, coffee cup and croissant, math compass and ruler",
        "template": (
            "Flat 2D vibrant 4-color vector sticker illustration of {subject}, centered on a pure flat solid "
            "cream-white #FFFFFF canvas with generous margins. Use ONLY 4 crisp solid flat colors with bold dark "
            "outlines and clean geometric shapes, modern screenprint enamel-pin style. STRICTLY flat 2D graphic file: "
            "NO gradients, NO shading, NO book, NO notebook, NO mockup, NO 3D perspective, NO shadows, NO texture."
        ),
        "template_bw": (
            "Flat 2D minimalist black-and-white vector icon illustration of {subject}, centered on a pure flat "
            "solid white #FFFFFF canvas with generous margins. Thick uniform jet-black #000000 monoline strokes, "
            "bold vinyl sticker decal style, clean SVG clip art, 2-color only. "
            "STRICTLY flat 2D graphic file: NO book, NO notebook, NO mockup, NO 3D perspective, NO shadows, "
            "NO hatching, NO gray shading, NO texture, NO frame."
        ),
    },
    "geometric": {
        "label": "Geometric / Art Deco / Mandala Pattern",
        "placeholder": "e.g. art deco sunburst arches, bauhaus geometric shapes, sacred geometry mandala",
        "template": (
            "Flat 2D vibrant 4-color bold geometric vector pattern of {subject}, filling a pure flat solid canvas "
            "edge to edge. Use ONLY 4 harmonious solid flat colors (e.g. navy, terracotta coral, mustard gold, cream) "
            "with crisp bold lines at least 2mm thick, mid-century modern screenprint style. STRICTLY flat 2D graphic file: "
            "NO gradients, NO book, NO notebook, NO mockup, NO 3D, NO shadows, NO gray texture."
        ),
        "template_bw": (
            "Flat 2D black-and-white bold geometric vector pattern of {subject}, filling a pure flat solid white "
            "#FFFFFF canvas edge to edge. Crisp solid jet-black #000000 lines and shapes (minimum 2mm thick), "
            "laser-cut stencil style, clean spacing, high contrast 2-color only. "
            "STRICTLY flat 2D graphic file: NO book, NO notebook, NO mockup, NO 3D, NO shadows, NO gradients, NO gray tones."
        ),
    },
    "lettering": {
        "label": "Creative Lettering (Short English Quote)",
        "placeholder": "e.g. GOOD VIBES ONLY, COFFEE FIRST, MATH 2027",
        "template": (
            "Flat 2D vibrant 4-color vector typographic poster graphic reading exact text \"{subject}\" in bold clean "
            "block hand-lettering with playful flat decorative accents, centered on a pure flat solid cream #FDF8F0 canvas. "
            "Use ONLY 4 solid flat colors, crisp screenprint vinyl decal style. STRICTLY flat 2D graphic file: "
            "NO gradients, NO book, NO notebook, NO mockup, NO 3D perspective, NO shadows, NO grunge texture."
        ),
        "template_bw": (
            "Flat 2D black-and-white vector typographic graphic reading exact text \"{subject}\" in bold clean "
            "block hand-lettering, centered on a pure flat solid white #FFFFFF canvas. Solid jet-black #000000 "
            "thick letters, crisp vinyl decal stencil style, high contrast 2-color only. "
            "STRICTLY flat 2D graphic file: NO book, NO notebook, NO mockup, NO 3D perspective, NO shadows, "
            "NO distressed grunge texture, NO gray tones."
        ),
    },
    "name_flourish": {
        "label": "Ornamental Frame / Crest (Add exact text in Card 3)",
        "placeholder": "e.g. floral wreath frame with math symbols, starry celestial oval crest",
        "template": (
            "Flat 2D vibrant 4-color vector ornamental wreath frame and decorative border of {subject}, "
            "leaving a large clean empty white center for custom text, on a pure flat solid white #FFFFFF canvas. "
            "Use ONLY 4 bold solid flat colors with clean thick strokes, crisp screenprint decal style. "
            "STRICTLY flat 2D graphic file: NO gradients, NO book, NO notebook, NO mockup, NO 3D, NO shadows, NO text."
        ),
        "template_bw": (
            "Flat 2D black-and-white vector ornamental wreath frame and decorative crest of {subject}, "
            "leaving a clean empty white center for custom text, on a pure flat solid white #FFFFFF canvas. "
            "Solid jet-black #000000 thick clean strokes, vinyl decal stencil style, high contrast 2-color only. "
            "STRICTLY flat 2D graphic file: NO book, NO notebook, NO mockup, NO 3D, NO shadows, NO text, NO gray tones."
        ),
    },
    "custom": {
        "label": "✏️ Custom Prompt (Freeform)",
        "placeholder": "Optional — or paste your full prompt below",
        "template": "{subject}",
        "template_bw": "{subject}",
    },
}


_AI_DEFAULT_HOSTS = [
    "https://image.pollinations.ai",
    "https://gen.pollinations.ai",
    "https://api.cloudflare.com",
    "https://router.huggingface.co",
    "https://v3.fal.media",
    "https://generativelanguage.googleapis.com",
    "https://api.openai.com",
    "http://127.0.0.1:11434",
    "http://localhost:11434",
]
_AI_GRANTED_HOSTS = set(_AI_DEFAULT_HOSTS)


def _ensure_ai_network_permission(extra_url: str = "") -> None:
    if not orca or not hasattr(orca, "request_permissions"):
        return
    eu = str(extra_url or "").strip()
    if not eu.startswith("http"):
        return
    parsed = urllib.parse.urlparse(eu)
    base = f"{parsed.scheme}://{parsed.netloc}"
    if not base or base in _AI_GRANTED_HOSTS:
        return
    try:
        orca.request_permissions(network_http=[base], threading=True)
        _AI_GRANTED_HOSTS.add(base)
    except Exception:
        pass


def _http_json_post(url: str, body: Dict[str, Any], headers: Dict[str, str], timeout: int = 90) -> Tuple[int, Dict[str, Any]]:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json", **headers},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw)
    except urllib.error.HTTPError as he:
        raw = he.read().decode("utf-8", errors="replace")
        try:
            return he.code, json.loads(raw)
        except Exception:
            return he.code, {"error": f"HTTP {he.code}: {raw[:240]}"}
    except Exception as exc:
        return 0, {"error": str(exc)}


def _ollama_list_local_models(base_url: str = "http://127.0.0.1:11434") -> Dict[str, Any]:
    bu = str(base_url or "http://127.0.0.1:11434").strip().rstrip("/")
    try:
        req = urllib.request.Request(f"{bu}/api/tags", headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        models = [str(m.get("name") or "") for m in (data.get("models") or []) if isinstance(m, dict) and m.get("name")]
        return {"ok": True, "models": models}
    except Exception as exc:
        return {"ok": False, "models": [], "error": f"Could not reach Ollama at {bu}: {exc}"}


def _ai_generate_cover(req_data: Dict[str, Any]) -> Dict[str, Any]:
    provider = str(req_data.get("provider") or "pollinations").strip().lower()
    api_key = str(req_data.get("api_key") or "").strip()
    cf_acct = str(req_data.get("cloudflare_account_id") or "").strip()
    model = str(req_data.get("model") or "").strip()
    prompt = str(req_data.get("prompt") or "").strip()
    ollama_url = str(req_data.get("ollama_url") or "http://127.0.0.1:11434").strip().rstrip("/")
    if not prompt:
        return {"ok": False, "error": "Please enter a subject or prompt first."}

    if provider == "pollinations":
        if not api_key:
            return {"ok": False, "error": "Enter your free Pollinations API key from enter.pollinations.ai in OrcaSlicer → Plugins → Configuration (needed for real FLUX; or use Cloudflare Workers AI for ~170 free FLUX.1/day)."}
        pm = model or "flux"
        seed = int((time.time() * 1000) % 9999991) + 1
        qp = urllib.parse.quote(prompt[:900], safe="")
        hdrs = {"User-Agent": "OrcaDiscboundNotebookStudio/2.2", "Accept": "image/*", "Authorization": f"Bearer {api_key}"}
        url = f"https://gen.pollinations.ai/image/{qp}?model={urllib.parse.quote(pm)}&width=768&height=1024&seed={seed}"
        req = urllib.request.Request(url, method="GET", headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                raw_bytes = resp.read()
                ctype = str(resp.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip()
            if ctype.startswith("image/") and len(raw_bytes) > 512:
                b64_img = base64.b64encode(raw_bytes).decode("ascii")
                return {
                    "ok": True,
                    "kind": "raster",
                    "data_url": f"data:{ctype};base64,{b64_img}",
                    "trim_bottom_pct": 0.0 if api_key else 0.06,
                    "note": f"Generated with Pollinations ({pm})! Adjust colors or click Export .3MF.",
                }
            txt = raw_bytes.decode("utf-8", errors="replace")[:260]
            return {"ok": False, "error": f"Pollinations returned non-image response: {txt}"}
        except urllib.error.HTTPError as he:
            err_raw = ""
            try:
                err_raw = he.read().decode("utf-8", errors="replace")[:240]
            except Exception:
                err_raw = str(he)
            if he.code in (429, 502, 503):
                return {"ok": False, "error": f"Pollinations free queue is busy (HTTP {he.code}). Retry in a few seconds, add a free key from enter.pollinations.ai, or switch to Cloudflare Workers AI (~200 free FLUX.1/day) in Plugin Configuration."}
            return {"ok": False, "error": f"Pollinations HTTP {he.code}: {err_raw}"}
        except Exception as exc:
            return {"ok": False, "error": f"Pollinations error: {exc}"}

    if provider == "cloudflare":
        if not cf_acct or not api_key:
            return {"ok": False, "error": "Enter your free Cloudflare Account ID and Workers AI API Token in OrcaSlicer → Plugins → Configuration (10,000 Neurons/day free, ~200 FLUX.1 images/day, no card needed)."}
        cm = model or "@cf/black-forest-labs/flux-1-schnell"
        url = f"https://api.cloudflare.com/client/v4/accounts/{urllib.parse.quote(cf_acct)}/ai/run/{cm}"
        cf_body: Dict[str, Any] = {"prompt": prompt}
        if "flux-1-schnell" in cm:
            cf_body["steps"] = 4
        req = urllib.request.Request(
            url,
            data=json.dumps(cf_body).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json, image/png, image/jpeg",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                raw_bytes = resp.read()
                ctype = str(resp.headers.get("Content-Type") or "application/json").split(";")[0].strip()
            if ctype.startswith("image/") and len(raw_bytes) > 512:
                b64_img = base64.b64encode(raw_bytes).decode("ascii")
                return {
                    "ok": True,
                    "kind": "raster",
                    "data_url": f"data:{ctype};base64,{b64_img}",
                    "note": f"Generated with Cloudflare Workers AI ({cm.split('/')[-1]})!",
                }
            payload = json.loads(raw_bytes.decode("utf-8", errors="replace"))
            res_obj = payload.get("result") if isinstance(payload, dict) else None
            b64_img = str(res_obj.get("image") or "") if isinstance(res_obj, dict) else ""
            if b64_img:
                mime = "image/png" if b64_img.startswith("iVBOR") else "image/jpeg"
                return {
                    "ok": True,
                    "kind": "raster",
                    "data_url": f"data:{mime};base64,{b64_img}",
                    "note": f"Generated with Cloudflare Workers AI ({cm.split('/')[-1]})!",
                }
            errs = payload.get("errors") if isinstance(payload, dict) else None
            err_msg = str((errs[0].get("message") if isinstance(errs, list) and errs and isinstance(errs[0], dict) else payload))[:280]
            return {"ok": False, "error": f"Cloudflare Workers AI error: {err_msg}"}
        except urllib.error.HTTPError as he:
            err_txt = ""
            try:
                err_raw = he.read().decode("utf-8", errors="replace")
                err_obj = json.loads(err_raw)
                errs = err_obj.get("errors") if isinstance(err_obj, dict) else None
                err_txt = str((errs[0].get("message") if isinstance(errs, list) and errs and isinstance(errs[0], dict) else err_raw))[:280]
            except Exception:
                err_txt = str(he)
            return {"ok": False, "error": f"Cloudflare HTTP {he.code}: {err_txt}"}
        except Exception as exc:
            return {"ok": False, "error": f"Cloudflare Workers AI error: {exc}"}

    if provider == "huggingface":
        if not api_key:
            return {"ok": False, "error": "Enter your Hugging Face token (requires HF PRO or Inference Credits) in OrcaSlicer → Plugins → Configuration — or switch to Pollinations / Cloudflare Workers AI for free."}
        hm = model or "black-forest-labs/FLUX.1-schnell"
        if hm == "black-forest-labs/FLUX.1-schnell":
            url = "https://router.huggingface.co/fal-ai/fal-ai/flux/schnell"
            body_bytes = json.dumps({"prompt": prompt, "image_size": "portrait_4_3"}).encode("utf-8")
            accept_hdr = "application/json, image/png"
        elif hm == "black-forest-labs/FLUX.1-dev":
            url = "https://router.huggingface.co/fal-ai/fal-ai/flux/dev"
            body_bytes = json.dumps({"prompt": prompt, "image_size": "portrait_4_3"}).encode("utf-8")
            accept_hdr = "application/json, image/png"
        else:
            url = f"https://router.huggingface.co/hf-inference/models/{hm}"
            body_bytes = json.dumps({"inputs": prompt, "parameters": {"width": 768, "height": 1024}}).encode("utf-8")
            accept_hdr = "image/png, application/json"
        req = urllib.request.Request(
            url,
            data=body_bytes,
            method="POST",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": accept_hdr,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                raw_bytes = resp.read()
                ctype = str(resp.headers.get("Content-Type") or "image/png").split(";")[0].strip()
            if ctype.startswith("image/") and len(raw_bytes) > 512:
                b64_img = base64.b64encode(raw_bytes).decode("ascii")
                return {
                    "ok": True,
                    "kind": "raster",
                    "data_url": f"data:{ctype};base64,{b64_img}",
                    "note": f"Generated with Hugging Face ({hm.split('/')[-1]})!",
                }
            payload = json.loads(raw_bytes.decode("utf-8", errors="replace"))
            imgs = payload.get("images") if isinstance(payload, dict) else None
            if isinstance(imgs, list) and imgs and isinstance(imgs[0], dict) and imgs[0].get("url"):
                img_u = str(imgs[0]["url"])
                _ensure_ai_network_permission(img_u)
                dl_req = urllib.request.Request(img_u, headers={"User-Agent": "OrcaDiscboundNotebookStudio/2.2"})
                with urllib.request.urlopen(dl_req, timeout=60) as dr:
                    dl_bytes = dr.read()
                    dl_mime = str(dr.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip()
                b64_img = base64.b64encode(dl_bytes).decode("ascii")
                return {
                    "ok": True,
                    "kind": "raster",
                    "data_url": f"data:{dl_mime};base64,{b64_img}",
                    "note": f"Generated with Hugging Face ({hm.split('/')[-1]})!",
                }
            return {"ok": False, "error": f"Hugging Face returned unexpected response: {str(payload)[:260]}"}
        except urllib.error.HTTPError as he:
            err_txt = ""
            try:
                err_raw = he.read().decode("utf-8", errors="replace")
                err_obj = json.loads(err_raw)
                err_txt = str(err_obj.get("error") or err_raw)[:280]
            except Exception:
                err_txt = str(he)
            if he.code in (402, 403):
                return {"ok": False, "error": f"Hugging Face HTTP {he.code}: Free inference credits exhausted (HF PRO/credits required). Switch to Pollinations (Free) or Cloudflare Workers AI (~200 FLUX.1/day free) in Plugin Configuration."}
            return {"ok": False, "error": f"Hugging Face HTTP {he.code}: {err_txt}"}
        except Exception as exc:
            return {"ok": False, "error": f"Hugging Face error: {exc}"}

    if provider == "gemini":
        if not api_key:
            return {"ok": False, "error": "Enter your Google Gemini API key in OrcaSlicer → Plugins → Configuration."}
        gm = model or "gemini-2.5-flash-image"
        if gm.startswith("imagen-"):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(gm)}:predict?key={urllib.parse.quote(api_key)}"
            st, payload = _http_json_post(
                url,
                {"instances": [{"prompt": prompt}], "parameters": {"sampleCount": 1, "aspectRatio": "3:4"}},
                headers={},
                timeout=90,
            )
            preds = payload.get("predictions") if isinstance(payload, dict) else None
            if isinstance(preds, list) and preds and isinstance(preds[0], dict) and preds[0].get("bytesBase64Encoded"):
                mime = str(preds[0].get("mimeType") or "image/png")
                return {"ok": True, "kind": "raster", "data_url": f"data:{mime};base64,{preds[0]['bytesBase64Encoded']}", "note": f"Generated with {gm}!"}
            err_msg = str(((payload.get("error") or {}).get("message") if isinstance(payload.get("error"), dict) else payload.get("error")) or f"Imagen returned HTTP {st}.")
            return {"ok": False, "error": err_msg}

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(gm)}:generateContent?key={urllib.parse.quote(api_key)}"
        st, payload = _http_json_post(
            url,
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
            },
            headers={},
            timeout=90,
        )
        cands = payload.get("candidates") if isinstance(payload, dict) else None
        if isinstance(cands, list):
            for c in cands:
                parts = ((c.get("content") or {}).get("parts") or []) if isinstance(c, dict) else []
                for pt in parts:
                    inl = pt.get("inlineData") or pt.get("inline_data")
                    if isinstance(inl, dict) and inl.get("data"):
                        mime = str(inl.get("mimeType") or inl.get("mime_type") or "image/png")
                        return {"ok": True, "kind": "raster", "data_url": f"data:{mime};base64,{inl['data']}", "note": f"Generated with {gm}!"}
        err_msg = str(((payload.get("error") or {}).get("message") if isinstance(payload.get("error"), dict) else payload.get("error")) or f"Gemini Image returned HTTP {st}.")
        if st == 429 or "limit: 0" in err_msg.lower():
            return {"ok": False, "error": "Gemini Image requires billing enabled on Google AI Studio (Free Tier limit is 0). Tip: switch to Pollinations (Free, no key) or Cloudflare Workers AI (~200 FLUX.1/day free) in Plugin Configuration."}
        return {"ok": False, "error": err_msg}

    if provider == "openai":
        if not api_key:
            return {"ok": False, "error": "Enter your OpenAI API key in OrcaSlicer → Plugins → Configuration."}
        om = model or "gpt-image-1"
        body: Dict[str, Any] = {"model": om, "prompt": prompt, "size": "1024x1536" if om == "gpt-image-1" else "1024x1792"}
        if om != "gpt-image-1":
            body["response_format"] = "b64_json"
        st, payload = _http_json_post(
            "https://api.openai.com/v1/images/generations",
            body,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=90,
        )
        dlist = payload.get("data") if isinstance(payload, dict) else None
        if isinstance(dlist, list) and dlist and isinstance(dlist[0], dict):
            b64 = dlist[0].get("b64_json")
            if b64:
                return {"ok": True, "kind": "raster", "data_url": f"data:image/png;base64,{b64}", "note": f"Generated with {om}!"}
            img_u = dlist[0].get("url")
            if isinstance(img_u, str) and img_u.startswith("http"):
                try:
                    with urllib.request.urlopen(img_u, timeout=30) as r:
                        b64_dl = base64.b64encode(r.read()).decode("ascii")
                    return {"ok": True, "kind": "raster", "data_url": f"data:image/png;base64,{b64_dl}", "note": f"Generated with {om}!"}
                except Exception:
                    pass
        err_msg = str(((payload.get("error") or {}).get("message") if isinstance(payload.get("error"), dict) else payload.get("error")) or f"OpenAI image generation failed (HTTP {st}).")
        return {"ok": False, "error": err_msg}

    if provider == "ollama_image":
        lm = model or "x/z-image-turbo"
        st, payload = _http_json_post(
            f"{ollama_url}/v1/images/generations",
            {"model": lm, "prompt": prompt, "size": "768x1024", "response_format": "b64_json"},
            headers={},
            timeout=120,
        )
        dlist = payload.get("data") if isinstance(payload, dict) else None
        if isinstance(dlist, list) and dlist and isinstance(dlist[0], dict) and dlist[0].get("b64_json"):
            return {"ok": True, "kind": "raster", "data_url": f"data:image/png;base64,{dlist[0]['b64_json']}", "note": f"Generated locally with {lm}!"}
        err_msg = str(payload.get("error") or f"Local image endpoint returned HTTP {st}. Make sure Ollama Image / Stable Diffusion / ComfyUI is running at {ollama_url}.")
        return {"ok": False, "error": err_msg}

    return {"ok": False, "error": f"Unknown AI provider: {provider}"}


# ---------------------------------------------------------------------------
# Native OrcaSlicer Plugin Configuration Store (has_config_ui / get_config_ui)
# ---------------------------------------------------------------------------
class DiscboundConfigStore:
    _capabilities: List[Any] = []
    _VALID_PROVIDERS = ("pollinations", "cloudflare", "huggingface", "gemini", "openai", "ollama_image")
    _KEY_FIELDS = ("key_pollinations", "key_cloudflare", "key_huggingface", "key_gemini", "key_openai")
    _cache: Dict[str, Any] = {
        "ai_provider": "cloudflare",
        "ai_model": "@cf/black-forest-labs/flux-1-schnell",
        "ai_custom_model": "",
        "key_pollinations": "",
        "key_cloudflare": "",
        "cloudflare_account_id": "",
        "key_huggingface": "",
        "key_gemini": "",
        "key_openai": "",
        "ollama_url": "http://127.0.0.1:11434",
        "export_mode": "download",
        "custom_export_dir": "",
        "ai_save_dir": "",
        "updated_at": 0,
    }

    @classmethod
    def default_config_dict(cls) -> Dict[str, Any]:
        return {
            "ai_provider": "cloudflare",
            "ai_model": "@cf/black-forest-labs/flux-1-schnell",
            "ai_custom_model": "",
            "key_pollinations": "",
            "key_cloudflare": "",
            "cloudflare_account_id": "",
            "key_huggingface": "",
            "key_gemini": "",
            "key_openai": "",
            "ollama_url": "http://127.0.0.1:11434",
            "export_mode": "download",
            "custom_export_dir": "",
            "ai_save_dir": "",
            "updated_at": 0,
        }

    @classmethod
    def register(cls, cap: Any) -> None:
        if cap is not None and cap not in cls._capabilities:
            cls._capabilities.append(cap)

    @classmethod
    def active_key(cls, cfg: Optional[Dict[str, Any]] = None) -> str:
        c = cfg or cls._cache
        pv = str(c.get("ai_provider") or "pollinations").strip().lower()
        return str(c.get(f"key_{pv}") or "").strip()

    @classmethod
    def active_model(cls, cfg: Optional[Dict[str, Any]] = None) -> str:
        c = cfg or cls._cache
        cm = str(c.get("ai_custom_model") or "").strip()
        return cm if cm else str(c.get("ai_model") or "").strip()

    @classmethod
    def _sanitize_provider(cls, raw_pv: Any, cfg: Dict[str, Any]) -> str:
        pv = str(raw_pv or "").strip().lower()
        if pv in cls._VALID_PROVIDERS:
            return pv
        return "pollinations"

    @classmethod
    def load(cls, cap: Any = None) -> Dict[str, Any]:
        if cap is not None:
            cls.register(cap)
        best_upd = int(cls._cache.get("updated_at") or 0)
        for c in list(cls._capabilities):
            if hasattr(c, "get_config"):
                try:
                    raw = c.get_config()
                    parsed = json.loads(raw) if isinstance(raw, str) and raw.strip() else (raw if isinstance(raw, dict) else {})
                    if not isinstance(parsed, dict) or not parsed:
                        continue
                    for kk in cls._KEY_FIELDS:
                        kv = str(parsed.get(kk) or "").strip()
                        if kv and kv != "__KEEP__":
                            cls._cache[kk] = kv
                    if str(parsed.get("cloudflare_account_id") or "").strip():
                        cls._cache["cloudflare_account_id"] = str(parsed.get("cloudflare_account_id")).strip()
                    cap_upd = int(parsed.get("updated_at") or 0)
                    cap_pv = str(parsed.get("ai_provider") or "").strip().lower()
                    has_modern_fields = (cap_pv in cls._VALID_PROVIDERS) or ("key_pollinations" in parsed) or ("key_cloudflare" in parsed)
                    if (cap_upd > best_upd) or (cap_upd == best_upd and has_modern_fields):
                        for k in cls.default_config_dict().keys():
                            if k == "updated_at":
                                continue
                            if k in parsed and parsed[k] is not None:
                                v = str(parsed[k]).strip()
                                if k.startswith("key_") and (not v or v == "__KEEP__"):
                                    continue
                                if k == "ai_provider" and v not in cls._VALID_PROVIDERS:
                                    continue
                                cls._cache[k] = v
                        best_upd = max(best_upd, cap_upd)
                        cls._cache["updated_at"] = best_upd
                except Exception:
                    pass
        cls._cache["ai_provider"] = cls._sanitize_provider(cls._cache.get("ai_provider"), cls._cache)
        return dict(cls._cache)

    @classmethod
    def save(cls, updates: Dict[str, Any], cap: Any = None) -> Dict[str, Any]:
        if cap is not None:
            cls.register(cap)
        for k in cls.default_config_dict().keys():
            if k == "updated_at":
                continue
            if k in updates and updates[k] is not None:
                v = str(updates[k]).strip()
                if k.startswith("key_") and v == "__KEEP__":
                    continue
                if k == "ai_provider" and v not in cls._VALID_PROVIDERS:
                    continue
                cls._cache[k] = v
        cls._cache["ai_provider"] = cls._sanitize_provider(cls._cache.get("ai_provider"), cls._cache)
        cls._cache["updated_at"] = int(time.time() * 1000)
        payload_str = json.dumps(cls._cache, ensure_ascii=False)
        for c in list(cls._capabilities):
            for fn_name in ("save_config", "set_config"):
                if hasattr(c, fn_name):
                    try:
                        getattr(c, fn_name)(payload_str)
                        break
                    except Exception:
                        pass
        return dict(cls._cache)

    @classmethod
    def public_summary(cls) -> Dict[str, Any]:
        cfg = cls.load()
        pv = cls._sanitize_provider(cfg.get("ai_provider"), cfg)
        return {
            "ai_provider": pv,
            "ai_model": cls.active_model(cfg),
            "ollama_url": cfg.get("ollama_url", "http://127.0.0.1:11434"),
            "has_api_key": bool(cls.active_key(cfg)),
            "has_account_id": bool(str(cfg.get("cloudflare_account_id") or "").strip()),
            "export_mode": cfg.get("export_mode", "download"),
            "custom_export_dir": cfg.get("custom_export_dir", ""),
            "ai_save_dir": cfg.get("ai_save_dir", ""),
        }


def build_config_ui_html(cap: Any = None) -> str:
    cfg = DiscboundConfigStore.load(cap)
    app_lang = "en"
    if orca and hasattr(orca, "host") and hasattr(orca.host, "app_language"):
        try:
            al = str(orca.host.app_language() or "en").lower()
            if al.startswith("pt"):
                app_lang = "pt"
        except Exception:
            pass
    cfg_json = json.dumps({
        "lang": app_lang,
        "ai_provider": cfg.get("ai_provider", "cloudflare"),
        "ai_model": cfg.get("ai_model", "@cf/black-forest-labs/flux-1-schnell"),
        "ai_custom_model": cfg.get("ai_custom_model", ""),
        "cloudflare_account_id": cfg.get("cloudflare_account_id", ""),
        "has_keys": {
            "pollinations": bool(str(cfg.get("key_pollinations", "")).strip()),
            "cloudflare": bool(str(cfg.get("key_cloudflare", "")).strip()),
            "huggingface": bool(str(cfg.get("key_huggingface", "")).strip()),
            "gemini": bool(str(cfg.get("key_gemini", "")).strip()),
            "openai": bool(str(cfg.get("key_openai", "")).strip()),
        },
        "ollama_url": cfg.get("ollama_url", "http://127.0.0.1:11434"),
        "export_mode": cfg.get("export_mode", "download"),
        "custom_export_dir": cfg.get("custom_export_dir", ""),
        "ai_save_dir": cfg.get("ai_save_dir", ""),
    }, ensure_ascii=False)
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>Orca Discbound Notebook Studio — Configuration</title>
<style>
:root { --bg:#0f141e; --card:#171e2c; --inp:#0d121b; --border:#283347; --text:#f1f5f9; --muted:#94a3b8; --accent:#ec4899; --ok:#34d399; --warn:#fbbf24; }
* { box-sizing:border-box; margin:0; padding:0; }
body { font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); font-size:12.5px; padding:14px; }
.wrap { max-width:680px; margin:0 auto; display:flex; flex-direction:column; gap:12px; }
.head { display:flex; align-items:center; justify-content:space-between; }
.title { font-size:15px; font-weight:800; }
.badge { font-size:11px; font-weight:700; padding:2px 9px; border-radius:999px; background:rgba(236,72,153,.18); color:#f472b6; }
.card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:14px 16px; display:flex; flex-direction:column; gap:10px; }
.card-t { font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:.04em; color:#38bdf8; }
label { display:block; font-size:11.5px; font-weight:700; color:#e2e8f0; margin-bottom:4px; }
input, select { width:100%; padding:8px 10px; border-radius:8px; border:1px solid var(--border); background:var(--inp); color:var(--text); font-size:12.5px; }
input:focus, select:focus { outline:none; border-color:var(--accent); }
.grid2 { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
@media (max-width:520px) { .grid2 { grid-template-columns:1fr; } }
.row { display:flex; gap:8px; align-items:center; }
.row > * { flex:1; min-width:0; }
.btn { border:1px solid var(--border); background:#232d40; color:var(--text); padding:8px 13px; border-radius:8px; font-weight:700; font-size:12px; cursor:pointer; }
.btn.primary { background:var(--accent); border-color:var(--accent); color:#fff; }
.btn:hover { filter:brightness(1.1); }
.hint { font-size:11px; color:var(--muted); line-height:1.45; }
.msg { display:none; padding:9px 11px; border-radius:8px; font-size:11.5px; font-weight:600; }
.msg.ok { display:block; background:rgba(52,211,153,.14); color:var(--ok); border:1px solid rgba(52,211,153,.35); }
.msg.warn { display:block; background:rgba(251,191,36,.12); color:var(--warn); border:1px solid rgba(251,191,36,.35); }
</style>
</head>
<body>
<div class="wrap">
  <div class="head">
    <div class="title" id="txtTitle">📓 Orca Discbound Notebook Studio — Settings</div>
    <span class="badge">v""" + PLUGIN_VERSION + """</span>
  </div>

  <div class="card">
    <div class="card-t" id="secAi">🤖 AI Image Cover Engine (Real Image Models)</div>
    <div class="grid2">
      <div>
        <label for="cfgProvider" id="lblProv">Active AI Provider:</label>
        <select id="cfgProvider">
          <option value="cloudflare">☁️ Cloudflare Workers AI — FLUX.1 (Free ~170/day, No Card)</option>
          <option value="pollinations">🌸 Pollinations.ai — FLUX (Free Key at enter.pollinations.ai)</option>
          <option value="huggingface">🤗 Hugging Face — FLUX.1 via fal-ai (Credits / PRO)</option>
          <option value="gemini">✨ Google Gemini Image (Pay-as-you-go)</option>
          <option value="openai">🤖 OpenAI Image (GPT-Image-1 / DALL-E 3)</option>
          <option value="ollama_image">🦙 Local Image API (Ollama / SD / ComfyUI)</option>
        </select>
      </div>
      <div>
        <label for="cfgModel" id="lblModel">Provider Primary Model:</label>
        <select id="cfgModel"></select>
      </div>
    </div>

    <div id="rowCfAcct" style="display:none">
      <label for="cfgCfAcct" id="lblCfAcct">Cloudflare Account ID:</label>
      <input type="text" id="cfgCfAcct" placeholder="e.g. a1b2c3d4e5f6... (Cloudflare Dashboard → Workers AI → Use REST API)" autocomplete="off"/>
    </div>

    <div id="rowKey">
      <label for="cfgKey"><span id="lblKey">API Key for Selected Provider:</span> <span id="keyState" style="color:var(--ok)"></span></label>
      <div class="row">
        <input type="password" id="cfgKey" placeholder="Paste your API key / token" autocomplete="off"/>
        <button class="btn" id="btnToggleKey" style="flex:none" title="Show / Hide">👁️</button>
      </div>
      <div class="hint" id="vaultHint">Multi-AI Vault active: Pollinations works free without a key (or add a free enter.pollinations.ai key); Cloudflare Workers AI gives ~200 free FLUX.1 images/day with no card!</div>
    </div>

    <div id="rowOllama" style="display:none">
      <label for="cfgOllamaUrl" id="lblOUrl">Local Image Server URL (Ollama / ComfyUI / Forge):</label>
      <div class="row">
        <input type="text" id="cfgOllamaUrl" value="http://127.0.0.1:11434"/>
        <button class="btn" id="btnDetectOllama" style="flex:none">🔍 Detect Models</button>
      </div>
    </div>

    <div>
      <label for="cfgCustomModel" id="lblCustom">Custom Model ID (optional — overrides dropdown):</label>
      <input type="text" id="cfgCustomModel" placeholder="e.g. @cf/black-forest-labs/flux-1-schnell, imagen-3.0-generate-002"/>
    </div>
  </div>

  <div class="card">
    <div class="card-t" id="secExp">📁 Export &amp; AI Auto-Save Folders</div>
    <div class="grid2">
      <div>
        <label for="cfgExportMode" id="lblExpMode">Default Export Mode:</label>
        <select id="cfgExportMode">
          <option value="download">Instant Download (Default)</option>
          <option value="custom_dir">Custom Folder Path</option>
        </select>
      </div>
      <div id="rowExpDir" style="display:none">
        <label for="cfgExportDir" id="lblExpDir">Custom Export Folder:</label>
        <div class="row" style="gap:6px">
          <input type="text" id="cfgExportDir" placeholder="C:\\Users\\You\\3DPrints\\Notebooks" style="flex:1"/>
          <button class="btn" type="button" id="btnPickExpDir" style="flex:none;padding:7px 10px">📁</button>
        </div>
      </div>
    </div>
    <div>
      <label for="cfgAiSaveDir" id="lblAiSaveDir">AI Covers Auto-Save Folder (optional — auto-saves every AI cover as PNG):</label>
      <div class="row" style="gap:6px">
        <input type="text" id="cfgAiSaveDir" placeholder="C:\\Users\\You\\Pictures\\OrcaDiscbound_AI_Covers" style="flex:1"/>
        <button class="btn" type="button" id="btnPickAiDir" style="flex:none;padding:7px 10px">📁 Use Default Folder</button>
      </div>
    </div>
  </div>

  <div class="row" style="justify-content:flex-end">
    <button class="btn primary" id="btnSaveCfg" style="flex:none">💾 Save Configuration</button>
  </div>
  <div id="cfgMsg" class="msg"></div>
</div>
<script>
const INIT_CFG = """ + cfg_json + r""";
const MODEL_CATALOG = {
  pollinations: [
    { id: "flux", label: "flux (Recommended — Free & Sharp)" },
    { id: "turbo", label: "turbo (Fastest — Free)" },
    { id: "zimage", label: "zimage (Stylized — Free)" }
  ],
  cloudflare: [
    { id: "@cf/black-forest-labs/flux-1-schnell", label: "FLUX.1-schnell (Recommended — ~200 Free/day)" },
    { id: "@cf/black-forest-labs/flux-2-klein-4b", label: "FLUX.2 Klein 4B (~95 Free/day)" },
    { id: "@cf/stabilityai/stable-diffusion-xl-base-1.0", label: "Stable Diffusion XL 1.0 Base" }
  ],
  huggingface: [
    { id: "black-forest-labs/FLUX.1-schnell", label: "FLUX.1-schnell (via fal-ai · HF Credits/PRO)" },
    { id: "black-forest-labs/FLUX.1-dev", label: "FLUX.1-dev (via fal-ai · HF Credits/PRO)" },
    { id: "stabilityai/stable-diffusion-3-medium", label: "Stable Diffusion 3 Medium (hf-inference)" }
  ],
  gemini: [
    { id: "gemini-2.5-flash-image", label: "gemini-2.5-flash-image (Recommended — Nano Banana)" },
    { id: "imagen-3.0-generate-002", label: "imagen-3.0-generate-002 (Imagen 3)" }
  ],
  openai: [
    { id: "gpt-image-1", label: "gpt-image-1 (Recommended — Best Typography)" },
    { id: "dall-e-3", label: "dall-e-3 (Classic HD)" }
  ],
  ollama_image: [
    { id: "x/z-image-turbo", label: "x/z-image-turbo (Ollama Image — Fast)" },
    { id: "x/flux2-klein", label: "x/flux2-klein (Ollama FLUX.2 Klein)" }
  ]
};

if (INIT_CFG.lang === "pt") {
  document.getElementById("txtTitle").textContent = "📓 Orca Discbound Notebook Studio — Configurações";
  document.getElementById("secAi").textContent = "🤖 Motor de Capas com IA (Modelos Reais de Imagem)";
  document.getElementById("lblProv").textContent = "Provedor de IA Ativo:";
  document.getElementById("lblModel").textContent = "Modelo Principal do Provedor:";
  document.getElementById("lblCfAcct").textContent = "Account ID da Cloudflare:";
  document.getElementById("lblKey").textContent = "Chave de API / Token do Provedor:";
  document.getElementById("vaultHint").textContent = "Cofre Multi-IA ativo: Pollinations funciona grátis sem chave (ou use chave grátis de enter.pollinations.ai); Cloudflare Workers AI oferece ~200 imagens FLUX.1 grátis/dia sem cartão!";
  document.getElementById("lblCustom").textContent = "Modelo customizado (opcional — sobrescreve a lista):";
  document.getElementById("secExp").textContent = "📁 Pastas de Exportação & Capas IA";
  document.getElementById("lblExpMode").textContent = "Modo de Exportação Padrão:";
  document.getElementById("lblExpDir").textContent = "Pasta de Exportação (.3MF/.STL):";
  document.getElementById("lblAiSaveDir").textContent = "Pasta para Salvar Capas IA (opcional — salva cada capa gerada em PNG):";
  document.getElementById("btnPickAiDir").textContent = "📁 Usar Pasta Padrão";
  document.getElementById("btnSaveCfg").textContent = "💾 Salvar Configurações";
}

const elProv = document.getElementById("cfgProvider");
const elModel = document.getElementById("cfgModel");
const elCustom = document.getElementById("cfgCustomModel");
const elCfAcct = document.getElementById("cfgCfAcct");
const elKey = document.getElementById("cfgKey");
const elKeySt = document.getElementById("keyState");
const elOUrl = document.getElementById("cfgOllamaUrl");
const elExpMode = document.getElementById("cfgExportMode");
const elExpDir = document.getElementById("cfgExportDir");
const elAiSaveDir = document.getElementById("cfgAiSaveDir");
const elMsg = document.getElementById("cfgMsg");

const pendingKeys = { pollinations: "", cloudflare: "", huggingface: "", gemini: "", openai: "" };
let prevProvider = INIT_CFG.ai_provider || "pollinations";

function populateModels(pv, selectedId) {
  elModel.innerHTML = "";
  const list = MODEL_CATALOG[pv] || [];
  list.forEach(m => {
    const o = document.createElement("option");
    o.value = m.id; o.textContent = m.label;
    elModel.appendChild(o);
  });
  if (selectedId && list.some(m => m.id === selectedId)) elModel.value = selectedId;
  else if (list.length) elModel.value = list[0].id;
}

function syncUI(keepModel) {
  const pv = elProv.value || "pollinations";
  const isO = pv === "ollama_image";
  document.getElementById("rowCfAcct").style.display = (pv === "cloudflare") ? "block" : "none";
  document.getElementById("rowKey").style.display = isO ? "none" : "block";
  document.getElementById("rowOllama").style.display = isO ? "block" : "none";
  document.getElementById("rowExpDir").style.display = (elExpMode.value === "custom_dir") ? "block" : "none";
  populateModels(pv, keepModel ? elModel.value : (pv === INIT_CFG.ai_provider ? INIT_CFG.ai_model : ""));
  const placeholders = {
    pollinations: INIT_CFG.lang === "pt"
      ? "Opcional — deixe vazio para usar grátis sem chave (ou cole chave enter.pollinations.ai)"
      : "Optional — leave blank for instant free mode (or paste enter.pollinations.ai key)",
    cloudflare: "Workers AI API Token (dash.cloudflare.com → Workers AI → Use REST API)",
    huggingface: "hf_... (requires HF PRO or Inference Credits)",
    gemini: "AIza... (Google AI Studio key with billing enabled)",
    openai: "sk-... (OpenAI API key)"
  };
  elKey.value = pendingKeys[pv] || "";
  const hasSaved = Boolean(INIT_CFG.has_keys && INIT_CFG.has_keys[pv]);
  if (hasSaved && !elKey.value) {
    elKeySt.textContent = INIT_CFG.lang === "pt" ? "(salva ✓ — deixe vazio para manter)" : "(saved ✓ — leave blank to keep)";
    elKey.placeholder = "•••••••••••• (saved)";
  } else if (pv === "pollinations" && !elKey.value) {
    elKeySt.textContent = INIT_CFG.lang === "pt" ? "(opcional — grátis sem chave ✓)" : "(optional — works free without key ✓)";
    elKey.placeholder = placeholders.pollinations;
  } else {
    elKeySt.textContent = "";
    elKey.placeholder = placeholders[pv] || "Paste API key";
  }
}

elProv.value = INIT_CFG.ai_provider || "pollinations";
elCustom.value = INIT_CFG.ai_custom_model || "";
elCfAcct.value = INIT_CFG.cloudflare_account_id || "";
elOUrl.value = INIT_CFG.ollama_url || "http://127.0.0.1:11434";
elExpMode.value = INIT_CFG.export_mode || "download";
elExpDir.value = INIT_CFG.custom_export_dir || "";
elAiSaveDir.value = INIT_CFG.ai_save_dir || "";
syncUI(false);

elProv.addEventListener("change", () => {
  if (prevProvider in pendingKeys && elKey.value.trim()) pendingKeys[prevProvider] = elKey.value.trim();
  prevProvider = elProv.value;
  syncUI(false);
});
elExpMode.addEventListener("change", () => {
  document.getElementById("rowExpDir").style.display = (elExpMode.value === "custom_dir") ? "block" : "none";
});
document.getElementById("btnToggleKey").addEventListener("click", () => {
  elKey.type = elKey.type === "password" ? "text" : "password";
});

function postCfg(obj) {
  const s = JSON.stringify(obj);
  if (window.orca && typeof window.orca.postMessage === "function") window.orca.postMessage(s);
  else if (window.chrome && window.chrome.webview && typeof window.chrome.webview.postMessage === "function") window.chrome.webview.postMessage(s);
}

function buildPayload() {
  const pv = elProv.value || "pollinations";
  if (pv in pendingKeys && elKey.value.trim()) pendingKeys[pv] = elKey.value.trim();
  const resolveKey = k => pendingKeys[k] ? pendingKeys[k] : (INIT_CFG.has_keys && INIT_CFG.has_keys[k] ? "__KEEP__" : "");
  return {
    ai_provider: pv,
    ai_model: elModel.value || "",
    ai_custom_model: elCustom.value.trim(),
    cloudflare_account_id: elCfAcct.value.trim(),
    key_pollinations: resolveKey("pollinations"),
    key_cloudflare: resolveKey("cloudflare"),
    key_huggingface: resolveKey("huggingface"),
    key_gemini: resolveKey("gemini"),
    key_openai: resolveKey("openai"),
    ollama_url: elOUrl.value.trim() || "http://127.0.0.1:11434",
    export_mode: elExpMode.value || "download",
    custom_export_dir: elExpDir.value.trim(),
    ai_save_dir: elAiSaveDir.value.trim(),
    updated_at: Date.now()
  };
}

document.getElementById("btnSaveCfg").addEventListener("click", () => {
  const payload = buildPayload();
  if (window.orca && typeof window.orca.saveConfig === "function") {
    try { window.orca.saveConfig(payload); } catch (_) {}
  }
  postCfg(Object.assign({ action: "save_config", source: "config_ui" }, payload));
  ["pollinations", "cloudflare", "huggingface", "gemini", "openai"].forEach(k => {
    if (pendingKeys[k]) {
      INIT_CFG.has_keys[k] = true;
      pendingKeys[k] = "";
    }
  });
  elKey.value = "";
  syncUI(true);
  elMsg.className = "msg ok";
  elMsg.textContent = INIT_CFG.lang === "pt"
    ? "✅ Configurações salvas no Cofre Multi-IA! Volte para a aba ✨ AI para gerar capas reais."
    : "✅ Settings saved to Multi-AI Vault! Switch to the ✨ AI tab to generate real cover art.";
});

document.getElementById("btnPickExpDir").addEventListener("click", () => {
  postCfg({ action: "pick_folder", target: "export_dir", initial_dir: elExpDir.value.trim() });
});
document.getElementById("btnPickAiDir").addEventListener("click", () => {
  postCfg({ action: "pick_folder", target: "ai_save_dir", initial_dir: elAiSaveDir.value.trim() });
});
document.getElementById("btnDetectOllama").addEventListener("click", () => {
  elMsg.className = "msg warn";
  elMsg.textContent = "⏳ Checking local Ollama server...";
  postCfg({ action: "ollama_list_models", ollama_url: elOUrl.value.trim() || "http://127.0.0.1:11434" });
});

window.__onHostMessage = function(raw) {
  let msg = raw;
  try { if (typeof raw === "string") msg = JSON.parse(raw); } catch (_) { return; }
  if (msg && msg.type === "folder_picked") {
    const d = msg.data || {};
    if (d.path) {
      if (d.target === "ai_save_dir") elAiSaveDir.value = d.path;
      else if (d.target === "export_dir") elExpDir.value = d.path;
      elMsg.className = "msg ok";
      elMsg.textContent = (INIT_CFG.lang === "pt" ? "📁 Pasta selecionada: " : "📁 Folder selected: ") + d.path;
    }
    return;
  }
  if (msg && msg.type === "ollama_models_result") {
    const d = msg.data || {};
    if (d.ok && Array.isArray(d.models) && d.models.length) {
      MODEL_CATALOG.ollama_image = d.models.map(m => ({ id: m, label: m + " (Local Ollama)" }));
      if (elProv.value === "ollama_image") populateModels("ollama_image", d.models[0]);
      elMsg.className = "msg ok";
      elMsg.textContent = "✅ Found " + d.models.length + " local model(s): " + d.models.slice(0, 4).join(", ");
    } else {
      elMsg.className = "msg warn";
      elMsg.textContent = "⚠️ " + (d.error || "No local Ollama models found. Run 'ollama serve' first.");
    }
  }
};
window.__orca_on_message = window.__onHostMessage;
</script>
</body>
</html>"""


def _dispatch_message(msg: Any, post: Any = None, cap: Any = None) -> Dict[str, Any]:
    data = json.loads(msg) if isinstance(msg, str) else (msg or {})
    act = str(data.get("action") or "")
    params = dict(data.get("params") or {})

    def _emit(payload: Dict[str, Any]) -> Dict[str, Any]:
        if callable(post):
            try:
                post(json.dumps(payload))
            except Exception:
                pass
        return payload

    if act == "init":
        pi = _read_active_orca_printer()
        if pi:
            _emit({"type": "printer_info", **pi})
        sfonts = _list_system_fonts()
        if sfonts:
            _emit({"type": "system_fonts", "fonts": sfonts})
        with _ENGINE_LOCK:
            res = _ENGINE.generate(params, for_export=False)
        return _emit({"type": "preview_result", "data": res})

    if act == "preview":
        with _ENGINE_LOCK:
            res = _ENGINE.generate(params, for_export=False)
        return _emit({"type": "preview_result", "data": res})

    if act == "export":
        fmt = str(data.get("format") or "3mf").lower()
        is_ft = bool(data.get("is_fittest", False))
        with _ENGINE_LOCK:
            res = _ENGINE.generate(params, for_export=True)
        saved_path = ""
        export_mode = str(data.get("export_mode") or "download").strip().lower()
        cfg_exp = DiscboundConfigStore.load(cap)
        if export_mode != "custom_dir" and cfg_exp.get("export_mode") == "custom_dir":
            export_mode = "custom_dir"
        custom_dir = str(data.get("custom_export_dir") or cfg_exp.get("custom_export_dir") or "").strip()
        if export_mode == "custom_dir" and custom_dir and isinstance(res, dict) and res.get("ok"):
            b64_key = "b64_stl" if fmt == "stl" else ("b64_svg" if fmt == "svg" else "b64_3mf")
            b64_val = res.get(b64_key) or ""
            fname = str(res.get("filename") or "orca_notebook.3mf")
            if fmt in ("stl", "svg") and fname.lower().endswith(".3mf"):
                fname = fname[:-4] + f".{fmt}"
            if b64_val:
                try:
                    target_dir = os.path.expanduser(custom_dir)
                    os.makedirs(target_dir, exist_ok=True)
                    target_path = os.path.join(target_dir, fname)
                    with open(target_path, "wb") as fh:
                        fh.write(base64.b64decode(b64_val))
                    saved_path = target_path
                    res = dict(res)
                    res["b64_3mf"] = ""
                    res["b64_stl"] = ""
                    res["b64_svg"] = ""
                except Exception:
                    saved_path = ""
        return _emit({"type": "export_result", "format": fmt, "is_fittest": is_ft, "saved_path": saved_path, "data": res})

    if act == "get_ai_config":
        return _emit({"type": "ai_config_result", "data": DiscboundConfigStore.public_summary()})

    if act == "save_config" or data.get("type") == "save_config":
        DiscboundConfigStore.save(data, cap=cap)
        summary = DiscboundConfigStore.public_summary()
        if _DOCK_HANDLE is not None and hasattr(_DOCK_HANDLE, "post"):
            try:
                _DOCK_HANDLE.post(json.dumps({"type": "ai_config_result", "data": summary}))
            except Exception:
                pass
        return _emit({"type": "ai_config_result", "data": summary})

    if act == "ollama_list_models":
        o_url = str(data.get("ollama_url") or DiscboundConfigStore.load(cap).get("ollama_url") or "http://127.0.0.1:11434")
        _ensure_ai_network_permission(o_url)
        def _run_ollama_list() -> None:
            try:
                res = _ollama_list_local_models(o_url)
            except Exception as exc:
                res = {"ok": False, "models": [], "error": str(exc)}
            _emit({"type": "ollama_models_result", "data": res})
        try:
            import threading
            threading.Thread(target=_run_ollama_list, daemon=True).start()
            return {"ok": True, "async": True}
        except Exception:
            _run_ollama_list()
            return {"ok": True}

    if act == "pick_folder":
        target = str(data.get("target") or "ai_save_dir")
        home = os.path.expanduser("~")
        if target == "ai_save_dir":
            base_dir = os.path.join(home, "Pictures") if os.path.isdir(os.path.join(home, "Pictures")) else home
            chosen = os.path.join(base_dir, "OrcaDiscbound_AI_Covers")
        else:
            base_dir = os.path.join(home, "Documents") if os.path.isdir(os.path.join(home, "Documents")) else home
            chosen = os.path.join(base_dir, "OrcaDiscbound_Exports")
        try:
            os.makedirs(chosen, exist_ok=True)
        except Exception:
            pass
        return _emit({"type": "folder_picked", "data": {"target": target, "path": chosen}})

    if act == "ai_generate_cover":
        cfg_now = DiscboundConfigStore.load(cap)
        merged_req = {
            "provider": str(data.get("provider") or cfg_now.get("ai_provider") or "pollinations"),
            "api_key": str(data.get("api_key") or DiscboundConfigStore.active_key(cfg_now) or ""),
            "cloudflare_account_id": str(data.get("cloudflare_account_id") or cfg_now.get("cloudflare_account_id") or ""),
            "model": str(data.get("model") or DiscboundConfigStore.active_model(cfg_now) or ""),
            "ollama_url": str(data.get("ollama_url") or cfg_now.get("ollama_url") or "http://127.0.0.1:11434"),
            "prompt": str(data.get("prompt") or ""),
        }
        o_url = merged_req["ollama_url"]
        prov = merged_req["provider"].strip().lower()
        _ensure_ai_network_permission(o_url if prov.startswith("ollama") else "")
        ai_save_dir = str(data.get("ai_save_dir") or cfg_now.get("ai_save_dir") or "").strip()
        def _run_ai_gen() -> None:
            try:
                res = _ai_generate_cover(merged_req)
                if isinstance(res, dict) and res.get("ok") and res.get("data_url") and ai_save_dir:
                    try:
                        os.makedirs(ai_save_dir, exist_ok=True)
                        durl = str(res["data_url"])
                        if "," in durl:
                            hdr, b64_body = durl.split(",", 1)
                            raw_img = base64.b64decode(b64_body)
                            ts = time.strftime("%Y%m%d_%H%M%S")
                            pv_slug = re.sub(r"[^a-z0-9]+", "_", str(merged_req.get("provider") or "ai").lower()).strip("_") or "ai"
                            out_name = f"ai_cover_{ts}_{pv_slug}.png"
                            out_path = os.path.join(ai_save_dir, out_name)
                            if Image is not None:
                                Image.open(io.BytesIO(raw_img)).convert("RGBA").save(out_path, format="PNG")
                            else:
                                ext = "jpg" if "jpeg" in hdr.lower() else ("webp" if "webp" in hdr.lower() else "png")
                                out_name = f"ai_cover_{ts}_{pv_slug}.{ext}"
                                out_path = os.path.join(ai_save_dir, out_name)
                                with open(out_path, "wb") as _f:
                                    _f.write(raw_img)
                            res["saved_path"] = out_path
                            res["saved_filename"] = out_name
                            base_note = str(res.get("note") or "Generated!").rstrip()
                            res["note"] = f"{base_note} · 💾 Saved: {out_name}"
                    except Exception:
                        pass
            except Exception as exc:
                res = {"ok": False, "error": str(exc)}
            _emit({"type": "ai_cover_result", "data": res})
        try:
            import threading
            threading.Thread(target=_run_ai_gen, daemon=True).start()
            return {"ok": True, "async": True}
        except Exception:
            _run_ai_gen()
            return {"ok": True}

    return {"ok": False, "error": f"Unknown action: {act}"}


def _open_or_show_dock() -> Any:
    global _DOCK_HANDLE
    if _DOCK_HANDLE is not None:
        try:
            _DOCK_HANDLE.show()
            return _DOCK_HANDLE
        except Exception:
            _DOCK_HANDLE = None
    ui = getattr(orca, "ui", None) if orca else None
    if ui is None or not hasattr(ui, "create_dock_panel"):
        return None

    def _on_msg(raw: Any) -> None:
        post_fn = (
            (lambda m: _DOCK_HANDLE.post(m if isinstance(m, str) else json.dumps(m)))
            if (_DOCK_HANDLE is not None and hasattr(_DOCK_HANDLE, "post"))
            else (lambda _m: None)
        )
        _dispatch_message(raw, post_fn)

    def _on_close() -> None:
        global _DOCK_HANDLE
        _DOCK_HANDLE = None

    _DOCK_HANDLE = ui.create_dock_panel(
        html=get_html(),
        title=f"{PLUGIN_NAME} v{PLUGIN_VERSION}",
        width=1220,
        height=780,
        on_message=_on_msg,
        on_close=_on_close,
        dock="right",
    )
    return _DOCK_HANDLE


def _close_dock() -> None:
    global _DOCK_HANDLE
    if _DOCK_HANDLE is not None:
        try:
            _DOCK_HANDLE.close()
        except Exception:
            pass
        _DOCK_HANDLE = None


try:
    import orca  # type: ignore
except Exception:
    orca = None

_ScriptBase = getattr(getattr(orca, "script", None), "ScriptPluginCapabilityBase", object) if orca else object
_PagesBase = getattr(getattr(orca, "pages", None), "PagesPluginCapabilityBase", object) if orca else object
_PluginBase = getattr(orca, "base", object) if orca else object


class DiscboundPageCapability(_PagesBase):
    def __init__(self) -> None:
        try:
            super().__init__()
        except Exception:
            pass
        DiscboundConfigStore.register(self)

    def get_name(self) -> str:
        return PLUGIN_NAME

    def has_config_ui(self) -> bool:
        return True

    def get_config_ui(self) -> str:
        return build_config_ui_html(self)

    def get_default_config(self) -> Dict[str, Any]:
        return DiscboundConfigStore.default_config_dict()

    def on_load(self) -> None:
        DiscboundConfigStore.load(self)

    def get_ui(self) -> str:
        DiscboundConfigStore.load(self)
        return get_html()

    def get_html(self) -> str:
        DiscboundConfigStore.load(self)
        return get_html()

    def on_message(self, raw: Any) -> None:
        post_fn = (lambda m: self.post_message(m if isinstance(m, str) else json.dumps(m))) if hasattr(self, "post_message") else (lambda _m: None)
        _dispatch_message(raw, post_fn, cap=self)


class DiscboundScriptCapability(_ScriptBase):
    def __init__(self) -> None:
        try:
            super().__init__()
        except Exception:
            pass
        DiscboundConfigStore.register(self)

    def get_name(self) -> str:
        return PLUGIN_NAME

    def has_config_ui(self) -> bool:
        return True

    def get_config_ui(self) -> str:
        return build_config_ui_html(self)

    def get_default_config(self) -> Dict[str, Any]:
        return DiscboundConfigStore.default_config_dict()

    def on_load(self) -> None:
        DiscboundConfigStore.load(self)

    def on_unload(self) -> None:
        _close_dock()

    def on_message(self, raw: Any) -> None:
        post_fn = (lambda m: self.post_message(m if isinstance(m, str) else json.dumps(m))) if hasattr(self, "post_message") else (lambda _m: None)
        _dispatch_message(raw, post_fn, cap=self)

    def execute(self) -> Any:
        if not orca:
            run_self_tests()
            return None
        DiscboundConfigStore.load(self)
        _open_or_show_dock()
        return orca.ExecutionResult.success(f"{PLUGIN_NAME} v{PLUGIN_VERSION} ready.")


if orca and hasattr(orca, "plugin"):
    @orca.plugin
    class OrcaDiscboundNotebookStudioPlugin(_PluginBase):
        def register_capabilities(self) -> None:
            if hasattr(orca, "request_permissions"):
                try:
                    orca.request_permissions(
                        network_http=list(_AI_DEFAULT_HOSTS),
                        threading=True,
                    )
                except Exception:
                    pass
            orca.register_capability(DiscboundScriptCapability)
            orca.register_capability(DiscboundPageCapability)


if __name__ == "__main__":
    run_self_tests()