"""
Generateur de la bibliotheque MIDI de WRAITH.

Encode des THEMES CONNUS du DOMAINE PUBLIC (classique, Noel, traditionnel) en
fichiers .mid jouables sur les instruments Heartopia. Le convertisseur du bot
(auto_music) transpose ensuite automatiquement pour rentrer dans la tessiture.

Relancer : python _generate_library.py   (regenere tous les .mid de ce dossier)
Pour ajouter un morceau : ajoute une entree dans SONGS (notes + durees en temps).
Les noms de note : C4 = do central (60). 1.0 = une noire ; rest = silence.
"""

import re
from pathlib import Path

import mido

HERE = Path(__file__).parent
PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def m(name):
    """'C4' -> 60, 'F#5' -> 78, 'Eb4' -> 63."""
    g = re.match(r"^([A-G])([#b]?)(-?\d)$", name)
    semis = PC[g.group(1)] + (1 if g.group(2) == "#" else -1 if g.group(2) == "b" else 0)
    return semis + (int(g.group(3)) + 1) * 12


def build(filename, seq, bpm=110, tpb=480):
    mid = mido.MidiFile(ticks_per_beat=tpb)
    tr = mido.MidiTrack()
    mid.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0))
    rest = 0
    for note, beats in seq:
        dur = int(beats * tpb)
        if note is None:
            rest += dur
            continue
        tr.append(mido.Message("note_on", note=m(note), velocity=80, time=rest))
        tr.append(mido.Message("note_off", note=m(note), velocity=0, time=dur))
        rest = 0
    mid.save(str(HERE / filename))


def s(*pairs):
    """Raccourci : s(('C4',1),('D4',1)) -> liste."""
    return list(pairs)


R = (None, 1)   # silence d'une noire (non utilise tel quel, voir (None, x))

# (nom de fichier, bpm, sequence de (note|None, duree_en_temps))
SONGS = {
    "Beethoven - Hymne a la joie.mid": (120, [
        ("E4",1),("E4",1),("F4",1),("G4",1), ("G4",1),("F4",1),("E4",1),("D4",1),
        ("C4",1),("C4",1),("D4",1),("E4",1), ("E4",1.5),("D4",.5),("D4",2),
        ("E4",1),("E4",1),("F4",1),("G4",1), ("G4",1),("F4",1),("E4",1),("D4",1),
        ("C4",1),("C4",1),("D4",1),("E4",1), ("D4",1.5),("C4",.5),("C4",2),
    ]),
    "Beethoven - Symphonie 5.mid": (108, [
        (None,.5),("G4",.5),("G4",.5),("G4",.5),("Eb4",2),
        (None,.5),("F4",.5),("F4",.5),("F4",.5),("D4",2),
    ]),
    "Beethoven - Lettre a Elise.mid": (120, [
        ("E5",.5),("D#5",.5),("E5",.5),("D#5",.5),("E5",.5),("B4",.5),("D5",.5),("C5",.5),
        ("A4",1),(None,.5),("C4",.5),("E4",.5),("A4",.5),("B4",1),(None,.5),
        ("E4",.5),("G#4",.5),("B4",.5),("C5",1),(None,.5),
        ("E4",.5),("E5",.5),("D#5",.5),("E5",.5),("D#5",.5),("E5",.5),("B4",.5),("D5",.5),("C5",.5),
        ("A4",1.5),
    ]),
    "Mozart - Petite musique de nuit.mid": (130, [
        ("G4",.5),("D4",.5),("G4",.5),(None,.25),("D4",.5),(None,.25),
        ("G4",.5),("B4",.5),("D5",.5),("G5",1),(None,.25),
        ("D5",.5),("A4",.5),("D5",.5),(None,.25),("A4",.5),(None,.25),
        ("D5",.5),("F#5",.5),("A5",.5),("D5",1),
    ]),
    "Mozart - Marche turque.mid": (132, [
        ("B4",.5),("A4",.5),("G#4",.5),("A4",.5),("C5",1),
        ("D5",.5),("C5",.5),("B4",.5),("C5",.5),("E5",1),
        ("F5",.5),("E5",.5),("D#5",.5),("E5",.5),("B5",.5),("A5",.5),("G#5",.5),("A5",.5),
        ("B5",.5),("A5",.5),("G#5",.5),("A5",.5),("C6",2),
    ]),
    "Pachelbel - Canon en re.mid": (100, [
        ("F#5",2),("E5",2),("D5",2),("C#5",2),
        ("B4",2),("A4",2),("B4",2),("C#5",2),
        ("D5",1),("C#5",1),("B4",1),("A4",1),("G4",1),("F#4",1),("G4",1),("E4",1),
    ]),
    "Bach - Menuet en sol.mid": (120, [
        ("D5",2),("G4",1),("A4",1),("B4",1),("C5",1),
        ("D5",2),("G4",1),("G4",2),
        ("E5",2),("C5",1),("D5",1),("E5",1),("F#5",1),
        ("G5",2),("G4",1),("G4",2),
    ]),
    "Vivaldi - Le Printemps.mid": (120, [
        ("E5",1),("E5",1),("E5",1),(None,.5),("E5",.5),("E5",1),("E5",1),
        ("E5",.5),("G#5",.5),("B5",.5),("A5",.5),("G#5",1),
        ("F#5",1),("F#5",1),("F#5",1),(None,.5),("F#5",.5),("F#5",1),("F#5",1),
        ("F#5",.5),("A5",.5),("D6",.5),("C#6",.5),("B5",1),
    ]),
    "Traditionnel - Greensleeves.mid": (90, [
        ("A4",1),("C5",2),("D5",1),("E5",1.5),("F5",.5),("E5",1),
        ("D5",2),("B4",1),("G4",1.5),("A4",.5),("B4",1),
        ("C5",2),("A4",1),("A4",1.5),("G#4",.5),("A4",1),
        ("B4",1.5),("G#4",.5),("E4",2),
    ]),
    "Traditionnel - Amazing Grace.mid": (90, [
        ("G4",1),("C5",2),("E5",1),("C5",2),("E5",1),
        ("D5",3),("C5",2),("A4",1),("G4",3),
        ("G4",1),("C5",2),("E5",1),("C5",2),("E5",1),("D5",4),
    ]),
    "Noel - Jingle Bells.mid": (130, [
        ("E5",1),("E5",1),("E5",2),("E5",1),("E5",1),("E5",2),
        ("E5",1),("G5",1),("C5",1.5),("D5",.5),("E5",3),
        ("F5",1),("F5",1),("F5",1.5),("F5",.5),("F5",1),("E5",1),("E5",1),("E5",.5),("E5",.5),
        ("E5",1),("D5",1),("D5",1),("E5",1),("D5",2),("G5",2),
    ]),
    "Noel - Douce nuit.mid": (90, [
        ("G4",1.5),("A4",.5),("G4",1),("E4",3),
        ("G4",1.5),("A4",.5),("G4",1),("E4",3),
        ("D5",2),("D5",1),("B4",3),("C5",2),("C5",1),("G4",3),
    ]),
    "Noel - Carol of the Bells.mid": (140, [
        ("B4",1),("A4",1),("B4",1),("G4",2),(None,1),
        ("B4",1),("A4",1),("B4",1),("G4",2),(None,1),
        ("B4",1),("A4",1),("B4",1),("G4",1),("E4",1),("G4",1),
    ]),
    "France - Au clair de la lune.mid": (110, [
        ("C4",1),("C4",1),("C4",1),("D4",1),("E4",2),("D4",2),
        ("C4",1),("E4",1),("D4",1),("D4",1),("C4",4),
    ]),
    "France - Frere Jacques.mid": (120, [
        ("C4",1),("D4",1),("E4",1),("C4",1), ("C4",1),("D4",1),("E4",1),("C4",1),
        ("E4",1),("F4",1),("G4",2), ("E4",1),("F4",1),("G4",2),
        ("G4",.5),("A4",.5),("G4",.5),("F4",.5),("E4",1),("C4",1),
        ("G4",.5),("A4",.5),("G4",.5),("F4",.5),("E4",1),("C4",1),
        ("C4",1),("G3",1),("C4",2), ("C4",1),("G3",1),("C4",2),
    ]),
    "France - La Marseillaise.mid": (120, [
        ("D4",.75),("D4",.25),("D4",1),("G4",1),("G4",1),
        ("A4",1),("A4",1),("D5",1.5),("B4",.5),("G4",1),
        ("D5",.75),("B4",.25),("G4",1),("D5",1),("B4",1.5),("G4",.5),
        ("F#4",1),("A4",1),("D4",2),
    ]),
    "Comptine - Twinkle (ABCDEF).mid": (110, [
        ("C4",1),("C4",1),("G4",1),("G4",1),("A4",1),("A4",1),("G4",2),
        ("F4",1),("F4",1),("E4",1),("E4",1),("D4",1),("D4",1),("C4",2),
        ("G4",1),("G4",1),("F4",1),("F4",1),("E4",1),("E4",1),("D4",2),
    ]),
}


def main():
    for fname, (bpm, seq) in SONGS.items():
        build(fname, seq, bpm=bpm)
    print(f"{len(SONGS)} morceaux generes dans {HERE}")


if __name__ == "__main__":
    main()
