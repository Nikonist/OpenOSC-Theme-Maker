#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenOSC Theme Maker v1.0
A desktop application to create and edit theme.json files for Zoyi ZT-703S / ZT-706S
running OpenOSC firmware.
"""

from __future__ import annotations

import json
import os
import sys
import math
from copy import deepcopy
from typing import Dict, Any, List, Optional, Tuple

# GUI / imaging imports
try:
    import tkinter as tk
    from tkinter import ttk, colorchooser, filedialog, messagebox, font as tkfont
    _HAS_TK = True
except ImportError:
    _HAS_TK = False
    tk = ttk = colorchooser = filedialog = messagebox = tkfont = None

try:
    from PIL import Image, ImageDraw, ImageFont
    try:
        from PIL import ImageTk
    except ImportError:
        ImageTk = None
    _HAS_PIL = True
except ImportError:
    _HAS_PIL = False
    Image = ImageDraw = ImageFont = ImageTk = None

APP_NAME = "OpenOSC Theme Maker"
APP_VERSION = "1.0"
SCREEN_W, SCREEN_H = 320, 240
PREVIEW_SCALE = 2  # 640x480 preview

# ---------------------------------------------------------------------------
# Default theme data (mirrors OpenOSC Theme::defaults for Cards layout)
# ---------------------------------------------------------------------------

DEFAULT_COLORS = {
    "background": "#0B1120",
    "foreground": "#E2E8F0",
    "accent": "#38BDF8",
    "grid": "#243449",
    "channel1": "#FACC15",
    "channel2": "#38BDF8",
    "panel": "#132034",
    "muted": "#94A3B8",
    "generator": "#FB923C",
    "math": "#4ADE80",
    "reference": "#A78BFA",
    "cursor": "#E2E8F0",
}

ELEMENT_NAMES = [
    "status", "waveform", "measurements", "reading", "unit",
    "icon", "parameters", "details", "preview"
]

SCREEN_KEYS = ["scope", "multimeter", "generator"]

# Approximate default element layouts (Cards preset). Positions are device pixels.
# These are used both for the live preview mock and as the baseline when emitting
# theme.json (only non-default overrides are written, matching firmware behaviour).

def _make_default_elements(layout: str = "cards") -> Dict[str, List[Dict[str, Any]]]:
    """Return element style lists for scope / multimeter / generator."""
    fg = DEFAULT_COLORS["foreground"]
    ac = DEFAULT_COLORS["accent"]
    ch1 = DEFAULT_COLORS["channel1"]

    # Scope (mode 0)
    scope = [
        {"id": "status", "x": 6, "y": 2, "width": 160, "height": 16, "color": fg, "font": 12, "visible": True, "z": 0},
        {"id": "waveform", "x": 12, "y": 55, "width": 296, "height": 145, "color": fg, "font": 12, "visible": True, "z": 1},
        {"id": "measurements", "x": 0, "y": 210, "width": 320, "height": 30, "color": fg, "font": 12, "visible": True, "z": 2},
        {"id": "reading", "x": 25, "y": 87, "width": 230, "height": 48, "color": fg, "font": 32, "visible": False, "z": 3},
        {"id": "unit", "x": 240, "y": 102, "width": 70, "height": 32, "color": ac, "font": 24, "visible": False, "z": 4},
        {"id": "icon", "x": 280, "y": 8, "width": 24, "height": 24, "color": fg, "font": 12, "visible": False, "z": 5},
        {"id": "parameters", "x": 2, "y": 22, "width": 316, "height": 32, "color": ch1, "font": 12, "visible": True, "z": 6},
        {"id": "details", "x": 12, "y": 66, "width": 296, "height": 18, "color": fg, "font": 14, "visible": False, "z": 7},
        {"id": "preview", "x": 12, "y": 179, "width": 296, "height": 52, "color": ac, "font": 12, "visible": False, "z": 8},
    ]

    # Multimeter (mode 1)
    meter = [
        {"id": "status", "x": 6, "y": 2, "width": 160, "height": 16, "color": fg, "font": 12, "visible": True, "z": 0},
        {"id": "waveform", "x": 12, "y": 55, "width": 296, "height": 145, "color": fg, "font": 12, "visible": False, "z": 1},
        {"id": "measurements", "x": 12, "y": 149, "width": 296, "height": 89, "color": fg, "font": 12, "visible": True, "z": 2},
        {"id": "reading", "x": 12, "y": 82, "width": 296, "height": 64, "color": fg, "font": 64, "visible": True, "z": 3},
        {"id": "unit", "x": 236, "y": 56, "width": 72, "height": 26, "color": ac, "font": 24, "visible": True, "z": 4},
        {"id": "icon", "x": 280, "y": 8, "width": 24, "height": 24, "color": fg, "font": 12, "visible": False, "z": 5},
        {"id": "parameters", "x": 2, "y": 22, "width": 316, "height": 32, "color": ac, "font": 12, "visible": True, "z": 6},
        {"id": "details", "x": 72, "y": 62, "width": 160, "height": 18, "color": fg, "font": 14, "visible": True, "z": 7},
        {"id": "preview", "x": 12, "y": 179, "width": 296, "height": 52, "color": ac, "font": 12, "visible": False, "z": 8},
    ]

    # Generator (mode 2) – similar shell to scope with generator accent
    gen = deepcopy(scope)
    for e in gen:
        if e["id"] == "parameters":
            e["color"] = DEFAULT_COLORS["generator"]
        if e["id"] == "waveform":
            e["visible"] = True
        if e["id"] in ("reading", "unit"):
            e["visible"] = False

    if layout == "legacy":
        for lst in (scope, meter, gen):
            for e in lst:
                if e["id"] == "status":
                    e.update({"x": 10, "y": 8, "width": 300, "height": 20})
                if e["id"] == "parameters":
                    e["visible"] = False
                if e["id"] == "waveform" and lst is scope:
                    e.update({"y": 38, "height": 160})

    return {"scope": scope, "multimeter": meter, "generator": gen}


# Plot section must match OpenOSC PlotJson::encode / PlotJson::parse.
# mode MUST be one of: yt, xy, fft, yt_fft  (NOT "time")
# reduction: peak | mean | auto
# interpolation: linear | sinc | spline
DEFAULT_PLOT = {
    "mode": "yt",
    "style": "vectors",
    "grid": "full",
    "math": "off",
    "reduction": "peak",
    "interpolation": "sinc",
    "zoom": 1,
    "zoom_out": 1,
    "pan_ppb": 0,
    "pan_permille": 0,
    "persistence_ms": 0,
    "averaging": 1,
    "lock_trigger": True,
    "show_trigger": True,
    "show_zero": True,
    "glow": False,
    "peak_hold": False,
    "show_scale": True,
    "grid_brightness": 100,
    "fft": {
        "channel": 0,
        "window": "hann",
        "scale": "dbfs",
        "remove_dc": True,
    },
    "counter": {
        "source": 0,
        "average": 1,
        "ppm": 0,
    },
    "channels": [
        {
            "position_permille": 500,
            "gain_percent": 100,
            "width": 1,
            "opacity": 255,
            "visible": True,
            "invert": False,
            "trace_brightness": 100,
            "grade": "off",
        },
        {
            "position_permille": 500,
            "gain_percent": 100,
            "width": 1,
            "opacity": 255,
            "visible": True,
            "invert": False,
            "trace_brightness": 100,
            "grade": "off",
        },
    ],
    "cursors": {
        "time": False,
        "voltage": False,
        "channel": 0,
        "a_x": 250,
        "b_x": 750,
        "a_y": 250,
        "b_y": 750,
    },
}


def hex_to_rgb(h: str) -> Tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{r:02X}{g:02X}{b:02X}"


# ---------------------------------------------------------------------------
# Theme model
# ---------------------------------------------------------------------------

class ThemeModel:
    def __init__(self):
        self.reset()

    def reset(self, layout: str = "cards"):
        self.schema = 1
        self.palette_revision = 1
        self.layout = layout
        self.colors = deepcopy(DEFAULT_COLORS)
        self.plot = deepcopy(DEFAULT_PLOT)
        self.elements = _make_default_elements(layout)
        self.device = "ZT-706S"  # or ZT-703S (cosmetic for now)
        self.view = "scope"  # scope | multimeter | generator

    def to_dict(self) -> Dict[str, Any]:
        """Produce a theme.json compatible document.
        Only writes element properties that differ from the stock defaults
        for the chosen layout (matches firmware ThemeJson::encode behaviour).
        """
        # Ensure plot is firmware-valid (mode must be yt/xy/fft/yt_fft)
        plot = deepcopy(self.plot)
        mode = plot.get("mode", "yt")
        if mode not in ("yt", "xy", "fft", "yt_fft"):
            plot["mode"] = "yt"
        # Fill any missing keys from DEFAULT_PLOT so the device parser is happy
        for k, v in DEFAULT_PLOT.items():
            if k not in plot:
                plot[k] = deepcopy(v)
            elif k in ("fft", "counter", "cursors") and isinstance(v, dict) and isinstance(plot.get(k), dict):
                for sk, sv in v.items():
                    plot[k].setdefault(sk, deepcopy(sv))

        defaults = _make_default_elements(self.layout)
        doc: Dict[str, Any] = {
            "schema": self.schema,
            "palette_revision": self.palette_revision,
            "layout": self.layout,
            "plot": plot,
            "colors": {k: v.upper() if isinstance(v, str) else v for k, v in self.colors.items()},
        }
        for screen in SCREEN_KEYS:
            arr = []
            base_list = defaults[screen]
            cur_list = self.elements[screen]
            for i, e in enumerate(cur_list):
                base = base_list[i]
                obj: Dict[str, Any] = {"id": e["id"]}
                for key in ("x", "y", "width", "height", "visible", "font", "z"):
                    if e.get(key) != base.get(key):
                        obj[key] = e[key]
                # Always write color (firmware always emits it)
                obj["color"] = e.get("color", base.get("color", "#E2E8F0")).upper()
                if e.get("icon"):
                    obj["icon"] = e["icon"]
                arr.append(obj)
            doc[screen] = arr
        return doc

    def from_dict(self, data: Dict[str, Any]):
        self.schema = data.get("schema", 1)
        self.palette_revision = data.get("palette_revision", 1)
        self.layout = data.get("layout", "cards")
        if "colors" in data:
            for k, v in data["colors"].items():
                if k in self.colors and isinstance(v, str):
                    self.colors[k] = v if v.startswith("#") else f"#{v}"
        if "plot" in data:
            # Deep-merge plot so nested fft/counter/channels are preserved
            incoming = data["plot"]
            for k, v in incoming.items():
                if k in ("fft", "counter", "cursors") and isinstance(v, dict):
                    self.plot.setdefault(k, {})
                    if isinstance(self.plot[k], dict):
                        self.plot[k].update(v)
                    else:
                        self.plot[k] = v
                elif k == "channels" and isinstance(v, list):
                    self.plot["channels"] = v
                else:
                    self.plot[k] = v
            # Firmware only accepts yt / xy / fft / yt_fft
            mode = self.plot.get("mode", "yt")
            if mode in ("time", "Time", "yt_time"):
                self.plot["mode"] = "yt"
            elif mode not in ("yt", "xy", "fft", "yt_fft"):
                self.plot["mode"] = "yt"
        defaults = _make_default_elements(self.layout)
        for screen in SCREEN_KEYS:
            if screen not in data:
                continue
            base_list = defaults[screen]
            for item in data[screen]:
                eid = item.get("id")
                if not eid:
                    continue
                for i, e in enumerate(self.elements[screen]):
                    if e["id"] == eid:
                        for key in ("x", "y", "width", "height", "visible", "font", "z", "color", "icon"):
                            if key in item:
                                e[key] = item[key]
                        break

    def json_text(self, pretty: bool = True) -> str:
        doc = self.to_dict()
        if pretty:
            return json.dumps(doc, indent=2, ensure_ascii=False)
        return json.dumps(doc, separators=(",", ":"), ensure_ascii=False)


# ---------------------------------------------------------------------------
# Preview renderer (PIL)
# ---------------------------------------------------------------------------

class PreviewRenderer:
    def __init__(self):
        self._font_cache: Dict[int, Any] = {}
        self._try_load_fonts()

    def _try_load_fonts(self):
        # Prefer monospaced / clean fonts available on most systems
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
            "C:/Windows/Fonts/consola.ttf",
            "C:/Windows/Fonts/cour.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/System/Library/Fonts/Menlo.ttc",
        ]
        self._ttf = None
        for p in candidates:
            if os.path.isfile(p):
                self._ttf = p
                break

    def _font(self, size: int):
        if size not in self._font_cache:
            try:
                if self._ttf:
                    self._font_cache[size] = ImageFont.truetype(self._ttf, size)
                else:
                    self._font_cache[size] = ImageFont.load_default()
            except Exception:
                self._font_cache[size] = ImageFont.load_default()
        return self._font_cache[size]

    def render(self, model: ThemeModel, scale: int = PREVIEW_SCALE) -> Image.Image:
        colors = model.colors
        bg = hex_to_rgb(colors["background"])
        fg = hex_to_rgb(colors["foreground"])
        ac = hex_to_rgb(colors["accent"])
        grid_c = hex_to_rgb(colors["grid"])
        ch1 = hex_to_rgb(colors["channel1"])
        ch2 = hex_to_rgb(colors["channel2"])
        panel = hex_to_rgb(colors["panel"])
        muted = hex_to_rgb(colors["muted"])
        gen_c = hex_to_rgb(colors["generator"])
        math_c = hex_to_rgb(colors["math"])

        img = Image.new("RGB", (SCREEN_W, SCREEN_H), bg)
        draw = ImageDraw.Draw(img)

        view = model.view
        elems = {e["id"]: e for e in model.elements[view]}

        # --- Background panel / status area ---
        # Top status bar background
        draw.rectangle([0, 0, SCREEN_W, 20], fill=panel)

        # Status text
        st = elems.get("status")
        if st and st.get("visible", True):
            font = self._font(max(10, st.get("font", 12)))
            text_c = hex_to_rgb(st.get("color", colors["foreground"]))
            if view == "scope":
                draw.text((st["x"], st["y"]), "STOP  1.00V  1.00ms  CH1", fill=text_c, font=font)
            elif view == "multimeter":
                draw.text((st["x"], st["y"]), "AUTO  HOLD", fill=text_c, font=font)
            else:
                draw.text((st["x"], st["y"]), "AWG  1 kHz  SINE", fill=text_c, font=font)

        # Parameter cards (4 zones)
        pr = elems.get("parameters")
        if pr and pr.get("visible", True):
            card_h = pr["height"]
            card_y = pr["y"]
            zone_w = pr["width"] // 4
            labels = {
                "scope": ["1.00 V", "1.00 ms", "DC", "TRIG"],
                "multimeter": ["VDC", "AUTO", "RANGE", "REL"],
                "generator": ["1.000 kHz", "1.00 Vpp", "SINE", "0°"],
            }.get(view, ["A", "B", "C", "D"])
            pcol = hex_to_rgb(pr.get("color", colors["accent"]))
            font = self._font(max(10, pr.get("font", 12)))
            for i, lab in enumerate(labels):
                x0 = pr["x"] + i * zone_w
                draw.rectangle([x0 + 1, card_y, x0 + zone_w - 2, card_y + card_h - 1], outline=pcol, width=1)
                # subtle fill
                draw.rectangle([x0 + 2, card_y + 1, x0 + zone_w - 3, card_y + card_h - 2], fill=panel)
                tw = draw.textlength(lab, font=font) if hasattr(draw, "textlength") else len(lab) * 6
                draw.text((x0 + (zone_w - tw) // 2, card_y + 8), lab, fill=pcol, font=font)

        if view == "scope" or view == "generator":
            # Waveform area
            wf = elems.get("waveform")
            if wf and wf.get("visible", True):
                x, y, w, h = wf["x"], wf["y"], wf["width"], wf["height"]
                # Plot background
                draw.rectangle([x, y, x + w, y + h], fill=bg)
                # Grid
                for gx in range(0, 11):
                    px = x + int(gx * w / 10)
                    draw.line([(px, y), (px, y + h)], fill=grid_c, width=1)
                for gy in range(0, 9):
                    py = y + int(gy * h / 8)
                    draw.line([(x, py), (x + w, py)], fill=grid_c, width=1)
                # Centre axes a bit brighter
                draw.line([(x + w // 2, y), (x + w // 2, y + h)], fill=tuple(min(255, c + 40) for c in grid_c), width=1)
                draw.line([(x, y + h // 2), (x + w, y + h // 2)], fill=tuple(min(255, c + 40) for c in grid_c), width=1)

                # Synthetic sine / triangle traces
                mid = y + h // 2
                amp = h // 3
                points1 = []
                points2 = []
                for i in range(w):
                    t = i / w * 4 * math.pi
                    yy1 = mid - int(amp * math.sin(t))
                    yy2 = mid - int(amp * 0.6 * math.sin(t * 1.5 + 1.0))
                    points1.append((x + i, max(y, min(y + h - 1, yy1))))
                    points2.append((x + i, max(y, min(y + h - 1, yy2))))
                if view == "generator":
                    # Generator uses the generator accent colour for the main waveform
                    if len(points1) > 1:
                        draw.line(points1, fill=gen_c, width=2)
                    # small marker
                    draw.polygon([(x + w // 2 - 4, y + 2), (x + w // 2 + 4, y + 2), (x + w // 2, y + 8)], fill=gen_c)
                else:
                    if len(points1) > 1:
                        draw.line(points1, fill=ch1, width=2)
                    if len(points2) > 1:
                        draw.line(points2, fill=ch2, width=1)
                    # Trigger marker
                    draw.polygon([(x + w // 2 - 4, y + 2), (x + w // 2 + 4, y + 2), (x + w // 2, y + 8)], fill=ac)

            # Footer measurements
            ms = elems.get("measurements")
            if ms and ms.get("visible", True):
                font = self._font(max(10, ms.get("font", 12)))
                text_c = hex_to_rgb(ms.get("color", colors["foreground"]))
                y0 = ms["y"]
                draw.rectangle([0, y0, SCREEN_W, SCREEN_H], fill=panel)
                if view == "generator":
                    draw.text((8, y0 + 6), "Freq 1.000 kHz   Amp 1.00 Vpp   Offset 0.00 V", fill=text_c, font=font)
                    draw.text((8, y0 + 18), "SINE  0°  HIGH-Z", fill=muted, font=font)
                else:
                    draw.text((8, y0 + 6), "Vpp 2.00 V   Freq 1.000 kHz   Duty 50.0 %", fill=text_c, font=font)
                    draw.text((8, y0 + 18), "CH1  CH2  MATH", fill=muted, font=font)

        elif view == "multimeter":
            # Large reading
            rd = elems.get("reading")
            if rd and rd.get("visible", True):
                font = self._font(min(56, max(20, rd.get("font", 48))))
                text_c = hex_to_rgb(rd.get("color", colors["foreground"]))
                value = "1.234"
                # Centre roughly
                try:
                    bbox = draw.textbbox((0, 0), value, font=font)
                    tw = bbox[2] - bbox[0]
                except Exception:
                    tw = len(value) * (rd.get("font", 48) // 2)
                tx = rd["x"] + (rd["width"] - tw) // 2
                ty = rd["y"] + 4
                draw.text((tx, ty), value, fill=text_c, font=font)

            # Unit badge
            un = elems.get("unit")
            if un and un.get("visible", True):
                font = self._font(max(14, un.get("font", 24)))
                text_c = hex_to_rgb(un.get("color", colors["accent"]))
                draw.text((un["x"] + 4, un["y"] + 2), "V", fill=text_c, font=font)

            # Details / function
            dt = elems.get("details")
            if dt and dt.get("visible", True):
                font = self._font(max(11, dt.get("font", 14)))
                text_c = hex_to_rgb(dt.get("color", colors["foreground"]))
                draw.text((dt["x"], dt["y"]), "DC Voltage", fill=text_c, font=font)

            # Secondary measurements area
            ms = elems.get("measurements")
            if ms and ms.get("visible", True):
                font = self._font(max(10, ms.get("font", 12)))
                text_c = hex_to_rgb(ms.get("color", colors["foreground"]))
                y0 = ms["y"]
                draw.rectangle([ms["x"], y0, ms["x"] + ms["width"], y0 + ms["height"]], outline=panel, width=1)
                draw.text((ms["x"] + 8, y0 + 10), "Max  1.250 V", fill=text_c, font=font)
                draw.text((ms["x"] + 8, y0 + 28), "Min  1.210 V", fill=text_c, font=font)
                draw.text((ms["x"] + 8, y0 + 46), "Avg  1.232 V", fill=muted, font=font)
                draw.text((ms["x"] + 160, y0 + 10), "Bar", fill=muted, font=font)
                # simple bar
                draw.rectangle([ms["x"] + 160, y0 + 30, ms["x"] + 280, y0 + 42], outline=ac, width=1)
                draw.rectangle([ms["x"] + 160, y0 + 30, ms["x"] + 230, y0 + 42], fill=ac)

        # Scale up
        if scale != 1:
            img = img.resize((SCREEN_W * scale, SCREEN_H * scale), Image.NEAREST)
        return img


# ---------------------------------------------------------------------------
# Main Application
# ---------------------------------------------------------------------------

class ThemeMakerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.configure(bg="#1e1e2e")

        # Adapt to screen resolution and start maximized / near full-screen
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        # Leave a small margin so window decorations / taskbar stay usable
        w = max(1000, int(sw * 0.96))
        h = max(700, int(sh * 0.92))
        x = (sw - w) // 2
        y = max(0, (sh - h) // 2 - 20)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(900, 600)
        try:
            # Windows / most desktops: maximize
            self.state("zoomed")
        except Exception:
            try:
                self.attributes("-zoomed", True)
            except Exception:
                pass

        self.model = ThemeModel()
        self.renderer = PreviewRenderer()
        self._photo = None
        self._updating = False
        self._preview_scale = 2  # will be adjusted dynamically

        self._build_style()
        self._build_ui()
        self._recolor_elements_from_palette()
        self._update_color_relevance()
        self._refresh_preview()
        self._refresh_json()

        # Recompute preview scale when the window is resized
        self.bind("<Configure>", self._on_resize)
        # Force a scale recalculation after the window is fully mapped
        self.after(200, self._on_resize)

    def _build_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TFrame", background="#1e1e2e")
        style.configure("TLabel", background="#1e1e2e", foreground="#cdd6f4")
        style.configure("TButton", padding=6)
        style.configure("TLabelframe", background="#1e1e2e", foreground="#89b4fa")
        style.configure("TLabelframe.Label", background="#1e1e2e", foreground="#89b4fa")
        style.configure("TRadiobutton", background="#1e1e2e", foreground="#cdd6f4")
        style.configure("TCombobox", fieldbackground="#313244", foreground="#cdd6f4")
        style.configure("TCheckbutton", background="#1e1e2e", foreground="#cdd6f4")
        style.map("TRadiobutton", background=[("active", "#313244")])
        style.map("TCheckbutton", background=[("active", "#313244")])

    def _build_ui(self):
        # Menu
        menubar = tk.Menu(self)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="New Theme", command=self._on_new)
        file_menu.add_command(label="Open theme.json…", command=self._on_open)
        file_menu.add_command(label="Save theme.json…", command=self._on_save)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)
        menubar.add_cascade(label="File", menu=file_menu)

        preset_menu = tk.Menu(menubar, tearoff=0)
        preset_menu.add_command(label="Default (Dark)", command=lambda: self._apply_preset("default"))
        preset_menu.add_command(label="High Contrast", command=lambda: self._apply_preset("high_contrast"))
        preset_menu.add_command(label="Amber", command=lambda: self._apply_preset("amber"))
        preset_menu.add_command(label="Daylight", command=lambda: self._apply_preset("daylight"))
        menubar.add_cascade(label="Presets", menu=preset_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="About", command=self._on_about)
        help_menu.add_command(label="How to apply on device", command=self._on_howto)
        menubar.add_cascade(label="Help", menu=help_menu)
        self.config(menu=menubar)

        # Main layout: left controls | centre preview | right JSON
        main = ttk.Frame(self)
        main.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        left = ttk.Frame(main, width=280)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        left.pack_propagate(False)

        centre = ttk.Frame(main)
        centre.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        right = ttk.Frame(main, width=320)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))
        right.pack_propagate(False)

        # ---- Left panel ----
        # View
        view_fr = ttk.LabelFrame(left, text="Preview Screen")
        view_fr.pack(fill=tk.X, pady=(0, 6))
        self.view_var = tk.StringVar(value=self.model.view)
        for v, label in (("scope", "Oscilloscope"), ("multimeter", "Multimeter"), ("generator", "Generator")):
            ttk.Radiobutton(view_fr, text=label, variable=self.view_var, value=v,
                            command=self._on_view).pack(anchor=tk.W, padx=6, pady=2)

        # Colors – fixed 3-column grid (stable layout, no shift when mode changes)
        # expand=True so its bottom sits flush with the preview frame bottom
        col_fr = ttk.LabelFrame(left, text="Palette Colors")
        col_fr.pack(fill=tk.BOTH, expand=True, pady=(0, 0))

        self.color_buttons: Dict[str, tk.Button] = {}
        self.color_labels: Dict[str, ttk.Label] = {}
        color_keys = [
            ("background", "Background"),
            ("foreground", "Foreground"),
            ("accent", "Accent"),
            ("grid", "Grid"),
            ("channel1", "Channel 1"),
            ("channel2", "Channel 2"),
            ("panel", "Panel"),
            ("muted", "Muted"),
            ("generator", "Generator"),
            ("math", "Math"),
            ("reference", "Reference"),
            ("cursor", "Cursor"),
        ]

        grid = ttk.Frame(col_fr)
        grid.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        cols = 3
        for idx, (key, label) in enumerate(color_keys):
            r, c = divmod(idx, cols)
            cell = ttk.Frame(grid)
            cell.grid(row=r, column=c, sticky="nsew", padx=4, pady=4)
            # Fixed-size swatch – border width never changes (avoids layout shift)
            btn = tk.Button(
                cell,
                text="",
                width=8,
                height=2,
                relief=tk.FLAT,
                bd=0,
                highlightthickness=3,
                highlightbackground="#313244",
                highlightcolor="#313244",
                cursor="hand2",
                command=lambda k=key: self._pick_color(k),
            )
            btn.pack(fill=tk.X)
            lbl = ttk.Label(cell, text=label, anchor="center", font=("", 8))
            lbl.pack(fill=tk.X, pady=(3, 0))
            self.color_buttons[key] = btn
            self.color_labels[key] = lbl

        for c in range(cols):
            grid.columnconfigure(c, weight=1)
        for r in range((len(color_keys) + cols - 1) // cols):
            grid.rowconfigure(r, weight=1)

        self._update_color_buttons()

        # ---- Centre: Preview ----
        prev_fr = ttk.LabelFrame(centre, text="Device Display Preview")
        prev_fr.pack(fill=tk.BOTH, expand=True)

        self.preview_label = tk.Label(prev_fr, bg="#000000", bd=2, relief=tk.SUNKEN)
        self.preview_label.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # ---- Right: JSON + actions ----
        act_fr = ttk.Frame(right)
        act_fr.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(act_fr, text="Copy JSON", command=self._copy_json).pack(side=tk.LEFT, padx=2)
        ttk.Button(act_fr, text="Save As…", command=self._on_save).pack(side=tk.LEFT, padx=2)
        ttk.Button(act_fr, text="Reset", command=self._on_new).pack(side=tk.LEFT, padx=2)

        json_fr = ttk.LabelFrame(right, text="theme.json (copy to /openosc/UI/theme.json)")
        json_fr.pack(fill=tk.BOTH, expand=True)

        self.json_text = tk.Text(json_fr, wrap=tk.NONE, bg="#11111b", fg="#a6e3a1",
                                 insertbackground="#cdd6f4", font=("Consolas", 9),
                                 relief=tk.FLAT, padx=6, pady=6)
        yscroll = ttk.Scrollbar(json_fr, orient=tk.VERTICAL, command=self.json_text.yview)
        xscroll = ttk.Scrollbar(json_fr, orient=tk.HORIZONTAL, command=self.json_text.xview)
        self.json_text.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        yscroll.pack(side=tk.RIGHT, fill=tk.Y)
        xscroll.pack(side=tk.BOTTOM, fill=tk.X)
        self.json_text.pack(fill=tk.BOTH, expand=True)

        # Status bar
        self.status = tk.StringVar(value="Ready – edit colors and export theme.json")
        sb = ttk.Label(self, textvariable=self.status, relief=tk.SUNKEN, anchor=tk.W)
        sb.pack(side=tk.BOTTOM, fill=tk.X)

    # ---- Event handlers ----

    def _on_view(self):
        self.model.view = self.view_var.get()
        # Re-apply semantic colours so elements match the newly selected mode
        self._recolor_elements_from_palette()
        self._update_color_relevance()
        self._refresh_preview()
        self._refresh_json()
        labels = {"scope": "Oscilloscope", "multimeter": "Multimeter", "generator": "Generator"}
        self.status.set(f"Preview: {labels.get(self.model.view, self.model.view)} – colours mapped for this mode")

    def _recolor_elements_from_palette(self):
        """Map element colours from the global palette according to each screen’s semantics.

        Scope:     parameters → channel1, unit/preview → accent, traces use channel1/channel2
        Multimeter: parameters/unit/preview → accent, reading/status → foreground
        Generator:  parameters → generator, unit/preview → accent (or generator)
        """
        c = self.model.colors
        for screen in SCREEN_KEYS:
            for e in self.model.elements[screen]:
                eid = e["id"]
                if screen == "scope":
                    if eid == "parameters":
                        e["color"] = c["channel1"]
                    elif eid in ("unit", "preview"):
                        e["color"] = c["accent"]
                    elif eid == "waveform":
                        e["color"] = c["foreground"]  # grid/frame; actual traces use ch1/ch2
                    else:
                        e["color"] = c["foreground"]
                elif screen == "multimeter":
                    if eid in ("parameters", "unit", "preview"):
                        e["color"] = c["accent"]
                    elif eid == "reading":
                        e["color"] = c["foreground"]
                    elif eid == "details":
                        e["color"] = c["foreground"]
                    else:
                        e["color"] = c["foreground"]
                else:  # generator
                    if eid == "parameters":
                        e["color"] = c["generator"]
                    elif eid in ("unit", "preview"):
                        e["color"] = c["generator"]
                    elif eid == "waveform":
                        e["color"] = c["foreground"]
                    else:
                        e["color"] = c["foreground"]

    def _update_color_relevance(self):
        """Highlight colours relevant to the current mode without changing geometry.

        Uses a fixed highlightthickness so swatches never move when switching
        Oscilloscope ↔ Multimeter ↔ Generator.
        """
        view = self.model.view
        primary = {
            "scope": {"background", "foreground", "grid", "channel1", "channel2", "panel", "math", "cursor"},
            "multimeter": {"background", "foreground", "accent", "panel", "muted"},
            "generator": {"background", "foreground", "generator", "panel", "accent", "muted"},
        }.get(view, set())

        for key, btn in self.color_buttons.items():
            if key in primary:
                # Active for this mode – bright border (same thickness)
                btn.configure(
                    highlightbackground="#89b4fa",
                    highlightcolor="#89b4fa",
                )
                if key in self.color_labels:
                    self.color_labels[key].configure(foreground="#89b4fa")
            else:
                # Inactive – neutral border (same thickness)
                btn.configure(
                    highlightbackground="#313244",
                    highlightcolor="#313244",
                )
                if key in self.color_labels:
                    self.color_labels[key].configure(foreground="#cdd6f4")

    def _pick_color(self, key: str):
        initial = self.model.colors.get(key, "#FFFFFF")
        result = colorchooser.askcolor(color=initial, title=f"Choose {key}")
        if result and result[1]:
            self.model.colors[key] = result[1].upper()
            self._update_color_buttons()
            self._recolor_elements_from_palette()
            self._update_color_relevance()
            self._refresh_preview()
            self._refresh_json()
            self.status.set(f"Updated {key} → {self.model.colors[key]}")

    def _update_color_buttons(self):
        for key, btn in self.color_buttons.items():
            c = self.model.colors.get(key, "#000000")
            btn.configure(bg=c, activebackground=c)
            # Keep swatch text empty / high-contrast if any
            r, g, b = hex_to_rgb(c)
            lum = (0.299 * r + 0.587 * g + 0.114 * b)
            btn.configure(fg="#000000" if lum > 140 else "#FFFFFF", text="")

    def _compute_preview_scale(self) -> int:
        """Choose an integer scale so the 320×240 screen fits nicely in the centre panel."""
        try:
            # Available space inside the preview frame
            self.update_idletasks()
            avail_w = max(320, self.preview_label.winfo_width() or 640)
            avail_h = max(240, self.preview_label.winfo_height() or 480)
            # Also consider the parent frame size if the label is still tiny
            if avail_w < 400 or avail_h < 300:
                parent = self.preview_label.master
                avail_w = max(avail_w, parent.winfo_width() - 40)
                avail_h = max(avail_h, parent.winfo_height() - 60)
            sx = max(1, avail_w // SCREEN_W)
            sy = max(1, avail_h // SCREEN_H)
            return max(1, min(sx, sy, 4))  # cap at 4× for performance / clarity
        except Exception:
            return 2

    def _on_resize(self, event=None):
        # Debounce slightly by only reacting to the main window
        if event and event.widget is not self:
            return
        new_scale = self._compute_preview_scale()
        if new_scale != self._preview_scale:
            self._preview_scale = new_scale
            self._refresh_preview()

    def _refresh_preview(self):
        try:
            scale = getattr(self, "_preview_scale", 2)
            img = self.renderer.render(self.model, scale=scale)
            self._photo = ImageTk.PhotoImage(img)
            self.preview_label.configure(image=self._photo)
        except Exception as ex:
            self.status.set(f"Preview error: {ex}")

    def _refresh_json(self):
        text = self.model.json_text(pretty=True)
        self.json_text.delete("1.0", tk.END)
        self.json_text.insert("1.0", text)

    def _copy_json(self):
        text = self.model.json_text(pretty=True)
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status.set("theme.json copied to clipboard – paste into a file on the device")

    def _on_new(self):
        if messagebox.askyesno("New Theme", "Reset to default dark theme?"):
            self.model.reset()
            self.view_var.set(self.model.view)
            self._update_color_buttons()
            self._update_color_relevance()
            self._refresh_preview()
            self._refresh_json()
            self.status.set("Reset to defaults")

    def _on_open(self):
        path = filedialog.askopenfilename(
            title="Open theme.json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.model.from_dict(data)
            self._update_color_buttons()
            self._update_color_relevance()
            self._refresh_preview()
            self._refresh_json()
            self.status.set(f"Loaded {os.path.basename(path)}")
        except Exception as ex:
            messagebox.showerror("Open failed", str(ex))

    def _on_save(self):
        path = filedialog.asksaveasfilename(
            title="Save theme.json",
            defaultextension=".json",
            initialfile="theme.json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.model.json_text(pretty=True))
            self.status.set(f"Saved {path}")
        except Exception as ex:
            messagebox.showerror("Save failed", str(ex))

    def _apply_preset(self, name: str):
        self.model.reset()
        if name == "high_contrast":
            self.model.colors.update({
                "background": "#000000",
                "foreground": "#FFFFFF",
                "accent": "#00FF00",
                "grid": "#333333",
                "channel1": "#FFFF00",
                "channel2": "#00FFFF",
                "panel": "#111111",
                "muted": "#AAAAAA",
                "generator": "#FF8800",
                "math": "#00FF88",
                "reference": "#FF00FF",
                "cursor": "#FFFFFF",
            })
        elif name == "amber":
            self.model.colors.update({
                "background": "#1A1200",
                "foreground": "#FFB000",
                "accent": "#FFCC00",
                "grid": "#3D2E00",
                "channel1": "#FFAA00",
                "channel2": "#FF8800",
                "panel": "#2A1E00",
                "muted": "#AA7700",
                "generator": "#FF6600",
                "math": "#CCFF00",
                "reference": "#FFDD55",
                "cursor": "#FFB000",
            })
        elif name == "daylight":
            self.model.colors.update({
                "background": "#F0F4F8",
                "foreground": "#1A202C",
                "accent": "#2B6CB0",
                "grid": "#CBD5E0",
                "channel1": "#C05621",
                "channel2": "#2B6CB0",
                "panel": "#E2E8F0",
                "muted": "#718096",
                "generator": "#DD6B20",
                "math": "#276749",
                "reference": "#6B46C1",
                "cursor": "#1A202C",
            })
        self._recolor_elements_from_palette()
        self._update_color_buttons()
        self._update_color_relevance()
        self._refresh_preview()
        self._refresh_json()
        self.status.set(f"Applied preset: {name}")

    def _on_about(self):
        messagebox.showinfo(
            "About",
            f"{APP_NAME} v{APP_VERSION}\n"
            "By Nikonist\n\n"
            "Create custom themes for Zoyi ZT-703S / ZT-706S\n"
            "running OpenOSC firmware.\n\n"
            "The generated theme.json is placed on the device at:\n"
            "/openosc/UI/theme.json\n\n"
            "Open source companion tool."
        )

    def _on_howto(self):
        messagebox.showinfo(
            "How to apply the theme",
            "1. Export or copy the generated theme.json.\n\n"
            "2. Connect the multimeter via USB (it appears as a mass-storage drive).\n\n"
            "3. Copy the file to:\n"
            "      openosc/UI/theme.json\n"
            "   (create the folders if they do not exist).\n\n"
            "4. Safely eject the drive, then on the device open the\n"
            "   Settings menu and choose the option to reload / apply\n"
            "   the theme (or simply reboot the instrument).\n\n"
            "Tip: keep a backup of the original theme.json before overwriting."
        )


def main():
    if not _HAS_TK:
        print("tkinter is required. On Windows it is included with the official Python installer.")
        print("On Linux install: sudo apt install python3-tk")
        sys.exit(1)
    if not _HAS_PIL:
        print("Pillow is required: pip install Pillow")
        sys.exit(1)
    app = ThemeMakerApp()
    app.mainloop()


if __name__ == "__main__":
    main()
