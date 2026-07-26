"""
Detection d'ecran pour Heartopia.
Utilise MSS (screenshots rapides) + OpenCV (template matching).
"""

import time
import threading
import numpy as np
from pathlib import Path

try:
    import cv2
except ImportError:
    import sys
    sys.exit("[!] pip install opencv-python")

try:
    import mss
except ImportError:
    import sys
    sys.exit("[!] pip install mss")

from core.warn_once import warn_once


TEMPLATES_DIR = Path(__file__).parent.parent / "templates"

# Cache des templates decodes : cv2.imread relisait le PNG du disque a CHAQUE
# scan (boucles serrees de detection). Les templates ne changent pas pendant
# une session -> on les decode une fois. Cle = chemin str, valeur = ndarray.
_TEMPLATE_CACHE = {}
_TEMPLATE_CACHE_LOCK = threading.Lock()


def load_template(template_path):
    """Decode un template (avec cache). Retourne ndarray BGR ou None si illisible."""
    key = str(template_path)
    with _TEMPLATE_CACHE_LOCK:
        if key in _TEMPLATE_CACHE:
            return _TEMPLATE_CACHE[key]
    tpl = cv2.imread(key)
    if tpl is None:
        warn_once(f"tpl_missing:{key}",
                  f"Template illisible ou absent: {key} - detection desactivee pour ce fichier")
    with _TEMPLATE_CACHE_LOCK:
        _TEMPLATE_CACHE[key] = tpl
    return tpl


class Screen:
    """Capture et analyse d'ecran rapide.

    Coordonnees : les captures plein ecran couvrent tout le BUREAU VIRTUEL
    (monitors[0]) et les positions renvoyees par find_* sont en coordonnees
    ABSOLUES bureau, coherentes avec le clicker (SendInput absolu multi-ecran).
    Le jeu est donc detecte/clique correctement meme sur un ecran secondaire.
    """

    # Registre de toutes les instances : permet de fermer le mss thread-local
    # de TOUTES les instances pour le thread courant (un bot ouvre plusieurs
    # Screen via survival/inventory/navigation/warehouse).
    _instances = []
    _instances_lock = threading.Lock()

    def __init__(self):
        # mss n'est PAS thread-safe : on garde une instance par thread.
        self._local = threading.local()
        with Screen._instances_lock:
            Screen._instances.append(self)

    def _sct(self):
        sct = getattr(self._local, "sct", None)
        if sct is None:
            sct = mss.mss()
            self._local.sct = sct
        return sct

    def _set_origin(self, ox, oy):
        self._local.origin = (ox, oy)

    def _origin(self):
        return getattr(self._local, "origin", (0, 0))

    def close(self):
        """Ferme le mss du thread courant (libere les handles GDI Windows).
        A appeler en fin de vie d'un thread worker pour eviter la fuite."""
        sct = getattr(self._local, "sct", None)
        if sct is not None:
            try:
                sct.close()
            except Exception:
                pass
            self._local.sct = None

    @classmethod
    def close_all_current_thread(cls):
        """Ferme le mss du thread courant sur TOUTES les instances Screen."""
        with cls._instances_lock:
            instances = list(cls._instances)
        for inst in instances:
            inst.close()

    def screenshot(self, region=None):
        """
        Capture l'ecran. Retourne une image numpy BGR.
        region = (x, y, w, h) en coords absolues bureau, ou None pour tout le
        bureau virtuel. L'origine de capture est memorisee (thread-local) pour
        que find_* renvoient des coordonnees absolues.
        """
        sct = self._sct()
        if region:
            x, y, w, h = region
            monitor = {"left": x, "top": y, "width": w, "height": h}
            self._set_origin(x, y)
        else:
            monitor = sct.monitors[0]  # tout le bureau virtuel (multi-ecran)
            self._set_origin(monitor["left"], monitor["top"])

        img = np.array(sct.grab(monitor))
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

    def find_template(self, screenshot, template_path, threshold=0.8):
        """
        Cherche un template dans une capture d'ecran.
        Retourne (x_centre, y_centre, confiance) en coords absolues bureau,
        ou None si pas trouve.
        """
        template = load_template(template_path)
        if template is None:
            return None

        # matchTemplate plante si le template est plus grand que la zone capturee.
        th, tw = template.shape[:2]
        sh, sw = screenshot.shape[:2]
        if th > sh or tw > sw:
            return None

        result = cv2.matchTemplate(screenshot, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        if max_val >= threshold:
            ox, oy = self._origin()
            cx = max_loc[0] + tw // 2 + ox
            cy = max_loc[1] + th // 2 + oy
            return cx, cy, float(max_val)

        return None

    def find_all_templates(self, screenshot, template_path, threshold=0.8):
        """Trouve toutes les occurrences d'un template. Retourne liste de (x, y, conf)
        en coords absolues bureau, triees par confiance decroissante."""
        template = load_template(template_path)
        if template is None:
            return []

        th, tw = template.shape[:2]
        sh, sw = screenshot.shape[:2]
        if th > sh or tw > sw:
            return []

        ox, oy = self._origin()
        result = cv2.matchTemplate(screenshot, template, cv2.TM_CCOEFF_NORMED)
        locations = np.where(result >= threshold)
        matches = []
        for pt in zip(*locations[::-1]):
            cx = pt[0] + tw // 2 + ox
            cy = pt[1] + th // 2 + oy
            matches.append((cx, cy, float(result[pt[1], pt[0]])))

        # Garder les meilleurs d'abord pour que la deduplication conserve le pic
        # de plus haute confiance (et pas le premier rencontre haut-gauche).
        matches.sort(key=lambda m: -m[2])

        # Filtrer les doublons proches (< 20px)
        filtered = []
        for m in matches:
            is_dup = False
            for f in filtered:
                if abs(m[0] - f[0]) < 20 and abs(m[1] - f[1]) < 20:
                    is_dup = True
                    break
            if not is_dup:
                filtered.append(m)

        return filtered

    def find_template_in_folder(self, screenshot, folder_name, threshold=0.8):
        """
        Cherche tous les templates d'un dossier (ex: templates/energy/).
        Utile quand on a plusieurs variantes d'un meme element.
        Retourne le meilleur match ou None.
        """
        folder = TEMPLATES_DIR / folder_name
        if not folder.exists():
            warn_once(f"folder_missing:{folder_name}",
                      f"Dossier de templates absent: templates/{folder_name} - "
                      "rien ne sera detecte pour cet element")
            return None

        pngs = list(folder.glob("*.png"))
        if not pngs:
            warn_once(f"folder_empty:{folder_name}",
                      f"Dossier de templates vide: templates/{folder_name} - "
                      "rien ne sera detecte pour cet element")
            return None

        best = None
        for img_path in pngs:
            result = self.find_template(screenshot, img_path, threshold)
            if result and (best is None or result[2] > best[2]):
                best = result

        return best

    def get_pixel_color(self, x, y):
        """Retourne la couleur RGB d'un pixel de l'ecran."""
        img = self.screenshot(region=(x, y, 1, 1))
        b, g, r = img[0, 0]
        return r, g, b

    def get_region_dominant_color(self, x, y, w, h):
        """Retourne la couleur dominante d'une region."""
        img = self.screenshot(region=(x, y, w, h))
        avg = img.mean(axis=(0, 1))
        return int(avg[2]), int(avg[1]), int(avg[0])  # BGR -> RGB

    def wait_for_template(self, template_path, timeout=10, interval=0.3, region=None):
        """Attend qu'un template apparaisse a l'ecran. Retourne position ou None."""
        start = time.time()
        while time.time() - start < timeout:
            img = self.screenshot(region)
            result = self.find_template(img, template_path)
            if result:
                return result
            time.sleep(interval)
        return None

    def wait_for_color(self, x, y, target_rgb, tolerance=30, timeout=10, interval=0.1):
        """Attend qu'un pixel atteigne une couleur cible."""
        start = time.time()
        while time.time() - start < timeout:
            r, g, b = self.get_pixel_color(x, y)
            tr, tg, tb = target_rgb
            if abs(r-tr) < tolerance and abs(g-tg) < tolerance and abs(b-tb) < tolerance:
                return True
            time.sleep(interval)
        return False
