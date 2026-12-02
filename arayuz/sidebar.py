"""ModelGenX açılır/kapanır hamburger menü yapısına sahip sol gezinme çubuğu."""

import tkinter as tk
import customtkinter as ctk

from arayuz.tema import (
    BG_SIDEBAR,
    CARD_BG,
    CARD_BORDER,
    SECTION_COLORS,
    TEXT,
)
from ortak.kaydirma import canvas_tekerlek_kaydir, tuval_tekerlek_bagla


class Sidebar(ctk.CTkFrame):
    COLLAPSED_WIDTH = 64
    EXPANDED_WIDTH = 280

    def __init__(self, master, menu_data, on_home, on_module, on_toggle=None):
        super().__init__(
            master,
            width=self.EXPANDED_WIDTH,
            corner_radius=0,
            fg_color=BG_SIDEBAR,
            border_width=0,
        )
        self.pack_propagate(False)
        self.menu_data = menu_data
        self.on_home = on_home
        self.on_module = on_module
        self.on_toggle = on_toggle

        self.is_expanded = True
        self._buttons = []
        self._section_headers = []
        self._active_button = None
        self._animation_running = False

        # 1. En Üst Hamburger & Logo Kontrol Bloğu
        self._top_control_olustur()

        # 2. Kaydırılabilir Menü Konteyneri (Özel Canvas + Görünür Scrollbar)
        scroll_wrap = ctk.CTkFrame(self, corner_radius=0, fg_color=BG_SIDEBAR)
        scroll_wrap.pack(fill="both", expand=True, padx=4, pady=(2, 4))
        scroll_wrap.grid_rowconfigure(0, weight=1)
        scroll_wrap.grid_columnconfigure(0, weight=1)

        self._canvas = tk.Canvas(
            scroll_wrap,
            bg=BG_SIDEBAR,
            highlightthickness=0,
            bd=0,
            yscrollincrement=16,
        )
        self._canvas.grid(row=0, column=0, sticky="nsew")

        self._scrollbar = ctk.CTkScrollbar(
            scroll_wrap,
            orientation="vertical",
            command=self._canvas.yview,
            width=10,
            corner_radius=5,
            fg_color="#071120",
            button_color="#2a4b7c",
            button_hover_color="#38bdf8",
            minimum_pixel_length=32,
        )
        self._scrollbar.grid(row=0, column=1, sticky="ns", padx=(2, 0), pady=2)
        self._canvas.configure(yscrollcommand=self._scrollbar.set)

        self.scroller = ctk.CTkFrame(
            self._canvas,
            corner_radius=0,
            fg_color=BG_SIDEBAR,
        )
        self._canvas_window = self._canvas.create_window((0, 0), window=self.scroller, anchor="nw")

        self.scroller.bind("<Configure>", self._scrollregion_guncelle)
        self._canvas.bind("<Configure>", self._on_canvas_configure)

        # Modülleri Oluştur
        self._kategorileri_olustur(menu_data, on_module)

        # Alt kısımda son kartın kesilmemesi için küçük tampon boşluk
        tk.Frame(self.scroller, height=8, bg=BG_SIDEBAR).pack(fill="x")

        # Fare tekerleğini hem doğrudan alt widget'lara hem de güvenli tuval dinleyicisine bağla
        self._bind_wheel_to_children(self._canvas)
        self._bind_wheel_to_children(self.scroller)
        tuval_tekerlek_bagla(self._canvas, adim_piksel=72)

        # 3. En Alt Çıkış Butonu
        self._bottom_exit_olustur()

        self.after_idle(self._scrollregion_guncelle)

    def _on_canvas_configure(self, event):
        if event.width > 1:
            self._canvas.itemconfigure(self._canvas_window, width=event.width)
        self._scrollregion_guncelle()

    def _scrollregion_guncelle(self, _event=None):
        if not self._canvas.winfo_exists():
            return
        bbox = self._canvas.bbox("all")
        if not bbox:
            return
        w = max(self._canvas.winfo_width(), 1)
        h = max(bbox[3], 1)
        self._canvas.configure(scrollregion=(0, 0, w, h))

    def _top_control_olustur(self):
        """ModelGenX tarzı üst hamburger ve logo butonları."""
        self.top_box = ctk.CTkFrame(self, height=84, corner_radius=0, fg_color=BG_SIDEBAR)
        self.top_box.pack(fill="x", padx=6, pady=(8, 4))
        self.top_box.pack_propagate(False)

        # Hamburger Butonu (☰)
        self.toggle_btn = ctk.CTkButton(
            self.top_box,
            text="☰",
            height=32,
            corner_radius=6,
            fg_color="transparent",
            hover_color="#0e2a47",
            text_color="#00d2ff",
            font=("Segoe UI", 18, "bold"),
            command=self.toggle_menu,
        )
        self.toggle_btn.pack(fill="x", padx=4, pady=(0, 4))

        # Dashboard / Logo Butonu
        self.logo_btn = ctk.CTkButton(
            self.top_box,
            text="⌂  Ana Menü",
            height=34,
            corner_radius=6,
            fg_color="#0c253d",
            hover_color="#0284c7",
            border_width=1,
            border_color="#14334f",
            text_color="#38bdf8",
            font=("Segoe UI", 11, "bold"),
            command=self.on_home,
        )
        self.logo_btn.pack(fill="x", padx=4, pady=(0, 2))

        # İnce ayırıcı çizgi
        sep = ctk.CTkFrame(self, height=1, fg_color="#101E33", corner_radius=0)
        sep.pack(fill="x", padx=8, pady=(2, 6))

    def _bottom_exit_olustur(self):
        """En alttaki çıkış butonu."""
        bottom_box = ctk.CTkFrame(self, height=44, corner_radius=0, fg_color=BG_SIDEBAR)
        bottom_box.pack(fill="x", padx=6, pady=6)
        bottom_box.pack_propagate(False)

        self.exit_btn = ctk.CTkButton(
            bottom_box,
            text="✕  Çıkış",
            height=34,
            corner_radius=6,
            fg_color="transparent",
            hover_color="#be123c",
            border_width=1,
            border_color="#f43f5e",
            text_color="#f43f5e",
            font=("Segoe UI", 11, "bold"),
            command=lambda: self.winfo_toplevel().destroy(),
        )
        self.exit_btn.pack(fill="x", padx=4)

    def toggle_menu(self):
        """Menüyü daraltır veya genişletir (bozulmasız, anında ve net geçiş)."""
        self.is_expanded = not self.is_expanded
        target_width = self.EXPANDED_WIDTH if self.is_expanded else self.COLLAPSED_WIDTH
        self.configure(width=target_width)
        self._update_text_states()
        if self.on_toggle:
            self.on_toggle(target_width)
        self.after_idle(self._scrollregion_guncelle)

    def _update_text_states(self):
        """Genişleme durumuna göre buton ve başlık metinlerini günceller."""
        if self.is_expanded:
            self.logo_btn.configure(text="⌂  Ana Menü")
            self.exit_btn.configure(text="✕  Çıkış")
            for header_lbl in self._section_headers:
                header_lbl.pack(side="left", fill="both", expand=True)
            for btn in self._buttons:
                data = getattr(btn, "_btn_data", None)
                if data:
                    btn.configure(text=f"{data['icon']}   {data['text']}", anchor="w")
        else:
            self.logo_btn.configure(text="⌂")
            self.exit_btn.configure(text="✕")
            for header_lbl in self._section_headers:
                header_lbl.pack_forget()
            for btn in self._buttons:
                data = getattr(btn, "_btn_data", None)
                if data:
                    btn.configure(text=data['icon'], anchor="center")

    def _kategorileri_olustur(self, menu_data, on_module):
        for kategori in menu_data.get("categories", []):
            tema = kategori.get("theme", "general")
            bolum = self._section(kategori.get("title", ""), tema)
            for oge in kategori.get("items", []):
                dugme = self._menu_button(
                    bolum,
                    oge.get("icon", "•"),
                    oge.get("text", ""),
                    lambda secili=oge: on_module(secili),
                    tema,
                )
                dugme._poyraz_item = oge

    def _scroll_with_wheel(self, event):
        return canvas_tekerlek_kaydir(self._canvas, event, 72)

    def _bind_wheel_to_children(self, widget):
        widget.bind("<MouseWheel>", self._scroll_with_wheel, add="+")
        widget.bind("<Button-4>", self._scroll_with_wheel, add="+")
        widget.bind("<Button-5>", self._scroll_with_wheel, add="+")
        for child in widget.winfo_children():
            self._bind_wheel_to_children(child)

    def _section(self, title, theme):
        renkler = SECTION_COLORS.get(theme, SECTION_COLORS["general"])
        bolum = ctk.CTkFrame(
            self.scroller,
            corner_radius=8,
            fg_color=CARD_BG,
            border_width=1.5,
            border_color=CARD_BORDER,
        )
        bolum.pack(fill="x", padx=3, pady=(5, 4))

        baslik = ctk.CTkFrame(bolum, height=26, fg_color="transparent")
        baslik.pack(fill="x", padx=8, pady=(4, 2))
        baslik.pack_propagate(False)

        dot = ctk.CTkLabel(
            baslik,
            text="●",
            width=12,
            text_color=renkler["dot"],
            font=("Segoe UI", 11, "bold"),
        )
        dot.pack(side="left", padx=(0, 5))

        header_lbl = ctk.CTkLabel(
            baslik,
            text=title,
            anchor="w",
            font=("Segoe UI", 11, "bold"),
            text_color=TEXT,
        )
        header_lbl.pack(side="left", fill="both", expand=True)
        self._section_headers.append(header_lbl)

        return bolum

    def _menu_button(self, parent, icon, text, command, theme):
        renkler = SECTION_COLORS.get(theme, SECTION_COLORS["general"])

        def calistir():
            self._set_active(dugme)
            command()

        dugme = ctk.CTkButton(
            parent,
            text=f"{icon}   {text}" if self.is_expanded else icon,
            anchor="w" if self.is_expanded else "center",
            height=40,
            corner_radius=8,
            fg_color=renkler["base"],
            hover_color=renkler["hover"],
            text_color=TEXT,
            font=("Segoe UI", 12, "bold"),
            command=calistir,
        )
        dugme.pack(fill="x", padx=6, pady=(2, 4))
        dugme._poyraz_colors = renkler
        dugme._btn_data = {"icon": icon, "text": text}
        self._buttons.append(dugme)
        return dugme

    def _set_active(self, selected):
        for dugme in self._buttons:
            dugme.configure(fg_color=dugme._poyraz_colors["base"])
        selected.configure(fg_color=selected._poyraz_colors["active"])
        self._active_button = selected

    def select_home(self):
        for dugme in self._buttons:
            dugme.configure(fg_color=dugme._poyraz_colors["base"])
        self._active_button = None

    def select_item(self, item):
        for dugme in self._buttons:
            menu_item = getattr(dugme, "_poyraz_item", None)
            if menu_item is not None and menu_item.get("module") == item.get("module"):
                self._set_active(dugme)
                self.after_idle(lambda secili=dugme: self._bring_into_view(secili))
                return

    def _bring_into_view(self, button):
        if not button.winfo_exists() or not self._canvas.winfo_exists():
            return
        self._scrollregion_guncelle()
        toplam_h = max(self.scroller.winfo_reqheight(), 1)
        ust = button.winfo_rooty() - self.scroller.winfo_rooty()
        alt = ust + button.winfo_height()
        gorunen_ust = self._canvas.canvasy(0)
        canvas_h = self._canvas.winfo_height()
        if ust < gorunen_ust or alt > gorunen_ust + canvas_h:
            yeni_ust = max(0, ust - 14)
            self._canvas.yview_moveto(yeni_ust / toplam_h)
