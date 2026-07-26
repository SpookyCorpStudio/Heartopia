"""
AutoMiniNeige - Aimbot scan-only pour le mini-jeu sculpture sur neige.

Le bot ne gere QUE le scan + clic des flocons.
L'utilisateur fait manuellement PUT (mettre la neige), START (lancer), et COLLECT
(recuperer la sculpture). Le bot tourne en boucle infinie pendant tout le mini-jeu
et enchaine toutes les manches sans jamais cliquer sur l'UI.

Detection (source: PckyDev/Heartopia-Snow-Sculptor + LucasHenriqueDiniz) :
- 20 cases fixes (10 a gauche du joueur + 10 a droite, en diamant 2-3-3-2).
- Coordonnees par defaut pour 1920x1080, auto-scalees a la resolution courante.
- Detection par LUMINANCE Rec.709 echantillonnee 5x5 (max).
- Seuil ADAPTATIF : mediane + max(delta_min, mad_mult * MAD) sur les 20 cases.
  -> robuste aux variations d'eclairage scene (jour/nuit, fond clair/sombre).
- Entre les manches, les cases sont uniformement sombres : la mediane est basse,
  MAD est basse, le seuil reste au plancher LIT_MIN_DELTA = 18 (anti-bruit).
  Le bot attend tranquillement la prochaine manche sans rien cliquer ailleurs.
"""

import time
import traceback

import numpy as np

from core.clicker import (
    send_input_click,
    is_window_focused,
    get_foreground_title,
)
from core.game import Screen
from core.calibration import load_config, save_config
from bots.base import BaseBot

# Sous-chaine du titre de la fenetre Heartopia (case-insensitive).
# Override possible via cfg["heartopia_window_title"].
DEFAULT_WINDOW_TITLE = "heartopia"

screen = Screen()


# ─── Layout par defaut (source: LucasHenriqueDiniz, 1920x1080) ───────────
# Diamant 2-3-3-2 de chaque cote du joueur.
DEFAULT_LEFT_1920 = [
    (274, 323), (456, 323),
    (181, 486), (368, 486), (552, 486),
    (183, 652), (371, 652), (553, 652),
    (280, 816), (460, 816),
]
DEFAULT_RIGHT_1920 = [
    (1457, 321), (1643, 321),
    (1369, 482), (1552, 482), (1730, 482),
    (1368, 651), (1545, 651), (1733, 651),
    (1465, 811), (1642, 811),
]
REF_W, REF_H = 1920, 1080

# Position par defaut de la fleche/icone au-dessus du piedestal (centre haut).
DEFAULT_DEPOSIT_1920 = (960, 270)


# ─── Detection (source: PckyDev, parametres ajustes) ─────────────────────
# Seuil ELEVE pour ne PAS confondre le decor/UI de Heartopia avec des flocons.
LIT_MIN_DELTA = 28.0       # remonte a 28 (etait 14) : exige un vrai flash lumineux
LIT_MAD_MULT = 2.5         # idem, plus strict
SAMPLE_RADIUS = 3          # 7x7 (49 px) - tolere les decalages de coords
MAX_LIT_BUTTONS = 20       # cap au nombre total de cases

# Anti-faux-positif hors mini-jeu : exiger N cases simultanement allumees.
# Le decor Heartopia peut avoir 1 spot brillant aleatoire, mais rarement 2+
# aux positions exactes du diamant 2-3-3-2.
MIN_LIT_TO_FIRE = 2

# Anti-sur-clic : meme case ne peut pas etre cliquee plus d'une fois par 600ms.
# Empeche de marteler le meme flocon avant que le jeu ne l'ait eteint.
PER_CASE_COOLDOWN = 0.6

# Hold du clic : down->up trop rapide n'est pas vu par certains jeux Unity.
CLICK_HOLD = 0.10          # 100ms entre down et up (+50ms pour fiabilite)
# Pause entre deux clics consecutifs : si trop rapide, l'UI du jeu bug.
INTER_CLICK_DELAY = 0.20   # 200ms entre chaque flocon (etait 100ms, le jeu buggait)

# Logs : on log uniquement les rafales >= ce seuil (anti-spam).
LOG_BURST_MIN = 3
# Detection inter-manches : si plus de cibles pendant ce temps, on log juste.
INTER_ROUND_LOG_INTERVAL = 5.0


def luminance_rec709(bgr_roi):
    """Renvoie un array 2D des luminances pour une ROI BGR."""
    return (0.2126 * bgr_roi[:, :, 2]
            + 0.7152 * bgr_roi[:, :, 1]
            + 0.0722 * bgr_roi[:, :, 0])


class AutoMiniNeige(BaseBot):
    NAME = "AutoMiniNeige"
    DESCRIPTION = "Aimbot mini-jeu neige (luminance + grille fixe 20 boutons)"
    LOG_PREFIX = "NEIGE"
    ANTIBOT_PROFILE = "speed"

    def __init__(self, config, antibot=None, on_status=None):
        super().__init__(config, antibot, on_status)
        self.stats = {"flocons": 0, "manches_estimees": 0, "rafales_ignorees": 0}
        self._self_mask = None
        self._points = None       # liste de (x, y) en coords ecran
        self._deposit = None      # (x, y) - kept for compat, plus utilise
        self._screen_w = REF_W
        self._screen_h = REF_H
        # Detection de transition de manche : on compte les flocons par manche
        self._flocons_this_round = 0
        self._last_lit_at = 0.0
        # Cooldown par case : timestamp du dernier clic sur chaque position
        self._click_timestamps = []  # initialise dans _load_points

    def log(self, msg):
        self.on_status(f"  [NEIGE] {msg}")

    def set_self_mask(self, x, y, w, h):
        self._self_mask = (int(x), int(y), int(w), int(h))

    def _in_self_mask(self, x, y):
        if self._self_mask is None:
            return False
        mx, my, mw, mh = self._self_mask
        return mx <= x < mx + mw and my <= y < my + mh

    # ── Initialisation des points ──────────────────────────────────────

    def _scale_points(self, scr_w, scr_h):
        """Auto-scale les points 1920x1080 a la resolution courante."""
        sx = scr_w / REF_W
        sy = scr_h / REF_H
        scaled = []
        for x, y in DEFAULT_LEFT_1920 + DEFAULT_RIGHT_1920:
            scaled.append((int(round(x * sx)), int(round(y * sy))))
        deposit = (int(round(DEFAULT_DEPOSIT_1920[0] * sx)),
                   int(round(DEFAULT_DEPOSIT_1920[1] * sy)))
        return scaled, deposit

    def _load_points(self):
        """Charge depuis config.json sinon utilise les defauts auto-scales."""
        full = load_config()
        nm = full.get("mininneige")
        if nm and "points" in nm and "deposit" in nm:
            self._points = [tuple(p) for p in nm["points"]]
            self._deposit = tuple(nm["deposit"])
            self._click_timestamps = [0.0] * len(self._points)
            self.log(f"Points charges depuis config: {len(self._points)} cases")
            try:
                img = screen.screenshot()
                self._screen_h, self._screen_w = img.shape[:2]
            except Exception:
                self._screen_w, self._screen_h = REF_W, REF_H
            return

        # Auto-scale defauts
        try:
            img = screen.screenshot()
            H, W = img.shape[:2]
        except Exception:
            W, H = REF_W, REF_H
        self._screen_w, self._screen_h = W, H
        self._points, self._deposit = self._scale_points(W, H)
        self._click_timestamps = [0.0] * len(self._points)
        self.log(f"Defauts auto-scales {W}x{H}: {len(self._points)} cases, depot {self._deposit}")

    # ── Detection ───────────────────────────────────────────────────────

    def _sample_max_luminance(self, img, x, y):
        """3x3 (ou plus) max luminance autour de (x, y)."""
        H, W = img.shape[:2]
        r = SAMPLE_RADIUS
        x0 = max(0, x - r); x1 = min(W, x + r + 1)
        y0 = max(0, y - r); y1 = min(H, y + r + 1)
        if x1 <= x0 or y1 <= y0:
            return 0.0
        roi = img[y0:y1, x0:x1]
        lum = luminance_rec709(roi.astype(np.float32))
        return float(lum.max())

    def _find_lit(self, img):
        """
        Renvoie la liste des indices de _points qui sont allumes.
        Approche PckyDev : seuil adaptatif median + max(delta, mad_mult*MAD).
        """
        lums = []
        for x, y in self._points:
            if self._in_self_mask(x, y):
                lums.append(0.0)
            else:
                lums.append(self._sample_max_luminance(img, x, y))
        arr = np.array(lums)
        median = float(np.median(arr))
        mad = float(np.median(np.abs(arr - median)))
        threshold = median + max(LIT_MIN_DELTA, LIT_MAD_MULT * mad)
        lit = [i for i, v in enumerate(lums) if v > threshold]
        # Trier par luminance descendante, cap a max_lit
        lit.sort(key=lambda i: -lums[i])
        return lit[:MAX_LIT_BUTTONS]

    # ── Actions ────────────────────────────────────────────────────────

    def _click_at(self, x, y):
        if self._in_self_mask(x, y):
            return False
        jx, jy = self.antibot.jitter(x, y)
        # SendInput avec hold : move+down atomique, puis sleep, puis up.
        # Necessaire pour les jeux Unity qui :
        # - capturent le curseur (SetCursorPos est annule entre move et click)
        # - exigent un down->up >= 20ms pour valider un click (sinon ignore)
        send_input_click(jx, jy, hold=CLICK_HOLD)
        return True

    def _game_focused(self):
        """True si la fenetre Heartopia est au premier plan."""
        title = self.cfg.get("heartopia_window_title", DEFAULT_WINDOW_TITLE)
        return is_window_focused(title)

    # ── Boucle principale (scan-only, multi-manches) ───────────────────

    def _run(self):
        self._load_points()
        self.log("Aimbot pret. Lance le mini-jeu, le bot scanne en continu.")
        self.log("Le bot ne touche pas a l'UI (PUT/START/COLLECT = a toi).")
        self.log("Le bot ne scanne QUE quand la fenetre Heartopia est au premier plan.")

        last_log_at = 0.0
        was_lit_last_tick = False
        was_focused = True

        while self.running:
            try:
                while self.paused and self.running:
                    time.sleep(0.1)
                if not self.running:
                    break

                # Garde de focus : ne scanner ni cliquer que si Heartopia
                # est au premier plan (evite les clics sur le desktop).
                if not self._game_focused():
                    if was_focused:
                        title = get_foreground_title()
                        self.log(f"Pause (fenetre active: '{title}'). Repasse sur Heartopia.")
                        was_focused = False
                    time.sleep(0.5)
                    continue

                if not was_focused:
                    self.log("Heartopia detecte au premier plan, reprise du scan.")
                    was_focused = True

                img = screen.screenshot()
                lit = self._find_lit(img)

                if lit:
                    now = time.time()
                    # Filtre 1 : exclure les cases recemment cliquees (anti-sur-clic).
                    # Empeche de marteler le meme flocon avant qu'il ne s'eteigne.
                    fresh = [i for i in lit if now - self._click_timestamps[i] > PER_CASE_COOLDOWN]
                    if not fresh:
                        # Tout est en cooldown : on attend, c'est normal entre 2 vagues
                        time.sleep(0.04)
                        continue

                    # Filtre 2 : exiger N cases simultanement allumees (anti-faux-positif).
                    # Hors mini-jeu, le decor peut allumer 1 case par hasard mais
                    # rarement 2+ aux positions exactes du diamant.
                    if len(fresh) < MIN_LIT_TO_FIRE:
                        self.stats["rafales_ignorees"] += 1
                        time.sleep(0.04)
                        continue

                    # Detection d'une nouvelle manche : transition "rien -> flocons"
                    if not was_lit_last_tick and self._flocons_this_round > 0:
                        self.stats["manches_estimees"] += 1
                        self.log(f"Manche #{self.stats['manches_estimees']} demarre "
                                 f"(total flocons: {self.stats['flocons']})")
                        self._flocons_this_round = 0

                    # Log uniquement les rafales >= seuil (anti-spam)
                    if len(fresh) >= LOG_BURST_MIN:
                        self.log(f"  rafale {len(fresh)} flocon(s)")

                    for i in fresh:
                        if not self.running or self.paused:
                            break
                        if not self._game_focused():
                            self.log("  Focus perdu pendant le clic, abandon de la rafale")
                            break
                        x, y = self._points[i]
                        try:
                            self._click_at(x, y)
                            self.stats["flocons"] += 1
                            self._flocons_this_round += 1
                            self._click_timestamps[i] = time.time()
                        except Exception as click_err:
                            self.log(f"  [ERR clic ({x},{y})] {type(click_err).__name__}: {click_err}")
                        time.sleep(INTER_CLICK_DELAY)

                    self._last_lit_at = time.time()
                    was_lit_last_tick = True
                    continue

                # Pas de cibles : on attend la prochaine manche
                was_lit_last_tick = False
                now = time.time()
                if now - last_log_at > INTER_ROUND_LOG_INTERVAL and self._flocons_this_round == 0 and self.stats["flocons"] > 0:
                    idle_s = now - self._last_lit_at if self._last_lit_at else 0
                    self.log(f"En attente de la prochaine manche (idle {idle_s:.0f}s)")
                    last_log_at = now

                time.sleep(0.04)

            except Exception as e:
                # Toute erreur dans une iteration est loggee mais ne crashe pas le bot
                tb = traceback.format_exc()
                self.log(f"[ERR iteration] {type(e).__name__}: {e}")
                # Affiche les 3 dernieres lignes de la stack pour diagnostic
                for line in tb.strip().split("\n")[-3:]:
                    self.log(f"  {line}")
                time.sleep(0.5)

        self.log(f"Arrete. Stats: {self.stats}")

    # ── Recalibration manuelle (optionnel via console) ─────────────────

    def recalibrate_points_to_current_screen(self):
        """A appeler si les defauts ne marchent pas. Re-scale aux dimensions actu."""
        try:
            img = screen.screenshot()
            H, W = img.shape[:2]
        except Exception:
            return
        self._points, self._deposit = self._scale_points(W, H)
        full = load_config()
        full["mininneige"] = {
            "points": [list(p) for p in self._points],
            "deposit": list(self._deposit),
        }
        save_config(full)
        self.log(f"Recalibre {W}x{H}")
