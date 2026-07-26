"""
AutoMusic - Jouer de la musique automatiquement.
Supporte 3 modes :
  1. Free Play - Joue un fichier MIDI via les touches clavier
  2. Score Mode - Suit les prompts numerotes a l'ecran (TODO: detection CV)
  3. Recording - Joue + enregistre sur CD (TODO: interaction UI)

Layouts : 22 touches (3 octaves) et 15 touches (2 octaves).
Smart pitch folding : replier les notes hors-plage vers l'octave valide.
"""

import time

try:
    import keyboard
except ImportError:
    keyboard = None

from core.clicker import type_key
from data.gamedata import NOTE_MAP_22, NOTE_MAP_15, NOTE_MAP_PIANO_CHROMATIC
from bots.base import BaseBot

# Code de layout -> table note MIDI -> touche
LAYOUTS = {
    "22": NOTE_MAP_22,                  # piano blanches, 3 octaves
    "15": NOTE_MAP_15,                  # violon/lyre/etc., 2 octaves
    "chroma": NOTE_MAP_PIANO_CHROMATIC,  # piano mode chromatique (demi-tons)
}


class AutoMusic(BaseBot):
    """Bot de musique automatique avec MIDI."""

    NAME = "AutoMusic"
    DESCRIPTION = "Jouer de la musique depuis un fichier MIDI"
    LOG_PREFIX = "MUSIQUE"

    def __init__(self, config, antibot=None, on_status=None):
        super().__init__(config, antibot, on_status)
        self.stats = {"notes_played": 0, "notes_skipped": 0}

        # Layout par defaut ("22" blanches, "15" 2 octaves, "chroma" demi-tons)
        layout = config.get("music_layout", "22")
        self.note_map = LAYOUTS.get(layout, NOTE_MAP_22)
        self.speed_mult = config.get("music_speed", 1.0)
        self.tap_length = config.get("music_tap", 0.03)  # hold par note (s)

    # ── MIDI Parsing ────────────────────────────────────────────────────

    def _load_midi(self, midi_path):
        """Charge un MIDI et extrait les notes avec timing."""
        try:
            import mido
        except ImportError:
            self.log("pip install mido pour le support MIDI")
            return []

        try:
            mid = mido.MidiFile(midi_path)
        except Exception as e:
            self.log(f"Fichier MIDI illisible ({type(e).__name__}): {e}")
            return []

        notes = []
        current_time = 0

        for msg in mid:
            current_time += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                notes.append((current_time, msg.note))

        self.log(f"{len(notes)} notes chargees")
        return notes

    # ── Conversion MIDI -> touches ──────────────────────────────────────

    def _best_transpose(self, pitches, aset):
        """Demi-tons a ajouter pour MAXIMISER les notes qui tombent pile sur une
        touche de l'instrument. A egalite, la transposition la plus faible."""
        best_shift, best_hits = 0, -1
        for shift in range(-24, 25):
            hits = sum(1 for n in pitches if (n + shift) in aset)
            if hits > best_hits or (hits == best_hits and abs(shift) < abs(best_shift)):
                best_hits, best_shift = hits, shift
        return best_shift, best_hits

    def _convert(self, notes):
        """[(temps, note_midi)] -> [(temps, touche)].

        1) auto-transposition : on cale le morceau sur la tonalite qui rentre le
           mieux dans les touches dispo (corrige le son faux / les dieses).
        2) les notes restantes hors-touche sont ramenees dans la tessiture par
           octaves puis rapprochees de la touche dispo la plus proche (au lieu
           d'etre repliees au hasard ou perdues).
        """
        avail = sorted(self.note_map.keys())
        aset = set(avail)
        lo, hi = avail[0], avail[-1]
        pitches = [n for _, n in notes]

        shift, hits = self._best_transpose(pitches, aset)

        out = []
        exact = 0
        for t, n in notes:
            m = n + shift
            if m in aset:
                exact += 1
            else:
                while m < lo:
                    m += 12
                while m > hi:
                    m -= 12
                if m not in aset:
                    m = min(avail, key=lambda k: abs(k - m))
            out.append((t, self.note_map[m]))

        pct = 100 * exact // max(1, len(notes))
        self.log(f"Transposition {shift:+d} demi-tons : {exact}/{len(notes)} notes "
                 f"exactes ({pct}%), le reste rapproche.")
        return out

    # ── Jouer une touche ────────────────────────────────────────────────

    def _play_key(self, key):
        """Presse une touche via la librairie `keyboard` (SendInput + scancode :
        keybd_event(scan=0) n'est PAS capte par le jeu Unity)."""
        if keyboard is not None:
            keyboard.press(key)
            time.sleep(self.tap_length)
            keyboard.release(key)
        else:
            type_key(key)  # fallback si la librairie keyboard manque
        self.stats["notes_played"] += 1

    # ── Mode Free Play ──────────────────────────────────────────────────

    def _free_play(self, midi_path):
        """Joue un fichier MIDI : conversion -> lecture en temps absolu."""
        notes = self._load_midi(midi_path)
        if not notes:
            return

        seq = self._convert(notes)
        total = len(seq)
        self.log(f"Lecture: {total} notes, vitesse x{self.speed_mult}")

        # Temps ABSOLU depuis le debut : le hold de chaque note (tap_length) n'est
        # pas ajoute au timing, donc le morceau ne prend pas de retard cumulatif.
        start = time.time()
        last_key, last_t = None, -1.0
        for i, (note_time, key) in enumerate(seq):
            if not self.running:
                break
            while self.paused and self.running:
                time.sleep(0.05)
            if not self.running:
                break

            scaled = note_time / self.speed_mult
            wait = (start + scaled) - time.time()
            if wait > 0:
                time.sleep(wait)

            # Dedup : meme touche quasi simultanee (accord avec doublon) -> on saute,
            # sinon on martele la touche avant que le jeu l'ait relachee.
            if key == last_key and (scaled - last_t) < self.tap_length:
                self.stats["notes_skipped"] += 1
            else:
                self._play_key(key)
                last_key, last_t = key, scaled

            if (i + 1) % 100 == 0:
                self.log(f"  {i+1}/{total} ({(i+1)*100//total}%)")

    # ── Boucle principale ───────────────────────────────────────────────

    def _run(self, midi_path=None):
        self.antibot.reset_session()

        if not midi_path:
            self.log("Aucun fichier MIDI specifie")
            return

        self.log(f"Preparation: {midi_path}")
        self.log("Ouvrez l'instrument dans Heartopia, F6 pour lancer")

        # Attente F6 INTERRUPTIBLE : un Stop ne laisse pas un thread bloque dans
        # keyboard.wait() (sinon bot fantome qui rejoue plus tard sur appui F6).
        self.wait_for_hotkey("f6")
        if not self.running:
            return

        self.log("Lecture...")
        self._free_play(midi_path)

        played = self.stats["notes_played"]
        skipped = self.stats["notes_skipped"]
        self.log(f"Termine. {played} jouees, {skipped} ignorees")
