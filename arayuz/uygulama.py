"""POYRAZ ana pencere sınıfı ve kullanıcı gezinme akışı."""

import logging
import os
import queue
import threading
from datetime import datetime

import tkinter as tk
from tkinter import ttk

import customtkinter as ctk
from PIL import Image, ImageTk

from arayuz.anasayfa import LaunchPage
from arayuz.embedded import _ana_thread_poller_baslat, arka_plan_ui_kuyrugunu_isle
from arayuz.menu import menu_ogelerini_dolas
from arayuz.modul_yukleyici import ModulYukleyici
from arayuz.panel_host import PanelHost
from arayuz.sidebar import Sidebar
from arayuz.tema import (
    BG_APP,
    BG_TOPBAR,
    MONO,
)
from arayuz.terminal import TerminalPanel
from ortak.log import arayuz_logunu_bicimlendir

APP_TITLE = "ModelGenX - Masaüstü Veri Seti Üretim Aracı"
APP_VERSION = "4.1 Premium"


class KontrolPaneli(ctk.CTk):
    def __init__(self, menu_data, log_file=None, modul_yukleyici=None):
        super().__init__()
        self.menu_data = menu_data
        self.log_file = log_file
        self.modul_yukleyici = modul_yukleyici or ModulYukleyici()
        self._loading = False
        self._closing_app = False
        self._islem_yapildi = False
        self._fullscreen_aktif = False
        self._navigation_token = 0
        self._log_queue = queue.Queue()
        self._log_flush_job = None
        self._items_by_text = {
            oge.get("text", ""): oge
            for oge in menu_ogelerini_dolas(menu_data)
        }

        self.title(APP_TITLE)
        self.geometry("1240x780")
        self.minsize(960, 620)
        self.configure(fg_color=BG_APP)
        self.protocol("WM_DELETE_WINDOW", self._on_closing)
        self._set_app_icon()
        self._odak_sinirlarini_kaldir()
        self._build_layout()
        self.show_home()
        _ana_thread_poller_baslat(self)
        self.after(25, self._flush_log_queue)
        self.after(100, self._maximize_on_start)
        self.after(400, self._ensure_maximized)
        self.after(600, self._arka_plan_onceden_yukle)

    def _odak_sinirlarini_kaldir(self):
        """Checkbutton, Radiobutton, Buton ve Scale öğelerinde tıklanınca çıkan noktalı odak çizgilerini tüm projede engeller."""
        hedef_siniflar = (
            "Checkbutton",
            "Radiobutton",
            "Button",
            "Scale",
            "TCheckbutton",
            "TRadiobutton",
            "TButton",
        )
        for cls in hedef_siniflar:
            self.option_add(f"*{cls}.takeFocus", 0)
            self.option_add(f"*{cls}.highlightThickness", 0)
        self.option_add("*Checkbutton.borderWidth", 0)
        self.option_add("*Radiobutton.borderWidth", 0)

        def _odagi_uzaklastir(event):
            try:
                top = event.widget.winfo_toplevel()
                if top and top.winfo_exists():
                    top.focus_set()
            except Exception:
                pass

        for cls in hedef_siniflar:
            self.bind_class(cls, "<FocusIn>", _odagi_uzaklastir, add="+")

        # ttk (clam ve aktif tema) düzenlerinden noktalı .focus çizim öğesini temizle
        try:
            stil = ttk.Style()
            if "clam" in stil.theme_names():
                stil.theme_use("clam")
            stil.layout(
                "TCheckbutton",
                [(
                    "Checkbutton.padding",
                    {
                        "sticky": "nswe",
                        "children": [
                            ("Checkbutton.indicator", {"side": "left", "sticky": ""}),
                            ("Checkbutton.label", {"side": "left", "sticky": "nswe"}),
                        ],
                    },
                )],
            )
            stil.layout(
                "TRadiobutton",
                [(
                    "Radiobutton.padding",
                    {
                        "sticky": "nswe",
                        "children": [
                            ("Radiobutton.indicator", {"side": "left", "sticky": ""}),
                            ("Radiobutton.label", {"side": "left", "sticky": "nswe"}),
                        ],
                    },
                )],
            )
            stil.layout(
                "TButton",
                [(
                    "Button.border",
                    {
                        "sticky": "nswe",
                        "border": "1",
                        "children": [(
                            "Button.padding",
                            {
                                "sticky": "nswe",
                                "children": [("Button.label", {"sticky": "nswe"})],
                            },
                        )],
                    },
                )],
            )
            stil.layout(
                "TNotebook.Tab",
                [(
                    "Notebook.tab",
                    {
                        "sticky": "nswe",
                        "children": [(
                            "Notebook.padding",
                            {
                                "side": "top",
                                "sticky": "nswe",
                                "children": [("Notebook.label", {"side": "top", "sticky": ""})],
                            },
                        )],
                    },
                )],
            )
        except Exception:
            pass

    def _arka_plan_onceden_yukle(self):
        """Uygulama açıldıktan hemen sonra arka planda modül bağımlılıklarını önceden yükler (sıfır gecikmeli geçiş)."""
        def _yukle():
            try:
                self.modul_yukleyici.onceden_yukle(self.menu_data)
            except Exception:
                pass
        threading.Thread(target=_yukle, daemon=True).start()

    def _maximize_on_start(self):
        self.attributes("-fullscreen", False)
        self.state("zoomed")

    def _set_app_icon(self):
        """Pencere başlık çubuğu ve görev çubuğu ikonunu kurt logosu olarak ayarlar."""
        try:
            kok_dizin = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            ico_yol = os.path.join(kok_dizin, "resimler", "logo.ico")
            png_yol = os.path.join(kok_dizin, "resimler", "logo.png")

            # Eğer .ico henüz yoksa png'den üret
            if not os.path.exists(ico_yol) and os.path.exists(png_yol):
                try:
                    im = Image.open(png_yol).convert("RGBA")
                    im.save(
                        ico_yol,
                        format="ICO",
                        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
                    )
                except Exception:
                    pass

            if os.path.exists(ico_yol):
                try:
                    self.iconbitmap(ico_yol)
                except Exception:
                    pass

            if os.path.exists(png_yol):
                try:
                    pil_img = Image.open(png_yol).convert("RGBA")
                    self._window_icon = ImageTk.PhotoImage(
                        pil_img.resize((32, 32), Image.Resampling.LANCZOS)
                    )
                    self.iconphoto(True, self._window_icon)
                except Exception:
                    pass
        except Exception as e:
            logging.debug(f"Uygulama ikonu ayarlanamadi: {e}")

    def _ensure_maximized(self):
        if self.winfo_exists() and self.state() != "zoomed": self.state("zoomed")

    def _build_layout(self):
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._topbar_olustur()

        self.body = ctk.CTkFrame(self, corner_radius=0, fg_color=BG_APP)
        self.body.grid(row=1, column=0, sticky="nsew")
        self.body.grid_propagate(False)
        self.body.grid_rowconfigure(0, weight=1)
        self.body.grid_columnconfigure(0, weight=0, minsize=Sidebar.EXPANDED_WIDTH)
        self.body.grid_columnconfigure(1, weight=1)

        # 1. ModelGenX Açılır/Kapanır Sol Hamburger Sidebar
        self.sidebar = Sidebar(
            self.body,
            self.menu_data,
            self.show_home,
            self.open_item,
            on_toggle=self._on_sidebar_toggle,
        )
        self.sidebar.grid(row=0, column=0, sticky="nsw")

        # 2. Orta Çalışma Alanı (Tüm genişliği tam kaplar, arkadaki modüller asla sıkışmaz)
        self.panel_host = PanelHost(self.body, self.show_home)
        self.panel_host.grid(row=0, column=1, sticky="nsew", padx=(12, 12), pady=9)

        # 3. ModelGenX Sağ Log Paneli (Tam Perde / Yüzen Katman Modu: Modüllerin üzerine yüzer, arkadaki ekranı zerre sıkıştırmaz)
        self.terminal_panel = TerminalPanel(
            self.body,
            on_toggle=self._on_terminal_toggle,
            on_step=self._on_terminal_step,
        )
        # Sağ kenara place ile yüzer; CustomTkinter place kurallarına tam uyumlu
        self.terminal_panel.place(relx=1.0, rely=0.0, relheight=1.0, anchor="ne", x=-6, y=9)
        self.terminal_panel.lift()
        self._terminal_acik = False

        self.DurumKutusu = self.terminal_panel.textbox

    def _on_sidebar_toggle(self, width):
        self.body.grid_columnconfigure(0, minsize=width)

    def _on_terminal_step(self, width):
        pass

    def _on_terminal_toggle(self, is_open=None):
        if is_open is not None:
            self._terminal_acik = bool(is_open)
        else:
            self._terminal_acik = not self._terminal_acik
        if self._terminal_acik and hasattr(self, "terminal_panel"):
            self.terminal_panel.lift()

    def _toggle_terminal(self):
        self.terminal_panel.toggle(animated=False)

    def _topbar_olustur(self):
        """ModelGenX logo, başlık, anlık saat ve çıkış butonunu içeren üst bar."""
        topbar_container = ctk.CTkFrame(self, height=78, corner_radius=0, fg_color=BG_TOPBAR)
        self.topbar_container = topbar_container
        topbar_container.grid(row=0, column=0, sticky="ew")
        topbar_container.grid_propagate(False)
        topbar_container.grid_columnconfigure(0, weight=1)

        topbar = ctk.CTkFrame(topbar_container, fg_color="transparent")
        topbar.pack(fill="both", expand=True, padx=20, pady=6)

        # SOL: Büyütülmüş Logo ve MODELGEN-X Estetik Marka Bloğu
        brand_frame = ctk.CTkFrame(topbar, fg_color="transparent")
        brand_frame.pack(side="left", fill="y", padx=(2, 0))

        logo_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "resimler", "logo.png")
        if not os.path.exists(logo_path):
            logo_path = "resimler/logo.png"

        if os.path.exists(logo_path):
            try:
                from PIL import Image
                pil_img = Image.open(logo_path)
                logo_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(62, 62))
                ctk.CTkLabel(brand_frame, image=logo_img, text="").pack(side="left", padx=(0, 16))
            except Exception:
                pass

        # MODELGEN-X Başlığı (Büyütülmüş 28pt Font)
        title_box = ctk.CTkFrame(brand_frame, fg_color="transparent")
        title_box.pack(side="left", fill="y")

        title_line = ctk.CTkFrame(title_box, fg_color="transparent")
        title_line.pack(side="left")
        ctk.CTkLabel(
            title_line,
            text="MODEL",
            font=("Segoe UI", 28, "bold"),
            text_color="#FFFFFF",
        ).pack(side="left")
        ctk.CTkLabel(
            title_line,
            text="GEN-X",
            font=("Segoe UI", 28, "bold"),
            text_color="#38bdf8",
        ).pack(side="left", padx=(2, 0))

        # SAĞ: Versiyon Açılır Menü Butonu ve Çıkış Butonu
        right_frame = ctk.CTkFrame(topbar, fg_color="transparent")
        right_frame.pack(side="right", fill="y", padx=4)

        self._version_popover = None
        self.popover_clock_label = None
        self.popover_ram_label = None
        self.popover_ram_btn = None

        self.version_btn = ctk.CTkButton(
            right_frame,
            text=f"v{APP_VERSION}  ▾",
            width=108,
            height=30,
            corner_radius=6,
            fg_color="#0c253d",
            hover_color="#143b5e",
            border_width=1,
            border_color="#1e496d",
            text_color="#38bdf8",
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            command=self._toggle_version_menu,
        )
        self.version_btn.pack(side="left", padx=(0, 10))

        exit_btn = ctk.CTkButton(
            right_frame,
            text="Çıkış",
            width=68,
            height=30,
            corner_radius=6,
            fg_color="#be123c",
            hover_color="#e11d48",
            text_color="#ffffff",
            font=("Segoe UI", 11, "bold"),
            command=self._on_closing,
        )
        exit_btn.pack(side="left")

        # Global tıklama ve odak takibi (menü dışına tıklanınca veya pencere arka plana geçince kapatma)
        self.bind_all("<Button-1>", self._on_global_click_version_menu, add="+")
        self.bind("<Escape>", lambda e: self._close_version_menu() if getattr(self, "_version_popover", None) else None, add="+")
        self.bind("<Configure>", self._on_window_configure, add="+")
        self.bind("<Unmap>", self._on_window_unmap, add="+")
        self.bind("<FocusOut>", self._on_window_focus_out, add="+")
        self._update_clock()
        self._periyodik_ram_kontrolu()

        # İnce alt ayırıcı çizgi
        divider = ctk.CTkFrame(self, height=2, corner_radius=0, fg_color="#162e4a")
        divider.grid(row=0, column=0, sticky="sew")

    def _toggle_version_menu(self):
        if getattr(self, "_version_popover", None) and self._version_popover.winfo_exists():
            self._close_version_menu()
        else:
            self._open_version_menu()

    def _close_version_menu(self):
        pop = getattr(self, "_version_popover", None)
        if pop and pop.winfo_exists():
            try:
                pop.destroy()
            except Exception:
                pass
        self._version_popover = None
        self._version_menu_rect = None
        self.popover_clock_label = None
        self.popover_ram_label = None
        self.popover_ram_btn = None
        if hasattr(self, "version_btn") and self.version_btn.winfo_exists():
            self.version_btn.configure(text=f"v{APP_VERSION}  ▾", fg_color="#0c253d")

    def _on_global_click_version_menu(self, event):
        pop = getattr(self, "_version_popover", None)
        if not pop or not pop.winfo_exists():
            return
        try:
            x, y = event.x_root, event.y_root
            px, py = pop.winfo_rootx(), pop.winfo_rooty()
            pw, ph = pop.winfo_width(), pop.winfo_height()
            if px <= x <= px + pw and py <= y <= py + ph:
                return
            bx, by = self.version_btn.winfo_rootx(), self.version_btn.winfo_rooty()
            bw, bh = self.version_btn.winfo_width(), self.version_btn.winfo_height()
            if bx <= x <= bx + bw and by <= y <= by + bh:
                return
        except Exception:
            pass
        self._close_version_menu()

    def _on_window_configure(self, event=None):
        """Yalnızca ana pencerenin konumu veya boyutu gerçekten değiştiğinde menüyü kapatır."""
        pop = getattr(self, "_version_popover", None)
        if not pop or not pop.winfo_exists():
            return
        if event is not None and event.widget is not self:
            return
        mevcut_rect = (self.winfo_x(), self.winfo_y(), self.winfo_width(), self.winfo_height())
        if getattr(self, "_version_menu_rect", None) != mevcut_rect:
            self._close_version_menu()

    def _on_window_unmap(self, event=None):
        """Ana pencere küçültüldüğünde açık olan versiyon menüsünü kapatır."""
        if event is not None and event.widget is not self:
            return
        if getattr(self, "_version_popover", None):
            self._close_version_menu()

    def _on_window_focus_out(self, event=None):
        """Uygulama arka plana düştüğünde açık olan versiyon menüsünü kapatır."""
        if event is not None and event.widget is not self:
            return
        pop = getattr(self, "_version_popover", None)
        if not pop or not pop.winfo_exists():
            return

        def _kontrol():
            if not self.winfo_exists():
                return
            aktif_pop = getattr(self, "_version_popover", None)
            if not aktif_pop or not aktif_pop.winfo_exists():
                return
            try:
                if self.focus_displayof() is None:
                    self._close_version_menu()
            except Exception:
                self._close_version_menu()

        self.after(60, _kontrol)

    def _open_version_menu(self):
        self._close_version_menu()

        # Bağımsız Toplevel (-topmost) yerine ana pencere içinde yüzen Frame:
        # Böylece uygulama arka plana geçtiğinde başka programların üstünde kalmaz.
        pop = tk.Frame(self, bg="#051322", bd=0, highlightthickness=0)
        self._version_popover = pop
        self.version_btn.configure(text=f"v{APP_VERSION}  ▴", fg_color="#13395c")

        # Kapsayıcı Frame (Siber kenarlık & kompakt koyu dolgu)
        govde = tk.Frame(
            pop,
            bg="#071728",
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#1e496d",
            padx=10,
            pady=8,
        )
        govde.pack(fill="both", expand=True)

        # 1. Başlık & Sürüm Bilgisi
        ust_baslik = tk.Frame(govde, bg="#071728")
        ust_baslik.pack(fill="x", pady=(0, 5))

        tk.Label(
            ust_baslik,
            text="MODELGEN-X",
            font=("Segoe UI", 9, "bold"),
            fg="#ffffff",
            bg="#071728",
        ).pack(side="left")

        tk.Label(
            ust_baslik,
            text=f"v{APP_VERSION}",
            font=("Segoe UI", 8, "bold"),
            fg="#38bdf8",
            bg="#0c253d",
            padx=5,
            pady=1,
        ).pack(side="right")

        tk.Frame(govde, height=1, bg="#132a42").pack(fill="x", pady=(0, 5))

        # 2. Sistem Durumu Rozeti
        durum_kutu = tk.Frame(
            govde, bg="#05121f", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#16382b", padx=8, pady=4
        )
        durum_kutu.pack(fill="x", pady=(0, 4))

        tk.Label(durum_kutu, text="●", font=("Segoe UI", 8), fg="#10b981", bg="#05121f").pack(side="left", padx=(0, 5))
        tk.Label(durum_kutu, text="Sistem Hazır", font=("Segoe UI", 8, "bold"), fg="#e4f9ed", bg="#05121f").pack(side="left")
        tk.Label(durum_kutu, text="Optimize", font=("Segoe UI", 7, "bold"), fg="#6ee7b7", bg="#05121f").pack(side="right")

        # 3. Canlı Tarih & Saat
        saat_kutu = tk.Frame(
            govde, bg="#05121f", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#162e4a", padx=8, pady=4
        )
        saat_kutu.pack(fill="x", pady=(0, 5))

        tk.Label(saat_kutu, text="📅", font=("Segoe UI", 8), fg="#94a3b8", bg="#05121f").pack(side="left", padx=(0, 5))
        now_str = datetime.now().strftime("%d.%m.%Y   %H:%M:%S")
        self.popover_clock_label = tk.Label(
            saat_kutu,
            text=now_str,
            font=("Consolas", 8, "bold"),
            fg="#38bdf8",
            bg="#05121f",
        )
        self.popover_clock_label.pack(side="left")

        # 4. RAM / Bellek Durumu & Boşaltma Aksiyonu
        ram_kutu = tk.Frame(
            govde, bg="#05121f", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1e3a5f", padx=8, pady=6
        )
        ram_kutu.pack(fill="x")

        ram_ust = tk.Frame(ram_kutu, bg="#05121f")
        ram_ust.pack(fill="x", pady=(0, 4))

        tk.Label(ram_ust, text="⚡ RAM:", font=("Segoe UI", 8, "bold"), fg="#94a3b8", bg="#05121f").pack(side="left")

        def _get_ram_str():
            try:
                import psutil
                vm = psutil.virtual_memory()
                return f"%{vm.percent:.0f} · {vm.used / (1024**3):.1f}/{vm.total / (1024**3):.1f} GB"
            except Exception:
                return "Aktif"

        self.popover_ram_label = tk.Label(
            ram_ust,
            text=_get_ram_str(),
            font=("Segoe UI", 8, "bold"),
            fg="#a5f3fc",
            bg="#05121f",
        )
        self.popover_ram_label.pack(side="right")

        def _popover_ram_bosalt():
            self._ram_bosalt(logla=True)
            if hasattr(self, "popover_ram_label") and self.popover_ram_label:
                try:
                    self.popover_ram_label.config(text=_get_ram_str())
                except Exception:
                    pass
            if hasattr(self, "popover_ram_btn") and self.popover_ram_btn:
                try:
                    self.popover_ram_btn.config(text="✓ Boşaltıldı!", bg="#047857")
                    self.after(
                        1500,
                        lambda: self.popover_ram_btn.config(text="🧹  RAM & GPU Boşalt", bg="#0d293e")
                        if hasattr(self, "popover_ram_btn") and self.popover_ram_btn else None
                    )
                except Exception:
                    pass

        self.popover_ram_btn = tk.Button(
            ram_kutu,
            text="🧹  RAM & GPU Boşalt",
            font=("Segoe UI", 8, "bold"),
            fg="#38bdf8",
            bg="#0d293e",
            activebackground="#153e5c",
            activeforeground="#ffffff",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=6,
            pady=3,
            command=_popover_ram_bosalt,
        )
        self.popover_ram_btn.pack(fill="x")

        pop.bind("<Escape>", lambda e: self._close_version_menu())

        # Konumlandırma: ana pencere içinde version_btn'in hemen altı
        self.update_idletasks()
        pop.update_idletasks()
        bx = self.version_btn.winfo_rootx() - self.winfo_rootx()
        by = self.version_btn.winfo_rooty() - self.winfo_rooty()
        bw = self.version_btn.winfo_width()
        bh = self.version_btn.winfo_height()

        pop_w = 236
        pop_h = pop.winfo_reqheight()
        pop_x = max(10, bx + bw - pop_w)
        pop_y = by + bh + 4
        self._version_menu_rect = (self.winfo_x(), self.winfo_y(), self.winfo_width(), self.winfo_height())
        pop.place(x=pop_x, y=pop_y, width=pop_w, height=pop_h)
        pop.lift()

    def _update_clock(self):
        if not self.winfo_exists(): return
        now_str = datetime.now().strftime("%d.%m.%Y   %H:%M:%S")
        if hasattr(self, "popover_clock_label") and self.popover_clock_label and self.popover_clock_label.winfo_exists():
            try:
                self.popover_clock_label.config(text=now_str)
            except Exception:
                pass
        self.after(1000, self._update_clock)

    def set_fullscreen_mode(self, aktif: bool):
        """Modül isteğine göre gerçek tam ekrana geçer veya ana çerçeveyi geri yükler."""
        if not self.winfo_exists():
            return
        hedef = bool(aktif)
        if hedef:
            self._fullscreen_aktif = True
            self.topbar_container.grid_remove()
            self.sidebar.grid_remove()
            self.body.grid_columnconfigure(0, minsize=0)
            self.terminal_panel.place_forget()
            self.panel_host.header.pack_forget()
            self.panel_host.grid_configure(padx=0, pady=0)
            try:
                self.attributes("-fullscreen", True)
            except tk.TclError:
                try:
                    self.state("zoomed")
                except tk.TclError:
                    pass
            self.after(60, self.panel_host._update_scroll_region)
            return

        if not getattr(self, "_fullscreen_aktif", False):
            return
        self._fullscreen_aktif = False
        try:
            self.attributes("-fullscreen", False)
        except tk.TclError:
            pass
        try:
            self.state("zoomed")
        except tk.TclError:
            pass

        self.topbar_container.grid(row=0, column=0, sticky="ew")
        self.panel_host.grid_configure(padx=(12, 12), pady=9)
        self.panel_host.header.pack(fill="x", padx=1, pady=1, before=self.panel_host.surface)
        self.terminal_panel.place(relx=1.0, rely=0.0, relheight=1.0, anchor="ne", x=-6, y=9)
        self.terminal_panel.lift()
        if getattr(self.panel_host, "_current_view_id", None) is not None:
            self.sidebar.grid(row=0, column=0, sticky="nsw")
            target_w = self.sidebar.EXPANDED_WIDTH if self.sidebar.is_expanded else self.sidebar.COLLAPSED_WIDTH
            self.body.grid_columnconfigure(0, minsize=target_w)
        self.after(60, self.panel_host._update_scroll_region)

    def show_home(self):
        if getattr(self, "_fullscreen_aktif", False):
            self.set_fullscreen_mode(False)
        self._navigation_token += 1
        self.sidebar.select_home()
        self.sidebar.grid_remove()
        self.body.grid_columnconfigure(0, minsize=0)
        self.panel_host.show_home_view(self.open_item, self.menu_data)

    def open_item_by_text(self, text):
        oge = self._items_by_text.get(text)
        if oge: self.open_item(oge)

    def open_item(self, item):
        modul_adi = item["module"]
        fonksiyon_adi = item["func"]
        etiket = item["text"]
        view_id = modul_adi

        self._islem_yapildi = True

        # 0. Aynı modül zaten ekrandaysa ve paneli hazırsa tekrar tıklama hiçbir şeyi bozmasın
        if (
            self.panel_host._current_view_id == view_id
            and self.panel_host.is_view_active_and_alive(view_id)
        ):
            self.sidebar.select_item(item)
            self.panel_host.switch_to_view(view_id)
            return

        if getattr(self, "_fullscreen_aktif", False):
            self.set_fullscreen_mode(False)

        # 1. Önce aktif ekranı (Ana Sayfa vb.) gizle ki arkada kalıp çakışmasın
        self.panel_host._hide_active_view()

        # 2. Modüle tıklandığı için sol menü barını görünür yap ve sütunu genişlet
        self.sidebar.grid(row=0, column=0, sticky="nsw")
        target_w = self.sidebar.EXPANDED_WIDTH if self.sidebar.is_expanded else self.sidebar.COLLAPSED_WIDTH
        self.body.grid_columnconfigure(0, minsize=target_w)
        self.sidebar.select_item(item)

        # 3. Modül zaten daha önce açılmışsa ve paneli canlıysa:
        if self.panel_host.is_view_active_and_alive(view_id):
            self.panel_host.switch_to_view(view_id)
            return

        # 4. Modül önbellekte zaten varsa doğrudan UI thread'de çalıştır (gecikmesiz/takılmasız)
        modul = self.modul_yukleyici.cacheden_al(modul_adi)
        if modul is not None:
            self._navigation_token += 1
            token = self._navigation_token
            self.panel_host.prepare(etiket, view_id=view_id)
            self._run_module(modul, fonksiyon_adi, etiket, token, target_view_id=view_id)
            return

        if self._loading:
            self.CanliLog("[WARN] Başka bir modül yükleniyor, lütfen bekleyin.")
            return

        self._navigation_token += 1
        token = self._navigation_token
        self.panel_host.prepare(etiket, view_id=view_id)

        if not self.modul_yukleyici.kullanilabilir_mi(modul_adi):
            eklenecek_mi = "eklenecek" in str(modul_adi).lower() or "eklenecek" in str(etiket).lower()
            mesaj = (
                "Bu modül henüz eklenmedi.\n"
                "Geliştirme aşamasındadır, yakında aktif olacaktır."
                if eklenecek_mi
                else "Bu modül kullanılamıyor.\nModül dosyasını ve kurulu bağımlılıkları kontrol edin."
            )
            self.panel_host.show_message(etiket, mesaj)
            self.CanliLog(f"[BİLGİ] '{etiket}' modülü henüz eklenmedi." if eklenecek_mi else f"[WARN] '{etiket}' modülü kullanılamıyor.")
            return

        self._loading = True

        def yukle():
            try:
                modul = self.modul_yukleyici.yukle(modul_adi)
                try:
                    if self._closing_app or not self.winfo_exists():
                        return
                    self.after(
                        10,
                        lambda: self._run_module(
                            modul,
                            fonksiyon_adi,
                            etiket,
                            token,
                            target_view_id=view_id,
                        ),
                    )
                except Exception:
                    return
            except Exception as hata:
                try:
                    if self._closing_app or not self.winfo_exists():
                        return
                    self.after(
                        0,
                        lambda yakalanan=hata: self._modul_yukleme_hatasi(
                            etiket,
                            yakalanan,
                        ),
                    )
                except Exception:
                    pass
            finally:
                self._loading = False

        threading.Thread(target=yukle, daemon=True).start()

    def _modul_yukleme_hatasi(self, etiket, hata):
        self.panel_host.show_message(
            etiket,
            f"Modül yüklenemedi:\n{hata}",)
        self.CanliLog(f"[!!] Modül yüklenemedi: {hata}")

    def modul_islemi_tamamlandi(self, modul_adi):
        """Tamamlanan modülü bildirir ve kullanılmayan RAM/GPU önbelleğini temizler."""
        self._ram_bosalt(logla=False)

    def _ram_bosalt(self, logla=True):
        """Python GC, PyTorch CUDA önbelleği ve Windows Working Set belleğini boşaltır."""
        def _temizle():
            try:
                import ctypes
                import gc
                import sys

                onceki_mb = None
                try:
                    import psutil
                    onceki_mb = psutil.virtual_memory().used / (1024 * 1024)
                except Exception:
                    pass

                gc.collect()
                if "torch" in sys.modules:
                    try:
                        import torch
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                            torch.cuda.ipc_collect()
                    except Exception:
                        pass

                if os.name == "nt":
                    try:
                        psapi = ctypes.windll.psapi
                        kernel32 = ctypes.windll.kernel32
                        # Sadece mevcut sürecin belleğini boşalt (tüm Windows sistemini dondurma)
                        psapi.EmptyWorkingSet(kernel32.GetCurrentProcess())
                    except Exception:
                        pass

                if logla:
                    try:
                        import psutil
                        vm = psutil.virtual_memory()
                        sonraki_mb = vm.used / (1024 * 1024)
                        kazanc = max(0.0, (onceki_mb - sonraki_mb)) if onceki_mb else 0.0
                        self.CanliLog(
                            f"[OK] RAM ve GPU önbelleği temizlendi! Açılan: ~{kazanc:.0f} MB | Güncel RAM Kullanımı: %{vm.percent:.1f}"
                        )
                    except Exception:
                        self.CanliLog("[OK] RAM ve GPU (VRAM) önbelleği başarıyla temizlendi.")
            except Exception as e:
                logging.debug("RAM temizleme hatasi: %s", e)

        threading.Thread(target=_temizle, daemon=True).start()

    def _periyodik_ram_kontrolu(self):
        """Her 45 saniyede bir RAM kullanımını denetler, %75'i aştıysa otomatik boşaltır (sessizce)."""
        try:
            import psutil
            vm = psutil.virtual_memory()
            if vm.percent >= 75.0:
                self._ram_bosalt(logla=False)
        except Exception:
            pass

        if not self._closing_app and self.winfo_exists():
            self.after(45000, self._periyodik_ram_kontrolu)

    def _run_module(self, modul, fonksiyon_adi, etiket, token, target_view_id=None):
        from ortak.hata_yonetimi import guvenli_islem

        # Eğer kullanıcı başka bir modüle geçtiyse ve şu an hedef görünümde değilse çalıştırma
        if token != self._navigation_token and (
            target_view_id is None or self.panel_host._current_view_id != target_view_id
        ):
            return

        fonksiyon = getattr(modul, fonksiyon_adi, None) or getattr(modul, "main", None)
        if fonksiyon is None:
            self.panel_host.show_message(
                etiket,
                f"'{fonksiyon_adi}' giriş fonksiyonu bulunamadı.",)
            self.CanliLog(f"[!!] '{fonksiyon_adi}' fonksiyonu bulunamadı.")
            return

        @guvenli_islem(
            parent_arg_idx=0,
            hata_mesaji=f"'{etiket}' çalıştırılırken hata",)
        def guvenli_cagir(app): return fonksiyon(app)

        guvenli_cagir(self)
        if token != self._navigation_token and (
            target_view_id is None or self.panel_host._current_view_id != target_view_id
        ):
            return
        if self.panel_host.current_panel is None: self.panel_host.show_no_panel_message()

    def CanliLog(self, message, seviye=None):
        if not message: return
        msg_str = str(message).strip()
        lower_msg = msg_str.lower()
        # Modül açılma, kapanma, yüklenme ve menü gezinme gibi önemsiz logları filtrele
        if (
            lower_msg.startswith(">>")
            or "yükleniyor..." in lower_msg
            or lower_msg.endswith("açıldı.")
            or lower_msg.endswith("açıldı")
            or lower_msg.endswith("kapandı.")
            or lower_msg.endswith("kapandı")
            or "sıfırlandı" in lower_msg
            or "modüller seçildiklerinde yüklenecek" in lower_msg
        ) and not any(k in lower_msg for k in ("hata", "uyarı", "kritik", "başarısız", "önizleme")):
            return

        # Arka plan thread'lerinden gelen logları doğrudan kuyruğa atarak ana döngüyü rahatlat
        # (Asla arka plan thread'inden self.after() çağırma; ana thread poller kuyruğu boşaltır)
        if threading.current_thread() is not threading.main_thread():
            try:
                self._log_queue.put_nowait((message, seviye))
            except Exception:
                pass
            return

        self._islem_log(message, seviye)

    def _flush_log_queue(self):
        """Kuyruktaki logları ve arka plan UI çağrılarını ana thread'i dondurmadan paketler halinde işler."""
        if self._closing_app or not self.winfo_exists():
            return
        self._log_flush_job = None
        arka_plan_ui_kuyrugunu_isle(max_islem=64)
        sayac = 0
        while not self._log_queue.empty() and sayac < 25:
            try:
                msg, sev = self._log_queue.get_nowait()
                self._islem_log(msg, sev)
                sayac += 1
            except Exception:
                break
        try:
            gecikme = 12 if not self._log_queue.empty() else 30
            self._log_flush_job = self.after(gecikme, self._flush_log_queue)
        except Exception:
            pass

    def _islem_log(self, message, seviye=None):
        metin, etiket, log_lvl = arayuz_logunu_bicimlendir(message, seviye)
        logging.getLogger("CanliLog").log(log_lvl, metin)
        try:
            self.terminal_panel.write(metin, etiket)
        except Exception:
            pass

    def _on_closing(self):
        if self._closing_app: return
        self._closing_app = True
        self._close_version_menu()
        self.withdraw()
        logging.getLogger("SYSTEM").info("Uygulama kullanıcı tarafından kapatılıyor.")
        try: self.panel_host.clear()
        except Exception: pass
        logging.shutdown()
        self.destroy()
