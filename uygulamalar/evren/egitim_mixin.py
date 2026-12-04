"""EVREN Model Eğitimi & Hiperparametre Mixin'i."""
from __future__ import annotations
from uygulamalar.evren.sabitler import (
    csv,
    json,
    shutil,
    threading,
    time,
    tk,
    Path,
    filedialog,
    messagebox,
    ttk,
    Any,
    Dict,
    List,
    Optional,
    Tuple,
    tuval_tekerlek_bagla,
    gunluk_yaz,
    masaustu_bildirim_gonder,
    BG_PANEL,
    BG_KART,
    BG_KUTU,
    BG_ENTRY,
    BORDER,
    FG_VURGU,
    FG_METIN,
    FG_MUTED,
    FG_SUCCESS,
    FG_DANGER,
    FG_CYAN,
    TASK_LIST,
    TR_TASK,
    TR_OPT,
    TR_CACHE,
    EVREN_PARAM_GROUPS,
    EVREN_PARAM_SPECS,
    EVREN_SPEC_BY_KEY,
    TR_PRESET_AD,
    BUILTIN_PRESETS,
    hiperparametreleri_excel_kaydet,
    sonuclari_excel_kaydet,
    yolo_egitim_analizlerini_olustur,
)
class EvrenEgitimMixin:
    def _kur_sekme2(self, parent: tk.Frame):
        parent.columnconfigure(0, weight=4, minsize=420, uniform="sekme2_col")
        parent.columnconfigure(1, weight=5, minsize=520, uniform="sekme2_col")
        parent.rowconfigure(0, weight=1)
        sol_cockpit = tk.Frame(parent, bg=BG_PANEL)
        sol_cockpit.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        sol_cockpit.columnconfigure(0, weight=1)
        sol_cockpit.rowconfigure(0, weight=0)
        sol_cockpit.rowconfigure(1, weight=1)
        sol_cockpit.rowconfigure(2, weight=1)
        ds_kart = tk.Frame(
            sol_cockpit, bg=BG_KART, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER, padx=12, pady=7,
        )
        ds_kart.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ds_kart.columnconfigure(0, weight=1)
        ds_hdr = tk.Frame(ds_kart, bg=BG_KART)
        ds_hdr.pack(fill="x", pady=(0, 4))
        tk.Label(ds_hdr, text="📁  Veri & Sürüm", bg=BG_KART, fg=FG_CYAN, font=("Segoe UI", 10, "bold")).pack(side="left")
        tk.Button(
            ds_hdr, text="📁 Veri Seti Değiştir", bg="#0e2a47", activebackground="#0284c7",
            fg=FG_CYAN, font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=8, pady=2,
            command=lambda: self._sekme_degistir("tab1"),
        ).pack(side="right")
        self.lbl_egitim_veri_ozet = tk.Label(
            ds_kart, text="Veri Kaynağı: Seçilmedi (Sekme 1'den seçin)", bg="#040d18", fg=FG_SUCCESS,
            font=("Segoe UI", 8, "bold"), padx=10, pady=5, anchor="w",
            bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER,
        )
        self.lbl_egitim_veri_ozet.pack(fill="x", pady=(1, 4))
        ver_row = tk.Frame(ds_kart, bg=BG_KART)
        ver_row.pack(fill="x")
        tk.Label(ver_row, text="Kullanılacak Sürüm:", bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8, "bold")).pack(side="left")
        self.cb_egitim_versiyon = ttk.Combobox(
            ver_row, textvariable=self.train_version_var, state="readonly", width=18, font=("Segoe UI", 8, "bold"), style="Evren.TCombobox"
        )
        self.cb_egitim_versiyon.pack(side="left", padx=(6, 10))
        self.cb_egitim_versiyon.bind("<<ComboboxSelected>>", self._on_egitim_versiyon_secildi)
        cfg_kart = tk.Frame(
            sol_cockpit, bg=BG_KART, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER, padx=12, pady=8,
        )
        cfg_kart.grid(row=1, column=0, sticky="nsew", pady=(0, 6))
        cfg_kart.columnconfigure(0, weight=1, uniform="cfg_half")
        cfg_kart.columnconfigure(1, weight=1, uniform="cfg_half")
        cfg_kart.rowconfigure(0, weight=0)
        cfg_kart.rowconfigure(1, weight=1)
        cfg_kart.rowconfigure(2, weight=1)
        cfg_kart.rowconfigure(3, weight=0)
        cfg_kart.rowconfigure(4, weight=0)
        cfg_hdr = tk.Frame(cfg_kart, bg=BG_KART)
        cfg_hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        tk.Label(cfg_hdr, text="🧠  Model & Görev", bg=BG_KART, fg=FG_CYAN, font=("Segoe UI", 10, "bold")).pack(side="left")
        self.btn_model_visibility = tk.Button(
            cfg_hdr,
            text="🌐 Herkese Açık",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=8,
            pady=2,
            command=self._toggle_model_visibility,
        )
        self.btn_model_visibility.pack(side="left", padx=(8, 0))
        hdr_ad_box = tk.Frame(cfg_hdr, bg=BG_KART)
        hdr_ad_box.pack(side="right")
        tk.Label(hdr_ad_box, text="🏷️ Eğitim Adı:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 8, "bold")).pack(side="left", padx=(0, 4))
        tk.Entry(
            hdr_ad_box, textvariable=self.run_name_var, bg=BG_ENTRY, fg=FG_CYAN,
            insertbackground="white", relief="flat", font=("Segoe UI", 9, "bold"),
            bd=1, highlightthickness=1, highlightbackground=BORDER, width=19,
        ).pack(side="left", ipady=2)
        c1_left = tk.Frame(cfg_kart, bg=BG_KART)
        c1_left.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(0, 4))
        c1_left.columnconfigure(0, weight=3)
        c1_left.columnconfigure(1, weight=1)
        tk.Label(c1_left, text="🧠 Model Mimarisi & Boyut:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 8, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 3))
        self.cb_arch = ttk.Combobox(
            c1_left, textvariable=self.train_arch_var,
            values=("yolo11", "yolo26", "yolov10", "yolov9", "yolov8", "rtdetr", "rfdetr", "dfine"),
            state="readonly", width=10, font=("Segoe UI", 9, "bold"), style="Evren.TCombobox",
        )
        self.cb_arch.grid(row=1, column=0, sticky="ew", padx=(0, 4), ipady=3)
        ttk.Combobox(
            c1_left, textvariable=self.train_size_var, values=("n", "s", "m", "l", "x"),
            state="readonly", width=4, font=("Segoe UI", 9, "bold"), style="Evren.TCombobox",
        ).grid(row=1, column=1, sticky="ew", ipady=3)
        c1_right = tk.Frame(cfg_kart, bg=BG_KART)
        c1_right.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(0, 4))
        c1_right.columnconfigure(0, weight=1)
        tk.Label(c1_right, text="📁 Proje Klasörü:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 3))
        self.cb_train_project = ttk.Combobox(c1_right, textvariable=self.train_project_var, state="readonly", font=("Segoe UI", 9), style="Evren.TCombobox")
        self.cb_train_project.pack(fill="x", ipady=3)
        self.cb_train_project.bind("<<ComboboxSelected>>", self._on_train_project_degisti)
        c2_left = tk.Frame(cfg_kart, bg=BG_KART)
        c2_left.grid(row=2, column=0, sticky="nsew", padx=(0, 6), pady=(0, 4))
        c2_left.columnconfigure(0, weight=1)
        tk.Label(c2_left, text="🎯 Görev Türü:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 3))
        self.cb_train_task = ttk.Combobox(
            c2_left, textvariable=self.train_task_var, values=TASK_LIST,
            state="readonly", font=("Segoe UI", 9), style="Evren.TCombobox",
        )
        self.cb_train_task.pack(fill="x", ipady=3)
        self.cb_train_task.bind("<<ComboboxSelected>>", self._on_train_task_degisti)
        c2_right = tk.Frame(cfg_kart, bg=BG_KART)
        c2_right.grid(row=2, column=1, sticky="nsew", padx=(6, 0), pady=(0, 4))
        c2_right.columnconfigure(0, weight=1)
        tk.Label(c2_right, text="🖥️ GPU Donanımı:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 3))
        self.cb_tier = ttk.Combobox(
            c2_right, textvariable=self.train_tier_var, state="readonly",
            font=("Segoe UI", 9, "bold"), style="Evren.TCombobox",
        )
        self.cb_tier.pack(fill="x", ipady=3)
        self.ft_box = tk.Frame(
            cfg_kart, bg="#0b1d2e", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#d97706", padx=8, pady=6,
        )
        self.ft_box.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 4))
        self.ft_box.columnconfigure(0, weight=3)
        self.ft_box.columnconfigure(1, weight=2)
        self.ft_box.columnconfigure(2, weight=0)
        ft_hdr = tk.Frame(self.ft_box, bg="#0b1d2e")
        ft_hdr.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 4))
        tk.Label(
            ft_hdr, text="🔁 Fine-Tuning Baz Model & Sürüm Seçimi",
            bg="#0b1d2e", fg="#fbbf24", font=("Segoe UI", 8, "bold"),
        ).pack(side="left")
        self.lbl_ft_next_ver = tk.Label(
            ft_hdr, text="✨ Yeni Sürüm: v2.0",
            bg="#064e3b", fg="#6ee7b7", font=("Segoe UI", 8, "bold"), padx=6, pady=1,
        )
        self.lbl_ft_next_ver.pack(side="right")
        self.btn_ft_model_sec = tk.Button(
            self.ft_box, text="📁 Baz Model Seçin...  ▾",
            bg="#061220", activebackground="#0e253d",
            fg="#f8fafc", activeforeground="white",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#1e3a5f",
            anchor="w", cursor="hand2", padx=8, pady=4,
            command=self._ft_model_secici_ac,
        )
        self.btn_ft_model_sec.grid(row=1, column=0, sticky="ew", padx=(0, 4))
        self.cb_ft_version = ttk.Combobox(
            self.ft_box, textvariable=self.ft_version_var, state="readonly",
            font=("Segoe UI", 8), style="Evren.TCombobox",
        )
        self.cb_ft_version.grid(row=1, column=1, sticky="ew", padx=(0, 4), ipady=2)
        self.cb_ft_version.bind("<<ComboboxSelected>>", self._on_ft_version_secildi)
        tk.Button(
            self.ft_box, text="🔄", bg="#132d48", activebackground="#1e4268",
            fg="#38bdf8", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=6, pady=2,
            command=lambda: self._ft_modelleri_doldur(force_refresh=True),
        ).grid(row=1, column=2)
        self.ft_box.grid_remove()
        opt_bar = tk.Frame(cfg_kart, bg=BG_KART)
        opt_bar.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        opt_bar.columnconfigure(0, weight=1)
        opt_inner = tk.Frame(opt_bar, bg=BG_KART)
        opt_inner.pack(side="right")
        tk.Checkbutton(
            opt_inner, text="⚡ Öncelikli (+%50)", variable=self.train_priority_var, bg=BG_KART, fg=FG_METIN,
            selectcolor="#0f2942", activebackground=BG_KART, activeforeground=FG_CYAN, font=("Segoe UI", 8, "bold"),
            bd=0, highlightthickness=0, cursor="hand2",
        ).pack(side="left", padx=(0, 14))
        tk.Checkbutton(
            opt_inner, text="💳 Kişisel Kredi", variable=self.train_personal_cr_var, bg=BG_KART, fg=FG_METIN,
            selectcolor="#0f2942", activebackground=BG_KART, activeforeground=FG_CYAN, font=("Segoe UI", 8, "bold"),
            bd=0, highlightthickness=0, cursor="hand2",
        ).pack(side="left")
        self._set_model_visibility(self.train_visibility_var.get() or "public")
        step3_kart = tk.Frame(
            sol_cockpit, bg=BG_KART, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER, padx=12, pady=8,
        )
        step3_kart.grid(row=2, column=0, sticky="nsew")
        step3_kart.columnconfigure(0, weight=1)
        step3_kart.rowconfigure(0, weight=0)
        step3_kart.rowconfigure(1, weight=1)
        step3_kart.rowconfigure(2, weight=1)
        s3_hdr = tk.Frame(step3_kart, bg=BG_KART)
        s3_hdr.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        tk.Label(s3_hdr, text="⚙️  Eğitim Ayarları & Önayarlar", bg=BG_KART, fg=FG_VURGU, font=("Segoe UI", 10, "bold")).pack(side="left")
        self.lbl_step3_badge = tk.Label(s3_hdr, text="", bg=BG_KART, font=("Segoe UI", 8, "bold"))
        self.lbl_step3_badge.pack(side="right")
        pre_frame = tk.Frame(step3_kart, bg=BG_KART)
        pre_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 6))
        pre_frame.columnconfigure((0, 1, 2, 3), weight=1, uniform="pre_pill")
        pre_frame.rowconfigure(0, weight=1)
        pre_frame.columnconfigure((0, 1, 2, 3), weight=1, uniform="pre_pill")
        self._preset_cards = {}
        self._preset_active_key = "balanced"
        preset_items = [
            ("quick", "⚡ 10 Tur", "Hızlı Test", "#0284c7"),
            ("balanced", "⚖️ 100 Tur", "Standart", "#059669"),
            ("quality", "💎 300 Tur", "Yüksek Kalite", "#8b5cf6"),
            ("highres", "🔍 1280px", "Yüksek Çöz.", "#d97706"),
        ]
        def _preset_anim_sec(target_key: str):
            self._preset_active_key = target_key
            if hasattr(self, "lbl_step3_badge") and target_key != "custom":
                self.lbl_step3_badge.config(text="", bg=BG_KART)
            for pk, card_data in self._preset_cards.items():
                is_active = (pk == target_key)
                f = card_data["frame"]
                l_baslik = card_data["lbl_baslik"]
                l_alt = card_data["lbl_alt"]
                accent = card_data["accent"]
                if is_active:
                    colors = ["#163859", "#1d4b78", "#22598e"]
                    def _pulse(step=0, _f=f, _accent=accent):
                        if self._preset_active_key == pk:
                            if step < len(colors):
                                try:
                                    _f.config(bg=colors[step], highlightbackground="#38bdf8")
                                    self.dialog.after(25, lambda: _pulse(step + 1, _f, _accent))
                                except Exception:
                                    pass
                            else:
                                try:
                                    _f.config(bg="#143452", highlightbackground="#00d2ff", highlightthickness=2)
                                except Exception:
                                    pass
                    _pulse()
                    l_baslik.config(bg="#143452", fg="#38bdf8", font=("Segoe UI", 8, "bold"))
                    l_alt.config(bg="#143452", fg="#ffffff", font=("Segoe UI", 8, "bold"))
                else:
                    f.config(bg="#081829", highlightbackground="#162e45", highlightthickness=1)
                    l_baslik.config(bg="#081829", fg="#94a3b8", font=("Segoe UI", 8, "bold"))
                    l_alt.config(bg="#081829", fg="#64748b", font=("Segoe UI", 7))
            if target_key != "custom":
                self._preset_uygula(target_key)
        self._preset_anim_sec = _preset_anim_sec
        for idx, (pkey, baslik, alt, acc_color) in enumerate(preset_items):
            is_init_active = (pkey == self._preset_active_key)
            card_bg = "#143452" if is_init_active else "#081829"
            card_border = "#00d2ff" if is_init_active else "#162e45"
            card_thick = 2 if is_init_active else 1
            p_card = tk.Frame(
                pre_frame, bg=card_bg, bd=0, relief="flat",
                highlightthickness=card_thick, highlightbackground=card_border,
                cursor="hand2", padx=4, pady=5,
            )
            p_card.grid(row=0, column=idx, sticky="nsew", padx=2)
            p_card.columnconfigure(0, weight=1)
            p_card.rowconfigure(0, weight=1)
            p_card.rowconfigure(1, weight=1)
            lbl_b = tk.Label(
                p_card, text=baslik, bg=card_bg,
                fg="#38bdf8" if is_init_active else "#94a3b8",
                font=("Segoe UI", 8, "bold"), cursor="hand2",
            )
            lbl_b.grid(row=0, column=0, sticky="s", pady=(2, 1))
            lbl_a = tk.Label(
                p_card, text=alt, bg=card_bg,
                fg="#ffffff" if is_init_active else "#64748b",
                font=("Segoe UI", 8 if is_init_active else 7, "bold" if is_init_active else "normal"), cursor="hand2",
            )
            lbl_a.grid(row=1, column=0, sticky="n", pady=(1, 2))
            def _on_p_enter(_e, k=pkey, _f=p_card, _lb=lbl_b, _la=lbl_a):
                if self._preset_active_key != k:
                    _f.config(bg="#0d243a", highlightbackground="#38bdf8")
                    _lb.config(bg="#0d243a", fg="#e2e8f0")
                    _la.config(bg="#0d243a", fg="#94a3b8")
            def _on_p_leave(_e, k=pkey, _f=p_card, _lb=lbl_b, _la=lbl_a):
                if self._preset_active_key != k:
                    _f.config(bg="#081829", highlightbackground="#162e45")
                    _lb.config(bg="#081829", fg="#94a3b8")
                    _la.config(bg="#081829", fg="#64748b")
            for w in (p_card, lbl_b, lbl_a):
                w.bind("<Enter>", _on_p_enter)
                w.bind("<Leave>", _on_p_leave)
                w.bind("<Button-1>", lambda _e, k=pkey: _preset_anim_sec(k))
            self._preset_cards[pkey] = {
                "frame": p_card,
                "lbl_baslik": lbl_b,
                "lbl_alt": lbl_a,
                "accent": acc_color,
            }
        param_grid = tk.Frame(
            step3_kart, bg=BG_KUTU, padx=10, pady=8, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        param_grid.grid(row=2, column=0, sticky="nsew", pady=(0, 2))
        param_grid.columnconfigure((0, 1, 2, 3), weight=1, uniform="p4")
        param_grid.rowconfigure(0, weight=1)
        f_p1 = tk.Frame(param_grid, bg=BG_KUTU)
        f_p1.grid(row=0, column=0, sticky="nsew", padx=3)
        f_p1.columnconfigure(0, weight=1)
        f_p1.rowconfigure(0, weight=1)
        f_p1.rowconfigure(1, weight=1)
        tk.Label(f_p1, text="epochs", bg=BG_KUTU, fg=FG_CYAN, font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="sw", pady=(0, 2))
        sp_epochs = tk.Spinbox(
            f_p1, from_=1, to=1000, textvariable=self.hp_epochs,
            bg=BG_ENTRY, fg="white", insertbackground="white",
            buttonbackground="#162e45",
            font=("Segoe UI", 9, "bold"), bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        sp_epochs.grid(row=1, column=0, sticky="new", ipady=3)
        f_p2 = tk.Frame(param_grid, bg=BG_KUTU)
        f_p2.grid(row=0, column=1, sticky="nsew", padx=3)
        f_p2.columnconfigure(0, weight=1)
        f_p2.rowconfigure(0, weight=1)
        f_p2.rowconfigure(1, weight=1)
        tk.Label(f_p2, text="batch", bg=BG_KUTU, fg=FG_CYAN, font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="sw", pady=(0, 2))
        cb_batch = ttk.Combobox(
            f_p2, textvariable=self.hp_batch, values=("16", "32", "64", "128", "-1"),
            state="readonly", font=("Segoe UI", 9, "bold"), style="Evren.TCombobox",
        )
        cb_batch.grid(row=1, column=0, sticky="new", ipady=2)
        f_p3 = tk.Frame(param_grid, bg=BG_KUTU)
        f_p3.grid(row=0, column=2, sticky="nsew", padx=3)
        f_p3.columnconfigure(0, weight=1)
        f_p3.rowconfigure(0, weight=1)
        f_p3.rowconfigure(1, weight=1)
        tk.Label(f_p3, text="imgsz", bg=BG_KUTU, fg=FG_CYAN, font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="sw", pady=(0, 2))
        cb_imgsz = ttk.Combobox(
            f_p3, textvariable=self.hp_imgsz, values=("640", "1280", "960", "480", "320"),
            state="readonly", font=("Segoe UI", 9, "bold"), style="Evren.TCombobox",
        )
        cb_imgsz.grid(row=1, column=0, sticky="new", ipady=2)
        f_p4 = tk.Frame(param_grid, bg=BG_KUTU)
        f_p4.grid(row=0, column=3, sticky="nsew", padx=3)
        f_p4.columnconfigure(0, weight=1)
        f_p4.rowconfigure(0, weight=1)
        f_p4.rowconfigure(1, weight=1)
        tk.Label(f_p4, text="workers", bg=BG_KUTU, fg=FG_CYAN, font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="sw", pady=(0, 2))
        sp_workers = tk.Spinbox(
            f_p4, from_=0, to=32, textvariable=self.hp_vars.get("workers", tk.IntVar(value=8)),
            bg=BG_ENTRY, fg="white", insertbackground="white",
            buttonbackground="#162e45",
            font=("Segoe UI", 9, "bold"), bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        sp_workers.grid(row=1, column=0, sticky="new", ipady=3)
        def _focus_in_spin(event):
            event.widget.config(highlightbackground="#00d2ff", highlightthickness=2)
        def _focus_out_spin(event):
            event.widget.config(highlightbackground=BORDER, highlightthickness=1)
        sp_epochs.bind("<FocusIn>", _focus_in_spin)
        sp_epochs.bind("<FocusOut>", _focus_out_spin)
        sp_workers.bind("<FocusIn>", _focus_in_spin)
        sp_workers.bind("<FocusOut>", _focus_out_spin)
        sag_cockpit = tk.Frame(parent, bg=BG_PANEL)
        sag_cockpit.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        sag_cockpit.columnconfigure(0, weight=1)
        sag_cockpit.rowconfigure(1, weight=1)
        cat_bar = tk.Frame(sag_cockpit, bg=BG_KART, padx=10, pady=7, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        cat_bar.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.hp_search_var = tk.StringVar(value="")
        search_wrap = tk.Frame(
            cat_bar, bg="#040d18", bd=0, relief="flat",
            highlightthickness=1, highlightbackground="#1e3a5f", padx=8, pady=3,
        )
        search_wrap.pack(side="left", fill="x", expand=True, padx=(0, 10))
        tk.Label(search_wrap, text="🔍", bg="#040d18", fg=FG_CYAN, font=("Segoe UI", 9)).pack(side="left", padx=(0, 5))
        self.en_hp_ara = tk.Entry(
            search_wrap, textvariable=self.hp_search_var, bg="#040d18", fg="white",
            insertbackground="white", relief="flat", bd=0, font=("Segoe UI", 9),
        )
        self.en_hp_ara.pack(side="left", fill="x", expand=True)
        btn_hp_ara_temizle = tk.Button(
            search_wrap, text="✕", bg="#040d18", activebackground="#162e45",
            fg="#64748b", activeforeground="white", font=("Segoe UI", 8, "bold"),
            relief="flat", bd=0, cursor="hand2", padx=4, pady=0,
            command=lambda: self.hp_search_var.set(""),
        )
        btn_hp_ara_temizle.pack(side="right")
        self.hp_search_var.trace_add("write", lambda *_: self._on_hp_arama_degisti())
        self.hp_only_modified_var = tk.BooleanVar(value=False)
        self.btn_hp_cats = {}
        def _toggle_degistirilenler():
            yeni = not self.hp_only_modified_var.get()
            self.hp_only_modified_var.set(yeni)
            self._hp_degistirilenler_sayaci_guncelle()
            self._on_hp_arama_degisti()
        self.btn_hp_degistirilenler = tk.Button(
            cat_bar, text="Değiştirilenler (0)", bg="#0b1d30", activebackground="#143252",
            fg="#94a3b8", activeforeground="#ffffff", font=("Segoe UI", 8, "bold"),
            relief="flat", bd=1, highlightthickness=1, highlightbackground="#1a3350",
            cursor="hand2", padx=9, pady=3, command=_toggle_degistirilenler,
        )
        self.btn_hp_degistirilenler.pack(side="left", padx=(0, 8))
        tk.Button(
            cat_bar, text="↺ Varsayılanlar", bg="#162e45", activebackground="#214466",
            fg=FG_METIN, font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self._hp_varsayilanlara_don,
        ).pack(side="right")
        tk.Button(
            cat_bar, text="💾 Kaydet", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self._hp_parametreleri_kaydet,
        ).pack(side="right", padx=(0, 6))
        tk.Button(
            cat_bar, text="📥 Yükle", bg="#0284c7", activebackground="#0369a1",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self._hp_parametreleri_yukle,
        ).pack(side="right", padx=(0, 6))
        hp_outer = tk.Frame(sag_cockpit, bg=BG_PANEL)
        hp_outer.grid(row=1, column=0, sticky="nsew")
        hp_outer.columnconfigure(0, weight=1)
        hp_outer.rowconfigure(0, weight=1)
        hp_canvas = tk.Canvas(hp_outer, bg=BG_PANEL, highlightthickness=0, bd=0)
        hp_canvas.grid(row=0, column=0, sticky="nsew")
        hp_scroll = ttk.Scrollbar(hp_outer, orient="vertical", command=hp_canvas.yview)
        hp_scroll.grid(row=0, column=1, sticky="ns")
        hp_canvas.configure(yscrollcommand=hp_scroll.set)
        self.hp_inner = tk.Frame(hp_canvas, bg=BG_PANEL)
        self._hp_win_id = hp_canvas.create_window((0, 0), window=self.hp_inner, anchor="nw")
        hp_canvas.bind("<Configure>", lambda e: hp_canvas.itemconfigure(self._hp_win_id, width=e.width))
        self.hp_inner.bind("<Configure>", lambda _e: hp_canvas.configure(scrollregion=hp_canvas.bbox("all")))
        tuval_tekerlek_bagla(hp_canvas, adim_piksel=64)
        self.hp_inner.columnconfigure(0, weight=1)
        self._hp_cards = {}
        self._hp_group_frames = {}
        self._hp_group_grids = {}
        sol_temel_keys = {"epochs", "batch", "imgsz", "workers", "arch", "size"}
        sakin_pal = {
            "card_bg": "#06111e",
            "inner_bg": "#081626",
            "border": "#14273e",
            "title_fg": "#cbd5e1",
            "grp_fg": "#7dd3fc",
        }
        for grp_idx, (grp_key, grp_title) in enumerate(EVREN_PARAM_GROUPS):
            specs = [s for s in EVREN_PARAM_SPECS if s["group"] == grp_key and s["key"] not in sol_temel_keys]
            if not specs:
                continue
            grp_card = tk.Frame(
                self.hp_inner, bg=sakin_pal["card_bg"], padx=10, pady=8, bd=1, relief="flat",
                highlightthickness=1, highlightbackground=sakin_pal["border"],
            )
            grp_card.grid(row=grp_idx, column=0, sticky="ew", pady=(0, 6))
            grp_card.columnconfigure(0, weight=1)
            grp_hdr = tk.Frame(grp_card, bg=sakin_pal["card_bg"])
            grp_hdr.grid(row=0, column=0, sticky="ew", pady=(0, 6))
            tk.Label(
                grp_hdr, text=grp_title, bg=sakin_pal["card_bg"], fg=sakin_pal["grp_fg"],
                font=("Segoe UI", 9, "bold"),
            ).pack(anchor="w")
            tk.Frame(grp_hdr, bg="#13263d", height=1).pack(fill="x", pady=(4, 0))
            grp_grid = tk.Frame(grp_card, bg=sakin_pal["card_bg"])
            grp_grid.grid(row=1, column=0, sticky="ew")
            grp_grid.columnconfigure((0, 1), weight=1, uniform="evren_hp_col2")
            for idx, spec in enumerate(specs):
                r_i = idx // 2
                c_i = idx % 2
                shade = {
                    "inner_bg": sakin_pal["inner_bg"],
                    "border": sakin_pal["border"],
                    "title_fg": sakin_pal["title_fg"],
                }
                self._hp_kart_olustur(grp_grid, spec, row=r_i, col=c_i, shade=shade)
            self._hp_group_frames[grp_key] = grp_card
            self._hp_group_grids[grp_key] = grp_grid
        act_box = tk.Frame(sag_cockpit, bg=BG_KART, padx=12, pady=10, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        act_box.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        act_box.columnconfigure(0, weight=1)
        self.exp_ready_banner = tk.Frame(
            act_box, bg="#06281e", padx=10, pady=6, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#10b981",
        )
        self.exp_ready_banner.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.exp_ready_banner.columnconfigure(0, weight=1)
        self.lbl_exp_ready = tk.Label(
            self.exp_ready_banner, text="", bg="#06281e", fg="#34d399",
            font=("Segoe UI", 8, "bold"), anchor="w",
        )
        self.lbl_exp_ready.grid(row=0, column=0, sticky="ew")
        tk.Button(
            self.exp_ready_banner, text="✕ İptal", bg="#162e45", activebackground="#7f1d1d",
            fg=FG_METIN, font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=8, pady=2, command=lambda: self._deney_parametresi_sec("", user_triggered=False),
        ).grid(row=0, column=1, sticky="e", padx=(6, 0))
        self.exp_ready_banner.grid_remove()
        act_row = tk.Frame(act_box, bg=BG_KART)
        act_row.grid(row=1, column=0, sticky="ew")
        act_row.columnconfigure(0, weight=1)
        self.lbl_dry_run = tk.Label(
            act_row, text="Tahmini Maliyet: -", bg=BG_KART, fg=FG_CYAN,
            font=("Segoe UI", 9, "bold"), anchor="w", wraplength=260, justify="left",
        )
        self.lbl_dry_run.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        tk.Button(
            act_row, text="🧮 Maliyet Hesapla", bg="#1e3a5f", activebackground="#2b5285",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=14, pady=8,
            command=self._dry_run_hesapla,
        ).grid(row=0, column=1, sticky="e", padx=(0, 6))
        self.btn_start_train = tk.Button(
            act_row, text="BAŞLAT", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 10, "bold"), relief="flat", bd=0, cursor="hand2", padx=18, pady=8,
            command=self._tekli_egitim_baslat,
        )
        self.btn_start_train.grid(row=0, column=2, sticky="e")
    def _s2_alt_degistir(self, hedef: str):
        if hedef == "s2_isler":
            self._sekme_degistir("tab3")
        else:
            self._sekme_degistir("tab2")
    def _hp_kategori_sec(self, secilen_g: str):
        for g_key, btn in getattr(self, "btn_hp_cats", {}).items():
            aktif = (g_key == secilen_g)
            btn.config(
                bg="#0d253f" if aktif else "#081526",
                fg=FG_CYAN if aktif else FG_MUTED,
            )
        if hasattr(self, "cb_hp_cat_sec"):
            rev_map = {
                "all": "Tümü (Tüm Parametreler)",
                "optimizer": "⚡ Optimizer & Öğrenme Hızı (LR)",
                "kayip": "🎯 Kayıp Fonksiyonu (Loss)",
                "aug_renk": "🎨 Veri Artırma — Renk (HSV)",
                "aug_geo": "📐 Veri Artırma — Geometri)",
                "aug_mix": "🧩 Veri Artırma — Karıştırma",
                "onislem": "🗂️ Ön İşleme & Veri Kontrolü",
                "temel": "🎛️ Temel Eğitim & Mimari",
            }
            if secilen_g in rev_map:
                try:
                    self.cb_hp_cat_sec.set(rev_map[secilen_g])
                except Exception:
                    pass
        for g_key, frame in getattr(self, "_hp_group_frames", {}).items():
            if secilen_g == "all" or g_key == secilen_g:
                frame.grid()
            else:
                frame.grid_remove()
    def _hp_kart_olustur(self, parent: tk.Frame, spec: Dict[str, Any], row: int, col: int, shade: Optional[Dict[str, str]] = None):
        key = spec["key"]
        var = self.hp_vars[key]
        box_bg = shade["inner_bg"] if shade else "#081626"
        box_border = shade["border"] if shade else "#14273e"
        title_fg = shade["title_fg"] if shade else "#cbd5e1"
        card = tk.Frame(
            parent, bg=box_bg, bd=0, relief="flat",
            highlightthickness=1, highlightbackground=box_border, cursor="hand2",
        )
        card.grid(row=row, column=col, sticky="nsew", padx=4, pady=4)
        card.columnconfigure(1, weight=1)
        card.rowconfigure(0, weight=1)
        accent_bar = tk.Frame(card, bg=box_bg, width=3)
        accent_bar.grid(row=0, column=0, sticky="ns")
        accent_bar.grid_propagate(False)
        inner = tk.Frame(card, bg=box_bg, padx=9, pady=7)
        inner.grid(row=0, column=1, sticky="nsew")
        inner.columnconfigure(0, weight=1)
        hdr = tk.Frame(inner, bg=box_bg)
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        hdr.columnconfigure(0, weight=1)
        lbl_title = tk.Label(
            hdr, text=key, bg=box_bg, fg=title_fg,
            font=("Segoe UI", 9, "bold"), anchor="w", cursor="hand2",
        )
        lbl_title.grid(row=0, column=0, sticky="w")
        def _tek_param_sifirla(k=key, s=spec):
            v = self.hp_vars.get(k)
            if v is not None:
                d = self._aktif_hp_varsayilan_getir(k)
                try:
                    if s.get("type") == "bool":
                        v.set(bool(d))
                    elif s.get("type") in ("int", "int_combo"):
                        v.set(int(float(d)))
                    elif s.get("type") == "float":
                        v.set(float(d))
                    else:
                        v.set(str(d))
                except Exception:
                    pass
        btn_reset = tk.Button(
            hdr, text="↺", bg=box_bg, activebackground="#162e45",
            fg="#64748b", activeforeground="#38bdf8", font=("Segoe UI", 8, "bold"),
            relief="flat", bd=0, cursor="hand2", padx=4, pady=0,
            command=_tek_param_sifirla,
        )
        btn_reset.grid(row=0, column=1, sticky="e", padx=(0, 2))
        btn_reset.grid_remove()
        btn_pick = tk.Button(
            hdr, text="🧪 Deney", bg="#0e2a47", activebackground="#059669",
            fg="#7dd3fc", font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=7, pady=1,
            command=lambda k=key: self._deney_parametresi_sec(k),
        )
        btn_pick.grid(row=0, column=2, sticky="e")
        btn_pick.grid_remove()
        ptype = spec["type"]
        if ptype == "bool":
            ctrl = tk.Checkbutton(
                inner, text="Enabled (True)", variable=var, bg=box_bg, fg=FG_METIN,
                selectcolor=BG_ENTRY, activebackground=box_bg, activeforeground="#38bdf8",
                font=("Segoe UI", 8), anchor="w", bd=0, highlightthickness=0, cursor="hand2",
            )
            ctrl.grid(row=1, column=0, sticky="ew")
        elif ptype in ("choice", "cache", "size", "arch"):
            ctrl = ttk.Combobox(
                inner, textvariable=var, values=spec["choices"], state="readonly",
                font=("Segoe UI", 9), style="Evren.TCombobox",
            )
            ctrl.grid(row=1, column=0, sticky="ew")
        elif ptype == "int_combo":
            ctrl = ttk.Combobox(
                inner, textvariable=var, values=spec["choices"],
                font=("Segoe UI", 9), style="Evren.TCombobox",
            )
            ctrl.grid(row=1, column=0, sticky="ew")
        elif ptype == "int":
            ctrl = tk.Spinbox(
                inner, from_=spec["min"], to=spec["max"], textvariable=var,
                bg=BG_ENTRY, fg="white", buttonbackground="#162e45",
                font=("Segoe UI", 9), bd=1, highlightthickness=1, highlightbackground=BORDER,
            )
            ctrl.grid(row=1, column=0, sticky="ew", ipady=2)
        else:
            ctrl = tk.Entry(
                inner, textvariable=var, bg=BG_ENTRY, fg="white", insertbackground="white",
                relief="flat", font=("Segoe UI", 9), bd=1,
                highlightthickness=1, highlightbackground=BORDER,
            )
            ctrl.grid(row=1, column=0, sticky="ew", ipady=3)
        def _on_enter(_e, k=key):
            if k in getattr(self, "_hp_sari_kartlar", set()):
                return
            aktif = (self.sweep_param_key_var.get() == k)
            if not aktif:
                card.config(highlightbackground="#254c73")
                btn_pick.config(text="🧪", bg="#0e2a47", fg="#7dd3fc")
                btn_pick.grid()
        def _on_leave(_e, k=key):
            if k in getattr(self, "_hp_sari_kartlar", set()):
                return
            aktif = (self.sweep_param_key_var.get() == k)
            if not aktif:
                self._hp_kart_vurgu_guncelle(k)
                btn_pick.grid_remove()
        for w in (card, inner, hdr, lbl_title):
            w.bind("<Enter>", _on_enter)
            w.bind("<Leave>", _on_leave)
            w.bind("<Button-1>", lambda _e, k=key: self._deney_parametresi_sec(k))
        self._hp_cards[key] = {
            "card": card,
            "inner": inner,
            "accent_bar": accent_bar,
            "hdr": hdr,
            "title": lbl_title,
            "btn": btn_pick,
            "btn_reset": btn_reset,
            "ctrl": ctrl,
            "type": ptype,
            "spec": spec,
            "default_bg": box_bg,
            "default_border": box_border,
            "default_title_fg": title_fg,
            "is_modified": False,
        }
        try:
            var.trace_add("write", lambda *_a, k=key: self._hp_kart_vurgu_guncelle(k))
            self._hp_kart_vurgu_guncelle(key)
        except Exception:
            pass
    def _hp_degistirilenler_sayaci_guncelle(self):
        """Üst bardaki 'Değiştirilenler (N)' filtre butonunun sayacını ve görünümünü günceller."""
        if not hasattr(self, "btn_hp_degistirilenler") or not self.btn_hp_degistirilenler.winfo_exists():
            return
        degisen_sayisi = sum(1 for r in self._hp_cards.values() if r.get("is_modified"))
        aktif = bool(getattr(self, "hp_only_modified_var", None) and self.hp_only_modified_var.get())
        self.btn_hp_degistirilenler.config(
            text=f"Değiştirilenler ({degisen_sayisi})",
            bg="#0c3a5e" if aktif else "#0b1d30",
            fg="#38bdf8" if (aktif or degisen_sayisi > 0) else "#94a3b8",
            highlightbackground="#38bdf8" if aktif else "#1a3350",
        )
    def _aktif_hp_varsayilan_getir(self, key: str) -> Any:
        """Aktif modun veya dışarıdan yüklenen setin ilgili parametre için varsayılan değerini döndürür."""
        aktif_map = getattr(self, "_aktif_hp_varsayilanlar", None)
        if isinstance(aktif_map, dict) and key in aktif_map:
            return aktif_map[key]
        return EVREN_SPEC_BY_KEY.get(key, {}).get("default")
    def _hp_kart_vurgu_guncelle(self, key: str):
        """Parametre değeri aktif varsayılandan farklıysa sol kenarda ince cyan şerit + ↺ sıfırla ikonu gösterir."""
        refs = self._hp_cards.get(key)
        if not refs:
            return
        spec = refs.get("spec") or EVREN_SPEC_BY_KEY.get(key, {})
        default_val = self._aktif_hp_varsayilan_getir(key)
        var = self.hp_vars.get(key)
        if var is None:
            return
        try:
            cur_val = var.get()
            if spec.get("type") == "float":
                is_diff = abs(float(cur_val) - float(default_val)) > 1e-9
            elif spec.get("type") in ("int", "int_combo"):
                is_diff = int(float(cur_val)) != int(float(default_val))
            elif spec.get("type") == "bool":
                is_diff = bool(cur_val) != bool(default_val)
            else:
                is_diff = str(cur_val).strip() != str(default_val).strip()
        except Exception:
            is_diff = False
        refs["is_modified"] = is_diff
        self._hp_degistirilenler_sayaci_guncelle()
        if key in getattr(self, "_hp_sari_kartlar", set()):
            return
        if self.sweep_param_key_var.get() == key:
            return
        accent = refs.get("accent_bar")
        btn_reset = refs.get("btn_reset")
        if is_diff:
            refs["card"].config(highlightbackground="#1e4976", highlightthickness=1)
            if accent:
                accent.config(bg="#38bdf8")
            refs["title"].config(text=key, fg="#ffffff")
            if btn_reset:
                btn_reset.grid()
        else:
            refs["card"].config(highlightbackground=refs["default_border"], highlightthickness=1)
            if accent:
                accent.config(bg=refs["default_bg"])
            refs["title"].config(text=key, fg=refs["default_title_fg"])
            if btn_reset:
                btn_reset.grid_remove()
    def _on_hp_arama_degisti(self):
        """Sağ paneldeki arama çubuğu ve 'Değiştirilenler' filtresine göre parametreleri anlık süzer."""
        q = (self.hp_search_var.get() if hasattr(self, "hp_search_var") else "").strip().lower()
        only_mod = bool(getattr(self, "hp_only_modified_var", None) and self.hp_only_modified_var.get())
        sol_temel_keys = {"epochs", "batch", "imgsz", "workers", "arch", "size"}
        for grp_key, _grp_title in EVREN_PARAM_GROUPS:
            grp_frame = self._hp_group_frames.get(grp_key)
            if not grp_frame:
                continue
            specs = [s for s in EVREN_PARAM_SPECS if s["group"] == grp_key and s["key"] not in sol_temel_keys]
            visible_specs = []
            for spec in specs:
                k = spec["key"]
                lbl = str(spec.get("label", "")).lower()
                refs = self._hp_cards.get(k)
                mod_ok = (not only_mod) or bool(refs and refs.get("is_modified"))
                q_ok = (not q) or (q in k.lower()) or (q in lbl)
                if mod_ok and q_ok:
                    visible_specs.append(spec)
                else:
                    if refs:
                        refs["card"].grid_remove()
            if not visible_specs:
                grp_frame.grid_remove()
            else:
                grp_frame.grid()
                for idx, spec in enumerate(visible_specs):
                    refs = self._hp_cards.get(spec["key"])
                    if refs:
                        refs["card"].grid(row=idx // 2, column=idx % 2, sticky="nsew", padx=4, pady=4)
    def _hp_kartlari_guncelle(self, active_key: str):
        for k, refs in self._hp_cards.items():
            aktif = bool(active_key) and k == active_key
            if not aktif and k in getattr(self, "_hp_sari_kartlar", set()):
                continue
            def_bg = refs.get("default_bg", BG_KUTU)
            def_border = refs.get("default_border", BORDER)
            def_title = refs.get("default_title_fg", FG_CYAN)
            bg = "#06281e" if aktif else def_bg
            border = "#10b981" if aktif else def_border
            refs["card"].config(bg=bg, highlightbackground=border, highlightthickness=2 if aktif else 1)
            refs["hdr"].config(bg=bg)
            refs["title"].config(bg=bg, fg="#34d399" if aktif else def_title)
            if aktif:
                refs["btn"].config(
                    text="✓ SEÇİLİ",
                    bg="#10b981",
                    fg="#03140e",
                )
                refs["btn"].grid()
            else:
                refs["btn"].config(
                    text="🧪",
                    bg="#0e2a47",
                    fg=def_title,
                )
                refs["btn"].grid_remove()
            if refs["type"] == "bool":
                refs["ctrl"].config(bg=bg, activebackground=bg)
    def _egitim_buton_durumu_guncelle(self):
        if not hasattr(self, "btn_start_train"):
            return
        param = self.sweep_param_key_var.get().strip()
        vals = self._parse_sweep_values(self.sweep_values_var.get()) if param else []
        if param and vals:
            spec = EVREN_SPEC_BY_KEY.get(param, {"label": param})
            exp_ad = self.exp_name_var.get().strip() or f"Deney-{param}"
            self.btn_start_train.config(
                text=f"🧪 Deneyi Başlat ({len(vals)} Model · {param})",
                bg="#059669",
            )
            if hasattr(self, "exp_ready_banner"):
                self.lbl_exp_ready.config(
                    text=f"🧪 AKTİF DENEY HAZIR: '{exp_ad}'  ·  Kıyaslanan: {spec['label']} ({' vs '.join(vals)})  ·  Diğer tüm hiperparametreler sabit"
                )
                self.exp_ready_banner.grid()
        else:
            self.btn_start_train.config(
                text="BAŞLAT",
                bg="#059669",
            )
            if hasattr(self, "exp_ready_banner"):
                self.exp_ready_banner.grid_remove()
    def _hp_varsayilanlara_don(self):
        self._hp_tum_sarilari_temizle()
        for spec in EVREN_PARAM_SPECS:
            k = spec["key"]
            if k in ("size", "arch"):
                continue
            d = self._aktif_hp_varsayilan_getir(k)
            try:
                if spec["type"] == "bool":
                    self.hp_vars[k].set(bool(d))
                elif spec["type"] in ("int", "int_combo"):
                    self.hp_vars[k].set(int(float(d)))
                elif spec["type"] == "float":
                    self.hp_vars[k].set(float(d))
                else:
                    self.hp_vars[k].set(str(d))
            except Exception:
                self.hp_vars[k].set(spec["default"])
        kaynak = getattr(self, "_aktif_varsayilan_kaynak", "EVREN")
        self._log_ekle(f"Tüm hiperparametreler '{kaynak}' varsayılanlarına sıfırlandı.")
    def _hp_onayla_ve_don(self):
        self._egitim_ozetini_guncelle()
        self._s2_alt_degistir("s2_egitim")
        self._log_ekle("Hiperparametre ayarları onaylandı.")
    def _hp_sari_vurgula(self, key: str):
        """Eksik veya değeri girilmemiş parametre kartını sarı (uyarı) ile vurgular."""
        if key not in self._hp_cards:
            return
        self._hp_sari_kartlar.add(key)
        c = self._hp_cards[key]
        yellow_border = "#eab308"
        yellow_bg = "#2e2004"
        yellow_title = "#fde047"
        c["card"].config(bg=yellow_bg, highlightbackground=yellow_border, highlightthickness=2)
        c["hdr"].config(bg=yellow_bg)
        c["title"].config(bg=yellow_bg, fg=yellow_title, text=f"⚠️ {key}")
        if c["type"] == "bool":
            try:
                c["ctrl"].config(bg=yellow_bg, activebackground=yellow_bg)
            except Exception:
                pass
        def _temizle_cb(_e=None, k=key):
            self._hp_sari_temizle(k)
        for w in (c["card"], c["hdr"], c["title"], c["ctrl"]):
            try:
                w.bind("<FocusIn>", _temizle_cb, add="+")
                w.bind("<Button-1>", _temizle_cb, add="+")
                w.bind("<KeyRelease>", _temizle_cb, add="+")
            except Exception:
                pass
    def _hp_sari_temizle(self, key: str):
        """Belirtilen kartın sarı vurgusunu kaldırıp normal temaya döndürür."""
        if key in self._hp_sari_kartlar:
            self._hp_sari_kartlar.discard(key)
        if key not in self._hp_cards:
            return
        c = self._hp_cards[key]
        def_bg = c.get("default_bg", BG_KUTU)
        def_border = c.get("default_border", BORDER)
        def_title = c.get("default_title_fg", FG_CYAN)
        if self.sweep_param_key_var.get() == key:
            self._hp_kartlari_guncelle(key)
            return
        c["card"].config(bg=def_bg, highlightbackground=def_border, highlightthickness=1)
        c["hdr"].config(bg=def_bg)
        c["title"].config(bg=def_bg, fg=def_title, text=key)
        if c["type"] == "bool":
            try:
                c["ctrl"].config(bg=def_bg, activebackground=def_bg)
            except Exception:
                pass
    def _hp_tum_sarilari_temizle(self):
        """Tüm sarı vurgulanmış kartları temizler."""
        for k in list(self._hp_sari_kartlar):
            self._hp_sari_temizle(k)
        self._hp_sari_kartlar.clear()
    def _hp_parametreleri_kaydet(self):
        """Tüm mevcut hiperparametreleri renkli Excel (.xlsx), CSV, TXT veya JSON dosyası olarak dışa aktarır."""
        dosya = filedialog.asksaveasfilename(
            parent=self.dialog,
            title="Hiperparametreleri Kaydet (Excel / CSV / JSON)",
            defaultextension=".xlsx",
            filetypes=[
                ("Excel Çalışma Kitabı (*.xlsx)", "*.xlsx"),
                ("CSV Dosyası (*.csv)", "*.csv"),
                ("JSON Dosyası (*.json)", "*.json"),
                ("Metin Dosyası (*.txt)", "*.txt"),
                ("Tüm Dosyalar (*.*)", "*.*"),
            ],
            initialfile="evren_hiperparametreler.xlsx",
        )
        if not dosya:
            return
        uzanti = Path(dosya).suffix.lower()
        try:
            cur_hp = {}
            for spec in EVREN_PARAM_SPECS:
                k = spec["key"]
                v = self.hp_vars[k].get() if k in self.hp_vars else spec.get("default", "")
                cur_hp[k] = v
            meta = {
                "run_name": self.train_name_var.get().strip() or "ModelGen-X",
                "architecture": self.train_arch_var.get() or "yolo11",
                "project_name": self.train_project_var.get() or "-",
                "dataset_name": self.train_ds_ver_var.get() or "-",
                "status": "Eğitim Öncesi Yapılandırma",
                "tarih": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            if uzanti == ".xlsx":
                hiperparametreleri_excel_kaydet(dosya, cur_hp, metadata=meta)
            elif uzanti == ".json":
                with open(dosya, "w", encoding="utf-8") as f:
                    json.dump(cur_hp, f, indent=4, ensure_ascii=False)
            elif uzanti == ".txt":
                with open(dosya, "w", encoding="utf-8") as f:
                    f.write("# ============================================================\n")
                    f.write("# EVREN AI Platformu - Model Eğitim Hiperparametreleri\n")
                    f.write(f"# Dışa Aktarma Tarihi: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write("# Format: parametre = deger\n")
                    f.write("# ============================================================\n\n")
                    current_group = None
                    for spec in EVREN_PARAM_SPECS:
                        grp = spec.get("group", "diger")
                        if grp != current_group:
                            current_group = grp
                            f.write(f"\n# --- {grp.upper()} ---\n")
                        k = spec["key"]
                        v = self.hp_vars[k].get() if k in self.hp_vars else spec.get("default", "")
                        f.write(f"{k} = {v}\n")
            else:
                with open(dosya, "w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.writer(f, delimiter=";")
                    writer.writerow(["Parametre Kodu", "Parametre Adı", "Değer", "Varsayılan Değer", "Kategori", "Açıklama"])
                    grp_title_map = dict(EVREN_PARAM_GROUPS)
                    for spec in EVREN_PARAM_SPECS:
                        k = spec["key"]
                        v = self.hp_vars[k].get() if k in self.hp_vars else spec.get("default", "")
                        d = spec.get("default", "")
                        grp_code = spec.get("group", "")
                        grp_name = grp_title_map.get(grp_code, grp_code)
                        lbl = spec.get("label", "")
                        tip = spec.get("type", "")
                        ornek = spec.get("example", "")
                        desc_parts = [f"Tür: {tip}"]
                        if ornek:
                            desc_parts.append(f"Örnek: {ornek}")
                        aciklama = " | ".join(desc_parts)
                        writer.writerow([k, lbl, v, d, grp_name, aciklama])
            self._log_ekle(f"Hiperparametreler başarıyla kaydedildi: {Path(dosya).name}")
            messagebox.showinfo(
                "Kaydedildi",
                f"Tüm hiperparametreler ({len(EVREN_PARAM_SPECS)} adet) başarıyla dışa aktarıldı:\n\n{dosya}",
                parent=self.dialog,
            )
        except Exception as e:
            self._log_ekle(f"Hiperparametre kaydetme hatası: {e}")
            messagebox.showerror("Kayıt Hatası", f"Dosya kaydedilemedi:\n{e}", parent=self.dialog)
    def _egitim_seceneklerini_doldur(self):
        proje_adlari = [p["name"] for p in self._projects]
        self.cb_train_project.configure(values=proje_adlari)
        if proje_adlari and not self.train_project_var.get():
            self.train_project_var.set(proje_adlari[0])
        filtre_projeler = ["Tüm Projeler"] + proje_adlari
        self.cb_job_project.configure(values=filtre_projeler)
        if hasattr(self, "cb_ds_proje"):
            self.cb_ds_proje.configure(values=filtre_projeler)
        if hasattr(self, "cb_exp_project"):
            self.cb_exp_project.configure(values=filtre_projeler)
        tier_labels = [
            f"{t['display_name']} ({t['cr_per_hour']} CR/sa)"
            for t in self._compute_tiers
        ]
        self.cb_tier.configure(values=tier_labels)
        if tier_labels and not self.train_tier_var.get():
            self.train_tier_var.set(tier_labels[0])
        self._yukle_proje_seceneklerini_doldur()
        if self.upload_hedef_mod_var.get() == "existing":
            self._on_yukle_proje_secildi()
        self._egitim_ozetini_guncelle()
    def _egitim_ozetini_guncelle(self):
        ds = next((d for d in self._datasets if d["id"] == self._selected_dataset_id), None)
        ver = next((v for v in self._versions if v["id"] == self._selected_version_id), None)
        if not ds:
            self.lbl_egitim_veri_ozet.config(text="Veri Kaynağı: Seçilmedi (Sekme 1'den seçin)", fg=FG_DANGER)
            return
        if ver:
            self.lbl_egitim_veri_ozet.config(
                text=f"Veri Kaynağı: {ds['name']}  /  {ver.get('version_tag', 'v1.0')}  ({ver.get('item_count', ds.get('item_count', 0)):,} görsel)",
                fg=FG_SUCCESS,
            )
        else:
            self.lbl_egitim_veri_ozet.config(
                text=f"Veri Kaynağı: {ds['name']} (Sürüm Hazırlanıyor... · {ds.get('item_count', 0):,} görsel)",
                fg=FG_CYAN,
            )
    def _preset_uygula(self, key: str):
        hp = None
        for p in self._presets:
            if p.get("key") == key:
                hp = p.get("hyperparams", {})
                break
        if hp is None:
            hp = BUILTIN_PRESETS.get(key, BUILTIN_PRESETS["balanced"])
        self._hp_tum_sarilari_temizle()
        for spec in EVREN_PARAM_SPECS:
            sk = spec["key"]
            if sk not in self.hp_vars or sk in ("size", "arch"):
                continue
            self.hp_vars[sk].set(spec["default"])
        for k, val in hp.items():
            if k not in self.hp_vars or k in ("size", "arch", "display_name"):
                continue
            spec = EVREN_SPEC_BY_KEY.get(k)
            if not spec:
                continue
            if k == "optimizer":
                opt_val = str(val)
                self.hp_vars[k].set("Otomatik" if opt_val == "auto" else opt_val)
            elif k == "cache":
                lbl = "RAM" if (val is True or val == "ram") else ("Kapalı" if (val is False or val == "false") else "Disk (NVMe)")
                self.hp_vars[k].set(lbl)
            elif spec["type"] in ("int", "int_combo"):
                self.hp_vars[k].set(int(val))
            elif spec["type"] == "float":
                self.hp_vars[k].set(float(val))
            elif spec["type"] == "bool":
                self.hp_vars[k].set(bool(val))
            else:
                self.hp_vars[k].set(str(val))
        preset_ad = TR_PRESET_AD.get(key, key)
        self._aktif_varsayilanlari_guncelle(preset_ad)
        self.lbl_dry_run.config(
            text=f"✓ '{preset_ad}' önayarı uygulandı",
            fg=FG_CYAN,
        )
    @staticmethod
    def _hp_deger_donustur(spec: Dict[str, Any], raw_val: Any) -> Any:
        ptype = spec["type"]
        key = spec["key"]
        if ptype in ("int", "int_combo"):
            return int(float(raw_val))
        if ptype == "float":
            return float(raw_val)
        if ptype == "bool":
            if isinstance(raw_val, bool):
                return raw_val
            return str(raw_val).strip().lower() in ("true", "1", "evet", "acik", "açık", "yes", "on")
        if ptype == "cache":
            if isinstance(raw_val, bool):
                return raw_val
            sval = str(raw_val).strip()
            low = sval.lower()
            if low in ("ram", "true"):
                return True
            if low in ("false", "kapalı", "kapali"):
                return False
            if low in ("disk", "nvme", "disk (nvme)"):
                return "disk"
            return TR_CACHE.get(sval, "disk")
        if ptype == "choice" and key == "optimizer":
            sval = str(raw_val).strip()
            return TR_OPT.get(sval, sval)
        if ptype == "tags":
            if isinstance(raw_val, list):
                return [str(x).strip() for x in raw_val if str(x).strip()]
            return [t.strip() for t in str(raw_val).split(",") if t.strip()]
        return str(raw_val).strip()
    def _on_train_task_degisti(self, _e=None):
        """Görev Türü 'Fine-Tuning' seçildiğinde baz model seçicisini açar; diğerlerinde gizler."""
        if not hasattr(self, "ft_box"):
            return
        if self.train_task_var.get().strip() == "Fine-Tuning":
            self.ft_box.grid()
            self._ft_modelleri_doldur()
        else:
            self.ft_box.grid_remove()
    def _egitim_payload_olustur(
        self,
        override_param: Optional[str] = None,
        override_val: Any = None,
        experiment_id: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        arch_base = self.train_arch_var.get().strip()
        size = self.train_size_var.get().strip()
        raw_task = self.train_task_var.get().strip()
        is_fine_tune = (raw_task == "Fine-Tuning")
        task = self._ft_base_task if is_fine_tune else TR_TASK.get(raw_task, raw_task)
        if override_param == "size":
            size = str(override_val).strip()
        elif override_param == "arch":
            arch_base = str(override_val).strip()
        is_ultra = arch_base not in ("rtdetr", "rfdetr", "dfine", "sybil")
        task_suffix = {"detect": "", "segment": "-seg", "classify": "-cls", "pose": "-pose", "obb": "-obb"}.get(task, "")
        if not is_ultra:
            architecture = arch_base if arch_base == "sybil" else f"{arch_base}-{size}"
        else:
            for s_char in ("n", "s", "m", "l", "x"):
                if arch_base.endswith(s_char) and len(arch_base) > 2 and arch_base[:-1] in ("yolo11", "yolo26", "yolov10", "yolov9", "yolov8"):
                    arch_base = arch_base[:-1]
                    size = s_char
                    break
            architecture = f"{arch_base}{size}{task_suffix}"
        base_run_name = self.run_name_var.get().strip() or architecture
        hyperparams: Dict[str, Any] = {
            "run_name": base_run_name,
            "task": task,
        }
        if is_fine_tune:
            hyperparams["fine_tune"] = True
            hyperparams["target_version"] = self._ft_next_ver_str
        classify_omit = {"box", "dfl", "mosaic", "copy_paste", "perspective", "shear", "target_steps", "close_mosaic"}
        for spec in EVREN_PARAM_SPECS:
            k = spec["key"]
            if k in ("size", "arch", "target_steps"):
                continue
            if spec.get("non_ultra") and is_ultra:
                continue
            if spec.get("task_only") and spec["task_only"] != task:
                continue
            if task == "classify" and k in classify_omit:
                continue
            val = self._hp_deger_donustur(spec, self.hp_vars[k].get())
            if k == "tags":
                if val:
                    hyperparams["tags"] = val
            else:
                hyperparams[k] = val
        if override_param:
            if override_param not in ("size", "arch", "target_steps"):
                spec = EVREN_SPEC_BY_KEY.get(override_param, {"key": override_param, "type": "str"})
                hyperparams[override_param] = self._hp_deger_donustur(spec, override_val)
            clean_v = str(override_val).strip().replace(" ", "_")
            hyperparams["run_name"] = f"{base_run_name}_{override_param}_{clean_v}"
        if len(hyperparams) > 50:
            for opt_key in ("tags", "dropout", "shear", "perspective", "label_smoothing", "freeze"):
                if opt_key in hyperparams and len(hyperparams) > 50:
                    val = hyperparams[opt_key]
                    if val in (0, 0.0, "", False, None, []):
                        del hyperparams[opt_key]
        vis = self.train_visibility_var.get().strip() or "private"
        payload: Dict[str, Any] = {
            "architecture": architecture,
            "compute_tier_id": self._secili_tier_id_bul(),
            "hyperparams": hyperparams,
            "visibility": vis,
            "is_priority": bool(self.train_priority_var.get()),
            "use_personal_credit": bool(self.train_personal_cr_var.get()),
        }
        if description:
            payload["description"] = description
            payload["notes"] = description
        if is_fine_tune and self._ft_base_version_id:
            payload["base_model_version_id"] = self._ft_base_version_id
        if experiment_id:
            payload["experiment_id"] = experiment_id
        if self._selected_version_id:
            payload["dataset_version_id"] = self._selected_version_id
        elif self._selected_dataset_id:
            payload["dataset_id"] = self._selected_dataset_id
        return payload
    def _egitim_aciklama_sor_diyalogu(self) -> Tuple[bool, str]:
        """Model eğitimi başlatılırken kullanıcıya açıklama eklemek isteyip istemediğini sorar.
        Kullanıcı isteği: Varsayılan olarak 'Hayır' seçilidir; Enter'a basınca açıklama eklemeden doğrudan başlar.
        'Evet' seçildiğinde açıklama/not metni girilerek eğitilir.
        """
        sonuc = {"onay": False, "not": ""}
        dlg = tk.Toplevel(self.dialog)
        dlg.title("Model Eğitimi Açıklaması / Notu")
        dlg.geometry("480x330")
        dlg.resizable(False, False)
        dlg.configure(bg="#0b1726")
        dlg.transient(self.dialog)
        dlg.grab_set()
        try:
            x = self.dialog.winfo_rootx() + (self.dialog.winfo_width() // 2) - 240
            y = self.dialog.winfo_rooty() + (self.dialog.winfo_height() // 2) - 165
            dlg.geometry(f"+{max(0, x)}+{max(0, y)}")
        except Exception:
            pass
        top_f = tk.Frame(dlg, bg="#0b1726")
        top_f.pack(fill="x", padx=20, pady=(16, 8))
        tk.Label(
            top_f,
            text="📝  Model Eğitimi Açıklaması",
            font=("Segoe UI", 12, "bold"),
            fg="#f8fafc",
            bg="#0b1726"
        ).pack(anchor="w")
        tk.Label(
            top_f,
            text="Modele özel bir açıklama veya eğitim notu eklemek ister misiniz?",
            font=("Segoe UI", 9),
            fg="#94a3b8",
            bg="#0b1726"
        ).pack(anchor="w", pady=(3, 0))
        secim_var = tk.StringVar(value="hayir")
        opts_f = tk.Frame(dlg, bg="#0b1726")
        opts_f.pack(fill="x", padx=20, pady=4)
        txt_not = tk.Text(
            dlg,
            height=4,
            bg="#071320",
            fg="#64748b",
            insertbackground="white",
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightcolor="#38bdf8",
            highlightbackground="#1e293b",
            font=("Segoe UI", 9),
            wrap="word",
        )
        txt_not.pack(fill="x", padx=20, pady=(6, 12))
        txt_not.insert("1.0", "Açıklama eklenmeyecek...")
        txt_not.config(state="disabled")
        def _secim_degisti():
            if secim_var.get() == "evet":
                txt_not.config(state="normal", fg="#f8fafc", bg="#081b2e")
                txt_not.delete("1.0", "end")
                txt_not.focus_set()
            else:
                txt_not.config(state="normal")
                txt_not.delete("1.0", "end")
                txt_not.insert("1.0", "Açıklama eklenmeyecek...")
                txt_not.config(state="disabled", fg="#64748b", bg="#071320")
        rb_hayir = tk.Radiobutton(
            opts_f,
            text="Hayır (Doğrudan Başlat)",
            variable=secim_var,
            value="hayir",
            command=_secim_degisti,
            bg="#0b1726",
            fg="#f8fafc",
            selectcolor="#0b1726",
            activebackground="#0b1726",
            activeforeground="#38bdf8",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        rb_hayir.pack(anchor="w", pady=2)
        rb_evet = tk.Radiobutton(
            opts_f,
            text="Evet (Açıklama / Not Ekle)",
            variable=secim_var,
            value="evet",
            command=_secim_degisti,
            bg="#0b1726",
            fg="#f8fafc",
            selectcolor="#0b1726",
            activebackground="#0b1726",
            activeforeground="#38bdf8",
            font=("Segoe UI", 9),
            cursor="hand2",
        )
        rb_evet.pack(anchor="w", pady=2)
        btn_f = tk.Frame(dlg, bg="#0b1726")
        btn_f.pack(fill="x", padx=20, pady=(4, 16), side="bottom")
        def _tamam(event=None):
            sonuc["onay"] = True
            if secim_var.get() == "evet":
                sonuc["not"] = txt_not.get("1.0", "end").strip()
            else:
                sonuc["not"] = ""
            dlg.destroy()
        def _iptal(event=None):
            sonuc["onay"] = False
            dlg.destroy()
        btn_iptal = tk.Button(
            btn_f,
            text="İptal",
            command=_iptal,
            bg="#1e293b",
            fg="#94a3b8",
            relief="flat",
            padx=14,
            pady=6,
            font=("Segoe UI", 9),
            cursor="hand2",
        )
        btn_iptal.pack(side="left")
        btn_baslat = tk.Button(
            btn_f,
            text="🚀 Eğitimi Başlat",
            command=_tamam,
            bg="#059669",
            fg="white",
            activebackground="#10b981",
            relief="flat",
            padx=18,
            pady=6,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        btn_baslat.pack(side="right")
        dlg.bind("<Return>", lambda e: _tamam() if secim_var.get() == "hayir" else None)
        dlg.bind("<Control-Return>", _tamam)
        dlg.bind("<Escape>", _iptal)
        btn_baslat.focus_set()
        self.dialog.wait_window(dlg)
        return bool(sonuc["onay"]), str(sonuc["not"])
    def _tekli_egitim_baslat(self):
        if self.sweep_param_key_var.get().strip():
            self._coklu_deney_baslat()
            return
        pid = self._secili_proje_id_bul()
        if not pid:
            messagebox.showwarning("Proje Seçilmedi", "Lütfen bir hedef proje seçin.", parent=self.dialog)
            return
        if not self._selected_dataset_id and not self._selected_version_id:
            messagebox.showwarning("Veri Seçilmedi", "Lütfen Sekme 1'den veri seti ve versiyon seçin.", parent=self.dialog)
            return
        if self.train_task_var.get().strip() == "Fine-Tuning" and not self._ft_base_version_id:
            messagebox.showwarning(
                "Baz Model Seçilmedi",
                "Lütfen Fine-Tuning yapılacak baz modeli ve sürümünü seçin.",
                parent=self.dialog,
            )
            return
        onay, aciklama_notu = self._egitim_aciklama_sor_diyalogu()
        if not onay:
            return
        payload = self._egitim_payload_olustur(description=aciklama_notu)
        self.btn_start_train.config(state="disabled", text="⏳ Gönderiliyor...")
        def _w():
            try:
                vis = self.train_visibility_var.get().strip() or "private"
                try:
                    p = next((x for x in getattr(self, "_projects", []) if x.get("id") == pid), None)
                    if p and p.get("visibility") != vis:
                        self.client.update_project(pid, visibility=vis)
                        p["visibility"] = vis
                except Exception:
                    pass
                job = self.client.start_training_job(pid, payload)
                job_id = str(job.get("id") or "").strip()
                r_nm = str(payload.get("hyperparams", {}).get("run_name") or "").strip()
                if aciklama_notu:
                    if job_id:
                        self._job_user_notes[job_id] = aciklama_notu
                    if r_nm:
                        self._job_user_notes[r_nm] = aciklama_notu
                    self._ayarlari_kaydet(sessiz=True)
                def _u():
                    self.btn_start_train.config(state="normal", text="BAŞLAT")
                    self._log_ekle(f"Eğitim işi EVREN GPU kümesine gönderildi! Job ID: {job.get('id')} | Mimari: {job.get('architecture')}")
                    gunluk_yaz(self.parent, f"[EVREN EĞİTİM] Başlatıldı: {payload['hyperparams']['run_name']} ({job.get('architecture')})")
                    self._sekme_degistir("tab3")
                    self.auto_refresh_var.set(True)
                    self._auto_refresh_degisti()
                    self._egitim_islerini_yukle()
                    messagebox.showinfo("Eğitim Kuyruğa Alındı", f"Eğitim işi EVREN Slurm GPU kümesine başarıyla gönderildi!\n\nJob ID: {job.get('id')}\nDurum: {job.get('status')}", parent=self.dialog)
                self.dialog.after(0, _u)
            except Exception as e:
                self.dialog.after(0, lambda err=e: (
                    self.btn_start_train.config(state="normal", text="BAŞLAT"),
                    messagebox.showerror("Eğitim Başlatılamadı", str(err), parent=self.dialog),
                ))
        threading.Thread(target=_w, daemon=True).start()
    def _egitim_durum_bildirimlerini_kontrol_et(self, yeni_jobs: List[Dict[str, Any]]):
        """Eğitimi devam eden bir iş COMPLETED veya FAILED durumuna geçtiğinde Windows bildirimi fırlatır."""
        if not hasattr(self, "_bilinen_is_durumlari"):
            self._bilinen_is_durumlari = {}
        if not hasattr(self, "_bildirim_yapilan_isler"):
            self._bildirim_yapilan_isler = set()
        bildirim_izin = getattr(self, "bildirim_aktif_var", None)
        bildirim_acik = bildirim_izin.get() if bildirim_izin else True
        for j in yeni_jobs:
            jid = j.get("id")
            if not jid:
                continue
            st = j.get("status")
            onceki_st = self._bilinen_is_durumlari.get(jid)
            if onceki_st is not None and onceki_st != st:
                hp = j.get("hyperparams") or {}
                model_adi = hp.get("run_name") or j.get("experiment_name") or j.get("architecture") or "Model"
                arch = j.get("architecture") or "-"
                if st == "COMPLETED" and jid not in self._bildirim_yapilan_isler:
                    self._bildirim_yapilan_isler.add(jid)
                    fm = self._normalize_metric_dict(j.get("final_metrics") or {})
                    m50 = fm.get("mAP50")
                    m50_txt = f" · mAP@50: %{float(m50)*100:.1f}" if m50 is not None else ""
                    ep_txt = f"{fm.get('best_epoch') or hp.get('epochs') or ''} Tur"
                    baslik = "🎉 EVREN AI — Model Eğitimi Tamamlandı!"
                    mesaj = f"'{model_adi}' ({arch}) eğitimi başarıyla bitti!\n{ep_txt}{m50_txt}\nModelGen-X'ten .pt ağırlığını indirebilirsiniz."
                    self._log_ekle(f"🔔 Bildirim gönderildi: {model_adi} tamamlandı.")
                    gunluk_yaz(self.parent, f"[EVREN BİLDİRİM] {baslik} - {model_adi}")
                    if bildirim_acik:
                        masaustu_bildirim_gonder(baslik, mesaj, durum="success")
                elif st in ("FAILED", "CANCELLED") and jid not in self._bildirim_yapilan_isler:
                    self._bildirim_yapilan_isler.add(jid)
                    err = j.get("error_message") or ("Kullanıcı tarafından iptal edildi" if st == "CANCELLED" else "Eğitim hatası")
                    baslik = "⚠️ EVREN AI — Model Eğitimi Durdu!"
                    mesaj = f"'{model_adi}' ({arch}) eğitimi durdu!\nDurum: {st}\nDetay: {str(err)[:100]}"
                    self._log_ekle(f"🔔 Bildirim gönderildi: {model_adi} durdu ({st}).")
                    gunluk_yaz(self.parent, f"[EVREN BİLDİRİM] {baslik} - {model_adi}")
                    if bildirim_acik:
                        masaustu_bildirim_gonder(baslik, mesaj, durum="warning")
            self._bilinen_is_durumlari[jid] = st
    def _secili_isi_tekrar_egit(self):
        """Seçili eğitim koşumuna (job) ait mimari, veri seti ve hiperparametreleri kokpite yükleyip Sekme 2'ye geçer."""
        job = self._secili_is_bul()
        if not job:
            messagebox.showwarning("İş Seçilmedi", "Lütfen önce detayları incelenen bir eğitim işi seçin.", parent=self.dialog)
            return
        hp = job.get("hyperparams") or {}
        run_name = hp.get("run_name") or job.get("experiment_name") or job.get("architecture") or "tekrar-egitim"
        meta = {
            "run_name": f"{run_name}-v2",
            "arch": job.get("architecture") or hp.get("arch"),
            "project_name": job.get("project_name"),
            "dataset_name": job.get("dataset_name"),
        }
        ds_id = job.get("dataset_id")
        ver_id = job.get("dataset_version_id") or job.get("version_id")
        if ds_id:
            self._selected_dataset_id = ds_id
        if ver_id:
            self._selected_version_id = ver_id
        self._sekme_degistir("tab2")
        self._hp_sozlukten_kokpite_yukle(hp, meta_dict=meta)
        self._log_ekle(f"🔁 '{run_name}' parametreleri eğitim kokpitine yüklendi. Eğitime hazır!")
        messagebox.showinfo(
            "Eğitime Hazır",
            f"✅ '{run_name}' modelinin tüm mimari ve hiperparametreleri ayarlandı!\n\n"
            f"• Mimari: {self.train_arch_var.get()}{self.train_size_var.get()}\n"
            f"• Epochs: {self.hp_epochs.get()}\n"
            f"• Batch: {self.hp_batch.get()}\n"
            f"• Çözünürlük: {self.hp_imgsz.get()}px\n\n"
            f"İstediğiniz parametreleri güncelleyip 'Eğitimi Başlat' butonuna basabilirsiniz.",
            parent=self.dialog,
        )
    def _kaydet_model_hiperparametre_dosyalari(self, saved_model_path: Path, job_veya_ver: Dict[str, Any], model_meta: Optional[Dict[str, Any]] = None):
        """Model ağırlığı indirildiğinde yanına hem 'model_ismi-param.xlsx' hem de 'model_ismi-sonuçlar.xlsx' dosyalarını kaydeder."""
        try:
            hp = job_veya_ver.get("hyperparams") or {}
            pure_name = (
                (model_meta.get("name") if model_meta else None)
                or hp.get("run_name")
                or job_veya_ver.get("experiment_name")
                or job_veya_ver.get("name")
                or saved_model_path.stem
            ).strip().replace(" ", "_")
            safe_name = "".join(c if c.isalnum() or c in "-_." else "_" for c in pure_name)
            base_stem = saved_model_path.stem
            arch = (
                job_veya_ver.get("architecture")
                or (model_meta.get("architecture") if model_meta else None)
                or hp.get("arch")
                or "yolo"
            )
            project_name = (
                job_veya_ver.get("project_name")
                or (model_meta.get("project_name") if model_meta else None)
                or (self._model_proje_kategorisi(model_meta) if model_meta else "-")
                or "-"
            )
            dataset_name = job_veya_ver.get("dataset_name") or (model_meta.get("dataset_name") if model_meta else "-") or "-"
            version_tag = job_veya_ver.get("dataset_version_tag") or job_veya_ver.get("version_tag") or "-"
            status = job_veya_ver.get("status") or "COMPLETED"
            is_exp, exp_ad = self._deney_bilgisi_bul(job_veya_ver, model_meta)
            meta = {
                "run_name": safe_name,
                "architecture": arch,
                "project_name": project_name,
                "dataset_name": f"{dataset_name} ({version_tag})",
                "status": status,
                "tarih": time.strftime("%Y-%m-%d %H:%M:%S"),
                "is_experiment": is_exp,
                "experiment_name": exp_ad,
            }
            if "file_size_bytes" in job_veya_ver:
                sz = job_veya_ver["file_size_bytes"]
                meta["file_size"] = f"{sz / (1024 * 1024):.1f} MB"
            elif saved_model_path.exists():
                meta["file_size"] = f"{saved_model_path.stat().st_size / (1024 * 1024):.1f} MB"
            if "training_duration_hours" in job_veya_ver and job_veya_ver["training_duration_hours"] is not None:
                meta["duration"] = f"{float(job_veya_ver['training_duration_hours']):.2f} sa"
            elif job_veya_ver.get("actual_gpu_hours") is not None:
                meta["duration"] = f"{float(job_veya_ver['actual_gpu_hours']):.2f} sa"
            if job_veya_ver.get("gpu_count"):
                meta["gpu_info"] = f"{job_veya_ver['gpu_count']}x GPU"
            parent_dir = saved_model_path.parent
            hedef_param_xlsx = parent_dir / f"{safe_name}-param.xlsx"
            hedef_param_sade = parent_dir / "hiperparametreler.xlsx"
            hiperparametreleri_excel_kaydet(hedef_param_xlsx, hp, metadata=meta)
            try:
                shutil.copy2(str(hedef_param_xlsx), str(hedef_param_sade))
            except Exception:
                hiperparametreleri_excel_kaydet(hedef_param_sade, hp, metadata=meta)
            self._log_ekle(f"📊 Model hiperparametreleri Excel formatında kaydedildi: {hedef_param_xlsx.name}")
            metrikler = {}
            if isinstance(job_veya_ver.get("metrics"), dict):
                metrikler.update(job_veya_ver["metrics"])
            if isinstance(job_veya_ver.get("final_metrics"), dict):
                metrikler.update(job_veya_ver["final_metrics"])
            epoch_history = job_veya_ver.get("epoch_metrics") if isinstance(job_veya_ver.get("epoch_metrics"), list) else None
            jid = job_veya_ver.get("id") or job_veya_ver.get("job_id")
            if not epoch_history and jid and hasattr(self, "client") and self.client:
                try:
                    m_list = self.client.get_training_metrics(jid)
                    if isinstance(m_list, list) and len(m_list) > 0:
                        epoch_history = m_list
                except Exception:
                    pass
            hedef_sonuc_xlsx = parent_dir / f"{safe_name}-sonuçlar.xlsx"
            sonuclari_excel_kaydet(hedef_sonuc_xlsx, metrikler, metadata=meta, epoch_history=epoch_history)
            self._log_ekle(f"📈 Model eğitim sonuç metrikleri Excel formatında kaydedildi: {hedef_sonuc_xlsx.name}")
            sonuclar_dir = parent_dir / "sonuclar"
            sonuclar_dir.mkdir(parents=True, exist_ok=True)
            yolo_egitim_analizlerini_olustur(
                hedef_klasor=sonuclar_dir,
                run_name=safe_name,
                epoch_history=epoch_history,
                metrikler=metrikler,
            )
            self._log_ekle(f"📁 Eğitim grafikleri ve analizleri 'sonuclar/' klasörüne üretildi.")
            if base_stem != safe_name:
                v_param = parent_dir / f"{base_stem}-param.xlsx"
                v_sonuc = parent_dir / f"{base_stem}-sonuçlar.xlsx"
                try:
                    hiperparametreleri_excel_kaydet(v_param, hp, metadata=meta)
                    sonuclari_excel_kaydet(v_sonuc, metrikler, metadata=meta, epoch_history=epoch_history)
                except Exception:
                    pass
        except Exception as e:
            self._log_ekle(f"⚠️ Model Excel rapor dosyalarını kaydetme hatası: {e}")
    def _secili_model_hp_csv_indir(self):
        """Seçili eğitim koşumuna (job) ait tüm hiperparametreleri renkli Excel (.xlsx) veya CSV dosyası olarak kaydeder."""
        job = getattr(self, "_jd_son_job", None) or self._secili_is_bul()
        if not job:
            messagebox.showwarning("Model Seçilmedi", "Lütfen önce hiperparametrelerini indirmek istediğiniz bir model seçin.", parent=self.dialog)
            return
        hp = job.get("hyperparams") or {}
        run_name = (hp.get("run_name") or job.get("experiment_name") or job.get("architecture") or "model").replace(" ", "_")
        arch = job.get("architecture") or hp.get("arch") or "yolo"
        varsayilan_ad = f"{run_name}_{arch}_hiperparametreler.xlsx"
        dosya = filedialog.asksaveasfilename(
            parent=self.dialog,
            title="Model Eğitim Hiperparametrelerini İndir (Excel / CSV)",
            defaultextension=".xlsx",
            filetypes=[
                ("Excel Çalışma Kitabı (*.xlsx)", "*.xlsx"),
                ("CSV Dosyası (*.csv)", "*.csv"),
                ("JSON Dosyası (*.json)", "*.json"),
                ("Metin Dosyası (*.txt)", "*.txt"),
                ("Tüm Dosyalar (*.*)", "*.*"),
            ],
            initialfile=varsayilan_ad,
        )
        if not dosya:
            return
        uzanti = Path(dosya).suffix.lower()
        try:
            meta = {
                "run_name": run_name,
                "architecture": arch,
                "project_name": job.get("project_name", "-"),
                "dataset_name": f"{job.get('dataset_name', '-')} ({job.get('version_tag', '-')})",
                "status": job.get("status", "-"),
                "tarih": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            if uzanti == ".xlsx":
                hiperparametreleri_excel_kaydet(dosya, hp, metadata=meta)
            elif uzanti == ".json":
                veri = {
                    "_model_meta": meta,
                    "hyperparameters": hp,
                }
                with open(dosya, "w", encoding="utf-8") as f:
                    json.dump(veri, f, indent=4, ensure_ascii=False)
            elif uzanti == ".txt":
                with open(dosya, "w", encoding="utf-8") as f:
                    f.write("# ============================================================\n")
                    f.write(f"# EVREN AI Platformu - Model Eğitim Hiperparametre Raporu\n")
                    f.write(f"# Model: {run_name}  |  Mimari: {arch}\n")
                    f.write(f"# Proje: {job.get('project_name', '-')}  |  Veri Seti: {job.get('dataset_name', '-')}\n")
                    f.write(f"# Dışa Aktarma Tarihi: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write("# ============================================================\n\n")
                    grp_title_map = dict(EVREN_PARAM_GROUPS)
                    cur_grp = None
                    for spec in EVREN_PARAM_SPECS:
                        grp_code = spec.get("group", "diger")
                        grp_name = grp_title_map.get(grp_code, grp_code)
                        if grp_name != cur_grp:
                            cur_grp = grp_name
                            f.write(f"\n# --- {grp_name} ---\n")
                        k = spec["key"]
                        lbl = spec.get("label", k)
                        if k == "arch":
                            v = job.get("architecture") or hp.get("arch") or spec.get("default", "-")
                        elif k in hp and hp[k] is not None:
                            v = hp[k]
                        else:
                            v = f"{spec.get('default', '-')} (varsayılan)"
                        f.write(f"{lbl:<32} ({k}) = {v}\n")
            else:
                with open(dosya, "w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.writer(f, delimiter=";")
                    writer.writerow(["# MODEL VE EĞİTİM BİLGİLERİ", "", "", "", "", ""])
                    writer.writerow(["Model / Çalışma Adı", run_name, "", "Proje", job.get("project_name", "-"), ""])
                    writer.writerow(["Model Mimarisi", arch, "", "Veri Seti", f"{job.get('dataset_name', '-')} ({job.get('version_tag', '-')})", ""])
                    writer.writerow(["Eğitim Durumu", job.get("status", "-"), "", "Dışa Aktarma", time.strftime('%Y-%m-%d %H:%M:%S'), ""])
                    writer.writerow([])
                    writer.writerow(["Parametre Kodu", "Parametre Adı", "Kullanılan Değer", "Varsayılan Değer", "Kategori", "Açıklama"])
                    grp_title_map = dict(EVREN_PARAM_GROUPS)
                    gosterilen_keys = set()
                    for spec in EVREN_PARAM_SPECS:
                        k = spec["key"]
                        gosterilen_keys.add(k)
                        lbl = spec.get("label", k)
                        grp_code = spec.get("group", "")
                        grp_name = grp_title_map.get(grp_code, grp_code)
                        d = spec.get("default", "")
                        if k == "arch":
                            v = job.get("architecture") or hp.get("arch") or d
                        elif k in hp and hp[k] is not None:
                            v = hp[k]
                        else:
                            v = f"{d} (varsayılan)"
                        tip = spec.get("type", "")
                        ornek = spec.get("example", "")
                        desc_parts = [f"Tür: {tip}"]
                        if ornek:
                            desc_parts.append(f"Örnek: {ornek}")
                        aciklama = " | ".join(desc_parts)
                        writer.writerow([k, lbl, v, d, grp_name, aciklama])
                    haric = {"run_name", "task", "project_name", "experiment_id", "project_id"}
                    ekstra_keys = [k for k in sorted(hp.keys()) if k not in gosterilen_keys and k not in haric]
                    if ekstra_keys:
                        writer.writerow([])
                        writer.writerow(["# DİĞER EVREN PARAMETRELERİ", "", "", "", "", ""])
                        for ek in ekstra_keys:
                            writer.writerow([ek, ek, hp[ek], "-", "Diğer", "Sistem Ekstra"])
            self._log_ekle(f"Model parametreleri kaydedildi: {Path(dosya).name}")
            messagebox.showinfo(
                "İndirildi",
                f"✅ Model eğitim hiperparametreleri başarıyla dışa aktarıldı:\n\n{dosya}",
                parent=self.dialog,
            )
        except Exception as e:
            self._log_ekle(f"Model hiperparametre indirme hatası: {e}")
            messagebox.showerror("Kayıt Hatası", f"Dosya kaydedilemedi:\n{e}", parent=self.dialog)
    def _kosumu_tekrar_egit(self, run: Dict[str, Any]):
        """Seçili veya silinmiş koşumun proje, veri seti, sürüm, mimari ve tüm hiperparametrelerini
        Sekme 2 (Model Eğit) kokpitine aktararak tek tıkla yeniden eğitime hazır hale getirir.
        """
        if not run:
            return
        info = self._run_bilgisi_zenginlestir(run, getattr(self, "_selected_experiment_id", None))
        hp = dict(info.get("hyperparams") or {})
        is_deleted = bool(info.get("_deleted"))
        raw_arch = str(info.get("architecture") or hp.get("arch") or "yolo11s").strip()
        raw_arch_low = raw_arch.lower()
        task = str(hp.get("task") or "detect").strip().lower()
        clean_arch = raw_arch_low
        for suf, t_name in (("-seg", "segment"), ("-cls", "classify"), ("-pose", "pose"), ("-obb", "obb")):
            if clean_arch.endswith(suf):
                clean_arch = clean_arch[:-len(suf)]
                task = t_name
                break
        ds_id = info.get("dataset_id")
        ds_name = str(info.get("dataset_name") or "").strip()
        if not ds_id and ds_name:
            ds_match = next(
                (d for d in (getattr(self, "_datasets", []) or []) if str(d.get("name") or "").strip().lower() == ds_name.lower()),
                None,
            )
            if ds_match:
                ds_id = ds_match.get("id")
        ver_id = info.get("dataset_version_id") or info.get("version_id")
        if ds_id:
            self._selected_dataset_id = ds_id
            self._selected_version_id = ver_id if ver_id else None
        elif ver_id:
            self._selected_version_id = ver_id
        proj_name = str(info.get("project_name") or info.get("_project_name") or "").strip()
        if (not proj_name or proj_name == "-") and info.get("project_id"):
            p_obj = next((p for p in (getattr(self, "_projects", []) or []) if str(p.get("id")) == str(info["project_id"])), None)
            if p_obj and p_obj.get("name"):
                proj_name = str(p_obj["name"])
        if hasattr(self, "sweep_param_key_var"):
            self.sweep_param_key_var.set("")
        if hasattr(self, "sweep_values_var"):
            self.sweep_values_var.set("")
        try:
            self._deney_parametresi_sec("", user_triggered=False)
        except Exception:
            pass
        task_tr_map = {
            "detect": "Detect",
            "segment": "Segment",
            "classify": "Classify",
            "pose": "Pose",
            "obb": "OBB",
        }
        if hasattr(self, "train_task_var"):
            self.train_task_var.set(task_tr_map.get(task, "Detect"))
        if hasattr(self, "ft_box") and self.train_task_var.get() != "Fine-Tuning":
            try:
                self.ft_box.grid_remove()
            except Exception:
                pass
        self._sekme_degistir("tab2")
        if hasattr(self, "cb_train_project") and (not self.cb_train_project["values"] or len(self.cb_train_project["values"]) == 0):
            try:
                self._egitim_seceneklerini_doldur()
            except Exception:
                pass
        base_run = str(hp.get("run_name") or info.get("name") or clean_arch or "model").strip()
        yeni_ad = base_run if is_deleted else f"{base_run}-v2"
        meta = {
            "run_name": yeni_ad,
            "arch": clean_arch,
            "project_name": proj_name if proj_name and proj_name != "-" else None,
        }
        self._hp_sozlukten_kokpite_yukle(hp, meta_dict=meta)
        if hasattr(self, "lbl_step3_badge"):
            self.lbl_step3_badge.config(
                text="🔁 Silinen Modelden Aktarıldı" if is_deleted else "🔁 Deneyden Aktarıldı",
                bg="#064e3b", fg="#6ee7b7", padx=8, pady=1,
            )
        self._egitim_ozetini_guncelle()
        self._egitim_buton_durumu_guncelle()
        if ds_id and not ver_id and self.bagli_mi:
            try:
                self._versiyonlari_yukle()
            except Exception:
                pass
        self._log_ekle(f"🔁 '{yeni_ad}' parametreleri Sekme 2 eğitim kokpitine aktarıldı.")
        messagebox.showinfo(
            "Eğitime Hazır",
            f"✅ '{yeni_ad}' modelinin tüm bilgileri Eğitim Kokpitine aktarıldı!\n\n"
            f"• Model Adı: {yeni_ad}\n"
            f"• Veri Seti: {ds_name or '-'}\n"
            f"• Mimari: {self.train_arch_var.get()}{self.train_size_var.get()}\n"
            f"• Epochs: {self.hp_epochs.get()}  ·  Batch: {self.hp_batch.get()}  ·  Çözünürlük: {self.hp_imgsz.get()}px\n\n"
            f"'🚀 Eğitimi Başlat' butonuna basarak hemen eğitebilirsiniz.",
            parent=self.dialog,
        )
