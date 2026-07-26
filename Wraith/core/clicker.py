"""
Clicker bas-niveau pour Heartopia (Windows API directe).
Fonctionne avec les jeux qui ignorent pyautogui.
"""

import ctypes
import time
import random

from core.warn_once import warn_once

# Fix DPI Windows 10/11
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

user32 = ctypes.windll.user32

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000
# Deplacement absolu sur le BUREAU VIRTUEL (gere le multi-ecran correctement)
_ABS_MOVE = MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE | MOUSEEVENTF_VIRTUALDESK

# GetSystemMetrics : bornes du bureau virtuel (tous les ecrans)
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

# Flags clavier (SendInput). Heartopia (Unity) lit le SCANCODE : keybd_event
# avec scancode 0 est ignore. On envoie donc toujours le scancode reel.
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
MAPVK_VK_TO_VSC = 0


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


# ── SendInput structures (preferred over mouse_event for game windows) ───
PUL = ctypes.POINTER(ctypes.c_ulong)


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", PUL),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_ushort),
        ("wScan", ctypes.c_ushort),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", PUL),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_ulong),
        ("union", _INPUT_UNION),
    ]


def _send(n, arr):
    """Envoie n inputs via SendInput et verifie qu'ils ont bien ete injectes.
    SendInput renvoie le nombre d'evenements reellement envoyes : 0 si bloque
    (UIPI/integrite, fenetre privilegiee au premier plan, BlockInput...).
    Sans ce controle, un clic/touche peut ne jamais atteindre le jeu alors que
    le bot croit avoir agi."""
    sent = user32.SendInput(n, arr, ctypes.sizeof(_INPUT))
    if sent != n:
        warn_once("sendinput_blocked",
                  "SendInput n'a pas injecte tous les evenements (bloque par "
                  "UIPI/focus/droits ?). Lance Wraith en administrateur si les "
                  "clics/touches ne passent pas dans le jeu.")
    return sent


def send_input_click(x, y, hold=0.03):
    """
    Clic via SendInput en coords absolues. Move+down envoyes en batch atomique,
    puis sleep(hold), puis up. Indispensable pour les jeux Unity qui :
    - capturent le curseur (move via SetCursorPos est annule)
    - exigent un down->up minimum (~20-50ms) pour valider un click

    hold = duree de maintien du bouton, en secondes (defaut 30ms).
    """
    nx, ny = _abs_coords(x, y)

    # Batch 1 : move + down (atomique pour eviter que le jeu deplace le curseur entre)
    move_down = (_INPUT * 2)()
    move_down[0] = _INPUT(INPUT_MOUSE, _INPUT_UNION(mi=_MOUSEINPUT(
        nx, ny, 0, _ABS_MOVE, 0, None)))
    move_down[1] = _INPUT(INPUT_MOUSE, _INPUT_UNION(mi=_MOUSEINPUT(
        0, 0, 0, MOUSEEVENTF_LEFTDOWN, 0, None)))
    _send(2, move_down)

    time.sleep(max(0.005, hold))

    # Batch 2 : up
    up = (_INPUT * 1)()
    up[0] = _INPUT(INPUT_MOUSE, _INPUT_UNION(mi=_MOUSEINPUT(
        0, 0, 0, MOUSEEVENTF_LEFTUP, 0, None)))
    _send(1, up)


# ── Primitives SendInput bas-niveau (fiables en jeu Unity) ───────────────

def _abs_coords(x, y):
    # Normalise sur le bureau virtuel (origine possiblement negative en multi-ecran).
    vx = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    vy = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    vw = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
    vh = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    return (int((x - vx) * 65535 / max(1, vw - 1)),
            int((y - vy) * 65535 / max(1, vh - 1)))


def _send_mouse(flags, dx=0, dy=0):
    inp = (_INPUT * 1)()
    inp[0] = _INPUT(INPUT_MOUSE, _INPUT_UNION(mi=_MOUSEINPUT(
        int(dx), int(dy), 0, flags, 0, None)))
    _send(1, inp)


def send_input_move(x, y):
    """Deplace le curseur en absolu via SendInput (fiable Unity, multi-ecran)."""
    nx, ny = _abs_coords(x, y)
    _send_mouse(_ABS_MOVE, nx, ny)


def send_input_rel_move(dx, dy):
    """Mouvement RELATIF (controle camera). Sans ABSOLUTE."""
    _send_mouse(MOUSEEVENTF_MOVE, dx, dy)


def send_input_down(x=None, y=None):
    """Bouton gauche enfonce. Si (x,y) fournis : move+down atomique."""
    if x is not None and y is not None:
        nx, ny = _abs_coords(x, y)
        md = (_INPUT * 2)()
        md[0] = _INPUT(INPUT_MOUSE, _INPUT_UNION(mi=_MOUSEINPUT(
            nx, ny, 0, _ABS_MOVE, 0, None)))
        md[1] = _INPUT(INPUT_MOUSE, _INPUT_UNION(mi=_MOUSEINPUT(
            0, 0, 0, MOUSEEVENTF_LEFTDOWN, 0, None)))
        _send(2, md)
    else:
        _send_mouse(MOUSEEVENTF_LEFTDOWN)


def send_input_up():
    """Relache le bouton gauche."""
    _send_mouse(MOUSEEVENTF_LEFTUP)


def right_down():
    _send_mouse(MOUSEEVENTF_RIGHTDOWN)


def right_up():
    _send_mouse(MOUSEEVENTF_RIGHTUP)


# ── Clavier via SendInput + scancode (Unity ignore keybd_event scancode 0) ─

# Touches "etendues" : leur scancode seul est ambigu (ex: une fleche peut etre
# lue comme une touche du pave numerique). Il faut le flag KEYEVENTF_EXTENDEDKEY.
_EXTENDED_VKS = {
    0x21, 0x22, 0x23, 0x24,        # PgUp, PgDn, End, Home
    0x25, 0x26, 0x27, 0x28,        # fleches gauche/haut/droite/bas
    0x2D, 0x2E,                    # Inser, Suppr
    0x5B, 0x5C, 0x5D,              # Win gauche/droite, Menu
    0xA3, 0xA5,                    # Ctrl droit, Alt droit (AltGr)
    0x6F,                          # division pave numerique
    0x90,                          # Verr.Num
}


def _scancode(vk):
    return user32.MapVirtualKeyW(int(vk), MAPVK_VK_TO_VSC)


def _key_flags(vk, base):
    """Ajoute KEYEVENTF_EXTENDEDKEY pour les touches etendues."""
    if int(vk) in _EXTENDED_VKS:
        return base | KEYEVENTF_EXTENDEDKEY
    return base


def _warn_if_no_scancode(vk, sc):
    if sc == 0:
        warn_once(f"no_scancode:{vk}",
                  f"Aucun scancode pour VK 0x{int(vk):02X} (wScan=0) - Unity "
                  "ignore les touches a scancode nul, cette touche n'aura aucun effet.")


def key_down(vk):
    """Enfonce une touche (VK code) via son scancode reel."""
    sc = _scancode(vk)
    _warn_if_no_scancode(vk, sc)
    inp = (_INPUT * 1)()
    inp[0] = _INPUT(INPUT_KEYBOARD, _INPUT_UNION(ki=_KEYBDINPUT(
        0, sc, _key_flags(vk, KEYEVENTF_SCANCODE), 0, None)))
    _send(1, inp)


def key_up(vk):
    """Relache une touche (VK code)."""
    sc = _scancode(vk)
    inp = (_INPUT * 1)()
    inp[0] = _INPUT(INPUT_KEYBOARD, _INPUT_UNION(ki=_KEYBDINPUT(
        0, sc, _key_flags(vk, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP), 0, None)))
    _send(1, inp)


def is_window_focused(title_substring):
    """
    Verifie si la fenetre au premier plan contient title_substring (case-insensitive).
    Retourne False si pas de fenetre active ou substring absente.
    """
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return False
    length = user32.GetWindowTextLengthW(hwnd)
    if length == 0:
        return False
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return title_substring.lower() in buf.value.lower()


def get_foreground_title():
    """Retourne le titre de la fenetre active (debug)."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return ""
    length = user32.GetWindowTextLengthW(hwnd)
    if length == 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def mouse_pos():
    """Position actuelle de la souris."""
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def move(x, y):
    """Deplace la souris (SendInput absolu, fiable en jeu)."""
    send_input_move(x, y)


def click(x, y, hold=0.05, humanize=True):
    """
    Clic gauche a (x, y) via SendInput (move+down atomique). Fiable Unity.
    humanize=True ajoute une variation aleatoire pour paraitre naturel.
    """
    if humanize:
        x += random.randint(-2, 2)
        y += random.randint(-2, 2)
        hold += random.uniform(-0.01, 0.02)
    send_input_click(int(x), int(y), hold=max(0.02, hold))


def hold_click(x, y, duration=1.0):
    """Clic maintenu (pour peche, minage, etc.)."""
    send_input_down(x, y)
    time.sleep(duration)
    send_input_up()


def release():
    """Relache le clic gauche."""
    send_input_up()


def mouse_down(x=None, y=None):
    """Appuie le clic gauche (sans relacher)."""
    send_input_down(x, y)


def mouse_up():
    """Relache le clic gauche."""
    send_input_up()


def press_key(vk_code, hold=0.05):
    """Appuie sur une touche clavier (virtual key code) via SendInput+scancode."""
    key_down(vk_code)
    time.sleep(max(0.01, hold))
    key_up(vk_code)


def type_key(key_char):
    """Appuie sur une touche par caractere.
    Supporte tout l'alphabet a-z, les chiffres 0-9 et quelques touches speciales.
    (Les codes VK des lettres/chiffres == leur valeur ASCII majuscule : A=0x41, 0=0x30.)
    """
    SPECIAL = {
        'esc': 0x1B, 'space': 0x20, 'shift': 0x10, 'tab': 0x09,
        'enter': 0x0D, 'ctrl': 0x11, 'alt': 0x12,
    }
    k = key_char.lower()
    vk = SPECIAL.get(k)
    if vk is None and len(k) == 1:
        if 'a' <= k <= 'z':
            vk = 0x41 + (ord(k) - ord('a'))
        elif '0' <= k <= '9':
            vk = 0x30 + (ord(k) - ord('0'))
    if vk is not None:
        press_key(vk)
        return True
    return False


def screen_size():
    """Retourne (largeur, hauteur) de l'ecran."""
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
