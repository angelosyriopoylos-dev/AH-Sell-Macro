import os
import threading
import time
import urllib.request
import webbrowser
from io import BytesIO
import tkinter as tk
from tkinter import ttk, messagebox

try:
    import pyperclip
    from pynput import keyboard
except ImportError as e:
    raise SystemExit(
        "Λείπει βιβλιοθήκη. Άνοιξε τερματικό και τρέξε:\n"
        "pip install pynput pyperclip pillow\n\n"
        f"Λεπτομέρειες: {e}"
    )

try:
    from PIL import Image, ImageTk, ImageEnhance, ImageFilter
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

WALLPAPER_URL = "https://wallpapercave.com/wp/wp7269751.jpg"
WALLPAPER_CACHE = "mc_wallpaper.jpg"
PARTNER_NAME = "McPvP Tiers"
PARTNER_URL = "https://discord.gg/nCRpnbZCh"


class RoundedButton(tk.Canvas):
    """Στρογγυλεμένο κουμπί με hover, press και disabled state."""
    def __init__(self, parent, text, command, bg, hover_bg, fg="#ffffff",
                 height=46, radius=14, font=("Segoe UI", 11, "bold"), state="normal", **kwargs):
        super().__init__(parent, height=height, highlightthickness=0, bd=0,
                         bg=parent["bg"], cursor="hand2", **kwargs)
        self.text = text
        self.command = command
        self.bg_normal = bg
        self.bg_hover = hover_bg
        self.bg_disabled = "#243044"
        self.fg_normal = fg
        self.fg_disabled = "#64748b"
        self.radius = radius
        self.font = font
        self.state = state
        self.hovered = False
        self.pressed = False

        self.bind("<Configure>", self._redraw)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)

    def set_state(self, state):
        self.state = state
        if state != "normal":
            self.hovered = False
            self.pressed = False
        self.config(cursor="hand2" if state == "normal" else "arrow")
        self._redraw()

    def _on_enter(self, _):
        if self.state == "normal":
            self.hovered = True
            self._redraw()

    def _on_leave(self, _):
        self.hovered = False
        self.pressed = False
        self._redraw()

    def _on_press(self, _):
        if self.state == "normal":
            self.pressed = True
            self._redraw()

    def _on_release(self, _):
        was_pressed = self.pressed
        self.pressed = False
        self._redraw()
        if was_pressed and self.state == "normal" and callable(self.command):
            self.command()

    def _redraw(self, _=None):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 2 or h <= 2:
            return

        if self.state != "normal":
            fill, fg = self.bg_disabled, self.fg_disabled
        elif self.pressed:
            fill, fg = self.bg_normal, self.fg_normal
        elif self.hovered:
            fill, fg = self.bg_hover, self.fg_normal
        else:
            fill, fg = self.bg_normal, self.fg_normal

        r = min(self.radius, h // 2, w // 2)
        d = r * 2
        self.create_arc(0, 0, d, d, start=90, extent=90, fill=fill, outline="")
        self.create_arc(w - d, 0, w, d, start=0, extent=90, fill=fill, outline="")
        self.create_arc(0, h - d, d, h, start=180, extent=90, fill=fill, outline="")
        self.create_arc(w - d, h - d, w, h, start=270, extent=90, fill=fill, outline="")
        self.create_rectangle(r, 0, w - r, h, fill=fill, outline="")
        self.create_rectangle(0, r, w, h - r, fill=fill, outline="")

        offset_y = 1 if self.pressed else 0
        self.create_text(w / 2, h / 2 + offset_y, text=self.text, fill=fg, font=self.font)


class FrostedRoundedCard(tk.Canvas):
    """Κάρτα με frosted wallpaper crop και στρογγυλεμένες γωνίες."""
    def __init__(self, parent, wallpaper_provider=None, card_bg="#0d1629",
                 border="#4f6ea3", radius=16, padx=16, pady=12, **kwargs):
        super().__init__(parent, highlightthickness=0, bd=0, bg="#0b1120", **kwargs)
        self.wallpaper_provider = wallpaper_provider
        self.card_bg = card_bg
        self.border = border
        self.radius = radius
        self._tk_crop = None
        self.inner = tk.Frame(self, bg=card_bg, padx=padx, pady=pady)
        self._win_id = self.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._sync_size)
        self.bind("<Configure>", self._redraw)

    def _sync_size(self, _=None):
        req_w = max(140, self.inner.winfo_reqwidth())
        req_h = max(44, self.inner.winfo_reqheight())
        self.config(width=req_w, height=req_h)
        self.itemconfig(self._win_id, width=req_w, height=req_h)
        self._redraw()

    def refresh_wallpaper(self):
        self._redraw()

    def _redraw(self, _=None):
        self.delete("bg_card")
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 4 or h <= 4:
            return
        r = min(self.radius, h // 2, w // 2)
        bd = r * 2

        border_ids = [
            self.create_arc(0, 0, bd, bd, start=90, extent=90, fill=self.border, outline=""),
            self.create_arc(w - bd, 0, w, bd, start=0, extent=90, fill=self.border, outline=""),
            self.create_arc(0, h - bd, bd, h, start=180, extent=90, fill=self.border, outline=""),
            self.create_arc(w - bd, h - bd, w, h, start=270, extent=90, fill=self.border, outline=""),
            self.create_rectangle(r, 0, w - r, h, fill=self.border, outline=""),
            self.create_rectangle(0, r, w, h - r, fill=self.border, outline=""),
        ]
        for i in border_ids:
            self.itemconfig(i, tags="bg_card")

        used_crop = False
        if HAS_PIL and callable(self.wallpaper_provider):
            try:
                rx = self.winfo_rootx()
                ry = self.winfo_rooty()
                crop = self.wallpaper_provider(rx, ry, max(10, w - 2), max(10, h - 2))
                if crop is not None:
                    self._tk_crop = ImageTk.PhotoImage(crop)
                    self.create_image(1, 1, image=self._tk_crop, anchor="nw", tags="bg_card")
                    used_crop = True
            except Exception:
                used_crop = False

        if not used_crop:
            ir = max(4, r - 1)
            ibd = ir * 2
            inner_ids = [
                self.create_arc(1, 1, 1 + ibd, 1 + ibd, start=90, extent=90, fill=self.card_bg, outline=""),
                self.create_arc(w - 1 - ibd, 1, w - 1, 1 + ibd, start=0, extent=90, fill=self.card_bg, outline=""),
                self.create_arc(1, h - 1 - ibd, 1 + ibd, h - 1, start=180, extent=90, fill=self.card_bg, outline=""),
                self.create_arc(w - 1 - ibd, h - 1 - ibd, w - 1, h - 1, start=270, extent=90, fill=self.card_bg, outline=""),
                self.create_rectangle(1 + ir, 1, w - 1 - ir, h - 1, fill=self.card_bg, outline=""),
                self.create_rectangle(1, 1 + ir, w - 1, h - 1 - ir, fill=self.card_bg, outline=""),
            ]
            for i in inner_ids:
                self.itemconfig(i, tags="bg_card")

        self.tag_lower("bg_card")


class WallpaperBackgroundCanvas(tk.Canvas):
    """Φορτώνει το wallpaper από το site (με fallback στο cache) και παρέχει frosted slices."""
    def __init__(self, parent, url=WALLPAPER_URL, cache_path=WALLPAPER_CACHE, on_ready=None, on_status=None, **kwargs):
        super().__init__(parent, highlightthickness=0, bd=0, **kwargs)
        self.url = url
        self.cache_path = cache_path
        self.on_ready = on_ready
        self.on_status = on_status
        self.pil_image = None
        self.frosted_image = None
        self.tk_image = None
        self._last_size = (0, 0)
        self._scaled_bg = None
        self._scaled_frosted = None
        self._scaled_wh = (0, 0)
        self.bind("<Configure>", self._on_configure)

        if HAS_PIL:
            threading.Thread(target=self._load_wallpaper_from_site, daemon=True).start()

    def reload_from_site(self):
        if HAS_PIL:
            threading.Thread(target=self._load_wallpaper_from_site, args=(True,), daemon=True).start()

    def _load_wallpaper_from_site(self, force_download=False):
        data = None
        source = "site"
        try:
            req = urllib.request.Request(
                self.url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Referer": "https://wallpapercave.com/",
                },
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = resp.read()
            if data and len(data) > 2048:
                with open(self.cache_path, "wb") as f:
                    f.write(data)
        except Exception:
            if not force_download and os.path.exists(self.cache_path):
                source = "cache"
                try:
                    with open(self.cache_path, "rb") as f:
                        data = f.read()
                except Exception:
                    data = None

        if not data:
            self.pil_image = None
            self.frosted_image = None
            if callable(self.on_status):
                self.after(0, lambda: self.on_status("Wallpaper: fallback"))
            return

        try:
            img = Image.open(BytesIO(data)).convert("RGB")
            self.pil_image = ImageEnhance.Brightness(img).enhance(0.72)
            blurred = img.filter(ImageFilter.GaussianBlur(radius=8))
            self.frosted_image = ImageEnhance.Brightness(blurred).enhance(0.50)
            self.after(0, self._force_redraw)
            if callable(self.on_status):
                label = "Wallpaper: wallpapercave (παντού)" if source == "site" else "Wallpaper: cache (παντού)"
                self.after(0, lambda l=label: self.on_status(l))
        except Exception:
            self.pil_image = None
            self.frosted_image = None

    def get_frosted_slice(self, root_x, root_y, w, h):
        if not HAS_PIL or self.frosted_image is None:
            return None
        win_w = self.winfo_width()
        win_h = self.winfo_height()
        if win_w < 10 or win_h < 10:
            return None
        if self._scaled_frosted is None or self._scaled_wh != (win_w, win_h):
            self._prepare_scaled(win_w, win_h)
        if self._scaled_frosted is None:
            return None
        lx = root_x - self.winfo_rootx()
        ly = root_y - self.winfo_rooty()
        x1 = max(0, min(win_w - 1, lx))
        y1 = max(0, min(win_h - 1, ly))
        x2 = max(x1 + 1, min(win_w, lx + w))
        y2 = max(y1 + 1, min(win_h, ly + h))
        return self._scaled_frosted.crop((x1, y1, x2, y2))

    def get_photo_slice(self, root_x, root_y, w, h):
        crop = self.get_frosted_slice(root_x, root_y, w, h)
        if crop is None:
            return None
        return ImageTk.PhotoImage(crop)

    def _prepare_scaled(self, w, h):
        if self.pil_image is None:
            return
        img_w, img_h = self.pil_image.size
        scale = max(w / img_w, h / img_h)
        nw, nh = int(img_w * scale), int(img_h * scale)
        left = (nw - w) // 2
        top = (nh - h) // 2

        bg_res = self.pil_image.resize((nw, nh), Image.Resampling.LANCZOS)
        self._scaled_bg = bg_res.crop((left, top, left + w, top + h))

        if self.frosted_image is not None:
            fr_res = self.frosted_image.resize((nw, nh), Image.Resampling.BILINEAR)
            self._scaled_frosted = fr_res.crop((left, top, left + w, top + h))
        self._scaled_wh = (w, h)

    def _force_redraw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w > 10 and h > 10:
            self._prepare_scaled(w, h)
            self._draw(w, h)
            if callable(self.on_ready):
                self.on_ready()

    def _on_configure(self, event):
        w, h = event.width, event.height
        if w < 10 or h < 10:
            return
        if (w, h) != self._last_size:
            self._last_size = (w, h)
            self._prepare_scaled(w, h)
            self._draw(w, h)
            if callable(self.on_ready):
                self.on_ready()

    def _draw(self, w, h):
        self.delete("bg_img")
        if self._scaled_bg is not None and HAS_PIL:
            self.tk_image = ImageTk.PhotoImage(self._scaled_bg)
            self.create_image(0, 0, image=self.tk_image, anchor="nw", tags="bg_img")
        else:
            bands = [(0.0, 0.25, "#07101f"), (0.25, 0.55, "#0d2238"), (0.55, 0.80, "#143546"), (0.80, 1.0, "#244732")]
            for y0, y1, col in bands:
                self.create_rectangle(0, h * y0, w, h * y1 + 2, fill=col, outline="", tags="bg_img")
        self.tag_lower("bg_img")


class WallpaperPanel(tk.Canvas):
    """Panel με wallpaper crop πίσω από header, partner bar και bottom dock."""
    def __init__(self, parent, wallpaper_provider, border="#4f6ea3", padx=16, pady=10, **kwargs):
        super().__init__(parent, highlightthickness=0, bd=0, bg="#0b1120", **kwargs)
        self.wallpaper_provider = wallpaper_provider
        self.border = border
        self._photo = None
        self.inner = tk.Frame(self, bg="#0b1120", padx=padx, pady=pady)
        self._win_id = self.create_window(1, 1, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._sync)
        self.bind("<Configure>", self._redraw)

    def _sync(self, _=None):
        w = max(120, self.inner.winfo_reqwidth())
        h = max(32, self.inner.winfo_reqheight())
        self.config(width=w + 2, height=h + 2)
        self.itemconfig(self._win_id, width=w, height=h)
        self._redraw()

    def refresh_wallpaper(self):
        self._redraw()

    def _redraw(self, _=None):
        self.delete("wp_panel")
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 4 or h <= 4:
            return
        self.create_rectangle(0, 0, w, h, outline=self.border, width=1, tags="wp_panel")
        if callable(self.wallpaper_provider):
            try:
                photo = self.wallpaper_provider(self.winfo_rootx() + 1, self.winfo_rooty() + 1, w - 2, h - 2)
                if photo is not None:
                    self._photo = photo
                    self.create_image(1, 1, image=self._photo, anchor="nw", tags="wp_panel")
            except Exception:
                pass
        self.tag_lower("wp_panel")


class MinecraftStudioApp:
    BG = "#0b1120"
    CARD = "#0d1629"
    BORDER = "#4f6ea3"
    INPUT_BG = "#070e1a"
    TEXT = "#f8fafc"
    MUTED = "#e2e8f0"
    PRIMARY = "#6366f1"
    DISCORD = "#5865f2"
    DISCORD_HOVER = "#4752c4"
    SUCCESS = "#10b981"
    SUCCESS_HOVER = "#059669"
    DANGER = "#f43f5e"
    DANGER_HOVER = "#e11d48"
    AMBER = "#f59e0b"
    BTN_SEC = "#1e2d47"
    BTN_SEC_HOVER = "#2d4366"

    TIME_UNITS = {
        "δευτερόλεπτο": 1.0,
        "λεπτό": 60.0,
        "ώρα": 3600.0,
    }

    def __init__(self, root):
        self.root = root
        self.root.title(f"AH Sell Macro • {PARTNER_NAME} Partner v13")
        self.root.geometry("820x920")
        self.root.minsize(720, 780)
        self.root.configure(bg=self.BG)

        self.controller = keyboard.Controller()
        self.running = False
        self.stop_event = threading.Event()
        self.worker_thread = None
        self.cards = []
        self.panels = []

        self.sell_cmd_var = tk.StringVar(value="/ah sell")
        self.price_k_var = tk.IntVar(value=30)
        self.suffix_var = tk.StringVar(value="k")
        self.step_var = tk.IntVar(value=1)
        self.sell_interval_var = tk.DoubleVar(value=1.0)
        self.sells_per_cycle_var = tk.IntVar(value=1)
        self.rate_unit_var = tk.StringVar(value="δευτερόλεπτο")
        self.chat_key_var = tk.StringVar(value="t")
        self.open_chat_delay_var = tk.DoubleVar(value=0.12)
        self.post_paste_delay_var = tk.DoubleVar(value=0.05)

        self.enable_check_var = tk.BooleanVar(value=True)
        self.check_cmd_var = tk.StringVar(value="/ah totem")
        self.check_interval_var = tk.IntVar(value=180)
        self.menu_pause_var = tk.DoubleVar(value=4.0)
        self.close_key_var = tk.StringVar(value="e")

        self.status_var = tk.StringVar(value="ΣΤΑΜΑΤΗΜΕΝΟ")
        self.status_sub_var = tk.StringVar(value="Πάτα F6 για εκκίνηση")
        self.price_display_var = tk.StringVar(value="30k")
        self.speed_info_var = tk.StringVar(value="1.00/δευτερόλεπτο")
        self.wallpaper_status_var = tk.StringVar(value="Wallpaper: φόρτωση από site...")
        self.sent_count = 0
        self.sent_var = tk.StringVar(value="0")

        self.setup_styles()
        self.build_ui()
        self.refresh_speed_info()

        self.listener = keyboard.Listener(on_press=self.on_key_press)
        self.listener.daemon = True
        self.listener.start()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "MC.TCombobox",
            fieldbackground=self.INPUT_BG,
            background=self.BTN_SEC,
            foreground=self.TEXT,
            arrowcolor=self.TEXT,
            borderwidth=0,
            padding=4,
        )
        style.map(
            "MC.TCombobox",
            fieldbackground=[("readonly", self.INPUT_BG)],
            foreground=[("readonly", self.TEXT)],
            selectbackground=[("readonly", self.INPUT_BG)],
            selectforeground=[("readonly", self.TEXT)],
        )
        style.configure("MC.TNotebook", background=self.BG, borderwidth=0)
        style.configure(
            "MC.TNotebook.Tab",
            background="#131f36",
            foreground=self.MUTED,
            padding=[18, 9],
            font=("Segoe UI", 11, "bold"),
            borderwidth=0,
        )
        style.map(
            "MC.TNotebook.Tab",
            background=[("selected", self.PRIMARY)],
            foreground=[("selected", "#ffffff")],
        )

    def _register_card(self, card):
        self.cards.append(card)
        return card

    def _register_panel(self, panel):
        self.panels.append(panel)
        return panel

    def _refresh_all_cards(self):
        for p in self.panels:
            try:
                p.refresh_wallpaper()
            except Exception:
                pass
        for c in self.cards:
            try:
                c.refresh_wallpaper()
            except Exception:
                pass

    def open_partner_discord(self):
        webbrowser.open(PARTNER_URL)

    def copy_partner_invite(self):
        pyperclip.copy(PARTNER_URL)
        messagebox.showinfo(PARTNER_NAME, f"Αντιγράφηκε το invite link:\n{PARTNER_URL}")

    def build_ui(self):
        self.bg_canvas = WallpaperBackgroundCanvas(
            self.root,
            bg=self.BG,
            on_ready=self._refresh_all_cards,
            on_status=lambda s: self.wallpaper_status_var.set(s),
        )
        self.bg_canvas.place(relx=0, rely=0, relwidth=1, relheight=1)

        # Header
        header_panel = self._register_panel(
            WallpaperPanel(self.root, self.bg_canvas.get_photo_slice, border=self.BORDER, padx=18, pady=10)
        )
        header_panel.pack(fill="x", padx=14, pady=(10, 5))
        header = header_panel.inner

        title_col = tk.Frame(header, bg="#0b1120")
        title_col.pack(side="left")
        tk.Label(title_col, text="AH Sell Macro", font=("Segoe UI", 18, "bold"), fg=self.TEXT, bg="#0b1120").pack(anchor="w")
        tk.Label(title_col, textvariable=self.wallpaper_status_var, font=("Segoe UI", 10), fg="#a5b4fc", bg="#0b1120").pack(anchor="w")

        pill = tk.Frame(header, bg="#1e1b4b", padx=16, pady=4, highlightthickness=1, highlightbackground=self.PRIMARY)
        pill.pack(side="right")
        tk.Label(pill, text="ΤΙΜΗ", font=("Segoe UI", 9, "bold"), fg="#a5b4fc", bg="#1e1b4b").pack()
        tk.Label(pill, textvariable=self.price_display_var, font=("Segoe UI", 16, "bold"), fg="#ffffff", bg="#1e1b4b").pack()

        # Partner Bar
        partner_panel = self._register_panel(
            WallpaperPanel(self.root, self.bg_canvas.get_photo_slice, border=self.DISCORD, padx=16, pady=7)
        )
        partner_panel.pack(fill="x", padx=14, pady=(0, 7))
        partner_bar = partner_panel.inner

        tk.Label(partner_bar, text=f"🤝 Partner: {PARTNER_NAME}", font=("Segoe UI", 11, "bold"), fg="#ffffff", bg="#161d38").pack(side="left")

        p_btns = tk.Frame(partner_bar, bg="#161d38")
        p_btns.pack(side="right")
        tk.Button(
            p_btns, text="Reload WP", command=self.bg_canvas.reload_from_site,
            bg=self.BTN_SEC, fg=self.TEXT, activebackground=self.BTN_SEC_HOVER, activeforeground=self.TEXT,
            relief="flat", bd=0, padx=11, pady=4, font=("Segoe UI", 10, "bold"), cursor="hand2"
        ).pack(side="left", padx=(0, 7))
        tk.Button(
            p_btns, text="Join Discord", command=self.open_partner_discord,
            bg=self.DISCORD, fg="#ffffff", activebackground=self.DISCORD_HOVER, activeforeground="#ffffff",
            relief="flat", bd=0, padx=12, pady=4, font=("Segoe UI", 10, "bold"), cursor="hand2"
        ).pack(side="left", padx=(0, 7))
        tk.Button(
            p_btns, text="Copy Link", command=self.copy_partner_invite,
            bg=self.BTN_SEC, fg=self.TEXT, activebackground=self.BTN_SEC_HOVER, activeforeground=self.TEXT,
            relief="flat", bd=0, padx=11, pady=4, font=("Segoe UI", 10, "bold"), cursor="hand2"
        ).pack(side="left")

        # Tabs
        tabs_wrap = tk.Frame(self.root, bg=self.BG, padx=14)
        tabs_wrap.pack(fill="both", expand=True)

        self.notebook = ttk.Notebook(tabs_wrap, style="MC.TNotebook")
        self.notebook.pack(fill="both", expand=True)

        macro_tab = tk.Frame(self.notebook, bg=self.BG)
        tutorial_tab = tk.Frame(self.notebook, bg=self.BG)
        self.notebook.add(macro_tab, text="  Macro & Settings  ")
        self.notebook.add(tutorial_tab, text="  Tutorial  ")
        self.notebook.bind("<<NotebookTabChanged>>", lambda _: self.root.after(60, self._refresh_all_cards))

        self._build_macro_tab(macro_tab)
        self._build_tutorial_tab(tutorial_tab)

        # Fixed Bottom Dock
        dock_panel = self._register_panel(
            WallpaperPanel(self.root, self.bg_canvas.get_photo_slice, border=self.BORDER, padx=16, pady=10)
        )
        dock_panel.pack(fill="x", side="bottom", padx=14, pady=(0, 10))
        dock = dock_panel.inner

        live_row = tk.Frame(dock, bg="#0d1526")
        live_row.pack(fill="x", pady=(0, 7))

        self.minus_btn = RoundedButton(
            live_row, "− Βήμα  (F7)", lambda: self.change_price(-self._get_step()),
            bg=self.BTN_SEC, hover_bg=self.BTN_SEC_HOVER, height=42, radius=13, font=("Segoe UI", 11, "bold")
        )
        self.minus_btn.pack(side="left", expand=True, fill="x", padx=(0, 7))

        self.plus_btn = RoundedButton(
            live_row, "+ Βήμα  (F8)", lambda: self.change_price(self._get_step()),
            bg=self.BTN_SEC, hover_bg=self.BTN_SEC_HOVER, height=42, radius=13, font=("Segoe UI", 11, "bold")
        )
        self.plus_btn.pack(side="right", expand=True, fill="x", padx=(7, 0))

        action_row = tk.Frame(dock, bg="#0d1526")
        action_row.pack(fill="x")

        self.start_btn = RoundedButton(
            action_row, "▶   RUN  (F6)", self.start_macro,
            bg=self.SUCCESS, hover_bg=self.SUCCESS_HOVER, height=48, radius=15, font=("Segoe UI", 12, "bold")
        )
        self.start_btn.pack(side="left", expand=True, fill="x", padx=(0, 7))

        self.stop_btn = RoundedButton(
            action_row, "■   STOP  (ESC)", self.stop_macro,
            bg=self.DANGER, hover_bg=self.DANGER_HOVER, height=48, radius=15, font=("Segoe UI", 12, "bold"), state="disabled"
        )
        self.stop_btn.pack(side="right", expand=True, fill="x", padx=(7, 0))

    def _make_frosted_card(self, parent, padx=16, pady=12):
        card = FrostedRoundedCard(
            parent,
            wallpaper_provider=self.bg_canvas.get_frosted_slice,
            card_bg=self.CARD,
            border=self.BORDER,
            radius=16,
            padx=padx,
            pady=pady,
        )
        return self._register_card(card)

    def _build_macro_tab(self, parent):
        grid = tk.Frame(parent, bg=self.BG)
        grid.pack(fill="both", expand=True, pady=(8, 6))
        grid.columnconfigure(0, weight=1, uniform="cols")
        grid.columnconfigure(1, weight=1, uniform="cols")

        left_col = tk.Frame(grid, bg=self.BG)
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 7))

        right_col = tk.Frame(grid, bg=self.BG)
        right_col.grid(row=0, column=1, sticky="nsew", padx=(7, 0))

        # Status & Counter Card
        status_card = self._make_frosted_card(left_col, padx=16, pady=10)
        status_card.pack(fill="x", pady=(0, 8))
        s_inner = status_card.inner

        left_s = tk.Frame(s_inner, bg=self.CARD)
        left_s.pack(side="left")
        self.status_dot = tk.Canvas(left_s, width=14, height=14, bg=self.CARD, highlightthickness=0)
        self.dot_id = self.status_dot.create_oval(2, 2, 12, 12, fill=self.DANGER, outline="")
        self.status_dot.pack(side="left", padx=(0, 9))

        t_s = tk.Frame(left_s, bg=self.CARD)
        t_s.pack(side="left")
        self.status_label = tk.Label(t_s, textvariable=self.status_var, font=("Segoe UI", 12, "bold"), fg=self.DANGER, bg=self.CARD)
        self.status_label.pack(anchor="w")
        tk.Label(t_s, textvariable=self.status_sub_var, font=("Segoe UI", 10), fg=self.MUTED, bg=self.CARD).pack(anchor="w")

        cnt = tk.Frame(s_inner, bg=self.INPUT_BG, padx=14, pady=4, highlightthickness=1, highlightbackground=self.BORDER)
        cnt.pack(side="right")
        tk.Label(cnt, text="SENT", font=("Segoe UI", 9, "bold"), fg=self.MUTED, bg=self.INPUT_BG).pack()
        tk.Label(cnt, textvariable=self.sent_var, font=("Segoe UI", 14, "bold"), fg=self.SUCCESS, bg=self.INPUT_BG).pack()

        # SELL SETTINGS
        sell_card = self._make_frosted_card(left_col, padx=16, pady=12)
        sell_card.pack(fill="both", expand=True)
        sc = sell_card.inner
        tk.Label(sc, text="◆  SELL SETTINGS", font=("Segoe UI", 12, "bold"), fg="#93c5fd", bg=self.CARD).pack(anchor="w", pady=(0, 6))

        self._entry_row(sc, "Εντολή Sell", self.sell_cmd_var, width=13)

        p_row = tk.Frame(sc, bg=self.CARD)
        p_row.pack(fill="x", pady=5)
        tk.Label(p_row, text="Αρχική Τιμή", font=("Segoe UI", 11, "bold"), fg=self.TEXT, bg=self.CARD).pack(side="left")
        p_right = tk.Frame(p_row, bg=self.CARD)
        p_right.pack(side="right")

        cb = ttk.Combobox(p_right, textvariable=self.suffix_var, values=["", "k", "m", "b"], width=4, state="readonly", style="MC.TCombobox", font=("Segoe UI", 11))
        cb.pack(side="right", padx=(5, 0), ipady=2)
        cb.bind("<<ComboboxSelected>>", lambda _: self.refresh_price_badge())

        pe = tk.Entry(p_right, textvariable=self.price_k_var, width=7, bg=self.INPUT_BG, fg=self.TEXT, insertbackground=self.TEXT,
                      relief="flat", highlightthickness=1, highlightbackground=self.BORDER, highlightcolor=self.PRIMARY, font=("Segoe UI", 11))
        pe.pack(side="right", ipady=4, ipadx=6)
        pe.bind("<KeyRelease>", lambda _: self.refresh_price_badge())

        self._entry_row(sc, "Βήμα F7/F8", self.step_var, width=8)
        e_count = self._entry_row(sc, "Sells/κύκλο", self.sells_per_cycle_var, width=8)
        e_interval = self._entry_row(sc, "Κύκλος (sec)", self.sell_interval_var, width=8)
        e_count.bind("<KeyRelease>", lambda _: self.refresh_speed_info())
        e_interval.bind("<KeyRelease>", lambda _: self.refresh_speed_info())

        u_row = tk.Frame(sc, bg=self.CARD)
        u_row.pack(fill="x", pady=5)
        tk.Label(u_row, text="Ανά", font=("Segoe UI", 11, "bold"), fg=self.TEXT, bg=self.CARD).pack(side="left")
        u_cb = ttk.Combobox(
            u_row, textvariable=self.rate_unit_var,
            values=["δευτερόλεπτο", "λεπτό", "ώρα"],
            width=13, state="readonly", style="MC.TCombobox", font=("Segoe UI", 11)
        )
        u_cb.pack(side="right", ipady=2)
        u_cb.bind("<<ComboboxSelected>>", lambda _: self.refresh_speed_info())

        speed_box = tk.Frame(sc, bg=self.INPUT_BG, padx=12, pady=7, highlightthickness=1, highlightbackground=self.BORDER)
        speed_box.pack(fill="x", pady=(8, 0))
        tk.Label(speed_box, text="Ταχύτητα:", font=("Segoe UI", 10, "bold"), fg=self.MUTED, bg=self.INPUT_BG).pack(side="left")
        tk.Label(speed_box, textvariable=self.speed_info_var, font=("Segoe UI", 11, "bold"), fg="#6ee7b7", bg=self.INPUT_BG).pack(side="right")

        # CHAT & PASTE
        chat_card = self._make_frosted_card(right_col, padx=16, pady=12)
        chat_card.pack(fill="x", pady=(0, 8))
        ch = chat_card.inner
        tk.Label(ch, text="◆  CHAT & PASTE", font=("Segoe UI", 12, "bold"), fg="#93c5fd", bg=self.CARD).pack(anchor="w", pady=(0, 6))

        self._entry_row(ch, "Chat Key", self.chat_key_var, width=8)
        e_open = self._entry_row(ch, "Open Delay", self.open_chat_delay_var, width=8)
        e_paste = self._entry_row(ch, "Paste Delay", self.post_paste_delay_var, width=8)
        e_open.bind("<KeyRelease>", lambda _: self.refresh_speed_info())
        e_paste.bind("<KeyRelease>", lambda _: self.refresh_speed_info())

        # /AH CHECK
        chk_card = self._make_frosted_card(right_col, padx=16, pady=12)
        chk_card.pack(fill="both", expand=True)
        cc = chk_card.inner
        tk.Label(cc, text="◈  ΕΛΕΓΧΟΣ /AH", font=("Segoe UI", 12, "bold"), fg="#93c5fd", bg=self.CARD).pack(anchor="w", pady=(0, 6))

        tk.Checkbutton(
            cc, text="Ενεργό /ah check", variable=self.enable_check_var,
            bg=self.CARD, fg=self.TEXT, selectcolor=self.INPUT_BG, activebackground=self.CARD,
            activeforeground=self.TEXT, font=("Segoe UI", 11, "bold"), bd=0, highlightthickness=0, cursor="hand2"
        ).pack(anchor="w", pady=(0, 6))

        self._entry_row(cc, "Εντολή", self.check_cmd_var, width=13)
        self._entry_row(cc, "Κάθε (sec)", self.check_interval_var, width=8)
        self._entry_row(cc, "Παύση (sec)", self.menu_pause_var, width=8)
        self._entry_row(cc, "Close GUI", self.close_key_var, width=8)

    def _build_tutorial_tab(self, parent):
        body = tk.Frame(parent, bg=self.BG)
        body.pack(fill="both", expand=True, pady=(8, 6))

        p_card = self._make_frosted_card(body, padx=18, pady=14)
        p_card.pack(fill="x", pady=(0, 8))
        pc = p_card.inner
        tk.Label(pc, text=f"🤝 Official Partner: {PARTNER_NAME}", font=("Segoe UI", 14, "bold"), fg="#a5b4fc", bg=self.CARD).pack(anchor="w")
        tk.Label(pc, text=PARTNER_URL, font=("Segoe UI", 11), fg="#cbd5e1", bg=self.CARD).pack(anchor="w", pady=(3, 8))
        p_row = tk.Frame(pc, bg=self.CARD)
        p_row.pack(anchor="w")
        tk.Button(
            p_row, text="Άνοιγμα Discord", command=self.open_partner_discord,
            bg=self.DISCORD, fg="#ffffff", activebackground=self.DISCORD_HOVER, activeforeground="#ffffff",
            relief="flat", bd=0, padx=16, pady=6, font=("Segoe UI", 11, "bold"), cursor="hand2"
        ).pack(side="left", padx=(0, 10))
        tk.Button(
            p_row, text="Αντιγραφή Link", command=self.copy_partner_invite,
            bg=self.BTN_SEC, fg=self.TEXT, activebackground=self.BTN_SEC_HOVER, activeforeground=self.TEXT,
            relief="flat", bd=0, padx=16, pady=6, font=("Segoe UI", 11, "bold"), cursor="hand2"
        ).pack(side="left")

        card = self._make_frosted_card(body, padx=18, pady=14)
        card.pack(fill="both", expand=True)
        ic = card.inner

        sections = [
            ("1. Συχνότητα αποστολής", "Διάλεξε δευτερόλεπτο, λεπτό ή ώρα στο πεδίο 'Ανά' για να δεις τον ρυθμό."),
            ("2. Copy-Paste χωρίς Inventory bug", "Χρησιμοποιεί Ctrl+V ώστε να μην πατιέται το 'e' πριν ανοίξει το chat."),
            ("3. Ροή λειτουργίας", "Στο RUN (F6) τρέχει /ah totem (αν είναι ενεργό), κλείνει το GUI και στέλνει /ah sell."),
            ("4. Hotkeys", "F6 → RUN   |   F7 → − Βήμα   |   F8 → + Βήμα   |   ESC → STOP"),
        ]
        for heading, desc in sections:
            row = tk.Frame(ic, bg=self.INPUT_BG, padx=14, pady=9, highlightthickness=1, highlightbackground=self.BORDER)
            row.pack(fill="x", pady=4)
            tk.Label(row, text=heading, font=("Segoe UI", 11, "bold"), fg="#6ee7b7", bg=self.INPUT_BG).pack(anchor="w")
            tk.Label(row, text=desc, font=("Segoe UI", 10), fg=self.TEXT, bg=self.INPUT_BG, justify="left").pack(anchor="w")

    def _entry_row(self, parent, label_text, var, width=13):
        row = tk.Frame(parent, bg=self.CARD)
        row.pack(fill="x", pady=5)
        tk.Label(row, text=label_text, font=("Segoe UI", 11, "bold"), fg=self.TEXT, bg=self.CARD).pack(side="left")
        entry = tk.Entry(
            row, textvariable=var, width=width, bg=self.INPUT_BG, fg=self.TEXT,
            insertbackground=self.TEXT, relief="flat", highlightthickness=1,
            highlightbackground=self.BORDER, highlightcolor=self.PRIMARY, font=("Segoe UI", 11)
        )
        entry.pack(side="right", ipady=4, ipadx=6)
        return entry

    def refresh_speed_info(self):
        try:
            count = max(1, int(self.sells_per_cycle_var.get()))
            interval = max(0.2, float(self.sell_interval_var.get()))
            open_d = max(0.02, float(self.open_chat_delay_var.get()))
            paste_d = max(0.02, float(self.post_paste_delay_var.get()))
        except tk.TclError:
            self.speed_info_var.set("Μη έγκυροι αριθμοί")
            return

        unit = self.rate_unit_var.get()
        mult = self.TIME_UNITS.get(unit, 1.0)
        rate = (count / interval) * mult
        min_per_cmd = open_d + paste_d + 0.06
        slot_per_cmd = interval / count

        rate_str = f"{rate:,.0f}" if rate >= 100 else f"{rate:.2f}"
        if slot_per_cmd < min_per_cmd:
            self.speed_info_var.set(f"{rate_str}/{unit} ⚠️")
        else:
            self.speed_info_var.set(f"{rate_str}/{unit}")

    def _get_step(self):
        try:
            return max(1, int(self.step_var.get()))
        except tk.TclError:
            return 1

    def get_full_price(self):
        try:
            val = self.price_k_var.get()
        except tk.TclError:
            val = 1
        return f"{val}{self.suffix_var.get()}"

    def refresh_price_badge(self):
        self.price_display_var.set(self.get_full_price())

    def change_price(self, delta):
        try:
            current = self.price_k_var.get()
        except tk.TclError:
            current = 30
        new_val = max(1, current + delta)
        self.price_k_var.set(new_val)
        self.refresh_price_badge()
        if self.running:
            self.set_status("ΤΡΕΧΕΙ", f"Νέα τιμή: {self.get_full_price()}", self.SUCCESS)
        else:
            self.set_status("ΣΤΑΜΑΤΗΜΕΝΟ", f"Έτοιμο ({self.get_full_price()})", self.DANGER)

    def set_status(self, main_text, sub_text, color):
        def _update():
            self.status_var.set(main_text)
            self.status_sub_var.set(sub_text)
            self.status_label.config(fg=color)
            self.status_dot.itemconfig(self.dot_id, fill=color)
        self.root.after(0, _update)

    def increment_sent(self):
        self.sent_count += 1
        val = str(self.sent_count)
        self.root.after(0, lambda: self.sent_var.set(val))

    def paste_command(self, cmd, chat_key, open_delay, post_paste_delay):
        if self.stop_event.is_set():
            return
        pyperclip.copy(cmd)

        key = (chat_key or "t").strip()[0]
        self.controller.press(key)
        self.controller.release(key)
        if self.stop_event.wait(open_delay):
            return

        with self.controller.pressed(keyboard.Key.ctrl):
            self.controller.press("v")
            self.controller.release("v")

        if self.stop_event.wait(post_paste_delay):
            return

        self.controller.press(keyboard.Key.enter)
        self.controller.release(keyboard.Key.enter)

    def close_menu(self, close_key):
        key = (close_key or "e").strip()[0]
        self.controller.press(key)
        self.controller.release(key)
        self.stop_event.wait(0.2)

    def loop_commands(self, cfg):
        try:
            if cfg["enable_check"]:
                self.set_status("ΕΛΕΓΧΟΣ /AH", cfg["check_cmd"], self.AMBER)
                self.paste_command(cfg["check_cmd"], cfg["chat_key"], cfg["open_chat_delay"], cfg["post_paste_delay"])
                if self.stop_event.wait(cfg["menu_pause"]):
                    return
                self.close_menu(cfg["close_key"])

            last_check = time.monotonic()

            while not self.stop_event.is_set():
                if cfg["enable_check"] and (time.monotonic() - last_check >= cfg["check_interval"]):
                    self.set_status("ΕΛΕΓΧΟΣ /AH", cfg["check_cmd"], self.AMBER)
                    self.paste_command(cfg["check_cmd"], cfg["chat_key"], cfg["open_chat_delay"], cfg["post_paste_delay"])
                    if self.stop_event.wait(cfg["menu_pause"]):
                        break
                    self.close_menu(cfg["close_key"])
                    last_check = time.monotonic()
                    if self.stop_event.is_set():
                        break

                start = time.monotonic()
                count = cfg["sells_per_cycle"]
                sub_interval = cfg["sell_interval"] / count

                for i in range(count):
                    if self.stop_event.is_set():
                        break
                    full_cmd = f"{cfg['sell_cmd'].strip()} {self.get_full_price()}"
                    self.set_status("ΤΡΕΧΕΙ", full_cmd, self.SUCCESS)
                    self.paste_command(full_cmd, cfg["chat_key"], cfg["open_chat_delay"], cfg["post_paste_delay"])
                    self.increment_sent()

                    target = start + (i + 1) * sub_interval
                    wait_time = max(0.0, target - time.monotonic())
                    if wait_time > 0 and self.stop_event.wait(wait_time):
                        break
        finally:
            self.running = False
            self.root.after(0, self.update_buttons)
            self.set_status("ΣΤΑΜΑΤΗΜΕΝΟ", "Πάτα F6 για εκκίνηση", self.DANGER)

    def update_buttons(self):
        if self.running:
            self.start_btn.set_state("disabled")
            self.stop_btn.set_state("normal")
        else:
            self.start_btn.set_state("normal")
            self.stop_btn.set_state("disabled")

    def start_macro(self):
        if self.running:
            return
        try:
            cfg = {
                "sell_cmd": self.sell_cmd_var.get(),
                "sells_per_cycle": max(1, min(5, int(self.sells_per_cycle_var.get()))),
                "sell_interval": max(0.2, float(self.sell_interval_var.get())),
                "chat_key": self.chat_key_var.get(),
                "open_chat_delay": max(0.02, float(self.open_chat_delay_var.get())),
                "post_paste_delay": max(0.02, float(self.post_paste_delay_var.get())),
                "enable_check": self.enable_check_var.get(),
                "check_cmd": self.check_cmd_var.get().strip() or "/ah",
                "check_interval": max(10, int(self.check_interval_var.get())),
                "menu_pause": max(0.5, float(self.menu_pause_var.get())),
                "close_key": self.close_key_var.get(),
            }
            self.refresh_price_badge()
            self.refresh_speed_info()
        except ValueError:
            messagebox.showerror("Σφάλμα", "Έλεγξε ότι έβαλες σωστούς αριθμούς στις ρυθμίσεις.")
            return

        self.sent_count = 0
        self.sent_var.set("0")
        self.running = True
        self.stop_event.clear()
        self.update_buttons()
        self.worker_thread = threading.Thread(target=self.loop_commands, args=(cfg,), daemon=True)
        self.worker_thread.start()

    def stop_macro(self):
        if not self.running:
            return
        self.stop_event.set()
        self.running = False
        self.update_buttons()
        self.set_status("ΣΤΑΜΑΤΗΜΕΝΟ", "Πάτα F6 για εκκίνηση", self.DANGER)

    def on_key_press(self, key):
        if key == keyboard.Key.f6:
            self.root.after(0, self.start_macro)
        elif key == keyboard.Key.esc:
            self.root.after(0, self.stop_macro)
        elif key == keyboard.Key.f7:
            self.root.after(0, lambda: self.change_price(-self._get_step()))
        elif key == keyboard.Key.f8:
            self.root.after(0, lambda: self.change_price(self._get_step()))

    def on_close(self):
        self.stop_macro()
        try:
            self.listener.stop()
        except Exception:
            pass
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = MinecraftStudioApp(root)
    root.mainloop()
    
