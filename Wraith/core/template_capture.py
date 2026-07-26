"""
Outil de capture de templates integre a Wraith.
Permet de selectionner une zone de l'ecran et de la sauvegarder
directement dans le bon dossier templates/.
"""

import tkinter as tk
from pathlib import Path
from PIL import Image
import mss

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"

# Categories de templates disponibles
TEMPLATE_CATEGORIES = {
    # ── Peche ──────────────────────────────────────────────────────────
    "fishing/bite":            "Peche - Point d'exclamation '!' quand poisson mord",
    "fishing/caught":          "Peche - Popup poisson attrape",
    "fishing/panel":           "Peche - Panneau de peche actif (apparait au cast)",
    "fishing/struggling_vfx":  "Peche - VFX de bataille du poisson (cf. AutoFishLogic.cs)",
    "fishing/scope_vfx":       "Peche - VFX du viseur (au-dessus du poisson)",
    # ── Insectes ───────────────────────────────────────────────────────
    "insects/bug":             "Insectes - Insecte a l'ecran (generique)",
    "insects/caught":          "Insectes - Popup insecte attrape",
    # ── Ressources ─────────────────────────────────────────────────────
    "resources/tree":          "Ressources - Arbre a couper",
    "resources/rock":          "Ressources - Rocher a miner",
    "resources/ore":           "Ressources - Minerai",
    "resources/berry":         "Ressources - Baie/fruit a ramasser",
    "resources/mushroom":      "Ressources - Champignon",
    # ── Navigation ─────────────────────────────────────────────────────
    "navigation/bus_stop":     "Navigation - Arret de bus",
    "navigation/home":         "Navigation - Bouton maison (menu montre)",
    "navigation/bus_foret":    "Navigation - Destination 'Foret' dans menu bus",
    "navigation/bus_champ_fleurs":   "Navigation - Destination 'Champ Fleurs'",
    "navigation/bus_village_pecheurs": "Navigation - Destination 'Village Pecheurs'",
    "navigation/bus_montagne_thermale": "Navigation - Destination 'Montagne Thermale'",
    "navigation/bus_banlieue_nord":  "Navigation - Destination 'Banlieue Nord'",
    "navigation/bus_banlieue_village": "Navigation - Destination 'Banlieue Village'",
    "navigation/bus_banlieue_ouest": "Navigation - Destination 'Banlieue Ouest'",
    "navigation/bus_place_centrale": "Navigation - Destination 'Place Centrale'",
    # ── Inventaire ─────────────────────────────────────────────────────
    "inventory/full":          "Inventaire - Indicateur plein",
    "inventory/full_popup":    "Inventaire - Popup 'plein'",
    "inventory/parfum_sirene": "Boost peche - Parfum de Sirene (skip mini-jeu)",
    "inventory/attracteur_sirene":   "Boost peche - Attracteur de Sirene",
    "inventory/attracteur_abeilles": "Boost insecte - Attracteur Abeilles",
    "inventory/renforceur_omniscient": "Boost insecte - Renforcateur Omniscient",
    "inventory/engrais":       "Boost jardin - Engrais (qualite +1)",
    "inventory/boost_croissance": "Boost jardin - Boost Croissance",
    # ── Entrepot ───────────────────────────────────────────────────────
    "warehouse/store":         "Entrepot - Bouton 'Stocker'",
    "warehouse/open":          "Entrepot - Interface ouverte",
    # ── UI generique ───────────────────────────────────────────────────
    "ui/popup_close":          "UI - Bouton X fermer popup",
    # ── Jardin ─────────────────────────────────────────────────────────
    "garden/ready":            "Jardin - Parcelle prete a recolter",
    "garden/dry":              "Jardin - Parcelle a arroser",
    "garden/weed":             "Jardin - Mauvaises herbes",
    "garden/empty":            "Jardin - Parcelle vide",
    # ── Cuisine ────────────────────────────────────────────────────────
    "cooking/spatula":         "Cuisine - QTE spatule (deja fourni)",
    "cooking/start":           "Cuisine - Bouton demarrer (deja fourni)",
    "cooking/done":            "Cuisine - Plat termine (deja fourni)",
    "cooking/has_ingredients": "Cuisine - Indicateur ingredients dispo (deja fourni)",
    "cooking/no_ingredients":  "Cuisine - Plus d'ingredients (deja fourni)",
    # ── Oiseaux ────────────────────────────────────────────────────────
    "birds/generic":           "Oiseaux - Oiseau visible (generique)",
    "birds/scanner_locked":    "Oiseaux - Scanner verrouille sur cible",
    "birds/photo_taken":       "Oiseaux - Confirmation photo prise",
    # ── Mini-jeu Sculpture sur Neige ──────────────────────────────────
    "snow/put":                "Neige - Bouton 'mettre la neige' (Lucas v1 fourni)",
    "snow/start":              "Neige - Bouton 'demarrer le mini-jeu' (Lucas v1 fourni)",
    "snow/collect":            "Neige - Icone 'recuperer la sculpture' (Lucas v1 fourni)",
}


class TemplateCapturePanel(tk.Toplevel):
    """Panneau de capture de templates."""

    def __init__(self, parent, gui):
        super().__init__(parent)
        self.gui = gui
        self.title("Capture de Templates")
        self.configure(bg="#111111")
        self.geometry("550x600")
        self.attributes("-topmost", True)

        tk.Label(self, text="CAPTURE TEMPLATES", font=("Segoe UI", 12, "bold"),
                 fg="#c8a96e", bg="#111111").pack(pady=(15, 5))
        tk.Label(self, text="1. Choisis une categorie  2. Clique 'Capturer'  3. Selectionne la zone a l'ecran",
                 font=("Segoe UI", 8), fg="#555555", bg="#111111").pack(pady=(0, 10))

        # Scrollable list
        list_frame = tk.Frame(self, bg="#111111")
        list_frame.pack(fill="both", expand=True, padx=20, pady=10)

        scrollbar = tk.Scrollbar(list_frame, bg="#1a1a1a", troughcolor="#0d0d0d",
                                 activebackground="#333333", highlightthickness=0, bd=0)
        scrollbar.pack(side="right", fill="y")

        canvas = tk.Canvas(list_frame, bg="#111111", highlightthickness=0,
                          yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=canvas.yview)

        inner = tk.Frame(canvas, bg="#111111")
        canvas.create_window((0, 0), window=inner, anchor="nw", width=490)

        # Lister les categories
        for key, desc in TEMPLATE_CATEGORIES.items():
            row = tk.Frame(inner, bg="#111111")
            row.pack(fill="x", padx=5, pady=2)

            folder = TEMPLATES_DIR / key
            count = len(list(folder.glob("*.png"))) if folder.exists() else 0
            color = "#6ec86e" if count > 0 else "#666666"

            status = tk.Label(row, text=f"[{count}]", font=("Consolas", 8),
                             fg=color, bg="#111111", width=5)
            status.pack(side="left")

            info = tk.Label(row, text=desc, font=("Segoe UI", 8),
                           fg="#888888", bg="#111111", anchor="w", width=50)
            info.pack(side="left", fill="x", expand=True)

            btn = tk.Label(row, text="Capturer", font=("Segoe UI", 8),
                          fg="#c8a96e", bg="#111111", cursor="hand2")
            btn.pack(side="right", padx=5)
            btn.bind("<Button-1>", lambda e, k=key, s=status: self._capture(k, s))
            btn.bind("<Enter>", lambda e, b=btn: b.configure(fg="#e8c98e"))
            btn.bind("<Leave>", lambda e, b=btn: b.configure(fg="#c8a96e"))

        inner.update_idletasks()
        canvas.config(scrollregion=canvas.bbox("all"))

        # Mousewheel scroll. bind_all est global a toute l'app : on ne l'active
        # QUE quand la souris est sur ce panneau, et on le retire a la fermeture,
        # sinon il reference un canvas detruit (TclError ailleurs dans l'app) et
        # ecrase le scroll des autres fenetres.
        def _scroll(e):
            try:
                canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
            except tk.TclError:
                pass

        def _bind_wheel(_e=None):
            canvas.bind_all("<MouseWheel>", _scroll)

        def _unbind_wheel(_e=None):
            try:
                canvas.unbind_all("<MouseWheel>")
            except tk.TclError:
                pass

        self.bind("<Enter>", _bind_wheel)
        self.bind("<Leave>", _unbind_wheel)
        self.bind("<Destroy>", _unbind_wheel)

    def _capture(self, category, status_label):
        """Lance la selection de zone en plein ecran."""
        self.withdraw()  # cacher la fenetre Wraith
        self.after(300, lambda: self._start_selection(category, status_label))

    def _start_selection(self, category, status_label):
        """Overlay plein ecran pour selectionner une zone."""
        # Toplevel enfant de self : garde en vie par la hierarchie tk.
        RegionSelector(self, on_done=lambda region: self._save_template(
            category, region, status_label
        ))

    def _save_template(self, category, region, status_label):
        """Sauvegarde la region selectionnee comme template."""
        self.deiconify()  # rouvrir Wraith

        if not region:
            return

        x1, y1, x2, y2 = region
        if abs(x2 - x1) < 5 or abs(y2 - y1) < 5:
            self.gui._log("[TEMPLATE] Zone trop petite")
            return

        # Capturer la zone
        with mss.mss() as sct:
            monitor = {
                "left": min(x1, x2),
                "top": min(y1, y2),
                "width": abs(x2 - x1),
                "height": abs(y2 - y1),
            }
            img = sct.grab(monitor)
            pil_img = Image.frombytes("RGB", img.size, img.bgra, "raw", "BGRX")

        # Sauvegarder dans le bon dossier
        folder = TEMPLATES_DIR / category
        folder.mkdir(parents=True, exist_ok=True)

        # Trouver un nom disponible
        i = 1
        while True:
            path = folder / f"v{i}.png"
            if not path.exists():
                break
            i += 1

        try:
            pil_img.save(path)
        except OSError as e:
            self.gui._log(f"[TEMPLATE] Echec sauvegarde {category}: {type(e).__name__}: {e}")
            return
        self.gui._log(f"[TEMPLATE] {category}/v{i}.png ({img.size[0]}x{img.size[1]})")

        # Mettre a jour le compteur
        count = len(list(folder.glob("*.png")))
        status_label.configure(text=f"[{count}]", fg="#6ec86e")


class RegionSelector(tk.Toplevel):
    """Overlay plein ecran pour selectionner une zone rectangulaire."""

    def __init__(self, parent, on_done):
        super().__init__(parent)
        self.on_done = on_done

        # Plein ecran transparent
        self.attributes("-fullscreen", True)
        self.attributes("-alpha", 0.3)
        self.attributes("-topmost", True)
        self.configure(bg="black", cursor="cross")

        self.canvas = tk.Canvas(self, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self.start_x = None
        self.start_y = None
        self.rect = None

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Escape>", lambda e: self._cancel())
        # Fermeture par le gestionnaire de fenetres (Alt+F4) sans selection :
        # sinon on_done n'est jamais appele et le panneau Wraith reste cache.
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self._done = False

        # Instruction
        self.canvas.create_text(
            self.winfo_screenwidth() // 2, 50,
            text="Selectionne la zone a capturer (Escape pour annuler)",
            fill="#c8a96e", font=("Segoe UI", 14, "bold"),
        )

    def _on_press(self, e):
        self.start_x = self.winfo_pointerx()
        self.start_y = self.winfo_pointery()
        self.rect = self.canvas.create_rectangle(
            e.x, e.y, e.x, e.y, outline="#c8a96e", width=2
        )

    def _on_drag(self, e):
        if self.rect:
            self.canvas.coords(
                self.rect,
                self.start_x - self.winfo_rootx(),
                self.start_y - self.winfo_rooty(),
                e.x, e.y,
            )

    def _on_release(self, e):
        if self._done:
            return
        self._done = True
        end_x = self.winfo_pointerx()
        end_y = self.winfo_pointery()
        region = (self.start_x, self.start_y, end_x, end_y)
        self.destroy()
        self.on_done(region)

    def _cancel(self):
        if self._done:
            return
        self._done = True
        self.destroy()
        self.on_done(None)
