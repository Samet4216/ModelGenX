"""Özellik ekranlarını ana pencerenin orta çalışma alanında barındırır ve çoklu modül durumunu korur."""

import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

from arayuz.tema import BG_APP, BG_PANEL, BORDER, TEXT
from ortak.kaydirma import canvas_tekerlek_kaydir


class PanelViewRecord:
    """Her bir açılan modülün canlı arayüz ve kaydırma bileşenlerini saklar."""

    def __init__(self, view_id, title, viewport, canvas, canvas_item, inner, xbar, ybar, loading_label=None):
        self.view_id = view_id
        self.title = title
        self.viewport = viewport
        self.canvas = canvas
        self.canvas_item = canvas_item
        self.inner = inner
        self.xbar = xbar
        self.ybar = ybar
        self.panel = None
        self.loading_label = loading_label
        self.generation = 0
        self.saved_scroll_y = 0.0


class PanelHost(ctk.CTkFrame):
    def __init__(self, master, on_home):
        super().__init__(
            master,
            corner_radius=10,
            fg_color=BG_APP,
            border_width=1,
            border_color=BORDER,
        )
        self.current_panel = None
        self.content_parent = None
        # CTkFrame kendi çizimi için `_canvas` adını kullanır. Bu sınıfın içerik
        # tuvali ayrı tutulmalı; aksi halde çerçevenin çizimi ve kapanışı bozulur.
        self._content_canvas = None
        self._content_canvas_item = None
        self._xbar = None
        self._loading_label = None
        self._generation = 0
        self._on_home = on_home

        # Çoklu sekme / modül durumu koruma mimarisi
        self._views = {}  # {view_id: PanelViewRecord}
        self._current_view_id = None
        self._home_widget = None

        header = ctk.CTkFrame(self, height=50, corner_radius=9, fg_color=BG_PANEL)
        header.pack(fill="x", padx=1, pady=1)
        header.pack_propagate(False)
        self.header = header
        self.back_button = ctk.CTkButton(
            header,
            text="←  Ana Sayfa",
            width=112,
            height=31,
            corner_radius=7,
            fg_color="#0284c7",
            hover_color="#0ea5e9",
            text_color=TEXT,
            font=("Segoe UI", 11, "bold"),
            command=self.go_back,
        )
        self.back_button.pack(side="left", padx=10)
        self.title_label = ctk.CTkLabel(
            header,
            text="Ana Sayfa",
            anchor="w",
            font=("Segoe UI", 15, "bold"),
            text_color=TEXT,
        )
        self.title_label.pack(side="left", fill="x", expand=True, padx=(3, 10))

        self.surface = tk.Frame(self, bg=BG_APP, highlightthickness=0)
        self.surface.pack(fill="both", expand=True, padx=1, pady=(0, 1))

        self.surface.bind_all("<MouseWheel>", self._on_mousewheel)
        self.surface.bind_all("<Button-4>", self._on_mousewheel)
        self.surface.bind_all("<Button-5>", self._on_mousewheel)

    # =========================================================================
    # FARE TEKERLEĞİ & KAYDIRMA ALANI YÖNETİMİ
    # =========================================================================
    def _is_pointer_in_canvas(self, event):
        canvas = self._content_canvas
        if canvas is None or not canvas.winfo_exists():
            return False
        try:
            x, y = event.x_root, event.y_root
            cx, cy = canvas.winfo_rootx(), canvas.winfo_rooty()
            cw, ch = canvas.winfo_width(), canvas.winfo_height()
            return (cx <= x <= cx + cw) and (cy <= y <= cy + ch)
        except Exception:
            return False

    def _is_descendant_of(self, widget, parent):
        if widget is None or parent is None:
            return False
        w_str = str(widget)
        p_str = str(parent)
        return w_str == p_str or w_str.startswith(p_str + ".")

    def _has_inner_scroller(self, widget, boundary):
        curr = widget
        while curr is not None and curr != boundary:
            if isinstance(curr, (tk.Text, ttk.Treeview, tk.Listbox)):
                return True
            if isinstance(curr, tk.Canvas) and str(curr) != str(self._content_canvas):
                if not type(curr).__name__.startswith("CTk"):
                    # Sadece dikey kaydırma yeteneği atanmış (yscrollcommand) veya
                    # açıkça iç kaydırıcı olarak işaretlenmiş tuvalleri scroller say.
                    # Görsel önizleme / etiketleme tuvalleri ana kaydırmayı engellememelidir.
                    if getattr(curr, "_is_inner_scroller", False):
                        return True
                    try:
                        if curr.cget("yscrollcommand"):
                            return True
                    except Exception:
                        pass
            curr = getattr(curr, "master", None)
        return False

    def _on_mousewheel(self, event):
        canvas = self._content_canvas
        if canvas is None or not canvas.winfo_exists():
            return

        w = getattr(event, "widget", None)
        in_canvas = self._is_descendant_of(w, canvas) or self._is_pointer_in_canvas(event)
        if not in_canvas:
            return

        if w is not None and self._has_inner_scroller(w, canvas):
            return

        return canvas_tekerlek_kaydir(canvas, event)

    def _get_scrollbar_style(self):
        try:
            stil = ttk.Style()
            if "clam" in stil.theme_names():
                stil.theme_use("clam")
            stil.configure(
                "ModernDark.Vertical.TScrollbar",
                gripcount=0,
                background="#174967",
                darkcolor="#0a2035",
                lightcolor="#0a2035",
                troughcolor="#071a2d",
                bordercolor="#071a2d",
                arrowcolor="#8faabd",
                arrowsize=11,
            )
            stil.map(
                "ModernDark.Vertical.TScrollbar",
                background=[("active", "#08c7ef"), ("pressed", "#0794bd")],
            )
            return "ModernDark.Vertical.TScrollbar"
        except Exception:
            return "Vertical.TScrollbar"

    # =========================================================================
    # BAŞLIK & GEZİNME DÜĞMESİ
    # =========================================================================
    def set_title(self, title):
        self.title_label.configure(text=title)

    def update_back_button(self):
        alt_panel = getattr(self.current_panel, "_previous_panel", None) is not None
        self.back_button.configure(text="←  Geri" if alt_panel else "←  Ana Sayfa")

    def go_back(self):
        if getattr(self.current_panel, "_previous_panel", None) is not None:
            self.current_panel.close_panel()
        else:
            self._on_home()

    # =========================================================================
    # ÇOKLU MODÜL VE DURUM KORUMA SİSTEMİ (STATE PERSISTENCE)
    # =========================================================================
    def _hide_active_view(self):
        """Mevcut görünümü (Ana Sayfa veya bir modül viewport'unu) yok etmeden gizler."""
        if self._current_view_id == "__home__":
            if self._home_widget is not None and self._home_widget.winfo_exists():
                self._home_widget.pack_forget()
        elif self._current_view_id in self._views:
            view = self._views[self._current_view_id]
            if view.viewport is not None and view.viewport.winfo_exists():
                try:
                    view.saved_scroll_y = view.canvas.yview()[0]
                except Exception:
                    pass
                view.viewport.pack_forget()

    def show_home_view(self, on_open_module, menu_data):
        """Ana Sayfaya geçerken açık modülleri kapatmaz; arka planda çalışmalarını sürdürür."""
        from arayuz.anasayfa import LaunchPage

        if self._current_view_id == "__home__":
            return

        self._hide_active_view()
        self.header.pack_forget()
        self.set_title("Ana Sayfa")

        if self._home_widget is None or not self._home_widget.winfo_exists():
            self._home_widget = LaunchPage(
                self.surface,
                on_open_module,
                menu_data,
            )

        self._home_widget.pack(fill="both", expand=True)
        self._current_view_id = "__home__"
        self.current_panel = None
        self.content_parent = None
        self._content_canvas = None
        self._content_canvas_item = None
        self._xbar = None
        self._loading_label = None
        self.update_back_button()

    def is_view_active_and_alive(self, view_id):
        """Belirtilen modülün daha önceden açılmış, arayüzünün kurulmuş (panel!=None) ve halen ayakta olup olmadığını kontrol eder."""
        if not view_id or view_id not in self._views:
            return False
        view = self._views[view_id]
        if view.viewport is None or not view.viewport.winfo_exists():
            self._views.pop(view_id, None)
            return False
        # Panel henüz mount edilmemişse (yükleme aşamasındaysa) veya yok edilmişse aktif/canlı sayılamaz
        if view.panel is None or not view.panel.winfo_exists():
            return False
        return True

    def switch_to_view(self, view_id):
        """Önceden açılmış ve çalışması devam eden modülü anında ekrana geri getirir."""
        if not self.is_view_active_and_alive(view_id):
            return
        if self._current_view_id == view_id:
            # Aynı modüle tekrar basıldı: gizlenmişse yeniden göster, aksi halde dokunma.
            view = self._views[view_id]
            if not view.viewport.winfo_ismapped():
                self.header.pack(fill="x", padx=1, pady=1, before=self.surface)
                view.viewport.pack(fill="both", expand=True)
                self.after_idle(self._update_scroll_region)
            return

        self._hide_active_view()

        # Üst başlık çubuğunu görünür yap
        self.header.pack(fill="x", padx=1, pady=1, before=self.surface)

        view = self._views[view_id]
        view.viewport.pack(fill="both", expand=True)

        self._current_view_id = view_id
        self.current_panel = view.panel
        self.content_parent = view.inner
        self._content_canvas = view.canvas
        self._content_canvas_item = view.canvas_item
        self._xbar = view.xbar
        self._loading_label = view.loading_label
        self._generation = view.generation

        self.set_title(view.title)
        self.update_back_button()

        # Modül değiştirildiğinde arka planda kalan kullanılmayan RAM & GPU belleğini otomatik temizle
        top = self.winfo_toplevel()
        if hasattr(top, "_ram_bosalt"):
            top.after(200, lambda: top._ram_bosalt(logla=False))

        self.after_idle(self._update_scroll_region)
        if view.saved_scroll_y > 0:
            self.after(40, lambda: view.canvas.yview_moveto(view.saved_scroll_y))

    def prepare(self, title, view_id=None):
        """Yeni bir modül için bağımsız, kaydırılabilir çalışma yüzeyi kurar."""
        if view_id is None:
            view_id = f"mod_{self._generation + 1}_{title}"

        # Zaten varsa ve aktifse sadece geçiş yap
        if self.is_view_active_and_alive(view_id):
            self.switch_to_view(view_id)
            return

        # Varsa eski ölü görünümü temizle
        if view_id in self._views:
            try:
                self._views[view_id].viewport.destroy()
            except Exception:
                pass
            self._views.pop(view_id, None)

        self._hide_active_view()
        self.header.pack(fill="x", padx=1, pady=1, before=self.surface)
        self.set_title(title)

        viewport = tk.Frame(self.surface, bg=BG_APP)
        viewport.pack(fill="both", expand=True)
        viewport.grid_rowconfigure(0, weight=1)
        viewport.grid_columnconfigure(0, weight=1)

        ybar_style = self._get_scrollbar_style()
        canvas = tk.Canvas(viewport, bg=BG_APP, highlightthickness=0, bd=0)
        ybar = ttk.Scrollbar(viewport, orient="vertical", command=canvas.yview, style=ybar_style)
        xbar = ttk.Scrollbar(viewport, orient="horizontal", command=canvas.xview)
        canvas.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")
        xbar.grid_remove()

        inner = tk.Frame(canvas, bg=BG_APP)
        item = canvas.create_window((0, 0), window=inner, anchor="nw")
        loading_label = tk.Label(
            inner,
            text="Modül yükleniyor…",
            bg=BG_APP,
            fg=TEXT,
            font=("Segoe UI", 12, "bold"),
        )
        loading_label.pack(expand=True, pady=24)

        canvas.bind("<Configure>", lambda e: self._update_scroll_region() if e.widget == canvas else None)
        canvas.bind(
            "<MouseWheel>",
            lambda event: canvas_tekerlek_kaydir(canvas, event),
        )

        self._generation += 1
        view = PanelViewRecord(
            view_id=view_id,
            title=title,
            viewport=viewport,
            canvas=canvas,
            canvas_item=item,
            inner=inner,
            xbar=xbar,
            ybar=ybar,
            loading_label=loading_label,
        )
        view.generation = self._generation
        self._views[view_id] = view

        self._current_view_id = view_id
        self.current_panel = None
        self.content_parent = inner
        self._content_canvas = canvas
        self._content_canvas_item = item
        self._xbar = xbar
        self._loading_label = loading_label
        self.update_back_button()

    def mount_panel(self, panel):
        """Modül paneli oluşturulduğunda kendi çalışma alanına bağlar."""
        if self.content_parent is None:
            raise RuntimeError("Görev için orta çalışma alanı hazırlanmadı")

        if self._loading_label is not None:
            try:
                self._loading_label.destroy()
            except Exception:
                pass
            self._loading_label = None

        if self._current_view_id in self._views:
            view = self._views[self._current_view_id]
            view.panel = panel
            if view.loading_label is not None:
                try:
                    view.loading_label.destroy()
                except Exception:
                    pass
                view.loading_label = None

        self.current_panel = panel
        self.update_back_button()
        panel.pack(fill="both", expand=True)

        try:
            panel.bind("<Configure>", lambda _e: self._update_scroll_region())
        except Exception:
            pass

        self.after_idle(self._update_scroll_region)
        self.after(80, self._update_scroll_region)
        self.after_idle(lambda: self._scroll_to_start(panel))

    def on_panel_destroyed(self, panel):
        """Bir panel kapatıldığında ilgili görünümü temizler."""
        destroyed_vid = None
        for vid, view in list(self._views.items()):
            if view.panel is panel:
                destroyed_vid = vid
                try:
                    if view.viewport.winfo_exists():
                        view.viewport.destroy()
                except Exception:
                    pass
                self._views.pop(vid, None)
                break

        if destroyed_vid == self._current_view_id:
            self._current_view_id = None
            self.current_panel = None
            self.content_parent = None
            self._content_canvas = None
            self._content_canvas_item = None
            self._xbar = None
            self._loading_label = None
            self.show_no_panel_message()

        # Panel kapandığında bellek temizliği yap
        top = self.winfo_toplevel()
        if hasattr(top, "_ram_bosalt"):
            top.after(150, lambda: top._ram_bosalt(logla=False))

    def clear(self):
        """Uygulama kapanırken veya sıfırlanırken tüm görünümleri temizler."""
        self._generation += 1
        for vid, view in list(self._views.items()):
            try:
                if view.panel is not None and view.panel.winfo_exists():
                    view.panel.close_panel()
            except Exception:
                pass
            try:
                if view.viewport.winfo_exists():
                    view.viewport.destroy()
            except Exception:
                pass
        self._views.clear()

        if self._home_widget is not None:
            try:
                self._home_widget.destroy()
            except Exception:
                pass
            self._home_widget = None

        self._current_view_id = None
        self.current_panel = None
        self.content_parent = None
        self._content_canvas = None
        self._content_canvas_item = None
        self._xbar = None
        self._loading_label = None
        self.update_back_button()

    def show_widget(self, widget, title="Ana Sayfa"):
        """Geriye dönük uyumluluk için tekil widget bağlama."""
        self._hide_active_view()
        self.set_title(title)
        if title == "Ana Sayfa":
            self.header.pack_forget()
        else:
            self.header.pack(fill="x", padx=1, pady=1, before=self.surface)
        widget.pack(fill="both", expand=True)

    def _scroll_to_start(self, panel):
        if self.current_panel is panel and self._content_canvas is not None:
            self._content_canvas.yview_moveto(0)

    def _update_scroll_region(self, _event=None):
        canvas = self._content_canvas
        inner = self.content_parent
        panel = self.current_panel
        if canvas is None or inner is None or not canvas.winfo_exists():
            return

        c_w = canvas.winfo_width()
        c_h = canvas.winfo_height()
        if c_w <= 1 or c_h <= 1:
            return

        min_w = 740
        req_w = max(c_w, min_w)

        inner_req_h = 1
        has_custom_h = False
        if panel is not None and panel.winfo_exists():
            if hasattr(panel, "get_content_req_height"):
                try:
                    inner_req_h = max(inner_req_h, panel.get_content_req_height())
                    has_custom_h = True
                except Exception:
                    inner_req_h = max(inner_req_h, panel.winfo_reqheight())
            else:
                inner_req_h = max(inner_req_h, panel.winfo_reqheight())
            if not has_custom_h:
                for child in panel.winfo_children():
                    try:
                        if child.winfo_ismapped():
                            inner_req_h = max(inner_req_h, child.winfo_reqheight())
                    except Exception:
                        pass
        else:
            inner_req_h = max(inner.winfo_reqheight(), 1)
        req_h = max(c_h, inner_req_h)

        if not has_custom_h and panel is not None and panel.winfo_exists():
            for child in panel.winfo_children():
                try:
                    if child.winfo_ismapped():
                        bottom = child.winfo_y() + child.winfo_height()
                        if bottom > req_h:
                            req_h = bottom
                except Exception:
                    pass

        if self._content_canvas_item is not None:
            try:
                curr_w = int(float(canvas.itemcget(self._content_canvas_item, "width") or 0))
                curr_h = int(float(canvas.itemcget(self._content_canvas_item, "height") or 0))
            except Exception:
                curr_w = curr_h = -1

            if curr_w != req_w or curr_h != req_h:
                canvas.itemconfigure(
                    self._content_canvas_item,
                    width=req_w,
                    height=req_h,
                )

        new_sr = (0, 0, req_w, req_h)
        new_sr_str = f"0 0 {req_w} {req_h}"
        if canvas.cget("scrollregion") != new_sr_str:
            canvas.configure(scrollregion=new_sr)

        if self._xbar is not None:
            if req_w > c_w + 2:
                if not self._xbar.winfo_ismapped():
                    self._xbar.grid()
            else:
                if self._xbar.winfo_ismapped():
                    self._xbar.grid_remove()
                    canvas.xview_moveto(0)

    def show_no_panel_message(self, expected_generation=None):
        if expected_generation is not None and expected_generation != self._generation:
            return
        if self.current_panel is not None:
            return

        target_parent = self.content_parent if (self.content_parent and self.content_parent.winfo_exists()) else self.surface
        for child in target_parent.winfo_children():
            try:
                child.destroy()
            except Exception:
                pass
        ctk.CTkLabel(
            target_parent,
            text=(
                "Görev ekranı kapandı. Sol menüden bir araç seçebilirsiniz.\n"
                "İşlem durumu sağdaki terminalde görünür."
            ),
            justify="center",
            font=("Segoe UI", 13),
            text_color=TEXT,
        ).pack(expand=True, pady=40)

    def show_message(self, title, message):
        """Hazırlanmış çalışma alanında bilgi veya geçiş mesajı gösterir."""
        self.header.pack(fill="x", padx=1, pady=1, before=self.surface)
        self.set_title(title)
        if self._loading_label is not None:
            try:
                self._loading_label.destroy()
            except Exception:
                pass
            self._loading_label = None
        parent = self.content_parent or self.surface
        ctk.CTkLabel(
            parent,
            text=message,
            justify="center",
            wraplength=520,
            font=("Segoe UI", 13),
            text_color=TEXT,
        ).pack(expand=True, padx=30, pady=30)
