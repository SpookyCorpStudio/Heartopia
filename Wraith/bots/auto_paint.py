"""
AutoPaint - Peinture automatique integree a WRAITH.
Config autonome, calibration integree, detection auto du format.
"""

import time
import json
from pathlib import Path

import numpy as np
from PIL import Image

import keyboard
from core.clicker import click as game_click, mouse_pos
from bots.base import BaseBot

# ============================================================================
#  PALETTE HEARTOPIA (126 couleurs, 13 pages)
# ============================================================================

PALETTE_PAGES_DEFAULT = [
    [(5,22,22),(65,69,69),(128,130,130),(191,192,192),(254,255,255),(251,248,241)],
    [(208,53,77),(238,110,114),(166,38,61),(245,172,166),(201,132,131),
     (163,93,94),(105,49,59),(230,213,212),(192,172,171),(117,94,94)],
    [(232,94,43),(249,131,88),(171,66,38),(254,186,159),(218,147,124),
     (175,107,88),(117,59,49),(232,213,208),(193,172,166),(117,94,89)],
    [(243,158,22),(254,174,59),(177,110,22),(254,206,145),(218,167,108),
     (179,129,75),(121,81,38),(245,227,206),(206,188,169),(128,110,94)],
    [(237,201,22),(249,216,56),(179,148,22),(250,230,144),(210,190,110),
     (171,149,75),(117,99,38),(238,230,198),(198,191,162),(120,114,89)],
    [(168,188,22),(183,200,49),(117,134,22),(215,223,147),(173,183,108),
     (133,144,75),(84,94,43),(229,233,198),(189,194,163),(110,116,93)],
    [(5,162,93),(65,185,123),(5,116,70),(156,217,173),(118,178,139),
     (80,137,104),(36,86,64),(196,224,203),(157,183,166),(84,104,93)],
    [(5,135,129),(5,171,160),(5,104,102),(126,204,194),(85,164,156),
     (43,126,120),(5,75,75),(191,224,217),(152,183,178),(78,106,102)],
    [(5,114,156),(5,153,186),(5,88,120),(121,187,203),(81,147,165),
     (36,108,127),(5,73,91),(198,221,226),(158,181,186),(80,103,110)],
    [(5,94,166),(43,131,193),(5,70,130),(131,168,200),(93,128,161),
     (54,91,127),(25,59,86),(194,204,213),(155,166,176),(76,89,103)],
    [(84,77,161),(117,119,189),(62,56,126),(162,160,200),(120,122,161),
     (85,86,126),(51,53,84),(200,203,213),(162,163,176),(86,88,104)],
    [(129,61,139),(161,103,169),(96,43,107),(184,155,185),(144,115,149),
     (108,77,115),(67,46,75),(208,200,209),(171,161,172),(96,86,101)],
    [(173,53,110),(208,106,143),(134,38,88),(218,161,180),(180,122,140),
     (139,82,103),(96,53,75),(227,213,217),(189,173,177),(114,94,102)],
]

# Couleurs "transparent" du jeu : ne pas utiliser pour la peinture.
# Format : {(page_idx, shade_idx), ...}
TRANSPARENT_SHADES = {
    (0, 5),  # NOIR/GRIS col 2, ligne 3 (RGB 251,248,241) = transparent
}

# Palette re-echantillonnee depuis le jeu (genere par PaletteRecalibrator).
# Si le fichier existe, il remplace PALETTE_PAGES_DEFAULT : plus besoin de
# re-saisir les RGB a la main quand le jeu retouche ses couleurs.
PALETTE_FILE = Path(__file__).parent.parent / "palette.json"


def load_palette_pages(log=print):
    """Charge palette.json si present, sinon les couleurs par defaut."""
    if PALETTE_FILE.exists():
        try:
            with open(PALETTE_FILE) as f:
                data = json.load(f)
            pages = [[tuple(int(v) for v in color) for color in page]
                     for page in data["pages"]]
            if pages and all(pages):
                return pages
        except Exception as e:
            # Ne PAS retomber silencieusement sur la palette par defaut : sinon
            # on peint avec les mauvaises couleurs sans le moindre avertissement.
            log(f"  [PALETTE] palette.json illisible ({type(e).__name__}: {e}) - "
                "couleurs par defaut utilisees")
    return PALETTE_PAGES_DEFAULT


def build_flat_palette(pages):
    """(pages) -> (FLAT_PALETTE, ALL_COLORS), en sautant les nuances transparentes."""
    flat = []
    for pi, page in enumerate(pages):
        for ci, color in enumerate(page):
            if (pi, ci) in TRANSPARENT_SHADES:
                continue
            flat.append((pi, ci, color))
    return flat, [c for _, _, c in flat]


PALETTE_PAGES = load_palette_pages()
FLAT_PALETTE, ALL_COLORS = build_flat_palette(PALETTE_PAGES)

PAGE_NAMES = [
    "NOIR/GRIS", "ROUGE", "ORANGE", "AMBRE/OR",
    "JAUNE", "VERT-JAUNE", "VERT", "TURQUOISE",
    "CYAN", "BLEU", "INDIGO/VIOLET", "VIOLET/MAGENTA", "ROSE",
]

GRID_SIZES = {
    "16:9": [(30,18),(50,28),(100,56),(150,84)],
    "4:3":  [(30,24),(50,38),(100,76),(150,114)],
    "1:1":  [(30,30),(50,50),(100,100),(150,150)],
    "3:4":  [(24,30),(38,50),(76,100),(114,150)],
    "9:16": [(18,30),(28,50),(56,100),(84,150)],
}

PAINT_CONFIG = Path(__file__).parent.parent / "paint_config.json"


# ============================================================================
#  CALIBRATION INTEGREE
# ============================================================================

def f5_capture(msg):
    print(f"\n  -> {msg}")
    print("     Placez la souris puis appuyez sur F5")
    keyboard.wait("f5")
    x, y = mouse_pos()
    print(f"     OK : ({x}, {y})")
    time.sleep(0.3)
    return x, y


def calibrate_paint(log=print):
    """Calibration peinture integree. Sauvegarde dans paint_config.json."""
    log("  ==========================================")
    log("  CALIBRATION PEINTURE (une seule fois)")
    log("  ==========================================")
    log("  Ouvrez Heartopia sur l'ecran de peinture.")
    log("  (Suivez les instructions dans le TERMINAL)")

    # Format (finesse toujours max)
    print("\n  Quel format dans Heartopia ?")
    print("  --- Toiles ---")
    print("    [1] 1:1        (150x150)")
    print("    [2] 16:9       (150x84)")
    print("    [3] 3:4        (114x150)")
    print("    [4] 4:3        (150x114)")
    print("    [5] 9:16       (84x150)")
    print("  --- Vetements ---")
    print("    [6] T-shirt    (64x80)")
    print("    [7] Debardeur  (64x80)")
    print("    [8] Short      (64x48)")
    print("    [9] Sweat      (64x80)")
    print("   [10] Pantalon   (64x80)")
    print("   [11] Robe       (64x80)")
    print("   [12] Casquette  (64x48)")
    print("   [13] Bob        (64x48)")
    print("  --- Autre ---")
    print("   [14] Custom     (vous entrez la taille)")

    ALL_FORMATS = {
        "1":  ("1:1",       150, 150),
        "2":  ("16:9",      150, 84),
        "3":  ("3:4",       114, 150),
        "4":  ("4:3",       150, 114),
        "5":  ("9:16",      84,  150),
        "6":  ("T-shirt",   64,  80),
        "7":  ("Debardeur", 64,  80),
        "8":  ("Short",     64,  48),
        "9":  ("Sweat",     64,  80),
        "10": ("Pantalon",  64,  80),
        "11": ("Robe",      64,  80),
        "12": ("Casquette", 64,  48),
        "13": ("Bob",       64,  48),
    }

    choice = input("  Choix [1] : ").strip() or "1"

    if choice == "14":
        grid_w = int(input("  Largeur en pixels : ").strip())
        grid_h = int(input("  Hauteur en pixels : ").strip())
        fmt = f"{grid_w}x{grid_h}"
    elif choice in ALL_FORMATS:
        fmt, grid_w, grid_h = ALL_FORMATS[choice]
    else:
        fmt, grid_w, grid_h = "1:1", 150, 150

    print(f"\n  -> {fmt} | {grid_w}x{grid_h}")

    # Canvas
    print("\n  Ouvrez Heartopia sur l'ecran de peinture (canvas vide).")
    input("  Appuyez Entree quand c'est pret...")

    cx1, cy1 = f5_capture("Coin HAUT-GAUCHE du canvas")
    cx2, cy2 = f5_capture("Coin BAS-DROITE du canvas")

    # Carrousel
    print("\n  Selectionnez une couleur AU MILIEU du carrousel (ex: vert)")
    input("  Appuyez Entree quand c'est fait...")

    nav_lx, nav_ly = f5_capture("Carre A GAUCHE du selectionne")
    nav_rx, nav_ry = f5_capture("Carre A DROITE du selectionne")

    print("\n  Quelle couleur est SELECTIONNEE ?")
    for i, name in enumerate(PAGE_NAMES):
        print(f"    [{i:2d}] {name}")
    cur = int(input("  Numero [6] : ").strip() or "6")

    # Nuances
    print("\n  Cliquez sur une page avec des nuances (ex: rouge)")
    px, py = f5_capture("1ere nuance (haut-gauche)")
    px2, py2 = f5_capture("Nuance juste A DROITE")
    px3, py3 = f5_capture("Nuance juste EN-DESSOUS")

    cfg = {
        "format": fmt,
        "grid_w": grid_w,
        "grid_h": grid_h,
        "canvas": {"x1": cx1, "y1": cy1, "x2": cx2, "y2": cy2},
        "carousel": {
            "nav_left": [nav_lx, nav_ly],
            "nav_right": [nav_rx, nav_ry],
            "start_page": cur,
        },
        "shades": {
            "x": px, "y": py,
            "col_spacing": px2 - px,
            "row_spacing": py3 - py,
        },
    }

    with open(PAINT_CONFIG, "w") as f:
        json.dump(cfg, f, indent=2)

    log("  [OK] Calibration sauvegardee !")
    log("  Vous n'aurez plus a refaire ca.")
    log(f"  Format : {fmt} | Grille : {grid_w}x{grid_h}")
    return cfg


# ============================================================================
#  TRAITEMENT D'IMAGE
# ============================================================================

_RESAMPLE = {
    "nearest": Image.NEAREST,     # pixel-art brut (garde le bruit)
    "box": Image.BOX,             # moyenne de zone (anti-bruit max)
    "bilinear": Image.BILINEAR,
    "lanczos": Image.LANCZOS,     # haute qualite (defaut, images IA/photo)
}


def process_image(image_path, grid_w, grid_h, log=print, resample="lanczos"):
    """
    Convertit une image en grille de couleurs de la palette Heartopia.

    `resample` controle la reduction de taille :
    - 'lanczos'/'box' MOYENNENT les pixels -> lisse le bruit et les degrades
      (recommande pour les images IA/photo, evite les points colores parasites).
    - 'nearest' garde les pixels bruts (uniquement pour du vrai pixel-art).
    Si la source a un canal alpha, on composite sur noir.
    """
    src = Image.open(image_path)
    log(f"  Image : {src.width}x{src.height} ({src.mode})")

    if src.mode in ("RGBA", "LA") or (src.mode == "P" and "transparency" in src.info):
        # Composite sur noir pour que les zones transparentes aient une couleur utile
        base = Image.new("RGB", src.size, (0, 0, 0))
        base.paste(src.convert("RGBA"), mask=src.convert("RGBA").split()[-1])
        src = base
    else:
        src = src.convert("RGB")

    flt = _RESAMPLE.get(str(resample).lower(), Image.LANCZOS)
    src = src.resize((grid_w, grid_h), flt)

    log(f"  Grille : {grid_w}x{grid_h} = {grid_w*grid_h} pixels (reduction: {resample})")

    # Mapping couleur -> palette vectorise (numpy) : la distance "redmean" est
    # calculee d'un coup pour tous les pixels.
    arr = np.asarray(src, dtype=np.float32)[:, :, :3]   # (H, W, 3) RGB
    pal = np.asarray(ALL_COLORS, dtype=np.float32)       # (P, 3)
    flat = arr.reshape(-1, 3)
    rmean = (flat[:, None, 0] + pal[None, :, 0]) / 2.0
    dr = flat[:, None, 0] - pal[None, :, 0]
    dg = flat[:, None, 1] - pal[None, :, 1]
    db = flat[:, None, 2] - pal[None, :, 2]
    dist2 = (2 + rmean / 256) * dr * dr + 4 * dg * dg + (2 + (255 - rmean) / 256) * db * db
    grid_arr = dist2.argmin(axis=1).reshape(grid_h, grid_w).astype(int)
    grid = grid_arr.tolist()

    # Pages utilisees : derive directement du tableau numpy (sans double boucle Python).
    used_idx = np.unique(grid_arr)
    used_pages = set(FLAT_PALETTE[idx][0] for idx in used_idx.tolist())
    log(f"  Pixels a peindre : {grid_w*grid_h}")
    log(f"  Pages : {', '.join(PAGE_NAMES[p] for p in sorted(used_pages))}")

    # Plus de skip : on peint tout. bg_idx = -1 reste pour compat (jamais egal a un idx reel).
    return grid, -1


def save_preview(grid, image_path):
    grid_arr = np.asarray(grid)
    h, w = grid_arr.shape
    # Construit l'apercu d'un coup depuis la palette (au lieu de putpixel par pixel).
    colors = np.asarray(ALL_COLORS, dtype=np.uint8)
    safe = np.clip(grid_arr, 0, len(ALL_COLORS) - 1)
    rgb = colors[safe]                      # (h, w, 3)
    rgb[grid_arr < 0] = (251, 248, 241)     # pixels transparents : beige toile
    preview = Image.fromarray(rgb, "RGB")
    scale = max(1, 500 // max(w, h))
    if scale > 1:
        preview = preview.resize((w * scale, h * scale), Image.NEAREST)
    out = Path(image_path).with_name(Path(image_path).stem + "_preview.png")
    preview.save(out)
    return str(out)


# ============================================================================
#  AUTO-DETECTION CANVAS (technique HeartopiaPainter)
# ============================================================================

def detect_canvas_auto(threshold_brightness=243, density_threshold=0.25, smooth_window=20):
    """
    Detecte automatiquement le canvas par analyse de rayures.
    Le canvas vide a des lignes diagonales brillantes.
    Retourne (x1, y1, x2, y2) ou None.
    """
    try:
        import mss
    except ImportError:
        return None

    with mss.mss() as sct:
        img = np.array(sct.grab(sct.monitors[1]))

    gray = np.mean(img[:, :, :3], axis=2)
    h, w = gray.shape

    # Detecter les pixels brillants (rayures du canvas vide)
    bright = gray > threshold_brightness

    # Densite par colonne / par ligne
    col_density = bright.sum(axis=0) / h
    row_density = bright.sum(axis=1) / w

    # Lisser avec une fenetre glissante
    def smooth(arr, win):
        kernel = np.ones(win) / win
        return np.convolve(arr, kernel, mode='same')

    col_smooth = smooth(col_density, smooth_window)
    row_smooth = smooth(row_density, smooth_window)

    # Trouver les bornes ou la densite depasse le seuil
    col_mask = col_smooth > density_threshold
    row_mask = row_smooth > density_threshold

    col_indices = np.where(col_mask)[0]
    row_indices = np.where(row_mask)[0]

    if len(col_indices) < 10 or len(row_indices) < 10:
        return None

    x1 = int(col_indices[0])
    x2 = int(col_indices[-1])
    y1 = int(row_indices[0])
    y2 = int(row_indices[-1])

    return x1, y1, x2, y2


# ============================================================================
#  VERIFICATION POST-PEINTURE (technique HeartopiaPainter)
# ============================================================================

def verify_painted_pixels(grid, pcfg, gw, gh, tolerance=30):
    """
    Verifie les pixels peints en comparant les couleurs reelles avec les attendues.
    Retourne la liste des pixels incorrects [(gx, gy, expected_rgb, actual_rgb), ...].
    Vectorise numpy : evite une double boucle Python sur des dizaines de milliers
    de pixels (qui prenait plusieurs secondes).
    """
    try:
        import mss
    except ImportError:
        return []

    cv = pcfg["canvas"]
    cw = cv["x2"] - cv["x1"]
    ch = cv["y2"] - cv["y1"]
    with mss.mss() as sct:
        region = {"left": cv["x1"], "top": cv["y1"], "width": cw, "height": ch}
        img = np.array(sct.grab(region))  # BGRA, shape (H, W, 4)

    H, W = img.shape[:2]
    # Position (au centre de chaque cellule) des pixels a echantillonner
    px = np.clip(((np.arange(gw) + 0.5) * cw / gw).astype(int), 0, W - 1)  # (gw,)
    py = np.clip(((np.arange(gh) + 0.5) * ch / gh).astype(int), 0, H - 1)  # (gh,)

    sampled = img[np.ix_(py, px)]              # (gh, gw, 4) BGRA
    actual = sampled[:, :, [2, 1, 0]].astype(np.int32)  # (gh, gw, 3) RGB

    grid_arr = np.asarray(grid)
    expected = np.asarray(ALL_COLORS, dtype=np.int32)[np.clip(grid_arr, 0, len(ALL_COLORS) - 1)]

    diff = expected - actual
    dist2 = (diff * diff).sum(axis=2)          # (gh, gw)
    ys, xs = np.where(dist2 > tolerance ** 2)

    bad_pixels = []
    for gy, gx in zip(ys.tolist(), xs.tolist()):
        bad_pixels.append((gx, gy,
                           ALL_COLORS[grid[gy][gx]],
                           tuple(int(v) for v in actual[gy, gx])))
    return bad_pixels


# ============================================================================
#  BOT DE PEINTURE
# ============================================================================

class AutoPaint(BaseBot):
    NAME = "AutoPaint"
    DESCRIPTION = "Peinture automatique depuis une image"
    LOG_PREFIX = "PAINT"

    def __init__(self, config, antibot=None, on_status=None):
        super().__init__(config, antibot, on_status)
        self.current_page = -1

    def pixel_pos(self, gx, gy, pcfg, gw, gh):
        cv = pcfg["canvas"]
        x = round(cv["x1"] + (gx + 0.5) * (cv["x2"] - cv["x1"]) / gw)
        y = round(cv["y1"] + (gy + 0.5) * (cv["y2"] - cv["y1"]) / gh)
        return x, y

    def _autodetect_canvas(self, pcfg, gw, gh):
        """Affine les coins de la toile via la detection auto des rayures.

        C'est LE correctif des "lignes blanches" : une calibration manuelle
        imprecise (coins pris sur le cadre) decale la grille de clics et laisse
        des rangees/colonnes non peintes. La detection auto donne les vrais bords
        au pixel pres. On ne remplace la calibration QUE si la detection est sure
        (taille plausible + ratio coherent avec gw/gh) ; sinon on garde le manuel.
        A appeler quand la toile VIDE (rayures) est au premier plan.
        """
        if not self.cfg.get("paint_autodetect", True):
            return
        try:
            auto = detect_canvas_auto()
        except Exception as e:
            self.log(f"Auto-detection toile echouee ({type(e).__name__}), calibration conservee")
            return
        if not auto:
            self.log("Toile non auto-detectee (rayures non vues), calibration manuelle conservee")
            return
        ax1, ay1, ax2, ay2 = auto
        aw, ah = ax2 - ax1, ay2 - ay1
        if aw < 100 or ah < 100:
            self.log("Auto-detection ignoree (zone trop petite), calibration conservee")
            return
        ratio, target = aw / ah, gw / gh
        if abs(ratio - target) / target > 0.12:
            self.log(f"Auto-detection ignoree (ratio {ratio:.2f} vs {target:.2f} attendu), "
                     "calibration conservee")
            return
        pcfg["canvas"] = {"x1": ax1, "y1": ay1, "x2": ax2, "y2": ay2}
        self.log(f"Toile auto-detectee {aw}x{ah}px ({ax1},{ay1})-({ax2},{ay2}) -> calibration affinee")

    def go_to_page(self, target, pcfg):
        if target == self.current_page:
            return
        car = pcfg["carousel"]
        diff = target - self.current_page
        bx, by = car["nav_right"] if diff > 0 else car["nav_left"]
        self.log(f"-> {PAGE_NAMES[target]} ({abs(diff)} clics)")
        done = 0
        for _ in range(abs(diff)):
            if not self.running:
                # Etat carrousel partiel : on note la progression reelle pour ne
                # pas mentir sur current_page.
                self.current_page += (1 if diff > 0 else -1) * done
                return
            game_click(bx, by, hold=0.12, humanize=False)
            time.sleep(0.4)
            done += 1
        self.current_page = target

    def click_shade(self, shade_idx, pcfg):
        shades = pcfg["shades"]
        x = shades["x"] + (shade_idx % 2) * shades["col_spacing"]
        y = shades["y"] + (shade_idx // 2) * shades["row_spacing"]
        game_click(x, y, hold=0.1, humanize=False)
        time.sleep(0.1)

    def _paint_groups(self, page_groups, pcfg, gw, gh, pixel_hold, pixel_delay,
                      total, start, painted):
        """Peint des groupes {page: {shade: [(gx,gy),...]}} en minimisant la
        navigation carrousel (par page, puis par nuance)."""
        for page_i in sorted(page_groups.keys()):
            if not self.running:
                break
            shades = page_groups[page_i]
            self.go_to_page(page_i, pcfg)
            time.sleep(0.3)

            for shade_idx in sorted(shades.keys(), key=lambda s: -len(shades[s])):
                if not self.running:
                    break
                pixels = shades[shade_idx]
                if not pixels:
                    continue

                self.click_shade(shade_idx, pcfg)
                color = PALETTE_PAGES[page_i][shade_idx]
                r, g, b = color
                self.log(f"  {PAGE_NAMES[page_i]} RGB({r},{g},{b}) x{len(pixels)}")

                for gx, gy in pixels:
                    while self.paused and self.running:
                        time.sleep(0.1)
                    if not self.running:
                        break
                    sx, sy = self.pixel_pos(gx, gy, pcfg, gw, gh)
                    game_click(sx, sy, hold=pixel_hold, humanize=False)
                    time.sleep(pixel_delay)
                    painted += 1

                    if painted % 500 == 0:
                        elapsed = time.time() - start
                        speed = painted / elapsed if elapsed > 0 else 0
                        remaining = (total - painted) / speed if speed > 0 else 0
                        self.log(f"  {painted}/{total} ({painted*100//total}%) ~{remaining:.0f}s")
        return painted

    def _run(self, image_path=None):
        if not image_path:
            self.log("Aucune image specifiee")
            return

        # Delai par pixel : configurable via settings.json -> paint_delay_ms.
        # Defaut 60ms (30ms etait trop rapide, le jeu drope les clics en rafale).
        # NB : les "lignes blanches non peintes" ne viennent PAS du timing mais du
        # fait que le pas de la grille (~7.5px) depasse un peu le pinceau (~7px) :
        # il faut agrandir le pinceau en jeu pour qu'il recouvre les bords.
        pixel_delay = max(0.010, self.cfg.get("paint_delay_ms", 60) / 1000.0)
        # Hold du clic : moitie du delai par defaut, min 30ms (le jeu Unity
        # ignore les clics down->up trop rapides).
        pixel_hold = max(0.030, pixel_delay * 0.5)
        self.log(f"Timing: hold={pixel_hold*1000:.0f}ms delai={pixel_delay*1000:.0f}ms")

        # --- Config : charger ou calibrer automatiquement ---
        if PAINT_CONFIG.exists():
            with open(PAINT_CONFIG, encoding="utf-8") as f:
                pcfg = json.load(f)
            self.log("Config peinture chargee")
        else:
            # calibrate_paint() est interactif (input() console) et bloquerait le
            # thread du GUI. La calibration se fait via l'interface (Calibrer Peinture).
            self.log("Pas de config peinture. Lance 'Calibrer Peinture' dans Reglages d'abord.")
            return

        # --- Format et grille depuis la config ---
        fmt = pcfg.get("format", "1:1")
        if "grid_w" in pcfg:
            gw = pcfg["grid_w"]
            gh = pcfg["grid_h"]
        else:
            # Ancien config sans grid_w/grid_h : fallback 150x150
            gw = 150
            gh = 150
            self.log("grid_w/grid_h absents, fallback 150x150")
        self.log(f"Format : {fmt} | Grille : {gw}x{gh}")
        self.current_page = pcfg.get("carousel", {}).get("start_page", 0)

        # --- Traitement image ---
        self.log(f"Traitement de {Path(image_path).name}...")
        grid, bg_idx = process_image(
            image_path, gw, gh, log=self.log,
            resample=self.cfg.get("paint_resample", "lanczos"))
        preview = save_preview(grid, image_path)
        self.log(f"Apercu : {preview}")

        # --- Regrouper par page/nuance ---
        page_groups = {}
        for y, row in enumerate(grid):
            for x, idx in enumerate(row):
                if idx == bg_idx:
                    continue
                pi, si, _ = FLAT_PALETTE[idx]
                page_groups.setdefault(pi, {}).setdefault(si, []).append((x, y))

        total = sum(sum(len(px) for px in s.values()) for s in page_groups.values())

        self.log(f"{total} pixels a peindre")
        self.log("Basculez sur Heartopia, selectionnez le pinceau, F6 pour lancer")

        # Attente F6 INTERRUPTIBLE (un Stop ne laisse pas un thread zombie).
        self.wait_for_hotkey("f6")
        if not self.running:
            return
        self.log("Demarrage dans 2s...")
        self.interruptible_sleep(2)
        if not self.running:
            return

        # --- Affiner les coins de la toile (corrige les lignes blanches) ---
        # La toile doit etre VIDE (rayures visibles) a cet instant.
        self._autodetect_canvas(pcfg, gw, gh)

        # --- Peindre pixel par pixel ---
        start = time.time()
        painted = self._paint_groups(page_groups, pcfg, gw, gh,
                                     pixel_hold, pixel_delay, total, start, 0)

        elapsed = time.time() - start
        status = "TERMINE" if self.running else "INTERROMPU"
        self.log(f"[{status}] {painted}/{total} pixels en {elapsed:.1f}s")

        # --- Verification post-peinture (technique HeartopiaPainter) ---
        if self.running and painted > 0:
            self.log("Verification post-peinture...")
            time.sleep(1.0)
            bad = verify_painted_pixels(grid, pcfg, gw, gh, tolerance=40)
            if bad:
                self.log(f"  {len(bad)} pixels incorrects detectes")
                # Regrouper la reparation par page/nuance (comme la peinture) au
                # lieu de re-naviguer le carrousel a CHAQUE pixel (O(n) clics).
                repair_groups = {}
                for gx, gy, _expected, _actual in bad:
                    idx = grid[gy][gx]
                    pi, si, _ = FLAT_PALETTE[idx]
                    repair_groups.setdefault(pi, {}).setdefault(si, []).append((gx, gy))
                repaired = self._paint_groups(repair_groups, pcfg, gw, gh,
                                              pixel_hold, pixel_delay, len(bad),
                                              time.time(), 0)
                self.log(f"  {repaired} pixels repares")
            else:
                self.log("  Verification OK - aucune erreur")


# ============================================================================
#  RECALIBRATION DES COULEURS (re-echantillonnage depuis le jeu)
# ============================================================================

class PaletteRecalibrator(BaseBot):
    """
    Re-echantillonne les 126 couleurs de la palette directement depuis le jeu.
    Navigue chaque page du carrousel et lit la couleur reelle a l'ecran a
    l'endroit EXACT ou le bot ira cliquer (positions de paint_config.json).
    Resultat garanti coherent avec ce que le jeu affiche, sans saisie manuelle.
    Sauvegarde dans palette.json, charge ensuite par load_palette_pages().
    """
    NAME = "RecalibrationCouleurs"
    DESCRIPTION = "Re-echantillonne les couleurs de la palette depuis le jeu"
    LOG_PREFIX = "PALETTE"

    def _sample(self, sct, np, x, y, radius=5):
        """Couleur mediane d'un petit patch centre sur (x, y). Retourne (r,g,b)."""
        box = {"left": int(x - radius), "top": int(y - radius),
               "width": radius * 2 + 1, "height": radius * 2 + 1}
        img = np.array(sct.grab(box))  # BGRA
        b = int(np.median(img[:, :, 0]))
        g = int(np.median(img[:, :, 1]))
        r = int(np.median(img[:, :, 2]))
        return (r, g, b)

    def _run(self, image_path=None):
        try:
            import mss
            import numpy as np
        except ImportError:
            self.log("mss/numpy requis : pip install mss numpy")
            return

        if not PAINT_CONFIG.exists():
            self.log("Calibration peinture manquante. Fais d'abord 'Calibrer Peinture'.")
            return
        with open(PAINT_CONFIG) as f:
            pcfg = json.load(f)

        car = pcfg.get("carousel", {})
        shades = pcfg.get("shades", {})
        if "nav_left" not in car or "nav_right" not in car or "x" not in shades:
            self.log("Config carrousel/nuances incomplete. Recalibre la peinture.")
            return

        sx0, sy0 = shades["x"], shades["y"]
        cs = shades.get("col_spacing", 0)
        rs = shades.get("row_spacing", 0)
        start_page = car.get("start_page", 0)

        self.log("Ouvre Heartopia sur l'ecran de peinture (livre de couleurs).")
        self.log(f"Page selectionnee au depart doit etre : {PAGE_NAMES[start_page]}")
        self.log("Bascule sur le jeu, puis F6 pour lancer l'echantillonnage.")
        self.wait_for_hotkey("f6")
        if not self.running:
            return
        self.log("Demarrage dans 2s...")
        self.interruptible_sleep(2)
        if not self.running:
            return

        current = start_page
        new_pages = []
        with mss.mss() as sct:
            for pi, page in enumerate(PALETTE_PAGES_DEFAULT):
                if not self.running:
                    break

                # Navigation carrousel (meme logique que AutoPaint.go_to_page)
                diff = pi - current
                if diff != 0:
                    bx, by = car["nav_right"] if diff > 0 else car["nav_left"]
                    for _ in range(abs(diff)):
                        if not self.running:
                            break
                        game_click(bx, by, hold=0.12, humanize=False)
                        time.sleep(0.4)
                    current = pi
                time.sleep(0.35)  # laisse l'UI se mettre a jour

                sampled = []
                for si in range(len(page)):
                    x = sx0 + (si % 2) * cs
                    y = sy0 + (si // 2) * rs
                    sampled.append(list(self._sample(sct, np, x, y)))
                new_pages.append(sampled)
                self.log(f"  {PAGE_NAMES[pi]} : {len(sampled)} nuances lues")

        if not self.running:
            self.log("Interrompu - palette NON sauvegardee.")
            return

        with open(PALETTE_FILE, "w") as f:
            json.dump({"pages": new_pages}, f, indent=2)
        self.log(f"[OK] Palette re-echantillonnee -> {PALETTE_FILE.name}")

        # Recharge en memoire pour la session courante (sans relancer le GUI)
        global PALETTE_PAGES, FLAT_PALETTE, ALL_COLORS
        PALETTE_PAGES = load_palette_pages()
        FLAT_PALETTE, ALL_COLORS = build_flat_palette(PALETTE_PAGES)
        self.log("Couleurs a jour. Tu peux relancer la peinture.")
