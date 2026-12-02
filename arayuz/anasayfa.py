"""Uygulamanın kullanılan tek açılış sayfası."""

import customtkinter as ctk

from arayuz.tema import (
    CARD_BG,
    CARD_BORDER,
    SECTION_COLORS,
    TEXT,
)


class LaunchPage(ctk.CTkScrollableFrame):
    """Araç kategorilerini ferah, dengeli, ekranı dolduran ve modern kartlar halinde gösteren başlangıç sayfası."""

    def __init__(self, master, on_open_module, menu_data):
        super().__init__(
            master,
            corner_radius=0,
            fg_color="transparent",
            scrollbar_button_color="#162e4a",
            scrollbar_button_hover_color="#38bdf8",
        )
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._cards, self._columns = [], None

        # Kartların ekranı dengeli ve ortalanmış şekilde dolduracağı ana konteyner
        self.cards_host = ctk.CTkFrame(self, fg_color="transparent")
        self.cards_host.grid(row=0, column=0, sticky="ew", padx=28, pady=(20, 20))

        for kategori in menu_data.get("categories", []):
            self._kategori_karti_olustur(kategori, on_open_module)

        self.bind("<Configure>", self._on_configure, add="+")
        self._parent_canvas.bind("<Configure>", self._on_canvas_configure, add="+")
        self.after_idle(lambda: self._layout_cards(2 if master.winfo_width() >= 720 else 1))

    def _kategori_karti_olustur(self, kategori, on_open):
        theme_key = kategori.get("theme", "general")
        renk = SECTION_COLORS.get(theme_key, SECTION_COLORS["general"])

        kart = ctk.CTkFrame(
            self.cards_host,
            corner_radius=16,
            fg_color=renk.get("card_bg", CARD_BG),
            border_width=1.5,
            border_color=renk.get("border", CARD_BORDER),
        )
        self._cards.append(kart)
        kart.grid_columnconfigure(0, weight=1)

        # Kart Üst Başlık Satırı
        baslik = ctk.CTkFrame(kart, fg_color="transparent")
        baslik.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 12))

        ctk.CTkLabel(
            baslik,
            text="●",
            width=18,
            text_color=renk["dot"],
            font=("Segoe UI", 14, "bold"),
        ).pack(side="left", padx=(0, 6))

        ctk.CTkLabel(
            baslik,
            text=kategori.get("title", ""),
            anchor="w",
            font=("Segoe UI", 14, "bold"),
            text_color="#F8FAFC",
        ).pack(side="left", fill="x", expand=True)

        ogeler = kategori.get("items", [])
        ctk.CTkLabel(
            baslik,
            text=f"{len(ogeler)} Modül",
            font=("Segoe UI", 9, "bold"),
            text_color=renk["dot"],
            fg_color="#071322",
            corner_radius=6,
            padx=8,
            pady=2,
        ).pack(side="right")

        for satir, oge in enumerate(ogeler, 1):
            # "YENİ" ibaresi kaldırıldı; sadece temiz simge ve modül adı
            metin = f"{oge.get('icon', '•')}   {oge.get('text', '')}"

            def _tikla(secili=oge):
                if callable(on_open):
                    try:
                        on_open(secili)
                    except TypeError:
                        on_open(secili.get("text", "") if isinstance(secili, dict) else secili)

            ctk.CTkButton(
                kart,
                text=metin,
                anchor="w",
                height=54,  # Geniş ve ferah buton yüksekliği
                corner_radius=10,
                fg_color=renk["base"],
                hover_color=renk["hover"],
                text_color=TEXT,
                font=("Segoe UI", 12, "bold"),
                command=_tikla,
            ).grid(row=satir, column=0, sticky="ew", padx=18, pady=(0, 10))

        ctk.CTkFrame(kart, height=6, fg_color="transparent").grid(
            row=len(ogeler) + 1, column=0
        )

    def _center_content(self):
        """Kutuları dikeyde tam ekran ortalayarak ferah bir görünüm sağlar."""
        if not self.winfo_exists():
            return
        try:
            canvas_h = self._parent_canvas.winfo_height()
            cards_h = self.cards_host.winfo_reqheight()
            if canvas_h > cards_h + 30:
                top_pad = max(20, (canvas_h - cards_h) // 2)
            else:
                top_pad = 20
            self.cards_host.grid_configure(pady=(top_pad, 20))
        except Exception:
            pass

    def _on_canvas_configure(self, event=None):
        if not self.winfo_exists():
            return
        self._center_content()
        self._check_scrollbar()

    def _on_configure(self, event):
        if event.widget != self:
            return
        self._layout_cards(2 if event.width >= 720 else 1)
        self._center_content()
        self._check_scrollbar()

    def _check_scrollbar(self):
        if not self.winfo_exists():
            return
        try:
            req_h = self._parent_frame.winfo_reqheight()
            canvas_h = self._parent_canvas.winfo_height()
            if canvas_h > 10 and req_h <= canvas_h:
                if self._scrollbar.winfo_ismapped():
                    self._scrollbar.grid_remove()
            elif canvas_h > 10:
                if not self._scrollbar.winfo_ismapped():
                    self._scrollbar.grid()
        except Exception:
            pass

    def _layout_cards(self, columns):
        if not self.winfo_exists() or self._columns == columns:
            return
        self._columns = columns
        for kart in self._cards:
            kart.grid_forget()

        total_rows = (len(self._cards) + columns - 1) // columns
        for r in range(max(total_rows, 3)):
            self.cards_host.grid_rowconfigure(r, weight=1)
        for c in range(2):
            self.cards_host.grid_columnconfigure(c, weight=1 if c < columns else 0)

        for index, kart in enumerate(self._cards):
            kart.grid(
                row=index // columns,
                column=index % columns,
                sticky="nsew",
                padx=12,
                pady=18,  # Üst ve alt kutular arası artırılmış belirgin dikey mesafe
            )
        self.after_idle(self._center_content)
        self.after_idle(self._check_scrollbar)
