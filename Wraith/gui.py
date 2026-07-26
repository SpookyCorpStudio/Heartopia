"""
WRAITH - Heartopia Automation Suite
"""

import os
import sys
import time
import json
import ctypes
import atexit
import traceback
import threading
import tkinter as tk
from tkinter import scrolledtext, filedialog
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

try:
    import keyboard
except ImportError:
    keyboard = None

from core.calibration import load_config, save_config
from core.clicker import mouse_pos
from core.antibot import AntiBot
from core.routine import create_farm_and_deposit, create_fishing_pro, create_full_auto
from core.template_capture import TemplateCapturePanel
from bots.auto_resource import AutoResource
from bots.auto_garden import AutoGarden
from bots.auto_fish import AutoFish
from bots.auto_insect import AutoInsect
from bots.auto_cook import AutoCook
from bots.auto_bird import AutoBird
from bots.auto_mininneige import AutoMiniNeige
from bots.auto_music import AutoMusic
from bots.auto_paint import AutoPaint, PaletteRecalibrator, PAGE_NAMES, PAINT_CONFIG
from data.gamedata import INSTRUMENTS

SETTINGS_FILE = Path(__file__).parent / "settings.json"
MIDI_DIR = Path(__file__).parent / "midi"   # bibliotheque de fichiers .mid
CRASH_LOG = Path(__file__).parent / "logs" / "crash.log"


def _write_crash(prefix, exc_info):
    """Ecrit une trace d'exception dans logs/crash.log (pour diagnostiquer les
    fermetures inattendues). Tolerant : n'echoue jamais lui-meme."""
    try:
        CRASH_LOG.parent.mkdir(exist_ok=True)
        with open(CRASH_LOG, "a", encoding="utf-8") as f:
            f.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} | {prefix} =====\n")
            f.write("".join(traceback.format_exception(*exc_info)))
    except Exception:
        pass


def _install_crash_logging():
    """Capture les exceptions non gerees (thread principal + threads de bots)
    pour qu'une fermeture 'toute seule' laisse une trace exploitable."""
    sys.excepthook = lambda et, e, tb: _write_crash("uncaught (main)", (et, e, tb))
    if hasattr(threading, "excepthook"):
        threading.excepthook = lambda a: _write_crash(
            f"thread {getattr(a, 'thread', None)}",
            (a.exc_type, a.exc_value, a.exc_traceback))

# Valeurs par defaut centralisees : une seule source de verite pour eviter les
# incoherences (ex: alpha 88 vs 92, delai peinture 30 vs 60).
DEFAULTS = {
    "alpha": 88,             # transparence du rail (%)
    "topmost": True,         # toujours au-dessus du jeu
    "paint_delay_ms": 60,    # delai par pixel (peinture)
    "paint_autodetect": True,  # auto-detection de la toile (corrige les lignes)
    "paint_resample": "lanczos",  # reduction image : lanczos (lisse) ou nearest (pixel-art)
    "antibot_profile": "normal",
    "music_layout": "22",    # 22 = piano, 15 = violon
    "rail_columns": 1,       # disposition du rail : 1 ou 2 colonnes
    "rail_labels": False,    # titres sous les icones (False = compact, nom au survol)
}


# ============================================================================
#  Bouton arrondi custom (Canvas)
# ============================================================================

class RoundButton(tk.Canvas):
    """Bouton avec coins arrondis dessine sur un Canvas."""

    def __init__(self, parent, text, color, command, width=120, height=40, radius=12, **kw):
        self.bg_parent = parent.cget("bg") if isinstance(parent, (tk.Frame, tk.Tk)) else "#0d0d0d"
        super().__init__(parent, width=width, height=height,
                         bg=self.bg_parent, highlightthickness=0, **kw)

        self.color = color
        self.text = text
        self.command = command
        self.radius = radius
        self.w = width
        self.h = height
        self._hover = False

        self._draw(color)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_click)
        self.bind("<Configure>", self._on_resize)

    def _round_rect(self, x1, y1, x2, y2, r, **kw):
        """Dessine un rectangle arrondi."""
        points = [
            x1+r, y1, x1+r, y1, x2-r, y1, x2-r, y1, x2, y1, x2, y1+r,
            x2, y1+r, x2, y2-r, x2, y2-r, x2, y2, x2-r, y2, x2-r, y2,
            x1+r, y2, x1+r, y2, x1, y2, x1, y2-r, x1, y2-r, x1, y1+r,
            x1, y1+r, x1, y1,
        ]
        return self.create_polygon(points, smooth=True, **kw)

    def _draw(self, color):
        self.delete("all")
        self._round_rect(0, 0, self.w, self.h, self.radius, fill=color, outline="")
        self.create_text(self.w // 2, self.h // 2, text=self.text,
                        fill="#cccccc", font=("Segoe UI", 9))

    def _lighten(self, c, amount=30):
        r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
        return f"#{min(255,r+amount):02x}{min(255,g+amount):02x}{min(255,b+amount):02x}"

    def _on_enter(self, e):
        self._hover = True
        self._draw(self._lighten(self.color))
        self.configure(cursor="hand2")

    def _on_leave(self, e):
        self._hover = False
        self._draw(self.color)

    def _on_resize(self, e):
        new_w, new_h = e.width, e.height
        if new_w != self.w or new_h != self.h:
            self.w = new_w
            self.h = new_h
            self._draw(self._lighten(self.color) if self._hover else self.color)

    def _on_click(self, e):
        if self.command:
            self.command()


# ============================================================================
#  Panneau de calibration (base partagee)
# ============================================================================

class _CapturePanel(tk.Toplevel):
    """Base pour les panneaux de calibration avec capture F5 (polling Windows API)."""

    VK_F5 = 0x74

    def __init__(self, parent, gui, title, width, height):
        super().__init__(parent)
        self.gui = gui
        self.title(title)
        self.configure(bg="#111111")
        self.geometry(f"{width}x{height}")
        self.resizable(False, False)
        self.attributes("-topmost", True)

        self._capture_target = None
        self._positions = {}
        self._labels = {}
        self._buttons = {}
        self._polling = False
        self._f5_was_down = False

        self.error_var = tk.StringVar()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _section_label(self, text):
        tk.Label(self, text=text, font=("Segoe UI", 7, "bold"),
                 fg="#555555", bg="#111111").pack(anchor="w", padx=20, pady=(8, 2))

    def _capture_row(self, key, label):
        bg = "#111111"
        frame = tk.Frame(self, bg=bg)
        frame.pack(fill="x", padx=20, pady=1)

        tk.Label(frame, text=label, font=("Segoe UI", 8), fg="#666666",
                 bg=bg, width=16, anchor="w").pack(side="left")

        pos = self._positions.get(key)
        pos_text = f"({pos[0]}, {pos[1]})" if pos else "---"
        pos_label = tk.Label(frame, text=pos_text, font=("Consolas", 8),
                            fg="#888888" if pos else "#444444", bg=bg, width=14)
        pos_label.pack(side="left")
        self._labels[key] = pos_label

        btn = tk.Label(frame, text="Capturer", font=("Segoe UI", 8),
                      fg="#c8a96e", bg=bg, cursor="hand2")
        btn.pack(side="right")
        btn.bind("<Button-1>", lambda e, k=key: self._start_capture(k))
        self._buttons[key] = btn

    def _start_polling(self):
        self._polling = True
        self._f5_was_down = bool(ctypes.windll.user32.GetAsyncKeyState(self.VK_F5) & 0x8000)
        self._poll_f5()

    def _poll_f5(self):
        if not self._polling:
            return
        down = bool(ctypes.windll.user32.GetAsyncKeyState(self.VK_F5) & 0x8000)
        if self._capture_target and down and not self._f5_was_down:
            key = self._capture_target
            x, y = mouse_pos()
            self._positions[key] = (x, y)
            self._labels[key].configure(text=f"({x}, {y})", fg="#888888")
            self._buttons[key].configure(text="OK", fg="#6ec86e")
            self._capture_target = None
        self._f5_was_down = down
        self.after(50, self._poll_f5)

    def _start_capture(self, key):
        if self._capture_target:
            self._buttons[self._capture_target].configure(text="Capturer", fg="#c8a96e")
        self._capture_target = key
        self._buttons[key].configure(text="F5...", fg="#c86e6e")
        self.error_var.set("")

    def _on_close(self):
        self._polling = False
        self.destroy()


# ============================================================================
#  Calibration Peinture (GUI)
# ============================================================================

class PaintCalibrationPanel(_CapturePanel):
    """Panneau de calibration peinture integre."""

    FORMATS = [
        ("1:1 (150x150)", "1:1", 150, 150),
        ("16:9 (150x84)", "16:9", 150, 84),
        ("3:4 (114x150)", "3:4", 114, 150),
        ("4:3 (150x114)", "4:3", 150, 114),
        ("9:16 (84x150)", "9:16", 84, 150),
        ("T-shirt (64x80)", "T-shirt", 64, 80),
        ("Debardeur (64x80)", "Debardeur", 64, 80),
        ("Short (64x48)", "Short", 64, 48),
        ("Sweat (64x80)", "Sweat", 64, 80),
        ("Pantalon (64x80)", "Pantalon", 64, 80),
        ("Robe (64x80)", "Robe", 64, 80),
        ("Casquette (64x48)", "Casquette", 64, 48),
        ("Bob (64x48)", "Bob", 64, 48),
    ]

    def __init__(self, parent, gui, on_complete=None):
        super().__init__(parent, gui, "Calibration Peinture", 400, 560)
        self.on_complete = on_complete
        self._load_existing()
        self._build_ui()
        self._start_polling()

    def _load_existing(self):
        cfg = {}
        if PAINT_CONFIG.exists():
            try:
                with open(PAINT_CONFIG, encoding="utf-8") as f:
                    cfg = json.load(f)
            except (OSError, json.JSONDecodeError):
                cfg = {}
        cv = cfg.get("canvas", {})
        if all(k in cv for k in ("x1", "y1", "x2", "y2")):
            self._positions["canvas_tl"] = (cv["x1"], cv["y1"])
            self._positions["canvas_br"] = (cv["x2"], cv["y2"])
        car = cfg.get("carousel", {})
        if car.get("nav_left"):
            self._positions["nav_left"] = tuple(car["nav_left"])
        if car.get("nav_right"):
            self._positions["nav_right"] = tuple(car["nav_right"])
        sh = cfg.get("shades", {})
        if sh.get("x") is not None:
            self._positions["shade1"] = (sh["x"], sh["y"])
            if sh.get("col_spacing"):
                self._positions["shade_right"] = (sh["x"] + sh["col_spacing"], sh["y"])
            if sh.get("row_spacing"):
                self._positions["shade_below"] = (sh["x"], sh["y"] + sh["row_spacing"])
        self._existing = cfg

    def _build_ui(self):
        bg = "#111111"

        tk.Label(self, text="CALIBRATION PEINTURE", font=("Segoe UI", 12, "bold"),
                 fg="#c8a96e", bg=bg).pack(pady=(15, 5))
        tk.Label(self, text="Placez la souris dans le jeu, appuyez F5",
                 font=("Segoe UI", 8), fg="#555555", bg=bg).pack(pady=(0, 10))

        # Format
        self._section_label("FORMAT")
        fmt_frame = tk.Frame(self, bg=bg)
        fmt_frame.pack(fill="x", padx=20, pady=(0, 8))

        self.fmt_var = tk.StringVar(value=self.FORMATS[0][0])
        if self._existing.get("format"):
            for label, code, w, h in self.FORMATS:
                if code == self._existing["format"]:
                    self.fmt_var.set(label)
                    break

        fmt_menu = tk.OptionMenu(fmt_frame, self.fmt_var, *[f[0] for f in self.FORMATS])
        fmt_menu.configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 9),
                          highlightthickness=0, activebackground="#222222",
                          activeforeground="#c8a96e")
        fmt_menu["menu"].configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 9),
                                   activebackground="#333333", activeforeground="#c8a96e")
        fmt_menu.pack(fill="x")

        # Canvas
        self._section_label("CANVAS")
        self._capture_row("canvas_tl", "Coin haut-gauche")
        self._capture_row("canvas_br", "Coin bas-droite")

        # Carrousel
        self._section_label("CARROUSEL")
        self._capture_row("nav_left", "Nav gauche")
        self._capture_row("nav_right", "Nav droite")

        page_frame = tk.Frame(self, bg=bg)
        page_frame.pack(fill="x", padx=20, pady=(2, 0))
        tk.Label(page_frame, text="Page selectionnee:", font=("Segoe UI", 8),
                 fg="#666666", bg=bg).pack(side="left")
        start = self._existing.get("carousel", {}).get("start_page", 6)
        self.page_var = tk.StringVar(value=PAGE_NAMES[start])
        page_menu = tk.OptionMenu(page_frame, self.page_var, *PAGE_NAMES)
        page_menu.configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 8),
                           highlightthickness=0, activebackground="#222222",
                           activeforeground="#c8a96e")
        page_menu["menu"].configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 8),
                                    activebackground="#333333", activeforeground="#c8a96e")
        page_menu.pack(side="right")

        # Nuances
        self._section_label("NUANCES")
        self._capture_row("shade1", "1ere nuance")
        self._capture_row("shade_right", "Nuance droite")
        self._capture_row("shade_below", "Nuance dessous")

        # Erreur
        tk.Label(self, textvariable=self.error_var, font=("Segoe UI", 8),
                 fg="#884444", bg=bg).pack(pady=(8, 0))

        # Sauvegarder
        save_frame = tk.Frame(self, bg=bg)
        save_frame.pack(pady=(10, 15))
        RoundButton(save_frame, "Sauvegarder", "#2d5a1e", self._save,
                    width=180, height=36, radius=10).pack()

    def _save(self):
        required = ["canvas_tl", "canvas_br", "nav_left", "nav_right",
                     "shade1", "shade_right", "shade_below"]
        missing = [k for k in required if k not in self._positions]
        if missing:
            self.error_var.set(f"{len(missing)} position(s) manquante(s)")
            return

        fmt_label = self.fmt_var.get()
        fmt, grid_w, grid_h = "1:1", 150, 150
        for label, code, w, h in self.FORMATS:
            if label == fmt_label:
                fmt, grid_w, grid_h = code, w, h
                break

        ct = self._positions["canvas_tl"]
        cb = self._positions["canvas_br"]
        nl = self._positions["nav_left"]
        nr = self._positions["nav_right"]
        s1 = self._positions["shade1"]
        sr = self._positions["shade_right"]
        sb = self._positions["shade_below"]

        cfg = {
            "format": fmt,
            "grid_w": grid_w,
            "grid_h": grid_h,
            "canvas": {"x1": ct[0], "y1": ct[1], "x2": cb[0], "y2": cb[1]},
            "carousel": {
                "nav_left": list(nl),
                "nav_right": list(nr),
                "start_page": PAGE_NAMES.index(self.page_var.get()),
            },
            "shades": {
                "x": s1[0], "y": s1[1],
                "col_spacing": sr[0] - s1[0],
                "row_spacing": sb[1] - s1[1],
            },
        }

        with open(PAINT_CONFIG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)

        self.gui._log("[OK] Calibration peinture sauvegardee")
        if self.on_complete:
            self.on_complete(cfg)
        self._on_close()


# ============================================================================
#  Calibration Generale (GUI)
# ============================================================================

class GeneralCalibrationPanel(_CapturePanel):
    """Panneau de calibration generale integre."""

    def __init__(self, parent, gui):
        super().__init__(parent, gui, "Calibration Generale", 400, 440)
        self._load_existing()
        self._build_ui()
        self._start_polling()

    def _load_existing(self):
        cfg = load_config()
        eb = cfg.get("energy_bar", {})
        if eb:
            self._positions["energy_left"] = (eb["x"], eb["y"])
            self._positions["energy_right"] = (eb["x"] + eb["w"], eb["y"])
        fs = cfg.get("food_slot", {})
        if fs:
            self._positions["food"] = (fs["x"], fs["y"])
        rs = cfg.get("repair_slot", {})
        if rs:
            self._positions["repair"] = (rs["x"], rs["y"])
        td = cfg.get("tool_durability", {})
        if td:
            self._positions["dura_left"] = (td["x"], td["y"])
            self._positions["dura_right"] = (td["x"] + td["w"], td["y"])
        fi = cfg.get("fishing", {})
        if fi:
            self._positions["fishing"] = (fi["line_x"], fi["line_y"])

    def _build_ui(self):
        bg = "#111111"

        tk.Label(self, text="CALIBRATION GENERALE", font=("Segoe UI", 12, "bold"),
                 fg="#c8a96e", bg=bg).pack(pady=(15, 5))
        tk.Label(self, text="Placez la souris dans le jeu, appuyez F5",
                 font=("Segoe UI", 8), fg="#555555", bg=bg).pack(pady=(0, 10))

        # Energie
        self._section_label("BARRE D'ENERGIE")
        self._capture_row("energy_left", "Coin gauche")
        self._capture_row("energy_right", "Coin droite")

        # Inventaire
        self._section_label("INVENTAIRE (touche B)")
        self._capture_row("food", "Slot aliment")
        self._capture_row("repair", "Slot repair kit")

        # Durabilite
        self._section_label("DURABILITE OUTIL (optionnel)")
        self._capture_row("dura_left", "Coin gauche")
        self._capture_row("dura_right", "Coin droite")

        # Peche
        self._section_label("PECHE (optionnel)")
        self._capture_row("fishing", "Position ligne")

        # Erreur
        tk.Label(self, textvariable=self.error_var, font=("Segoe UI", 8),
                 fg="#884444", bg=bg).pack(pady=(8, 0))

        # Sauvegarder
        save_frame = tk.Frame(self, bg=bg)
        save_frame.pack(pady=(10, 15))
        RoundButton(save_frame, "Sauvegarder", "#2d5a1e", self._save,
                    width=180, height=36, radius=10).pack()

    def _save(self):
        required = ["energy_left", "energy_right", "food", "repair"]
        missing = [k for k in required if k not in self._positions]
        if missing:
            self.error_var.set(f"{len(missing)} position(s) manquante(s)")
            return

        el = self._positions["energy_left"]
        er = self._positions["energy_right"]
        food = self._positions["food"]
        repair = self._positions["repair"]

        cfg = load_config()
        cfg["energy_bar"] = {"x": el[0], "y": el[1], "w": er[0] - el[0],
                             "h": max(10, abs(er[1] - el[1]))}
        cfg["food_slot"] = {"x": food[0], "y": food[1]}
        cfg["repair_slot"] = {"x": repair[0], "y": repair[1]}
        cfg["backpack_key"] = "b"
        cfg["energy_threshold"] = 0.2

        if "dura_left" in self._positions and "dura_right" in self._positions:
            dl = self._positions["dura_left"]
            dr = self._positions["dura_right"]
            cfg["tool_durability"] = {"x": dl[0], "y": dl[1], "w": dr[0] - dl[0],
                                      "h": max(5, abs(dr[1] - dl[1]))}

        if "fishing" in self._positions:
            fl = self._positions["fishing"]
            cfg["fishing"] = {"line_x": fl[0], "line_y": fl[1],
                              "line_check_w": 20, "line_check_h": 20}

        save_config(cfg)
        self.gui._log("[OK] Calibration generale sauvegardee")
        self._on_close()


# ============================================================================
#  Panneau parametres
# ============================================================================

class SettingsPanel(tk.Toplevel):
    """Popup parametres."""

    def __init__(self, parent, gui):
        super().__init__(parent)
        self.gui = gui
        self.title("Parametres")
        self.geometry("300x600")
        self.resizable(False, False)
        self.configure(bg="#111111")
        self.attributes("-topmost", True)

        self.settings = self._load()

        # Transparence
        tk.Label(self, text="TRANSPARENCE", font=("Segoe UI", 7, "bold"),
                 fg="#555555", bg="#111111").pack(anchor="w", padx=20, pady=(15, 2))

        self.alpha_var = tk.IntVar(value=int(self.settings.get("alpha", DEFAULTS["alpha"])))
        alpha_frame = tk.Frame(self, bg="#111111")
        alpha_frame.pack(fill="x", padx=20)

        self.alpha_slider = tk.Scale(
            alpha_frame, from_=40, to=100, orient="horizontal",
            variable=self.alpha_var, command=self._on_alpha,
            bg="#111111", fg="#888888", troughcolor="#1a1a1a",
            highlightthickness=0, bd=0, sliderrelief="flat",
            activebackground="#c8a96e", font=("Segoe UI", 8),
        )
        self.alpha_slider.pack(fill="x")

        # Toujours devant
        tk.Label(self, text="FENETRE", font=("Segoe UI", 7, "bold"),
                 fg="#555555", bg="#111111").pack(anchor="w", padx=20, pady=(15, 2))

        self.topmost_var = tk.BooleanVar(value=self.settings.get("topmost", DEFAULTS["topmost"]))
        tk.Checkbutton(
            self, text="Toujours devant", variable=self.topmost_var,
            command=self._on_topmost, bg="#111111", fg="#888888",
            selectcolor="#1a1a1a", activebackground="#111111",
            activeforeground="#c8a96e", font=("Segoe UI", 9),
        ).pack(anchor="w", padx=20)

        col_frame = tk.Frame(self, bg="#111111")
        col_frame.pack(fill="x", padx=20, pady=(4, 0))
        tk.Label(col_frame, text="Disposition du rail", font=("Segoe UI", 8),
                 fg="#666666", bg="#111111").pack(side="left")
        cur_cols = int(self.settings.get("rail_columns", DEFAULTS["rail_columns"]))
        self.cols_var = tk.StringVar(value="2 colonnes" if cur_cols == 2 else "1 colonne")
        col_menu = tk.OptionMenu(col_frame, self.cols_var, "1 colonne", "2 colonnes",
                                 command=self._on_columns)
        col_menu.configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 8),
                           highlightthickness=0, activebackground="#222222",
                           activeforeground="#c8a96e")
        col_menu["menu"].configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 8),
                                   activebackground="#333333", activeforeground="#c8a96e")
        col_menu.pack(side="right")

        self.labels_var = tk.BooleanVar(
            value=self.settings.get("rail_labels", DEFAULTS["rail_labels"]))
        tk.Checkbutton(
            self, text="Afficher les titres (sinon icones seules, + petit)",
            variable=self.labels_var, command=self._on_columns,
            bg="#111111", fg="#888888", selectcolor="#1a1a1a",
            activebackground="#111111", activeforeground="#c8a96e",
            font=("Segoe UI", 8),
        ).pack(anchor="w", padx=20, pady=(2, 0))

        # Vitesse peinture
        tk.Label(self, text="PEINTURE", font=("Segoe UI", 7, "bold"),
                 fg="#555555", bg="#111111").pack(anchor="w", padx=20, pady=(15, 2))

        self.speed_var = tk.IntVar(
            value=int(self.settings.get("paint_delay_ms", DEFAULTS["paint_delay_ms"])))
        speed_frame = tk.Frame(self, bg="#111111")
        speed_frame.pack(fill="x", padx=20)

        tk.Label(speed_frame, text="Delai par pixel (ms)", font=("Segoe UI", 8),
                 fg="#666666", bg="#111111").pack(side="left")

        tk.Scale(
            speed_frame, from_=10, to=100, orient="horizontal",
            variable=self.speed_var, command=self._on_speed,
            bg="#111111", fg="#888888", troughcolor="#1a1a1a",
            highlightthickness=0, bd=0, sliderrelief="flat",
            activebackground="#c8a96e", font=("Segoe UI", 8), length=120,
        ).pack(side="right")

        self.autodetect_var = tk.BooleanVar(
            value=self.settings.get("paint_autodetect", DEFAULTS["paint_autodetect"]))
        tk.Checkbutton(
            self, text="Auto-detecter la toile (corrige les lignes)",
            variable=self.autodetect_var, command=self._save,
            bg="#111111", fg="#888888", selectcolor="#1a1a1a",
            activebackground="#111111", activeforeground="#c8a96e",
            font=("Segoe UI", 8),
        ).pack(anchor="w", padx=20, pady=(4, 0))

        rdr_frame = tk.Frame(self, bg="#111111")
        rdr_frame.pack(fill="x", padx=20, pady=(6, 0))
        tk.Label(rdr_frame, text="Rendu", font=("Segoe UI", 8),
                 fg="#666666", bg="#111111").pack(side="left")
        cur_rs = self.settings.get("paint_resample", DEFAULTS["paint_resample"])
        self.resample_var = tk.StringVar(
            value="Pixel-art" if cur_rs == "nearest" else "Lisse (IA/photo)")
        rs_menu = tk.OptionMenu(rdr_frame, self.resample_var,
                                "Lisse (IA/photo)", "Pixel-art", command=self._on_music)
        rs_menu.configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 8),
                          highlightthickness=0, activebackground="#222222",
                          activeforeground="#c8a96e")
        rs_menu["menu"].configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 8),
                                  activebackground="#333333", activeforeground="#c8a96e")
        rs_menu.pack(side="right")

        # Musique
        tk.Label(self, text="MUSIQUE", font=("Segoe UI", 7, "bold"),
                 fg="#555555", bg="#111111").pack(anchor="w", padx=20, pady=(15, 2))
        mus_frame = tk.Frame(self, bg="#111111")
        mus_frame.pack(fill="x", padx=20)
        tk.Label(mus_frame, text="Instrument par defaut", font=("Segoe UI", 8),
                 fg="#666666", bg="#111111").pack(side="left")
        cur_layout = self.settings.get("music_layout", DEFAULTS["music_layout"])
        self.music_var = tk.StringVar(
            value="Piano (22)" if cur_layout == "22" else "Violon (15)")
        mus_menu = tk.OptionMenu(mus_frame, self.music_var,
                                 "Piano (22)", "Violon (15)", command=self._on_music)
        mus_menu.configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 8),
                           highlightthickness=0, activebackground="#222222",
                           activeforeground="#c8a96e")
        mus_menu["menu"].configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 8),
                                   activebackground="#333333", activeforeground="#c8a96e")
        mus_menu.pack(side="right")

        # Calibrations
        tk.Label(self, text="CALIBRATIONS", font=("Segoe UI", 7, "bold"),
                 fg="#555555", bg="#111111").pack(anchor="w", padx=20, pady=(15, 2))

        cal_frame = tk.Frame(self, bg="#111111")
        cal_frame.pack(fill="x", padx=20, pady=(2, 0))

        btn_paint = tk.Label(cal_frame, text="Recalibrer Peinture", font=("Segoe UI", 9),
                            fg="#c8a96e", bg="#111111", cursor="hand2")
        btn_paint.pack(anchor="w", pady=2)
        btn_paint.bind("<Button-1>", lambda e: PaintCalibrationPanel(self.gui.root, self.gui))
        btn_paint.bind("<Enter>", lambda e: btn_paint.configure(fg="#e8c98e"))
        btn_paint.bind("<Leave>", lambda e: btn_paint.configure(fg="#c8a96e"))

        btn_gen = tk.Label(cal_frame, text="Recalibrer General", font=("Segoe UI", 9),
                          fg="#c8a96e", bg="#111111", cursor="hand2")
        btn_gen.pack(anchor="w", pady=2)
        btn_gen.bind("<Button-1>", lambda e: GeneralCalibrationPanel(self.gui.root, self.gui))
        btn_gen.bind("<Enter>", lambda e: btn_gen.configure(fg="#e8c98e"))
        btn_gen.bind("<Leave>", lambda e: btn_gen.configure(fg="#c8a96e"))

        btn_tpl = tk.Label(cal_frame, text="Capture Templates", font=("Segoe UI", 9),
                          fg="#c8a96e", bg="#111111", cursor="hand2")
        btn_tpl.pack(anchor="w", pady=2)
        btn_tpl.bind("<Button-1>", lambda e: TemplateCapturePanel(self.gui.root, self.gui))
        btn_tpl.bind("<Enter>", lambda e: btn_tpl.configure(fg="#e8c98e"))
        btn_tpl.bind("<Leave>", lambda e: btn_tpl.configure(fg="#c8a96e"))

        # Recalibrer les couleurs de la palette (deplace ici depuis le rail :
        # c'est un reglage, pas une action courante).
        btn_pal = tk.Label(cal_frame, text="Recalibrer Couleurs (palette)", font=("Segoe UI", 9),
                           fg="#c8a96e", bg="#111111", cursor="hand2")
        btn_pal.pack(anchor="w", pady=2)
        btn_pal.bind("<Button-1>", lambda e: (self.destroy(), self.gui._recalibrate_palette()))
        btn_pal.bind("<Enter>", lambda e: btn_pal.configure(fg="#e8c98e"))
        btn_pal.bind("<Leave>", lambda e: btn_pal.configure(fg="#c8a96e"))

        # Anti-bot
        tk.Label(self, text="ANTI-BOT", font=("Segoe UI", 7, "bold"),
                 fg="#555555", bg="#111111").pack(anchor="w", padx=20, pady=(15, 2))

        ab_frame = tk.Frame(self, bg="#111111")
        ab_frame.pack(fill="x", padx=20, pady=(2, 0))

        tk.Label(ab_frame, text="Profil:", font=("Segoe UI", 8),
                 fg="#666666", bg="#111111").pack(side="left")

        profiles = ["paranoid", "normal", "speed"]
        self.ab_var = tk.StringVar(value=self.settings.get("antibot_profile", DEFAULTS["antibot_profile"]))
        ab_menu = tk.OptionMenu(ab_frame, self.ab_var, *profiles, command=self._on_antibot)
        ab_menu.configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 8),
                         highlightthickness=0, activebackground="#222222",
                         activeforeground="#c8a96e")
        ab_menu["menu"].configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 8),
                                  activebackground="#333333", activeforeground="#c8a96e")
        ab_menu.pack(side="right")

    def _on_antibot(self, val):
        self.gui.antibot.set_profile(val)
        self.settings["antibot_profile"] = val
        self._save()

    def _load(self):
        # Source unique de verite : le dict en memoire du GUI (deja fusionne avec
        # les DEFAULTS au demarrage). Evite les 3 lectures disque dupliquees et la
        # divergence entre deux objets ecrivant le meme fichier.
        return self.gui.settings

    def _save(self):
        # On modifie le dict du GUI puis on delegue l'ecriture (atomique, geree
        # une seule fois) -> une seule source, pas de perte de cles concurrente.
        self.gui.settings.update({
            "alpha": self.alpha_var.get(),
            "topmost": self.topmost_var.get(),
            "paint_delay_ms": self.speed_var.get(),
            "paint_autodetect": self.autodetect_var.get(),
            "paint_resample": "nearest" if self.resample_var.get() == "Pixel-art" else "lanczos",
            "antibot_profile": self.ab_var.get(),
            "music_layout": "22" if self.music_var.get().startswith("Piano") else "15",
            "rail_columns": 2 if self.cols_var.get().startswith("2") else 1,
            "rail_labels": bool(self.labels_var.get()),
        })
        self.gui._save_settings()

    def _on_music(self, _val):
        self._save()

    def _on_columns(self, _val=None):
        self._save()
        # Reconstruire le rail a chaud (colonnes ou titres)
        try:
            self.gui._rebuild_rail()
        except Exception as e:
            self.gui._log(f"[!] Reconstruction du rail echouee: {type(e).__name__}: {e}")

    def _on_alpha(self, val):
        self.gui.root.attributes("-alpha", int(val) / 100)
        self._save()

    def _on_topmost(self):
        self.gui.root.attributes("-topmost", self.topmost_var.get())
        self._save()

    def _on_speed(self, val):
        self._save()


# ============================================================================
#  Barre laterale (rail d'icones)
# ============================================================================

RAIL_BG = "#0d0d0d"
ICON_IDLE = "#8a7a52"     # or mat (defaut)
ICON_HOVER = "#e6c878"
SEP_COLOR = "#1e1e1e"
ICON_FONT = ("Segoe UI Emoji", 11)        # icones (compactes)
LABEL_FONT = ("Segoe UI", 6)              # titre sous l'icone (mini)
LABEL_IDLE = "#7d7666"
LABEL_HOVER = "#d8cfb0"
CAT_FONT = ("Segoe UI", 6, "bold")        # en-tete de categorie
CAT_COLOR = "#5a5448"
CARD_BG = "#14141a"        # "casse" de groupe (boite)
CARD_BORDER = "#2a2a34"
CELL_BG = "#1c1c24"        # "casse" d'icone (boite)
CELL_HOVER = "#2c2c3a"
TRANSPARENT_KEY = "#ff00ff"   # couleur-cle rendue transparente (coins arrondis)
CORNER_RADIUS = 9


def _lighten(hexcol, f=0.4):
    """Eclaircit une couleur hex vers le blanc (effet survol)."""
    h = hexcol.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return "#%02x%02x%02x" % (
        int(r + (255 - r) * f), int(g + (255 - g) * f), int(b + (255 - b) * f))


class _Tooltip:
    """Petite infobulle a gauche du widget (nom de l'icone en mode compact)."""

    def __init__(self, widget, text, root):
        self.widget, self.text, self.root, self.tip = widget, text, root, None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")

    def _show(self, _e=None):
        if self.tip or not self.text:
            return
        self.tip = tk.Toplevel(self.root)
        self.tip.overrideredirect(True)
        try:
            self.tip.attributes("-topmost", True)
            self.tip.attributes("-alpha", 0.93)
        except tk.TclError:
            pass
        tk.Label(self.tip, text=self.text, bg="#1a1a1a", fg=ICON_HOVER,
                 font=("Segoe UI", 9), padx=8, pady=3, bd=0).pack()
        self.tip.update_idletasks()
        x = self.widget.winfo_rootx() - self.tip.winfo_width() - 8
        y = (self.widget.winfo_rooty()
             + (self.widget.winfo_height() - self.tip.winfo_height()) // 2)
        self.tip.geometry(f"+{x}+{y}")

    def _hide(self, _e=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


# ============================================================================
#  Panneau Musique : choix instrument + bibliotheque MIDI + import
# ============================================================================

class MusicPanel(tk.Toplevel):
    """Sous-menu musique : instrument (tous), bibliotheque du dossier midi/,
    et import d'un fichier telecharge."""

    def __init__(self, parent, gui):
        super().__init__(parent)
        self.gui = gui
        self.title("Musique")
        self.geometry("340x510")
        self.configure(bg="#111111")
        self.attributes("-topmost", True)
        self._files = []

        tk.Label(self, text="INSTRUMENT", font=("Segoe UI", 7, "bold"),
                 fg="#555555", bg="#111111").pack(anchor="w", padx=16, pady=(14, 2))
        names = list(INSTRUMENTS.keys())
        cur = gui.settings.get("music_instrument", names[0])
        if cur not in names:
            cur = names[0]
        self.instr_var = tk.StringVar(value=cur)
        im = tk.OptionMenu(self, self.instr_var, *names)
        im.configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 9),
                     highlightthickness=0, activebackground="#222222",
                     activeforeground="#c8a96e")
        im["menu"].configure(bg="#1a1a1a", fg="#888888", font=("Segoe UI", 9),
                             activebackground="#333333", activeforeground="#c8a96e")
        im.pack(fill="x", padx=16)

        # Vitesse de lecture (x0.5 a x2.0)
        tk.Label(self, text="VITESSE", font=("Segoe UI", 7, "bold"),
                 fg="#555555", bg="#111111").pack(anchor="w", padx=16, pady=(12, 2))
        sp_frame = tk.Frame(self, bg="#111111")
        sp_frame.pack(fill="x", padx=16)
        self.speed_lbl = tk.Label(sp_frame, text="x1.0", font=("Segoe UI", 9, "bold"),
                                  fg="#c8a96e", bg="#111111", width=5)
        self.speed_lbl.pack(side="right")
        init_speed = int(round(float(gui.settings.get("music_speed", 1.0)) * 100))
        self.speed_var = tk.IntVar(value=max(50, min(200, init_speed)))
        tk.Scale(sp_frame, from_=50, to=200, orient="horizontal", variable=self.speed_var,
                 command=self._on_speed, showvalue=False, resolution=5,
                 bg="#111111", fg="#888888", troughcolor="#1a1a1a", highlightthickness=0,
                 bd=0, sliderrelief="flat", activebackground="#c8a96e").pack(
                     side="left", fill="x", expand=True)
        self._on_speed(self.speed_var.get())

        tk.Label(self, text="BIBLIOTHEQUE (dossier midi/)", font=("Segoe UI", 7, "bold"),
                 fg="#555555", bg="#111111").pack(anchor="w", padx=16, pady=(12, 2))
        lf = tk.Frame(self, bg="#111111")
        lf.pack(fill="both", expand=True, padx=16)
        self.listbox = tk.Listbox(
            lf, bg="#0d0d0d", fg="#bbbbbb", font=("Consolas", 9),
            selectbackground="#2d4a3a", highlightthickness=0, bd=0, activestyle="none")
        sb = tk.Scrollbar(lf, command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.listbox.pack(side="left", fill="both", expand=True)
        self.listbox.bind("<Double-Button-1>", lambda e: self._play_selected())
        self._refresh()

        bf = tk.Frame(self, bg="#111111")
        bf.pack(fill="x", padx=16, pady=10)
        RoundButton(bf, "Jouer", "#2d5a1e", self._play_selected,
                    width=110, height=34, radius=10).pack(side="left")
        RoundButton(bf, "Importer .mid", "#1e4a5a", self._import,
                    width=140, height=34, radius=10).pack(side="right")

    def _refresh(self):
        self.listbox.delete(0, "end")
        try:
            MIDI_DIR.mkdir(exist_ok=True)
            self._files = sorted(
                p for p in MIDI_DIR.iterdir()
                if p.suffix.lower() in (".mid", ".midi"))
        except OSError:
            self._files = []
        if self._files:
            for p in self._files:
                self.listbox.insert("end", p.name)
        else:
            self.listbox.insert("end", "(vide - depose des .mid dans le dossier midi/)")

    def _play_selected(self):
        sel = self.listbox.curselection()
        if sel and self._files and sel[0] < len(self._files):
            self._play(self._files[sel[0]])

    def _import(self):
        path = filedialog.askopenfilename(
            title="Choisir un fichier MIDI",
            filetypes=[("MIDI", "*.mid *.midi"), ("Tous", "*.*")])
        if path:
            self._play(Path(path))

    def _on_speed(self, val):
        self.speed_lbl.configure(text=f"x{int(val) / 100:.2f}".rstrip("0").rstrip("."))

    def _play(self, path):
        self.gui._launch_music(str(path), self.instr_var.get(),
                               self.speed_var.get() / 100.0)
        self.destroy()


# ============================================================================
#  GUI Principal
# ============================================================================

class PhantomGUI:

    COLORS = {
        "Ressources": "#2d5a1e", "Jardin": "#3a6b2a", "Peche": "#1e3a5a",
        "Insectes": "#5a4a1e", "Cuisine": "#5a2a1e", "Oiseaux": "#3a1e5a",
        "MiniNeige": "#1e5a78",
        "Peinture": "#5a3a1e", "Musique": "#1e4a5a", "Calibrer": "#333333",
    }

    def __init__(self):
        self.root = tk.Tk()
        # Une exception dans un callback tkinter ne doit pas fermer l'app : on la
        # journalise (console + logs/crash.log) au lieu de laisser le process mourir.
        self.root.report_callback_exception = self._on_tk_exception
        self.root.title("WRAITH")
        self.root.overrideredirect(True)   # sans bordure : overlay discret
        self.root.configure(bg=TRANSPARENT_KEY)
        try:
            self.root.attributes("-transparentcolor", TRANSPARENT_KEY)  # coins arrondis
        except tk.TclError:
            pass

        # Charger settings (tolerant : un fichier corrompu ne doit pas empecher
        # l'app de demarrer). Les DEFAULTS sont fusionnes une fois ici -> plus
        # besoin de .get(key, DEFAULTS[key]) partout, et pas de cle manquante.
        loaded = {}
        if SETTINGS_FILE.exists():
            try:
                with open(SETTINGS_FILE, encoding="utf-8") as f:
                    loaded = json.load(f)
                if not isinstance(loaded, dict):
                    loaded = {}
            except (OSError, json.JSONDecodeError):
                loaded = {}
        self.settings = {**DEFAULTS, **loaded}

        self.root.attributes("-topmost", bool(self.settings.get("topmost", DEFAULTS["topmost"])))
        # Garde sur alpha : une valeur non numerique (edition manuelle de
        # settings.json) ne doit pas faire planter le demarrage.
        try:
            alpha = int(self.settings.get("alpha", DEFAULTS["alpha"]))
        except (TypeError, ValueError):
            alpha = DEFAULTS["alpha"]
        self.root.attributes("-alpha", max(20, min(100, alpha)) / 100)
        try:
            self.root.attributes("-toolwindow", True)  # pas d'entree barre des taches
        except tk.TclError:
            pass

        self.config = load_config()
        self.active_bot = None
        self.bot_thread = None
        self.log_area = None
        self.console_win = None
        self.stop_icon = None
        self._stop_base = "#444444"
        self._drag = None

        # Anti-bot (profile sauvegarde dans settings)
        ab_profile = self.settings.get("antibot_profile", DEFAULTS["antibot_profile"])
        self.antibot = AntiBot(profile=ab_profile, log=self._log_safe)

        self._quit_done = False
        self._build_ui()
        self._position_window()
        self._setup_hotkeys()
        # overrideredirect -> pas de barre de titre : on quitte via l'icone X.
        # On garantit malgre tout un nettoyage sur TOUS les chemins de sortie
        # (Ctrl-C, exception, fermeture par le WM) -> hotkeys desinstalles et
        # bot arrete, jamais de thread daemon qui continue de cliquer.
        atexit.register(self._on_quit)
        try:
            self.root.protocol("WM_DELETE_WINDOW", self._on_quit)
        except tk.TclError:
            pass

    def _setup_hotkeys(self):
        if not keyboard:
            return
        # Les hotkeys F7/F8 sont optionnelles : leur installation peut echouer
        # (droits insuffisants, hook deja pris) sans empecher l'app de demarrer.
        try:
            # Les handlers tournent dans le thread du listener `keyboard` -> toute
            # action UI passe par root.after, sans condition cote thread listener.
            keyboard.on_press_key("f8", lambda e: self.root.after(0, self._stop_bot))
            keyboard.on_press_key("f7", lambda e: self.root.after(0, self._toggle_pause))
        except Exception as e:
            self._log_safe(f"[!] Raccourcis F7/F8 indisponibles ({type(e).__name__})")

    def _on_quit(self):
        """Fermeture propre : desinstalle les hotkeys, arrete le bot, detruit la
        fenetre. Idempotent (appele via X, atexit, Ctrl-C...)."""
        if getattr(self, "_quit_done", False):
            return
        self._quit_done = True
        if keyboard:
            try:
                keyboard.unhook_all()
            except Exception:
                pass
        try:
            if self.active_bot:
                self.active_bot.stop()
        except Exception as e:
            self._log(f"[!] Echec arret du bot a la fermeture: {type(e).__name__}: {e}")
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def _toggle_pause(self):
        # Appele depuis le thread UI (via root.after) : pas besoin de re-deferer.
        if self.active_bot and hasattr(self.active_bot, "paused"):
            self.active_bot.paused = not self.active_bot.paused
            paused = self.active_bot.paused
            self._log("[PAUSE]" if paused else "[REPRISE]")
            # Texte d'etat COURT et fixe : un nom long ferait grossir le rail.
            self.status_var.set("Pause" if paused else "Actif")

    # \u2500\u2500 Construction du rail vertical d'icones \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500

    # (glyph, titre, classe de bot, couleur) pour la categorie FARM/collecte
    _FARM = [
        ("\U0001F333", "Ressources", AutoResource, "#6bbf59"),
        ("\U0001F331", "Jardin", AutoGarden, "#8bd45a"),
        ("\U0001F3A3", "Peche", AutoFish, "#4aa3e0"),
        ("\U0001F98B", "Insectes", AutoInsect, "#e0b84a"),
        ("\U0001F373", "Cuisine", AutoCook, "#e08a50"),
        ("\U0001F426", "Oiseaux", AutoBird, "#b07ad8"),
        ("\u2744", "Neige", AutoMiniNeige, "#6fd0e8"),
    ]

    def _build_ui(self):
        self._build_console()
        self._build_rail()

    def _build_rail(self):
        """Construit le rail. Recree-able a chaud (changement de colonnes)."""
        cols = max(1, int(self.settings.get("rail_columns", DEFAULTS["rail_columns"])))
        labels = bool(self.settings.get("rail_labels", DEFAULTS["rail_labels"]))
        # Fond a coins arrondis : canvas transparent (couleur-cle) + rect arrondi.
        self._canvas = tk.Canvas(self.root, bg=TRANSPARENT_KEY, highlightthickness=0)
        self._canvas.pack(fill="both", expand=True)
        rail = tk.Frame(self._canvas, bg=RAIL_BG)

        # -- Poignee (deplacer : fleches 4 directions) + Quitter --
        head = tk.Frame(rail, bg=RAIL_BG)
        head.pack(fill="x", pady=(1, 1), padx=3)
        move = tk.Label(head, text="\u2725", font=("Segoe UI Symbol", 10),
                        fg="#6a6a6a", bg=RAIL_BG, cursor="fleur")
        move.pack(side="left")
        quit_lbl = tk.Label(head, text="\u2715", font=("Segoe UI", 9),
                            fg="#6a6a6a", bg=RAIL_BG, cursor="hand2")
        quit_lbl.pack(side="right")
        quit_lbl.bind("<Button-1>", lambda e: self._on_quit())
        quit_lbl.bind("<Enter>", lambda e: quit_lbl.configure(fg="#e06464"))
        quit_lbl.bind("<Leave>", lambda e: quit_lbl.configure(fg="#6a6a6a"))

        # -- Etat : pastille + texte --
        self.status_var = tk.StringVar(value="Pret")
        srow = tk.Frame(rail, bg=RAIL_BG)
        srow.pack(fill="x", pady=(0, 2))
        self.status_dot = tk.Canvas(srow, width=9, height=9, bg=RAIL_BG, highlightthickness=0)
        self.status_dot.pack()
        self._dot_id = self.status_dot.create_oval(1, 1, 9, 9, fill="#2a5a2a", outline="")
        tk.Label(srow, textvariable=self.status_var, font=("Segoe UI", 6),
                 fg="#6a6a6a", bg=RAIL_BG, wraplength=92 * cols).pack()

        # -- Groupes : une "casse" par categorie, contenant des "casses" d'icones --
        farm = [(g, t, c, (lambda cl=cls, nm=t: self._start_bot(cl, nm)), False)
                for g, t, cls, c in self._FARM]
        groups = [
            ("FARM", farm),
            ("CREATIF", [
                ("\U0001F3A8", "Peinture", "#e07ab0", self._start_paint, False),
                ("\U0001F3B5", "Musique", "#46c0ad", self._start_music, False),
            ]),
            ("ROUTINES", [
                ("\U0001F504", "Farm+Depot", "#5ab98a", lambda: self._start_routine("farm"), False),
                ("\U0001F41F", "Peche Pro", "#4aa3e0", lambda: self._start_routine("fish"), False),
                ("\U0001F916", "Full Auto", "#e0705a", lambda: self._start_routine("full"), False),
            ]),
            ("SYSTEME", [
                ("\U0001F3AF", "Calibrer", "#c8a04a", self._calibrate, False),
                ("\U0001F4DC", "Console", "#9aa0b0", self._toggle_console, False),
                ("\u2699", "Reglages", "#9a9a9a", self._open_settings, False),
                ("\u23f9", "Stop", "#c86464", self._stop_bot, True),
            ]),
        ]
        for cat, items in groups:
            card = tk.Frame(rail, bg=CARD_BG, highlightthickness=1,
                            highlightbackground=CARD_BORDER, highlightcolor=CARD_BORDER)
            card.pack(fill="x", padx=3, pady=(0, 3))
            tk.Label(card, text=cat, font=CAT_FONT, fg=CAT_COLOR, bg=CARD_BG,
                     anchor="w").pack(fill="x", padx=4, pady=(1, 0))
            grid = tk.Frame(card, bg=CARD_BG)
            grid.pack(fill="x", padx=2, pady=(0, 2))
            for i, (glyph, title, color, cmd, is_stop) in enumerate(items):
                cell = self._item(grid, glyph, title, color, cmd, is_stop, show_label=labels)
                rr, cc = divmod(i, cols)
                cell.grid(row=rr, column=cc, padx=1, pady=1, sticky="nsew")
            for cc in range(cols):
                grid.columnconfigure(cc, weight=1, uniform="cell")

        # -- Mesure + fond arrondi + placement du rail sur le canvas --
        rail.update_idletasks()
        r = CORNER_RADIUS
        w = rail.winfo_reqwidth() + 2 * r
        h = rail.winfo_reqheight() + 2 * r
        self._canvas.configure(width=w, height=h)
        self._round_rect(self._canvas, 0, 0, w, h, r, fill=RAIL_BG, outline="")
        self._canvas.create_window(r, r, anchor="nw", window=rail)

        # Glisser depuis le canvas (bords), la poignee fleches, l'etat
        for w_ in (self._canvas, head, move, srow):
            w_.bind("<Button-1>", self._drag_start)
            w_.bind("<B1-Motion>", self._drag_move)
            w_.bind("<ButtonRelease-1>", self._drag_end)

    def _rebuild_rail(self):
        """Reconstruit le rail (ex: bascule 1 <-> 2 colonnes)."""
        try:
            self._canvas.destroy()
        except (AttributeError, tk.TclError):
            pass
        self._build_rail()
        self._position_window()

    @staticmethod
    def _round_rect(cv, x1, y1, x2, y2, r, **kw):
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
               x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return cv.create_polygon(pts, smooth=True, **kw)

    def _item(self, parent, glyph, title, color, command, is_stop=False, show_label=True):
        """Une 'casse' d'icone (cellule). show_label=False -> icone seule (compact),
        le nom apparait au survol. Retourne la cellule (placee par grid)."""
        cell = tk.Frame(parent, bg=CELL_BG, cursor="hand2",
                        highlightthickness=1, highlightbackground=CARD_BG)
        ic = tk.Label(cell, text=glyph, font=ICON_FONT, bg=CELL_BG, pady=0, padx=2,
                      fg=(self._stop_base if is_stop else color))
        ic.pack(pady=(2, 2) if not show_label else (1, 0))
        widgets = [cell, ic]
        lb = None
        if show_label:
            lb = tk.Label(cell, text=title, font=LABEL_FONT, fg=LABEL_IDLE, bg=CELL_BG, pady=0)
            lb.pack(pady=(0, 1))
            widgets.append(lb)
        else:
            _Tooltip(cell, title, self.root)

        def on_enter(_e=None):
            cur = self._stop_base if is_stop else color
            cell.configure(bg=CELL_HOVER, highlightbackground=cur)
            ic.configure(bg=CELL_HOVER, fg=_lighten(cur))
            if lb:
                lb.configure(bg=CELL_HOVER, fg=LABEL_HOVER)

        def on_leave(_e=None):
            cur = self._stop_base if is_stop else color
            cell.configure(bg=CELL_BG, highlightbackground=CARD_BG)
            ic.configure(bg=CELL_BG, fg=cur)
            if lb:
                lb.configure(bg=CELL_BG, fg=LABEL_IDLE)

        for w in widgets:
            w.bind("<Button-1>", lambda e: command())
            w.bind("<Enter>", on_enter)
            w.bind("<Leave>", on_leave)
        if is_stop:
            self.stop_icon = ic
        return cell

    # \u2500\u2500 Deplacement (overrideredirect = pas de barre de titre) \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500

    def _position_window(self):
        self.root.update_idletasks()
        w, h = self.root.winfo_width(), self.root.winfo_height()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        pos = self.settings.get("rail_pos")
        if pos and len(pos) == 2:
            x, y = int(pos[0]), int(pos[1])
        else:
            x, y = sw - w - 8, max(8, (sh - h) // 2)
        x = max(0, min(x, sw - w))
        y = max(0, min(y, sh - h))
        self.root.geometry(f"+{x}+{y}")

    def _drag_start(self, e):
        self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def _drag_move(self, e):
        if self._drag:
            self.root.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    def _drag_end(self, _e):
        self._drag = None
        self.settings["rail_pos"] = [self.root.winfo_x(), self.root.winfo_y()]
        self._save_settings()

    # \u2500\u2500 Console (fenetre de log repliable) \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500

    def _build_console(self):
        if self.console_win is not None:
            return  # deja construite (rebuild du rail ne la recree pas)
        self.console_win = tk.Toplevel(self.root)
        self.console_win.title("WRAITH - Console")
        self.console_win.configure(bg="#0d0d0d")
        self.console_win.geometry("380x260")
        try:
            self.console_win.attributes("-alpha", 0.92)
            self.console_win.attributes("-topmost", True)
        except tk.TclError:
            pass
        # Fermer la console = stopper le bot en cours (demande utilisateur).
        self.console_win.protocol("WM_DELETE_WINDOW", self._console_close)
        self.log_area = scrolledtext.ScrolledText(
            self.console_win, bg="#111111", fg="#888888",
            font=("Consolas", 8), relief="flat", bd=0,
            insertbackground="#888888", state="disabled",
            highlightthickness=0, wrap="word",
        )
        self.log_area.pack(fill="both", expand=True, padx=6, pady=6)
        self.console_win.withdraw()  # cachee par defaut

    def _console_close(self):
        """X de la console : arrete le bot actif puis cache la console."""
        if self.active_bot:
            self._stop_bot()
        if self.console_win:
            self.console_win.withdraw()

    def _show_console(self):
        """Affiche la console (a gauche du rail) si elle est cachee."""
        if self.console_win and self.console_win.state() == "withdrawn":
            self.console_win.deiconify()
            cx, cy = self.root.winfo_x() - 388, self.root.winfo_y()
            self.console_win.geometry(f"+{max(0, cx)}+{max(0, cy)}")

    def _toggle_console(self):
        if not self.console_win:
            return
        if self.console_win.state() == "withdrawn":
            self._show_console()
        else:
            self.console_win.withdraw()

    def _open_settings(self):
        SettingsPanel(self.root, self)

    # -- Log --

    def _log(self, msg):
        if not self.log_area:
            return
        self.log_area.configure(state="normal")
        self.log_area.insert("end", msg + "\n")
        self.log_area.see("end")
        self.log_area.configure(state="disabled")

    def _log_safe(self, msg):
        """Log thread-safe : les bots tournent dans des threads, tkinter non.
        Toute ecriture widget passe par root.after(0, ...)."""
        try:
            self.root.after(0, self._log, msg)
        except (RuntimeError, tk.TclError):
            pass  # fenetre detruite

    def _save_settings(self):
        """Ecrit self.settings dans settings.json de maniere ATOMIQUE (tmp +
        os.replace) : un crash pendant l'ecriture ne corrompt pas le fichier."""
        try:
            tmp = SETTINGS_FILE.with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, SETTINGS_FILE)
        except OSError as e:
            self._log(f"[!] Echec sauvegarde settings: {e}")

    def _make_config(self, **extra):
        """Config passee aux bots = calibration (config.json) + reglages GUI utiles.
        Source unique, pour ne plus copier les reglages a la main partout."""
        cfg = load_config()
        cfg["paint_delay_ms"] = int(self.settings.get("paint_delay_ms", DEFAULTS["paint_delay_ms"]))
        cfg["paint_autodetect"] = bool(self.settings.get("paint_autodetect", DEFAULTS["paint_autodetect"]))
        cfg["paint_resample"] = self.settings.get("paint_resample", DEFAULTS["paint_resample"])
        cfg["music_layout"] = self.settings.get("music_layout", DEFAULTS["music_layout"])
        cfg.update(extra)
        return cfg

    # -- Bot control --

    def _set_active(self, name):
        # Statut COURT et fixe (le nom complet va dans la console) : evite que le
        # rail change de taille et "decale" les icones au lancement d'un bot.
        self.status_var.set("Actif")
        self.status_dot.itemconfig(self._dot_id, fill="#c8a96e")
        self._stop_base = "#c86464"
        if self.stop_icon:
            self.stop_icon.configure(fg=self._stop_base)

    def _set_idle(self):
        self.status_var.set("Pret")
        self.status_dot.itemconfig(self._dot_id, fill="#2a5a2a")
        self._stop_base = "#444444"
        if self.stop_icon:
            self.stop_icon.configure(fg=self._stop_base)

    def _launch(self, bot, status, run_args=()):
        """Lance un bot dans un thread et gere son cycle de vie (auto-idle a la fin)."""
        self._show_console()   # voir l'avancement automatiquement
        self.active_bot = bot
        self._set_active(status)
        self.bot_thread = threading.Thread(
            target=self._run_bot, args=(bot, run_args), daemon=True)
        self.bot_thread.start()

    def _run_bot(self, bot, run_args):
        try:
            bot.run(*run_args)
        except Exception as e:
            self._log_safe(f"[ERREUR] {bot.NAME}: {type(e).__name__}: {e}")
        finally:
            # Quand le bot finit seul, liberer l'UI (sinon tout reste bloque).
            self.root.after(0, self._on_bot_finished, bot)

    def _on_bot_finished(self, bot):
        if self.active_bot is bot:
            self.active_bot = None
            self._set_idle()

    def _bot_busy(self):
        """True si un bot est actif OU si son thread n'a pas encore fini.
        Empeche de relancer un bot pendant que l'ancien thread envoie encore des
        inputs (sinon clics entrelaces des deux threads)."""
        if self.active_bot is not None:
            return True
        return bool(self.bot_thread and self.bot_thread.is_alive())

    def _start_bot(self, bot_class, name):
        if self._bot_busy():
            busy = self.active_bot.NAME if self.active_bot else "le bot precedent"
            self._log(f"[!] Arretez d'abord {busy} (arret en cours...)")
            return
        self.config = self._make_config()
        bot = bot_class(self.config, antibot=self.antibot, on_status=self._log_safe)
        # Passe la geometrie de la fenetre Wraith au bot pour qu'il l'evite.
        if hasattr(bot, "set_self_mask"):
            self.root.update_idletasks()
            bot.set_self_mask(
                self.root.winfo_x(),
                self.root.winfo_y(),
                self.root.winfo_width(),
                self.root.winfo_height(),
            )
        self._launch(bot, name)
        self._log(f"[START] {name} (antibot: {self.antibot.profile_name})")

    def _stop_bot(self):
        if not self.active_bot:
            return
        self._log(f"[STOP] {self.active_bot.NAME}")
        self.active_bot.stop()
        # Laisse une courte fenetre au thread pour sortir (relacher la souris,
        # fermer mss) sans geler l'UI. Le thread restant est garde via
        # _bot_busy() qui empeche un redemarrage premature.
        if self.bot_thread and self.bot_thread is not threading.current_thread():
            self.bot_thread.join(timeout=2)
            if self.bot_thread.is_alive():
                self._log("[STOP] arret en cours... (le bot se termine)")
        self.active_bot = None
        self._set_idle()

    def _start_paint(self):
        if self._bot_busy():
            self._log("[!] Arretez d'abord le bot actif")
            return
        path = filedialog.askopenfilename(
            title="Choisir une image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.webp"), ("Tous", "*.*")],
        )
        if not path:
            return
        if not PAINT_CONFIG.exists():
            self._log("[PAINT] Calibration necessaire...")
            PaintCalibrationPanel(self.root, self,
                                  on_complete=lambda cfg: self._launch_paint(path))
        else:
            self._launch_paint(path)

    def _launch_paint(self, path):
        self.config = self._make_config()
        bot = AutoPaint(self.config, on_status=self._log_safe)
        self._launch(bot, f"Peinture - {Path(path).name}", run_args=(path,))
        self._log(f"[PAINT] {Path(path).name} (delai/pixel: {self.config['paint_delay_ms']}ms)")

    def _recalibrate_palette(self):
        if self._bot_busy():
            self._log("[!] Arretez d'abord le bot actif")
            return
        if not PAINT_CONFIG.exists():
            self._log("[PALETTE] Calibre d'abord la peinture (bouton Calibrer).")
            return
        self.config = self._make_config()
        bot = PaletteRecalibrator(self.config, on_status=self._log_safe)
        self._launch(bot, "Recalibration couleurs")
        self._log("[PALETTE] Bascule sur Heartopia (livre ouvert), puis F6 pour lancer")

    def _start_music(self):
        if self._bot_busy():
            self._log("[!] Arretez d'abord le bot actif")
            return
        MusicPanel(self.root, self)

    def _launch_music(self, path, instrument, speed=1.0):
        """Lance la lecture d'un MIDI avec l'instrument et la vitesse choisis."""
        layout = INSTRUMENTS.get(instrument, "15")
        speed = max(0.25, min(4.0, float(speed)))
        self.settings["music_instrument"] = instrument
        self.settings["music_layout"] = layout
        self.settings["music_speed"] = speed
        self._save_settings()
        self.config = self._make_config(music_layout=layout, music_speed=speed)
        bot = AutoMusic(self.config, on_status=self._log_safe)
        self._launch(bot, f"Musique - {Path(path).name}", run_args=(path,))
        self._log(f"[MUSIC] {Path(path).name} ({instrument}, {layout} touches, x{speed:g})")

    def _start_routine(self, routine_type):
        if self._bot_busy():
            self._log("[!] Arretez d'abord le bot actif")
            return
        creators = {
            "farm": create_farm_and_deposit,
            "fish": create_fishing_pro,
            "full": create_full_auto,
        }
        creator = creators.get(routine_type)
        if not creator:
            return
        self.config = self._make_config()
        routine = creator(self.config, self.antibot, self._log_safe)
        self._launch(routine, f"Routine: {routine.name}")
        self._log(f"[ROUTINE] {routine.name} (antibot: {self.antibot.profile_name})")

    def _calibrate(self):
        GeneralCalibrationPanel(self.root, self)

    def _on_tk_exception(self, exc, val, tb):
        """Callback d'erreur tkinter : journalise au lieu de crasher l'app."""
        _write_crash("tkinter callback", (exc, val, tb))
        try:
            self._log(f"[ERREUR] {getattr(exc, '__name__', exc)}: {val}")
        except Exception:
            pass

    def run(self):
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            pass
        except Exception:
            _write_crash("mainloop", sys.exc_info())
            raise
        finally:
            # Nettoyage garanti meme si le mainloop sort par exception/Ctrl-C :
            # hotkeys desinstalles et bot arrete.
            self._on_quit()


if __name__ == "__main__":
    _install_crash_logging()
    try:
        PhantomGUI().run()
    except KeyboardInterrupt:
        pass
    except Exception:
        _write_crash("fatal (demarrage)", sys.exc_info())
        raise
