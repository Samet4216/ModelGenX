"""EVREN AI Platformu Stüdyosu — Ana Panel Koordinatörü."""
from __future__ import annotations
from uygulamalar.evren.sabitler import (
    json,
    os,
    re,
    threading,
    time,
    tk,
    webbrowser,
    Path,
    messagebox,
    ttk,
    Any,
    Dict,
    List,
    Optional,
    create_tk_panel,
    pencereyi_ortala,
    tuval_tekerlek_bagla,
    gunluk_yaz,
    masaustu_bildirim_gonder,
    DEFAULT_API_URL,
    DEFAULT_WEB_URL,
    EvrenApiClient,
    normalize_api_url,
    BG_PANEL,
    BG_KART,
    BG_ENTRY,
    BORDER,
    FG_VURGU,
    FG_METIN,
    FG_MUTED,
    FG_SUCCESS,
    FG_CYAN,
    TR_SCOPE,
    TR_SORT,
    TR_ORDER,
    EVREN_PARAM_SPECS,
    CONFIG_DOSYASI,
    DEFAULT_COMPUTE_TIERS,
)
from uygulamalar.evren.projeler_mixin import EvrenProjelerMixin
from uygulamalar.evren.veriseti_mixin import EvrenVerisetiMixin
from uygulamalar.evren.egitim_mixin import EvrenEgitimMixin
from uygulamalar.evren.isler_mixin import EvrenIslerMixin
from uygulamalar.evren.modeller_mixin import EvrenModellerMixin
from uygulamalar.evren.deneyler_mixin import EvrenDeneylerMixin
from uygulamalar.evren.ui_yardimci import arkaplanda_calistir
class EvrenPlatformuPaneli(
    EvrenProjelerMixin,
    EvrenVerisetiMixin,
    EvrenEgitimMixin,
    EvrenIslerMixin,
    EvrenModellerMixin,
    EvrenDeneylerMixin,
):
    SON_PANEL = None
    def _arkaplanda(self, fn, on_ok=None, on_err=None):
        """Arka plan thread + Tk ana thread teslimi için ortak kısa yol."""
        return arkaplanda_calistir(self.dialog, fn, on_ok=on_ok, on_err=on_err)
    def __init__(self, parent):
        self.parent = parent
        EvrenPlatformuPaneli.SON_PANEL = self
        self.dialog = create_tk_panel(parent)
        self.pencere = self.dialog
        self.dialog._controller = self
        self.dialog.title("EVREN AI")
        if getattr(self.dialog, "_panel_host", None) is None:
            self.dialog.geometry("1320x860")
            self.dialog.minsize(1140, 760)
            pencereyi_ortala(self.dialog, parent)
        self.dialog.configure(bg=BG_PANEL)
        self.client = EvrenApiClient()
        self.api_url_var = tk.StringVar(value=DEFAULT_API_URL)
        self.api_key_var = tk.StringVar(value="")
        self.bagli_mi = False
        self._user_info: Dict[str, Any] = {}
        self._balance_info: Dict[str, Any] = {}
        self._queue_info: Dict[str, Any] = {}
        self._projects: List[Dict[str, Any]] = []
        self._datasets: List[Dict[str, Any]] = []
        self._dataset_cache_map: Dict[str, Dict[str, Any]] = {}
        self._versions: List[Dict[str, Any]] = []
        self._compute_tiers: List[Dict[str, Any]] = list(DEFAULT_COMPUTE_TIERS)
        self._architectures: List[Dict[str, Any]] = []
        self._presets: List[Dict[str, Any]] = []
        self._jobs: List[Dict[str, Any]] = []
        self._job_user_notes: Dict[str, str] = {}
        self._deleted_exp_runs: Dict[str, List[Dict[str, Any]]] = {}
        self._selected_project_id: Optional[str] = None
        self._selected_dataset_id: Optional[str] = None
        self._selected_version_id: Optional[str] = None
        self.proje_ara_var = tk.StringVar()
        self.yeni_proje_ad_var = tk.StringVar()
        self.yeni_proje_vis_var = tk.StringVar(value="Özel")
        self.ds_proje_filtre_var = tk.StringVar(value="Tüm Projeler")
        self.ds_scope_var = tk.StringVar(value="Benimkiler")
        self.ds_sort_var = tk.StringVar(value="Tarih")
        self.ds_order_var = tk.StringVar(value="Azalan")
        self.ds_health_var = tk.StringVar(value="")
        self.ds_search_var = tk.StringVar()
        self.upload_hedef_mod_var = tk.StringVar(value="new")
        self.yeni_ds_ad_var = tk.StringVar()
        self.yeni_ds_vis_var = tk.StringVar(value="Özel")
        self.yukle_yeni_proje_var = tk.StringVar(value="(Aktif Proje)")
        self.yukle_proje_var = tk.StringVar(value="Tüm Veri Setlerim")
        self.yukle_dataset_var = tk.StringVar(value="")
        self._yukle_proje_ds_listesi: List[Dict[str, Any]] = []
        self._yukle_hedef_dataset_id: Optional[str] = None
        self.yerel_dataset_var = tk.StringVar()
        self.dedup_var = tk.BooleanVar(value=True)
        self.auto_split_after_upload_var = tk.BooleanVar(value=False)
        self.upload_split_target_var = tk.StringVar(value="auto")
        self.link_project_after_upload_var = tk.BooleanVar(value=True)
        self.ver_tag_var = tk.StringVar(value="v1.0")
        self.ver_desc_var = tk.StringVar()
        self.ver_train_pct = tk.IntVar(value=80)
        self.ver_val_pct = tk.IntVar(value=10)
        self.ver_test_pct = tk.IntVar(value=10)
        self.ver_redistribute_var = tk.BooleanVar(value=False)
        self.train_version_var = tk.StringVar()
        self.run_name_var = tk.StringVar(value="poyraz-egitim-1")
        self.train_project_var = tk.StringVar()
        self.train_arch_var = tk.StringVar(value="yolo11")
        self.train_size_var = tk.StringVar(value="s")
        self.train_task_var = tk.StringVar(value="Detect")
        self.train_tier_var = tk.StringVar()
        self.train_priority_var = tk.BooleanVar(value=False)
        self.train_personal_cr_var = tk.BooleanVar(value=True)
        self.train_use_raw_ds_var = tk.BooleanVar(value=False)
        self.train_visibility_var = tk.StringVar(value="public")
        self.ft_model_var = tk.StringVar()
        self.ft_version_var = tk.StringVar()
        self._ft_models_map: Dict[str, Dict[str, Any]] = {}
        self._ft_versions_list: List[Dict[str, Any]] = []
        self._ft_base_model_id: Optional[str] = None
        self._ft_base_version_id: Optional[str] = None
        self._ft_base_task: str = "detect"
        self._ft_next_ver_str: str = "v2.0"
        self.hp_vars: Dict[str, tk.Variable] = {}
        for _spec in EVREN_PARAM_SPECS:
            _k = _spec["key"]
            if _k == "size":
                self.hp_vars[_k] = self.train_size_var
            elif _k == "arch":
                self.hp_vars[_k] = self.train_arch_var
            elif _spec["type"] in ("int", "int_combo"):
                self.hp_vars[_k] = tk.IntVar(value=int(_spec["default"]))
            elif _spec["type"] == "float":
                self.hp_vars[_k] = tk.DoubleVar(value=float(_spec["default"]))
            elif _spec["type"] == "bool":
                self.hp_vars[_k] = tk.BooleanVar(value=bool(_spec["default"]))
            else:
                self.hp_vars[_k] = tk.StringVar(value=str(_spec["default"]))
        self._aktif_hp_varsayilanlar: Dict[str, Any] = {
            _s["key"]: _s["default"] for _s in EVREN_PARAM_SPECS
        }
        self._aktif_varsayilan_kaynak: str = "Standart (100 Tur)"
        self.hp_epochs = self.hp_vars["epochs"]
        self.hp_batch = self.hp_vars["batch"]
        self.hp_imgsz = self.hp_vars["imgsz"]
        self.hp_optimizer = self.hp_vars["optimizer"]
        self.hp_lr0 = self.hp_vars["lr0"]
        self.hp_lrf = self.hp_vars["lrf"]
        self.hp_momentum = self.hp_vars["momentum"]
        self.hp_wd = self.hp_vars["weight_decay"]
        self.hp_warmup = self.hp_vars["warmup_epochs"]
        self.hp_patience = self.hp_vars["patience"]
        self.hp_mosaic = self.hp_vars["mosaic"]
        self.hp_mixup = self.hp_vars["mixup"]
        self.hp_degrees = self.hp_vars["degrees"]
        self.hp_fliplr = self.hp_vars["fliplr"]
        self.hp_scale = self.hp_vars["scale"]
        self.hp_cos_lr = self.hp_vars["cos_lr"]
        self.hp_amp = self.hp_vars["amp"]
        self.exp_name_var = tk.StringVar(value="")
        self.exp_hyp_var = tk.StringVar(value="")
        self.sweep_param_key_var = tk.StringVar(value="")
        self.sweep_param_var = tk.StringVar(value="")
        self.sweep_values_var = tk.StringVar(value="")
        self._last_auto_sweep_vals = ""
        self._hp_cards: Dict[str, Dict[str, Any]] = {}
        self._hp_sari_kartlar: set[str] = set()
        self._hp_group_frames: Dict[str, Any] = {}
        self._sweep_stop_event = threading.Event()
        self._sweep_running = False
        self.job_filter_project_var = tk.StringVar(value="Tüm Projeler")
        self.job_filter_status_var = tk.StringVar(value="Tümü")
        self.job_search_var = tk.StringVar()
        self.auto_refresh_var = tk.BooleanVar(value=True)
        self.bildirim_aktif_var = tk.BooleanVar(value=True)
        self._bilinen_is_durumlari: Dict[str, str] = {}
        self._bildirim_yapilan_isler: set[str] = set()
        self._auto_refresh_job: Optional[str] = None
        self._selected_job_id: Optional[str] = None
        self._selected_run_id: Optional[str] = None
        self._aktif_indirmeler: Dict[str, threading.Event] = {}
        self.btn_win_indir: Optional[tk.Button] = None
        self.btn_hdr_win_indir: Optional[tk.Button] = None
        self.indirme_dizini_var = tk.StringVar(
            value=str(Path.home() / "Downloads" / "Evren_Egitilen_Modeller")
        )
        self.proje_ikonlari: Dict[str, str] = {}
        self._proje_ikon_resimleri: Dict[str, Any] = {}
        self._experiments: List[Dict[str, Any]] = []
        self._selected_experiment_id: Optional[str] = None
        self._experiment_runs: List[Dict[str, Any]] = []
        self._models: List[Dict[str, Any]] = []
        self._selected_model_id: Optional[str] = None
        self._model_versions: List[Dict[str, Any]] = []
        self.exp_project_var = tk.StringVar(value="Tüm Projeler")
        self.exp_group_by_var = tk.StringVar(value="Proje Bazında")
        self.exp_search_var = tk.StringVar()
        self._exp_run_metrics: Dict[str, List[Dict[str, Any]]] = {}
        self.model_search_var = tk.StringVar()
        self.model_dl_format_var = tk.StringVar(value="pytorch (.pt)")
        self._ayarlari_yukle()
        self._kur()
        self._egitim_seceneklerini_doldur()
        self._son_otomatik_yenileme = 0.0
        self.dialog.bind("<FocusIn>", self._odakta_sessiz_yenile, add="+")
        self.dialog.after(30000, self._periyodik_sessiz_yenile)
        if hasattr(self.dialog, "_panel_host") and self.dialog._panel_host is not None:
            self.dialog.get_content_req_height = lambda: 720
        if self.api_key_var.get().strip():
            self.dialog.after(150, self._baglanti_ve_senkronize_baslat)
    def _ayarlari_kaydet(self, sessiz=False):
        norm_url = normalize_api_url(self.api_url_var.get())
        self.api_url_var.set(norm_url)
        self.client.configure(self.api_key_var.get(), norm_url)
        data = {
            "api_url": norm_url,
            "api_key": self.api_key_var.get().strip(),
            "indirme_dizini": self.indirme_dizini_var.get().strip(),
            "proje_ikonlari": self.proje_ikonlari,
            "job_user_notes": getattr(self, "_job_user_notes", {}),
            "deleted_experiment_runs": getattr(self, "_deleted_exp_runs", {}),
            "bildirim_aktif": self.bildirim_aktif_var.get(),
            "guncelleme": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        try:
            CONFIG_DOSYASI.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            gunluk_yaz(self.parent, "[EVREN] Platform yapılandırması kaydedildi.")
            if not sessiz:
                messagebox.showinfo("Kaydedildi", "EVREN yapılandırması başarıyla kaydedildi.", parent=self.dialog)
        except Exception as e:
            if not sessiz:
                messagebox.showerror("Hata", f"Ayarlar kaydedilemedi: {e}", parent=self.dialog)
    def _kur(self):
        govde = tk.Frame(self.dialog, bg=BG_PANEL, padx=16, pady=10)
        govde.pack(fill="both", expand=True)
        govde.columnconfigure(0, weight=1)
        govde.rowconfigure(2, weight=1)
        ust_bar = tk.Frame(govde, bg=BG_PANEL)
        ust_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        sag_ust = tk.Frame(ust_bar, bg=BG_PANEL)
        sag_ust.pack(side="right")
        self.lbl_global_durum = tk.Button(
            sag_ust, text="⚪ Çevrimdışı (API Bağlantısı) ▾", bg="#091829", fg=FG_MUTED,
            activebackground="#112942", activeforeground="white",
            font=("Segoe UI", 8, "bold"), padx=10, pady=4,
            bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER,
            cursor="hand2", command=self._toggle_api_popover,
        )
        self.lbl_global_durum.pack(side="left", padx=(0, 6))
        tk.Button(
            sag_ust, text="🔄 Senkronize Et", bg="#162e45", activebackground="#214466",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=10, pady=4, command=self._baglanti_ve_senkronize_baslat,
        ).pack(side="left", padx=(0, 6))
        tk.Button(
            sag_ust, text="🌐 Evren Web", bg="#183654", activebackground="#234c74",
            fg=FG_CYAN, font=("Segoe UI", 8, "bold"), relief="flat",
            bd=1, highlightthickness=1, highlightbackground="#22527f",
            cursor="hand2", padx=10, pady=4, command=lambda: webbrowser.open(DEFAULT_WEB_URL),
        ).pack(side="left")
        sekme_bar = tk.Frame(
            govde, bg="#061220", padx=4, pady=4, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        sekme_bar.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.sekme_butonlari: Dict[str, tk.Button] = {}
        sekmeler = [
            ("tab1", "📁 1. Veri Setlerim"),
            ("tab2", "🚀 2. Model Eğit"),
            ("tab3", "📊 3. Eğitimlerim"),
            ("tab4", "🧪 4. Deneylerim"),
        ]
        self.aktif_sekme = tk.StringVar(value="tab1")
        for idx, (key, text) in enumerate(sekmeler):
            sekme_bar.columnconfigure(idx, weight=1, uniform="evren_ana_sekme")
            btn = tk.Button(
                sekme_bar, text=text, font=("Segoe UI", 9, "bold"),
                relief="flat", bd=0, cursor="hand2", padx=12, pady=7,
                command=lambda k=key: self._sekme_degistir(k),
            )
            btn.grid(row=0, column=idx, sticky="ew", padx=2)
            self.sekme_butonlari[key] = btn
        self.icerik_alani = tk.Frame(govde, bg=BG_PANEL)
        self.icerik_alani.grid(row=2, column=0, sticky="nsew")
        self.icerik_alani.columnconfigure(0, weight=1)
        self.icerik_alani.rowconfigure(0, weight=1)
        self._treeview_stili_kur()
        self.frame_tab1 = tk.Frame(self.icerik_alani, bg=BG_PANEL)
        self.frame_tab2 = tk.Frame(self.icerik_alani, bg=BG_PANEL)
        self.frame_tab3 = tk.Frame(self.icerik_alani, bg=BG_PANEL)
        self.frame_tab4 = tk.Frame(self.icerik_alani, bg=BG_PANEL)
        self._api_popover = tk.Frame(
            govde, bg="#071526", bd=1, relief="flat",
            highlightthickness=2, highlightbackground=FG_CYAN, padx=16, pady=14,
        )
        self._api_popover_acik = False
        self._kur_api_popover(self._api_popover)
        self._kur_sekme1(self.frame_tab1)
        self._kur_sekme2(self.frame_tab2)
        self._kur_sekme3(self.frame_tab3)
        self._kur_sekme4(self.frame_tab4)
        self._sekme_degistir("tab1")
    def _treeview_stili_kur(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Evren.Treeview",
            background="#061322", foreground="#f8fafc",
            fieldbackground="#061322", rowheight=28, borderwidth=0,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Evren.Treeview.Heading",
            background="#0a1d30", foreground="#38bdf8",
            relief="flat", borderwidth=1, font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "Evren.Treeview",
            background=[("selected", "#0284c7")],
            foreground=[("selected", "#ffffff")],
        )
        style.configure(
            "EvrenModern.Treeview",
            background="#051221", foreground="#e2e8f0",
            fieldbackground="#051221", rowheight=34, borderwidth=0,
            font=("Segoe UI", 9),
        )
        style.configure(
            "EvrenModern.Treeview.Heading",
            background="#0b223a", foreground="#38bdf8",
            relief="flat", borderwidth=0, font=("Segoe UI", 9, "bold"),
            padding=(8, 6),
        )
        style.map(
            "EvrenModern.Treeview",
            background=[("selected", "#0369a1")],
            foreground=[("selected", "#ffffff")],
        )
        style.configure(
            "Evren.TCombobox",
            fieldbackground="#05101d",
            background="#162e45",
            foreground="#f8fafc",
            arrowcolor="#38bdf8",
            bordercolor="#1b2f4a",
            lightcolor="#1b2f4a",
            darkcolor="#1b2f4a",
            padding=4,
        )
        style.map(
            "Evren.TCombobox",
            fieldbackground=[("readonly", "#05101d"), ("disabled", "#081220")],
            foreground=[("readonly", "#f8fafc"), ("disabled", "#64748b")],
            selectbackground=[("readonly", "#05101d")],
            selectforeground=[("readonly", "#38bdf8")],
        )
        try:
            self.dialog.option_add("*TCombobox*Listbox.background", "#081526")
            self.dialog.option_add("*TCombobox*Listbox.foreground", "#f8fafc")
            self.dialog.option_add("*TCombobox*Listbox.selectBackground", "#0284c7")
            self.dialog.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
        except Exception:
            pass
    def _sekme_degistir(self, hedef: str):
        self.aktif_sekme.set(hedef)
        for key, btn in self.sekme_butonlari.items():
            aktif = key == hedef
            btn.config(
                bg=FG_VURGU if aktif else "#061220",
                fg="#05101d" if aktif else FG_MUTED,
                activebackground="#d97706" if aktif else "#0b233a",
                activeforeground="#05101d" if aktif else "white",
            )
        for f in (self.frame_tab1, self.frame_tab2, self.frame_tab3, self.frame_tab4):
            f.grid_forget()
        if hedef == "tab1":
            self.frame_tab1.grid(row=0, column=0, sticky="nsew")
            if self.bagli_mi:
                if not self._projects:
                    self._projeleri_yukle()
                if not self._datasets:
                    self._datasetleri_yukle()
        elif hedef == "tab2":
            self.frame_tab2.grid(row=0, column=0, sticky="nsew")
            if not self.cb_tier["values"] or len(self.cb_tier["values"]) == 0:
                self._egitim_seceneklerini_doldur()
            if self._selected_dataset_id and not self._selected_version_id and self.bagli_mi:
                self._versiyonlari_yukle()
            self._egitim_ozetini_guncelle()
            self._egitim_buton_durumu_guncelle()
        elif hedef == "tab3":
            self.frame_tab3.grid(row=0, column=0, sticky="nsew")
            if self.bagli_mi:
                self._egitim_islerini_yukle()
        elif hedef == "tab4":
            self.frame_tab4.grid(row=0, column=0, sticky="nsew")
            if self.bagli_mi:
                if not self._experiments:
                    self._deneyleri_yukle()
                if not self._models:
                    self._modelleri_yukle()
    def _kur_sekme1(self, parent: tk.Frame):
        parent.columnconfigure(0, weight=0, minsize=290)
        parent.columnconfigure(1, weight=1)
        parent.rowconfigure(0, weight=1)
        self.sol_master = tk.Frame(
            parent, bg=BG_KART, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER, padx=12, pady=12,
        )
        self.sol_master.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.sol_master.columnconfigure(0, weight=1)
        self.sol_master.rowconfigure(3, weight=1)
        p_hdr = tk.Frame(self.sol_master, bg=BG_KART)
        p_hdr.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        tk.Label(
            p_hdr, text="📁  Projeler", bg=BG_KART, fg=FG_VURGU,
            font=("Segoe UI", 11, "bold"),
        ).pack(side="left")
        self._yeni_proje_acik = False
        self.btn_yeni_proje_toggle = tk.Button(
            p_hdr, text="➕ Yeni", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=8, pady=3, command=self._toggle_yeni_proje_kutusu,
        )
        self.btn_yeni_proje_toggle.pack(side="right")
        self.yeni_proje_kutusu = tk.Frame(
            self.sol_master, bg="#051221", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#16395e", padx=10, pady=8,
        )
        self.yeni_proje_kutusu.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.yeni_proje_kutusu.columnconfigure(0, weight=1)
        tk.Label(
            self.yeni_proje_kutusu, text="Yeni Proje Adı:",
            bg="#051221", fg=FG_METIN, font=("Segoe UI", 8, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 2))
        tk.Entry(
            self.yeni_proje_kutusu, textvariable=self.yeni_proje_ad_var,
            bg=BG_ENTRY, fg="white", insertbackground="white", relief="flat",
            font=("Segoe UI", 9), bd=1, highlightthickness=1, highlightbackground=BORDER,
        ).grid(row=1, column=0, sticky="ew", ipady=3, pady=(0, 6))
        p_alt_row = tk.Frame(self.yeni_proje_kutusu, bg="#051221")
        p_alt_row.grid(row=2, column=0, sticky="ew")
        ttk.Combobox(
            p_alt_row, textvariable=self.yeni_proje_vis_var, values=("Özel", "Açık"),
            state="readonly", width=7, font=("Segoe UI", 8), style="Evren.TCombobox",
        ).pack(side="left")
        tk.Button(
            p_alt_row, text="Oluştur", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=10, pady=3, command=self._yeni_proje_olustur,
        ).pack(side="right")
        self.yeni_proje_kutusu.grid_remove()
        en_para = tk.Entry(
            self.sol_master, textvariable=self.proje_ara_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 8),
            bd=1, highlightthickness=1, highlightbackground=BORDER,
        )
        en_para.grid(row=2, column=0, sticky="ew", ipady=3, pady=(0, 8))
        en_para.bind("<KeyRelease>", lambda _e: self._proje_kartlarini_ciz())
        p_scroll_box = tk.Frame(self.sol_master, bg=BG_ENTRY, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        p_scroll_box.grid(row=3, column=0, sticky="nsew")
        p_scroll_box.columnconfigure(0, weight=1)
        p_scroll_box.rowconfigure(0, weight=1)
        self.prj_canvas = tk.Canvas(p_scroll_box, bg=BG_ENTRY, highlightthickness=0, bd=0)
        self.prj_canvas.grid(row=0, column=0, sticky="nsew")
        p_sc = ttk.Scrollbar(p_scroll_box, orient="vertical", command=self.prj_canvas.yview)
        p_sc.grid(row=0, column=1, sticky="ns")
        self.prj_canvas.configure(yscrollcommand=p_sc.set)
        self.prj_kart_frame = tk.Frame(self.prj_canvas, bg=BG_ENTRY, padx=6, pady=6)
        self._prj_win = self.prj_canvas.create_window((0, 0), window=self.prj_kart_frame, anchor="nw")
        self.prj_kart_frame.bind("<Configure>", lambda _e: self.prj_canvas.configure(scrollregion=self.prj_canvas.bbox("all")))
        self.prj_canvas.bind("<Configure>", lambda e: self.prj_canvas.itemconfig(self._prj_win, width=e.width))
        tuval_tekerlek_bagla(self.prj_canvas, adim_piksel=48)
        self.sag_detail = tk.Frame(
            parent, bg=BG_KART, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER, padx=16, pady=12,
        )
        self.sag_detail.grid(row=0, column=1, sticky="nsew")
        self.sag_detail.columnconfigure(0, weight=1)
        self.sag_detail.rowconfigure(1, weight=1)
        d_top = tk.Frame(self.sag_detail, bg=BG_KART)
        d_top.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.lbl_ds_proje_baslik = tk.Label(
            d_top, text="📁  Tüm Veri Setlerim", bg=BG_KART, fg=FG_VURGU,
            font=("Segoe UI", 12, "bold"),
        )
        self.lbl_ds_proje_baslik.pack(side="left", padx=(0, 16))
        search_frame = tk.Frame(d_top, bg=BG_ENTRY, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        search_frame.pack(side="left", padx=(0, 10))
        tk.Label(search_frame, text="🔍", bg=BG_ENTRY, fg=FG_MUTED, font=("Segoe UI", 9)).pack(side="left", padx=(6, 2))
        en_ds_ara = tk.Entry(
            search_frame, textvariable=self.ds_search_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9), width=24, bd=0,
        )
        en_ds_ara.pack(side="left", ipady=4, padx=(0, 6))
        en_ds_ara.bind("<KeyRelease>", lambda _e: self._datasetleri_yukle())
        tk.Button(
            d_top, text="➕ Yeni Veri Seti Yükle", bg="#d97706", activebackground="#f59e0b",
            fg="#040c17", font=("Segoe UI", 9, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=14, pady=5, command=lambda: self._veri_seti_yukle_dialog(),
        ).pack(side="right")
        ds_scroll_box = tk.Frame(self.sag_detail, bg=BG_ENTRY, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        ds_scroll_box.grid(row=1, column=0, sticky="nsew")
        ds_scroll_box.columnconfigure(0, weight=1)
        ds_scroll_box.rowconfigure(0, weight=1)
        self.ds_canvas = tk.Canvas(ds_scroll_box, bg=BG_ENTRY, highlightthickness=0, bd=0)
        self.ds_canvas.grid(row=0, column=0, sticky="nsew")
        ds_sc = ttk.Scrollbar(ds_scroll_box, orient="vertical", command=self.ds_canvas.yview)
        ds_sc.grid(row=0, column=1, sticky="ns")
        self.ds_canvas.configure(yscrollcommand=ds_sc.set)
        self.ds_kart_frame = tk.Frame(self.ds_canvas, bg=BG_ENTRY, padx=12, pady=12)
        self._ds_win = self.ds_canvas.create_window((0, 0), window=self.ds_kart_frame, anchor="nw")
        self.ds_kart_frame.bind("<Configure>", lambda _e: self.ds_canvas.configure(scrollregion=self.ds_canvas.bbox("all")))
        self.ds_canvas.bind("<Configure>", lambda e: self.ds_canvas.itemconfig(self._ds_win, width=e.width))
        tuval_tekerlek_bagla(self.ds_canvas, adim_piksel=64)
        self._ds_kart_referanslari: Dict[str, tuple] = {}
        ds_act = tk.Frame(self.sag_detail, bg=BG_KART)
        ds_act.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.lbl_aktif_proje_bilgi = tk.Label(
            ds_act, text="Aktif Filtre: Tüm Projeler", bg=BG_KART, fg=FG_MUTED,
            font=("Segoe UI", 8, "bold"),
        )
        self.lbl_aktif_proje_bilgi.pack(side="left")
    def _alt_sekme_degistir(self, hedef: str):
        if hedef == 'sub_yukle':
            self._veri_seti_yukle_dialog()
        elif hedef == 'sub_api':
            self._toggle_api_popover()
        else:
            self._sekme_degistir('tab1')
    def _cop_butonu_olustur(self, parent: tk.Widget, command, width: int = 29, height: int = 25) -> tk.Canvas:
        """Piksel-simetrik, tam ortalanmış vektörel çöp kutusu ikonu içeren kırmızı silme butonu üretir."""
        bg_norm = "#2a0d18"
        bg_hover = "#dc2626"
        brd_norm = "#5c162e"
        brd_hover = "#f43f5e"
        fg_norm = "#f43f5e"
        fg_hover = "#ffffff"
        c = tk.Canvas(
            parent, width=width, height=height,
            bg=bg_norm, highlightthickness=0, bd=0, cursor="hand2",
        )
        cx = width // 2
        cy = height // 2
        c.create_rectangle(0, 0, width - 1, height - 1, fill=bg_norm, outline=brd_norm, tags="bg_box")
        c.create_rectangle(cx - 2, cy - 7, cx + 2, cy - 5, outline=fg_norm, fill="", tags="ico_out")
        c.create_rectangle(cx - 7, cy - 5, cx + 7, cy - 4, outline=fg_norm, fill=fg_norm, tags="ico_fill")
        c.create_rectangle(cx - 6, cy - 3, cx + 6, cy + 7, outline=fg_norm, fill="", tags="ico_out")
        for rx in (cx - 3, cx, cx + 3):
            c.create_rectangle(rx, cy - 1, rx, cy + 5, outline=fg_norm, fill=fg_norm, tags="ico_fill")
        def _enter(_e):
            c.itemconfig("bg_box", fill=bg_hover, outline=brd_hover)
            c.itemconfig("ico_out", outline=fg_hover)
            c.itemconfig("ico_fill", outline=fg_hover, fill=fg_hover)
        def _leave(_e):
            c.itemconfig("bg_box", fill=bg_norm, outline=brd_norm)
            c.itemconfig("ico_out", outline=fg_norm)
            c.itemconfig("ico_fill", outline=fg_norm, fill=fg_norm)
        def _click(_e):
            command()
            return "break"
        c.bind("<Enter>", _enter)
        c.bind("<Leave>", _leave)
        c.bind("<Button-1>", _click)
        return c
    def _aktif_varsayilanlari_guncelle(self, kaynak_ad: str = "EVREN"):
        """Kokpitteki mevcut parametre değerlerini aktif varsayılan (baseline) olarak kaydeder ve kart vurgularını yeniler."""
        yeni_varsayilanlar: Dict[str, Any] = {}
        for spec in EVREN_PARAM_SPECS:
            k = spec["key"]
            var = self.hp_vars.get(k)
            if var is None:
                yeni_varsayilanlar[k] = spec["default"]
                continue
            try:
                yeni_varsayilanlar[k] = var.get()
            except Exception:
                yeni_varsayilanlar[k] = spec["default"]
        self._aktif_hp_varsayilanlar = yeni_varsayilanlar
        self._aktif_varsayilan_kaynak = kaynak_ad
        for k in list(getattr(self, "_hp_cards", {}).keys()):
            self._hp_kart_vurgu_guncelle(k)
        self._hp_degistirilenler_sayaci_guncelle()
    @staticmethod
    def _parse_sweep_values(raw: str) -> List[str]:
        parts = re.split(r"\s*(?:,|;|\bvs\b)\s*", (raw or "").strip(), flags=re.IGNORECASE)
        return [p.strip() for p in parts if p.strip()]
    def _kur_sekme3(self, parent: tk.Frame):
        self._kur_s3_isler(parent)
    def _toggle_key_gorunurluk(self):
        self.sifre_gizli = not self.sifre_gizli
        self.key_entry.config(show="•" if self.sifre_gizli else "")
        self.btn_show_key.config(text="👁" if self.sifre_gizli else "🔒")
    def _sessiz_listeleri_yenile(self, min_aralik: float = 8.0):
        """EVREN web'inde yapılan silme/ekleme işlemlerini uygulamaya sessizce yansıtır (hata penceresi açmaz)."""
        if not self.api_key_var.get().strip():
            return
        simdi = time.time()
        if simdi - getattr(self, "_son_otomatik_yenileme", 0.0) < min_aralik:
            return
        self._son_otomatik_yenileme = simdi
        def _w():
            try:
                projects = self.client.list_projects()
                proje_obj = None
                try:
                    secim = self.ds_proje_filtre_var.get()
                    if secim and secim != "Tüm Projeler":
                        proje_obj = next((p for p in projects if p["name"] == secim), None)
                except Exception:
                    pass
                if proje_obj:
                    ds = self.client.get_project_datasets(proje_obj["id"])
                    for item in ds:
                        cached = self._dataset_cache_map.get(item.get("id"))
                        if cached:
                            for key in ("class_count", "health_grade", "health_score", "split_distribution", "annotated_count", "annotation_count"):
                                if (item.get(key) is None or item.get(key) == 0) and cached.get(key):
                                    item[key] = cached[key]
                else:
                    ds = self.client.list_datasets(
                        scope=TR_SCOPE.get(self.ds_scope_var.get(), "owned"),
                        sort=TR_SORT.get(self.ds_sort_var.get(), "created_at"),
                        order=TR_ORDER.get(self.ds_order_var.get(), "desc"),
                        health_grade=self.ds_health_var.get(), search=self.ds_search_var.get(), page_size=50,
                    )
                    for item in ds:
                        if isinstance(item, dict) and item.get("id"):
                            self._dataset_cache_map[item["id"]] = item
            except Exception:
                return
            def _u():
                try:
                    if not self.dialog.winfo_exists():
                        return
                    eski_p = [(p["id"], p.get("name")) for p in self._projects]
                    yeni_p = [(p["id"], p.get("name")) for p in projects]
                    eski_d = [(d["id"], d.get("item_count")) for d in self._datasets]
                    yeni_d = [(d["id"], d.get("item_count")) for d in ds]
                    if eski_p != yeni_p:
                        self._projects = projects
                        self._projeleri_tabloya_bas()
                        self._egitim_seceneklerini_doldur()
                    if eski_d != yeni_d:
                        self._datasets = ds
                        self._datasetleri_tabloya_bas()
                except Exception:
                    pass
            self.dialog.after(0, _u)
        threading.Thread(target=_w, daemon=True).start()
    def _odakta_sessiz_yenile(self, event=None):
        if event is not None and event.widget is not self.dialog:
            return
        self._sessiz_listeleri_yenile(min_aralik=8.0)
    def _periyodik_sessiz_yenile(self):
        try:
            if not self.dialog.winfo_exists():
                return
            self._sessiz_listeleri_yenile(min_aralik=20.0)
            self.dialog.after(30000, self._periyodik_sessiz_yenile)
        except Exception:
            pass
    def _ust_durumu_guncelle(self):
        ad = self._user_info.get("full_name") or self._user_info.get("email") or "Kullanıcı"
        cr = self._balance_info.get("available") or self._balance_info.get("balance") or "-"
        try:
            cr_txt = f"{float(cr):.1f} CR"
        except Exception:
            cr_txt = f"{cr} CR"
        avail_gpu = self._queue_info.get("available_gpus", "-")
        tot_gpu = self._queue_info.get("total_gpus", "-")
        self.lbl_global_durum.config(
            text=f"🟢 {ad} · 💎 {cr_txt} · 🖥️ {avail_gpu}/{tot_gpu} GPU",
            fg=FG_SUCCESS,
        )
        if hasattr(self, "lbl_alt_baglanti_ozet"):
            self.lbl_alt_baglanti_ozet.config(text=f"🟢 Bağlı ({ad})", fg=FG_SUCCESS)
        if hasattr(self, "lbl_api_hesap"):
            email = self._user_info.get("email") or ""
            self.lbl_api_hesap.config(text=ad)
            if hasattr(self, "lbl_api_email"):
                self.lbl_api_email.config(text=email if email else "Aktif Hesap")
            self.lbl_api_kredi.config(text=cr_txt)
            self.lbl_api_gpu.config(text=f"{avail_gpu} / {tot_gpu} GPU")
    @staticmethod
    def _temiz_evren_adi(ad: str) -> str:
        """Proje ve veri seti adının başındaki/sonundaki boşlukları temizler.
        (Silinmiş slug çakışmaları EvrenApiClient.create_project içinde otomatik çözülür)."""
        if not ad:
            return ""
        return ad.strip()
    def _ds_kart_secim_vurgula(self):
        for did, (kart, ic_list, base_bg, sec_bg) in getattr(self, "_ds_kart_referanslari", {}).items():
            if not kart.winfo_exists():
                continue
            secili = did == self._selected_dataset_id
            yeni_bg = sec_bg if secili else base_bg
            kart.config(
                highlightbackground=FG_CYAN if secili else "#152840",
                highlightthickness=2 if secili else 1,
                bg=yeni_bg,
            )
            for w in ic_list:
                if w.winfo_exists():
                    w.config(bg=yeni_bg)
    def _ds_kart_sec(self, did: str):
        self._selected_dataset_id = did
        self._ds_kart_secim_vurgula()
        self._on_dataset_secildi()
    def _on_version_secildi(self, _e=None):
        sel = self.tree_versions.selection()
        if not sel:
            self._selected_version_id = None
        else:
            self._selected_version_id = sel[0]
        self._egitim_ozetini_guncelle()
    def _secili_tier_id_bul(self) -> Optional[str]:
        tlabel = self.train_tier_var.get()
        for t in self._compute_tiers:
            if t.get("display_name", "") in tlabel:
                return t.get("tier_key") or t.get("id")
        return (self._compute_tiers[0].get("tier_key") or self._compute_tiers[0].get("id")) if self._compute_tiers else "small"
    @staticmethod
    def _mimari_parcala(arch_str: str) -> tuple:
        """'yolo11s-obb' gibi bir mimari adından (arch_base, size, task) üçlüsünü çıkarır."""
        import re
        raw = (arch_str or "yolo11s").strip().lower()
        task = "detect"
        for suf, tname in [("-obb", "obb"), ("-seg", "segment"), ("-cls", "classify"), ("-pose", "pose")]:
            if raw.endswith(suf):
                task = tname
                raw = raw[: -len(suf)]
                break
        if "-" in raw:
            parts = raw.split("-", 1)
            return parts[0], parts[1][:1] or "l", task
        m = re.match(r"^(yolo(?:v?\d+))([nsmlx])$", raw)
        if m:
            return m.group(1), m.group(2), task
        return raw, "s", task
    def _on_ft_version_secildi(self, _e=None):
        if not self._ft_versions_list:
            self._ft_base_version_id = None
            return
        idx = self.cb_ft_version.current()
        if idx < 0 or idx >= len(self._ft_versions_list):
            idx = 0
        ver = self._ft_versions_list[idx]
        self._ft_base_version_id = ver.get("id")
        v_hp = ver.get("hyperparams") or {}
        if v_hp.get("task"):
            self._ft_base_task = str(v_hp["task"])
    def _bildirim_durumu_degistir(self):
        yeni_durum = not self.bildirim_aktif_var.get()
        self.bildirim_aktif_var.set(yeni_durum)
        if hasattr(self, "btn_bildirim_toggle") and self.btn_bildirim_toggle.winfo_exists():
            if yeni_durum:
                self.btn_bildirim_toggle.config(
                    text="🔔 Bildirim: Açık",
                    bg="#064e3b", fg="#34d399",
                    highlightbackground="#10b981",
                )
            else:
                self.btn_bildirim_toggle.config(
                    text="🔕 Bildirim: Kapalı",
                    bg="#1f2937", fg="#9ca3af",
                    highlightbackground="#374151",
                )
        self._ayarlari_kaydet(sessiz=True)
        durum_str = "Açık" if yeni_durum else "Kapalı"
        self._log_ekle(f"Masaüstü bildirimleri: {durum_str}")
        if yeni_durum:
            masaustu_bildirim_gonder("EVREN AI Bildirimleri Açık", "Model eğitimleri tamamlandığında veya hata aldığında masaüstü bildirimi alacaksınız.")
    def _auto_refresh_degisti(self):
        if self._auto_refresh_job:
            try:
                self.dialog.after_cancel(self._auto_refresh_job)
            except Exception:
                pass
            self._auto_refresh_job = None
        if self.auto_refresh_var.get() and self.dialog.winfo_exists():
            def _tick():
                if self.auto_refresh_var.get() and self.dialog.winfo_exists():
                    self._egitim_islerini_yukle()
                    aktif_var = any(j.get("status") in ("TRAINING", "QUEUED", "EXPORTING") for j in getattr(self, "_jobs", []))
                    aralik = 4000 if aktif_var else 10000
                    self._auto_refresh_job = self.dialog.after(aralik, _tick)
            aktif_var = any(j.get("status") in ("TRAINING", "QUEUED", "EXPORTING") for j in getattr(self, "_jobs", []))
            aralik = 4000 if aktif_var else 10000
            self._auto_refresh_job = self.dialog.after(aralik, _tick)
    def _jd_tab_degistir(self, tab: str):
        self._jd_active_tab = tab
        if tab == "ozet":
            self.btn_jd_tab_ozet.config(bg="#0e2942", fg=FG_CYAN)
            self.btn_jd_tab_hp.config(bg="#05101d", fg="#64748b")
        else:
            self.btn_jd_tab_ozet.config(bg="#05101d", fg="#64748b")
            self.btn_jd_tab_hp.config(bg="#0e2942", fg=FG_CYAN)
        if hasattr(self, "_jd_son_job"):
            self._is_detay_metni_guncelle(self._jd_son_job, getattr(self, "_jd_son_epoch_metrics", None))
    @staticmethod
    def _normalize_metric_dict(d: Any) -> Dict[str, Any]:
        """Epoch metriklerindeki veya job sözlüğündeki farklı YOLO/Ultralytics/EVREN formatlarını standart anahtarlara dönüştürür."""
        if not isinstance(d, dict):
            return {}
        res = dict(d)
        def _pick(keys):
            for k in keys:
                if k in d and d[k] is not None:
                    try:
                        return float(d[k])
                    except (ValueError, TypeError):
                        pass
            lower_d = {str(k).lower().strip(): v for k, v in d.items() if v is not None}
            for k in keys:
                lk = str(k).lower().strip()
                if lk in lower_d:
                    try:
                        return float(lower_d[lk])
                    except (ValueError, TypeError):
                        pass
            return None
        v_m50 = _pick([
            "mAP50", "map50", "metrics/mAP50(B)", "metrics/mAP50", "val/mAP50",
            "ap50", "mAP_0.5", "mAP@50", "val/mAP_0.5", "metrics/mAP_0.5",
            "map_50", "ap_50", "mAP50(B)", "map50(b)", "metrics/mAP_0.5(B)"
        ])
        if v_m50 is not None:
            res["mAP50"] = v_m50
        v_m95 = _pick([
            "mAP50_95", "map50_95", "metrics/mAP50-95(B)", "metrics/mAP50-95", "val/mAP50-95",
            "map", "ap", "mAP_0.5:0.95", "mAP@50-95", "val/mAP_0.5:0.95",
            "metrics/mAP_0.5:0.95", "map_50_95", "mAP50-95(B)", "map50-95(b)"
        ])
        if v_m95 is not None:
            res["mAP50_95"] = v_m95
        v_p = _pick([
            "precision", "metrics/precision(B)", "metrics/precision", "val/precision",
            "p", "prec", "precision(B)", "precision(b)"
        ])
        if v_p is not None:
            res["precision"] = v_p
        v_r = _pick([
            "recall", "metrics/recall(B)", "metrics/recall", "val/recall",
            "r", "rec", "recall(B)", "recall(b)"
        ])
        if v_r is not None:
            res["recall"] = v_r
        v_f1 = _pick([
            "f1", "f1_score", "fitness", "metrics/f1", "val/f1"
        ])
        if v_f1 is not None:
            res["f1"] = v_f1
        elif res.get("precision") is not None and res.get("recall") is not None:
            p, r = float(res["precision"]), float(res["recall"])
            if (p + r) > 0:
                res["f1"] = (2.0 * p * r) / (p + r)
        return res
    @staticmethod
    def _format_tarih_str(val: Any) -> str:
        """Tarih ve zaman değerini kullanıcı dostu GG.AA.YYYY SS:DD formatına dönüştürür."""
        if not val:
            return "-"
        s = str(val).strip()
        if not s or s in ("-", "None", "null"):
            return "-"
        try:
            if s.replace(".", "", 1).isdigit():
                ts = float(s)
                return time.strftime("%d.%m.%Y %H:%M", time.localtime(ts))
            s_clean = s.replace("T", " ").split(".")[0].replace("Z", "").strip()
            if len(s_clean) >= 10 and s_clean[4] == "-" and s_clean[7] == "-":
                tarih_kismi = s_clean[:10]
                saat_kismi = s_clean[11:16] if len(s_clean) >= 16 else ""
                ymd = tarih_kismi.split("-")
                if len(ymd) == 3:
                    tr_tarih = f"{ymd[2]}.{ymd[1]}.{ymd[0]}"
                    return f"{tr_tarih} {saat_kismi}".strip()
            return s_clean
        except Exception:
            return str(val)[:19]
    def _secili_isi_webde_ac(self):
        job = self._secili_is_bul()
        if job and job.get("project_id"):
            webbrowser.open(f"{DEFAULT_WEB_URL}/projects/{job['project_id']}")
        else:
            webbrowser.open(f"{DEFAULT_WEB_URL}/training")
    def _secili_isi_durdur(self):
        job = self._secili_is_bul()
        if not job:
            return
        def _w():
            try:
                self.client.stop_training_job(job["id"])
                self._log_ekle(f"İş durduruldu: {job['id']}")
                self.dialog.after(0, self._egitim_islerini_yukle)
            except Exception as e:
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", str(err), parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
    def _secili_isi_sil(self):
        job = self._secili_is_bul()
        if not job:
            return
        if not messagebox.askyesno("İşi Sil", "Seçili eğitim işi silinsin mi?", parent=self.dialog):
            return
        def _w():
            try:
                self.client.delete_training_job(job["id"])
                self._log_ekle(f"İş silindi: {job['id']}")
                self.dialog.after(0, self._egitim_islerini_yukle)
            except Exception as e:
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", str(err), parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
    def _kur_sekme4(self, parent: tk.Frame):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)
        alt_bar = tk.Frame(
            parent, bg="#071321", padx=6, pady=3, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        alt_bar.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        self.s4_alt_butonlari: Dict[str, tk.Button] = {}
        for key, text in [
            ("s4_deneyler", "🧪 1. Deneylerim"),
            ("s4_modeller", "📦 2. Kayıtlı Modellerim"),
        ]:
            btn = tk.Button(
                alt_bar, text=text, font=("Segoe UI", 8, "bold"),
                relief="flat", bd=0, cursor="hand2", padx=12, pady=4,
                command=lambda k=key: self._s4_alt_degistir(k),
            )
            btn.pack(side="left", padx=(0, 6))
            self.s4_alt_butonlari[key] = btn
        self.lbl_s4_ozet = tk.Label(
            alt_bar, text="EVREN Deneyler & Modeller — Canlı Senkronize",
            bg="#071321", fg=FG_MUTED, font=("Segoe UI", 8, "bold"),
        )
        self.lbl_s4_ozet.pack(side="right", padx=(0, 8))
        self.s4_icerik = tk.Frame(parent, bg=BG_PANEL)
        self.s4_icerik.grid(row=1, column=0, sticky="nsew")
        self.s4_icerik.columnconfigure(0, weight=1)
        self.s4_icerik.rowconfigure(0, weight=1)
        self.s4_frame_deneyler = tk.Frame(self.s4_icerik, bg=BG_PANEL)
        self.s4_frame_modeller = tk.Frame(self.s4_icerik, bg=BG_PANEL)
        self._kur_s4_deneyler(self.s4_frame_deneyler)
        self._kur_s4_modeller(self.s4_frame_modeller)
        self._s4_alt_degistir("s4_deneyler")
    @staticmethod
    def _pct_str(val: Any) -> str:
        if val is None:
            return "-"
        try:
            v = float(val)
            return f"%{v * 100:.2f}" if v <= 1.0 else f"%{v:.2f}"
        except Exception:
            return "-"
    @staticmethod
    def _calc_f1(p_val: Any, r_val: Any, explicit_f1: Any = None) -> Optional[float]:
        if explicit_f1 is not None:
            try:
                v = float(explicit_f1)
                return v * 100.0 if v <= 1.0 else v
            except Exception:
                pass
        try:
            if p_val is not None and r_val is not None:
                p = float(p_val)
                r = float(r_val)
                p = p * 100.0 if p <= 1.0 else p
                r = r * 100.0 if r <= 1.0 else r
                if (p + r) > 0:
                    return (2.0 * p * r) / (p + r)
        except Exception:
            pass
        return None
    def _exp_subtab_degistir(self, hedef: str):
        self.exp_subtab_var.set(hedef)
        for k, btn in getattr(self, "exp_subtab_buttons", {}).items():
            if btn:
                aktif = (k == hedef)
                btn.config(
                    bg="#d97706" if aktif else "#071321",
                    fg="#040c17" if aktif else FG_MUTED,
                    activebackground="#f59e0b",
                    activeforeground="#040c17",
                )
        panes = {
            "ozet": getattr(self, "sub_pane_ozet", None),
            "vs": getattr(self, "sub_pane_vs", None),
            "grafik": getattr(self, "sub_pane_grafik", None),
            "tablo": getattr(self, "sub_pane_tablo", None),
        }
        for pane in panes.values():
            if pane:
                pane.grid_forget()
        p = panes.get(hedef)
        if p:
            p.grid(row=0, column=0, sticky="nsew")
            if hedef == "grafik":
                self.dialog.after_idle(self._deney_grafiklerini_ciz)
    def _run_bilgisi_zenginlestir(self, run: Dict[str, Any], eid: Optional[str] = None) -> Dict[str, Any]:
        """Deney koşumu sözlüğünü _jobs, _experiments, _datasets, _projects ve metrik önbelleğinden zenginleştirir."""
        info = dict(run or {})
        info["hyperparams"] = dict(info.get("hyperparams") or {})
        info["final_metrics"] = dict(info.get("final_metrics") or info.get("metrics") or {})
        rid = str(info.get("id") or "").strip()
        target_eid = str(eid or info.get("experiment_id") or getattr(self, "_selected_experiment_id", "") or "").strip()
        if target_eid and not info.get("experiment_id"):
            info["experiment_id"] = target_eid
        if rid:
            job = next((j for j in (getattr(self, "_jobs", []) or []) if str(j.get("id") or "") == rid), None)
            if job:
                for k in (
                    "name", "architecture", "status", "created_at", "started_at", "completed_at",
                    "updated_at", "dataset_id", "dataset_name", "dataset_version_id", "version_id",
                    "version_tag", "dataset_version_tag", "dataset_version", "project_id",
                    "project_name", "duration_seconds", "actual_gpu_hours", "gpu_count",
                    "actual_cr", "credits_consumed", "model_id", "model_version_id",
                    "description", "notes", "item_count",
                ):
                    if info.get(k) in (None, "", "-") and job.get(k) not in (None, ""):
                        info[k] = job.get(k)
                j_hp = job.get("hyperparams") or {}
                for hk, hv in j_hp.items():
                    if hk not in info["hyperparams"] or info["hyperparams"].get(hk) in (None, ""):
                        info["hyperparams"][hk] = hv
        if target_eid:
            exp = next((e for e in (getattr(self, "_experiments", []) or []) if str(e.get("id") or "") == target_eid), None)
            if exp:
                if info.get("_experiment_name") in (None, "", "-"):
                    info["_experiment_name"] = exp.get("name")
                if info.get("project_name") in (None, "", "-") and exp.get("_project_name"):
                    info["project_name"] = exp.get("_project_name")
                if info.get("project_id") in (None, "", "-") and exp.get("project_id"):
                    info["project_id"] = exp.get("project_id")
                if info.get("dataset_id") in (None, "", "-") and exp.get("dataset_id"):
                    info["dataset_id"] = exp.get("dataset_id")
                if info.get("dataset_name") in (None, "", "-") and exp.get("dataset_name"):
                    info["dataset_name"] = exp.get("dataset_name")
        if info.get("dataset_id") and info.get("dataset_name") in (None, "", "-"):
            ds_obj = next((d for d in (getattr(self, "_datasets", []) or []) if str(d.get("id")) == str(info["dataset_id"])), None)
            if ds_obj and ds_obj.get("name"):
                info["dataset_name"] = ds_obj["name"]
        if info.get("project_id") and info.get("project_name") in (None, "", "-"):
            p_obj = next((p for p in (getattr(self, "_projects", []) or []) if str(p.get("id")) == str(info["project_id"])), None)
            if p_obj and p_obj.get("name"):
                info["project_name"] = p_obj["name"]
        if info.get("dataset_version") not in (None, "") and info.get("version_tag") in (None, "", "-"):
            info["version_tag"] = f"v{info['dataset_version']}"
        if info.get("version_tag") and info.get("dataset_version_tag") in (None, "", "-"):
            info["dataset_version_tag"] = info["version_tag"]
        if not info["final_metrics"] and rid:
            m_list = (getattr(self, "_exp_run_metrics", {}) or {}).get(rid) or info.get("_epoch_metrics") or []
            if isinstance(m_list, list) and m_list:
                info["final_metrics"] = dict(m_list[-1])
        return info
def arayuzden_calistir(parent=None):
    if parent is None:
        return False
    EvrenPlatformuPaneli(parent)
    return True
def disaridan_veriseti_yukle(kaynak_yolu: str, parent_uygulama=None) -> bool:
    """Başka modüllerden (ör. Frame Etiketle) dışa aktarılan ZIP veya klasörü EVREN Veri Seti Yükle penceresine aktarır."""
    if not kaynak_yolu or not os.path.exists(str(kaynak_yolu)):
        return False
    if parent_uygulama and hasattr(parent_uygulama, "open_item_by_text"):
        parent_uygulama.open_item_by_text("EVREN")
    panel = EvrenPlatformuPaneli.SON_PANEL
    if panel and hasattr(panel, "dialog") and panel.dialog.winfo_exists():
        def _ac():
            try:
                panel._veri_seti_yukle_dialog()
                panel._yerel_kaynak_ayarla(str(kaynak_yolu))
            except Exception:
                pass
        panel.dialog.after(150, _ac)
        return True
    return False
def disaridan_model_tekrar_egit(model_bilgileri: Dict[str, Any], parent_uygulama=None) -> bool:
    """Model Karşılaştır vb. panellerden gelen hiperparametre ve mimari bilgileriyle
    EVREN Platformu Eğitim Kokpitini (Sekme 2) otomatik doldurur ve açar.
    """
    if parent_uygulama and hasattr(parent_uygulama, "open_item_by_text"):
        parent_uygulama.open_item_by_text("EVREN")
    elif parent_uygulama is not None:
        try:
            EvrenPlatformuPaneli(parent_uygulama)
        except Exception:
            pass
    panel = EvrenPlatformuPaneli.SON_PANEL
    if panel and hasattr(panel, "dialog") and panel.dialog.winfo_exists():
        def _yukle_ve_ac():
            try:
                panel._sekme_degistir("tab2")
                hp = model_bilgileri.get("hyperparams") or {}
                meta = {
                    "arch": model_bilgileri.get("architecture") or model_bilgileri.get("arch"),
                    "size": model_bilgileri.get("size"),
                    "_run_name": model_bilgileri.get("run_name") or f"{model_bilgileri.get('name', 'model')}-retrain",
                    "_project_name": model_bilgileri.get("project_name"),
                }
                panel._hp_sozlukten_kokpite_yukle(hp, meta)
                ds_name = model_bilgileri.get("dataset_name") or model_bilgileri.get("dataset")
                if ds_name and hasattr(panel, "lbl_secili_ds_egitim"):
                    panel.lbl_secili_ds_egitim.config(text=f"📁 {ds_name} (Önceki Modelden)")
            except Exception as e:
                gunluk_yaz(None, f"[EVREN TEKRAR EGİT] Hata: {e}")
        panel.dialog.after(200, _yukle_ve_ac)
        return True
    return False
