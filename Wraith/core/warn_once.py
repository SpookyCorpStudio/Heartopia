"""
Helper anti-echec-silencieux : log un warning UNE seule fois par cle.
Evite que les bots tournent en pensant que tout va bien quand
des templates ou de la calibration manquent.
"""

import threading

_warned = set()
_lock = threading.Lock()


def warn_once(key, msg, log=print):
    """Log msg une seule fois pour la cle donnee (thread-safe)."""
    with _lock:
        if key in _warned:
            return
        _warned.add(key)
    log(f"[WARN] {msg}")


def reset():
    """Pour les tests : permet de re-trigger les warnings."""
    with _lock:
        _warned.clear()
