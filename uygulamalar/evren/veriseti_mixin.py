"""EVREN Veri Seti Yükleme, Versiyonlama & Canlı İndirici Mixin'i."""
from __future__ import annotations
from uygulamalar.evren.sabitler import (
    csv,
    json,
    re,
    shutil,
    threading,
    time,
    tk,
    zipfile,
    Path,
    filedialog,
    messagebox,
    simpledialog,
    ttk,
    Any,
    Dict,
    List,
    Optional,
    pencereyi_ortala,
    gunluk_yaz,
    DEFAULT_API_URL,
    normalize_api_url,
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
    TR_VIS,
    TR_SCOPE,
    TR_SORT,
    TR_ORDER,
    EVREN_PARAM_SPECS,
    TR_JOB_STATUS,
    CONFIG_DOSYASI,
    hiperparametreleri_excelden_oku,
)
class EvrenVerisetiMixin:
    def _ayarlari_yukle(self):
        if CONFIG_DOSYASI.exists():
            try:
                data = json.loads(CONFIG_DOSYASI.read_text(encoding="utf-8"))
                self.api_url_var.set(normalize_api_url(data.get("api_url", DEFAULT_API_URL)))
                self.api_key_var.set(data.get("api_key", ""))
                self.indirme_dizini_var.set(
                    data.get("indirme_dizini", str(Path.home() / "Downloads" / "Evren_Egitilen_Modeller"))
                )
                if isinstance(data.get("proje_ikonlari"), dict):
                    self.proje_ikonlari = dict(data["proje_ikonlari"])
                if isinstance(data.get("job_user_notes"), dict):
                    self._job_user_notes = dict(data["job_user_notes"])
                if isinstance(data.get("deleted_experiment_runs"), dict):
                    self._deleted_exp_runs = dict(data["deleted_experiment_runs"])
                if "bildirim_aktif" in data:
                    self.bildirim_aktif_var.set(bool(data["bildirim_aktif"]))
            except Exception:
                pass
        self.client.configure(self.api_key_var.get(), self.api_url_var.get())
    def _veri_seti_yukle_dialog(self, did=None):
        dlg = tk.Toplevel(self.dialog)
        dlg.title("EVREN AI - Veri Seti Yükle")
        dlg.geometry("820x620")
        dlg.minsize(740, 520)
        pencereyi_ortala(dlg, self.dialog)
        dlg.configure(bg=BG_PANEL)
        dlg.transient(self.dialog)
        self._kur_alt_yukle(dlg)
        target_did = did or self._selected_dataset_id
        if target_did:
            self.upload_hedef_mod_var.set("existing")
            ds_obj = next((d for d in self._datasets if d["id"] == target_did), None)
            if ds_obj:
                self.yukle_dataset_var.set(f"{ds_obj['name']} ({ds_obj.get('item_count', 0):,} görsel)")
                self._yukle_hedef_dataset_id = target_did
            self._upload_mod_degisti()
        else:
            if self._selected_project_id:
                p = next((x for x in self._projects if x["id"] == self._selected_project_id), None)
                if p:
                    self.yukle_yeni_proje_var.set(p["name"])
            self._upload_mod_degisti()
    def _secili_datasete_yuklemeye_git(self):
        self._veri_seti_yukle_dialog(did=self._selected_dataset_id)
    def _kur_alt_yukle(self, parent: tk.Frame):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        up_box = tk.Frame(
            parent, bg=BG_KART, padx=22, pady=18, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        up_box.grid(row=0, column=0, sticky="nsew")
        up_box.columnconfigure(0, weight=1)
        up_box.rowconfigure(1, weight=1)
        ust_row = tk.Frame(up_box, bg=BG_KART)
        ust_row.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        tk.Label(
            ust_row, text="📦  Veri Seti Yükle",
            bg=BG_KART, fg=FG_VURGU, font=("Segoe UI", 13, "bold"),
        ).pack(side="left")
        seg_box = tk.Frame(
            ust_row, bg=BG_ENTRY, padx=3, pady=3, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        seg_box.pack(side="right")
        self.btn_up_mod_new = tk.Button(
            seg_box, text="✨ Yeni Veri Seti", font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, cursor="hand2", padx=14, pady=5,
            command=lambda: (self.upload_hedef_mod_var.set("new"), self._upload_mod_degisti()),
        )
        self.btn_up_mod_new.pack(side="left", padx=(0, 3))
        self.btn_up_mod_existing = tk.Button(
            seg_box, text="📥 Mevcut Sete Ekle", font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, cursor="hand2", padx=14, pady=5,
            command=lambda: (self.upload_hedef_mod_var.set("existing"), self._upload_mod_degisti()),
        )
        self.btn_up_mod_existing.pack(side="left")
        orta = tk.Frame(up_box, bg=BG_KART)
        orta.grid(row=1, column=0, sticky="nsew", pady=(0, 14))
        orta.columnconfigure(0, weight=1, uniform="upcol")
        orta.columnconfigure(1, weight=1, uniform="upcol")
        orta.rowconfigure(0, weight=1)
        sol_kart = tk.Frame(
            orta, bg=BG_KUTU, padx=18, pady=16, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        sol_kart.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        sol_kart.columnconfigure(0, weight=1)
        tk.Label(
            sol_kart, text="1. Hedef & Yükleme Ayarları",
            bg=BG_KUTU, fg=FG_CYAN, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 12))
        self.yukle_mod_konteyner = tk.Frame(sol_kart, bg=BG_KUTU)
        self.yukle_mod_konteyner.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        self.yukle_mod_konteyner.columnconfigure(0, weight=1)
        self.yukle_yeni_frame = tk.Frame(self.yukle_mod_konteyner, bg=BG_KUTU)
        self.yukle_yeni_frame.columnconfigure(0, weight=2)
        self.yukle_yeni_frame.columnconfigure(1, weight=1)
        tk.Label(self.yukle_yeni_frame, text="Veri Seti Adı", bg=BG_KUTU, fg=FG_MUTED, font=("Segoe UI", 8, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 4),
        )
        self.en_yeni_ds_ad = tk.Entry(
            self.yukle_yeni_frame, textvariable=self.yeni_ds_ad_var, bg=BG_ENTRY, fg=FG_METIN,
            insertbackground="white", relief="flat", font=("Segoe UI", 10, "bold"),
            bd=1, highlightthickness=1, highlightbackground=BORDER, highlightcolor=FG_CYAN,
        )
        self.en_yeni_ds_ad.grid(row=1, column=0, columnspan=2, sticky="ew", ipady=6, pady=(0, 10))
        tk.Label(self.yukle_yeni_frame, text="Bağlanacak Proje", bg=BG_KUTU, fg=FG_MUTED, font=("Segoe UI", 8, "bold")).grid(
            row=2, column=0, sticky="w", padx=(0, 10), pady=(0, 4),
        )
        tk.Label(self.yukle_yeni_frame, text="Görünürlük", bg=BG_KUTU, fg=FG_MUTED, font=("Segoe UI", 8, "bold")).grid(
            row=2, column=1, sticky="w", pady=(0, 4),
        )
        self.cb_yukle_yeni_proje = ttk.Combobox(
            self.yukle_yeni_frame, textvariable=self.yukle_yeni_proje_var,
            state="readonly", font=("Segoe UI", 9), style="Evren.TCombobox",
        )
        self.cb_yukle_yeni_proje.grid(row=3, column=0, sticky="ew", padx=(0, 10))
        self.cb_yeni_ds_vis = ttk.Combobox(
            self.yukle_yeni_frame, textvariable=self.yeni_ds_vis_var, values=("Özel", "Açık"),
            state="readonly", font=("Segoe UI", 9), style="Evren.TCombobox",
        )
        self.cb_yeni_ds_vis.grid(row=3, column=1, sticky="ew")
        self.yukle_mevcut_frame = tk.Frame(self.yukle_mod_konteyner, bg=BG_KUTU)
        self.yukle_mevcut_frame.columnconfigure(0, weight=1)
        tk.Label(self.yukle_mevcut_frame, text="Proje Seçin", bg=BG_KUTU, fg=FG_MUTED, font=("Segoe UI", 8, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 4),
        )
        self.cb_yukle_proje = ttk.Combobox(
            self.yukle_mevcut_frame, textvariable=self.yukle_proje_var,
            state="readonly", font=("Segoe UI", 9, "bold"), style="Evren.TCombobox",
        )
        self.cb_yukle_proje.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        self.cb_yukle_proje.bind("<<ComboboxSelected>>", lambda _e: self._on_yukle_proje_secildi())
        tk.Label(self.yukle_mevcut_frame, text="Hedef Veri Seti", bg=BG_KUTU, fg=FG_MUTED, font=("Segoe UI", 8, "bold")).grid(
            row=2, column=0, sticky="w", pady=(0, 4),
        )
        self.cb_yukle_dataset = ttk.Combobox(
            self.yukle_mevcut_frame, textvariable=self.yukle_dataset_var,
            state="readonly", font=("Segoe UI", 9, "bold"), style="Evren.TCombobox",
        )
        self.cb_yukle_dataset.grid(row=3, column=0, sticky="ew", padx=(0, 6))
        self.cb_yukle_dataset.bind("<<ComboboxSelected>>", lambda _e: self._on_yukle_dataset_secildi())
        tk.Button(
            self.yukle_mevcut_frame, text="🔄", bg="#162e45", activebackground="#214466",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=10, pady=4, command=self._on_yukle_proje_secildi,
        ).grid(row=3, column=1)
        self.yukle_yeni_frame.grid(row=0, column=0, sticky="ew")
        tk.Frame(sol_kart, bg=BORDER, height=1).grid(row=2, column=0, sticky="ew", pady=(4, 8))
        split_secim_frame = tk.Frame(sol_kart, bg=BG_KUTU)
        split_secim_frame.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        tk.Label(
            split_secim_frame, text="Hedef Küme (Split):",
            bg=BG_KUTU, fg=FG_CYAN, font=("Segoe UI", 8, "bold")
        ).pack(side="left")
        self.cb_upload_split = ttk.Combobox(
            split_secim_frame, textvariable=self.upload_split_target_var,
            values=(
                "Otomatik (ZIP / Klasör Yapısı)",
                "🧪 Doğrudan TEST Kümesi (test/)",
                "🏋️ Doğrudan TRAIN Kümesi (train/)",
                "🔍 Doğrudan VAL Kümesi (val/)",
            ),
            state="readonly", font=("Segoe UI", 8), style="Evren.TCombobox", width=28,
        )
        self.cb_upload_split.pack(side="right")
        self.upload_split_target_var.set("Otomatik (ZIP / Klasör Yapısı)")
        chk_box = tk.Frame(sol_kart, bg=BG_KUTU)
        chk_box.grid(row=4, column=0, sticky="ew")
        for txt_cb, var in [
            ("Benzer / Mükerrer Görselleri Ele", self.dedup_var),
            ("Yükleme Sonrası Projeye Bağla", self.link_project_after_upload_var),
        ]:
            tk.Checkbutton(
                chk_box, text=txt_cb, variable=var, bg=BG_KUTU, fg=FG_METIN, selectcolor=BG_ENTRY,
                activebackground=BG_KUTU, activeforeground=FG_CYAN, font=("Segoe UI", 9),
                bd=0, highlightthickness=0, cursor="hand2", pady=3,
            ).pack(anchor="w")
        sag_kart = tk.Frame(
            orta, bg=BG_KUTU, padx=18, pady=16, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        sag_kart.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        sag_kart.columnconfigure(0, weight=1)
        sag_kart.rowconfigure(1, weight=1)
        tk.Label(
            sag_kart, text="2. Kaynak Klasör veya ZIP Arşivi",
            bg=BG_KUTU, fg=FG_CYAN, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 10))
        drop_zone = tk.Frame(
            sag_kart, bg="#051120", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#21466e", padx=16, pady=18, cursor="hand2",
        )
        drop_zone.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        drop_zone.columnconfigure(0, weight=1)
        drop_zone.rowconfigure(0, weight=1)
        dz_ic = tk.Frame(drop_zone, bg="#051120", cursor="hand2")
        dz_ic.grid(row=0, column=0)
        lbl_dz_icon = tk.Label(dz_ic, text="📂", bg="#051120", fg=FG_VURGU, font=("Segoe UI", 28), cursor="hand2")
        lbl_dz_icon.pack(pady=(0, 6))
        lbl_dz_baslik = tk.Label(
            dz_ic, text="Klasör veya .zip Seçmek İçin Tıklayın",
            bg="#051120", fg=FG_METIN, font=("Segoe UI", 10, "bold"), cursor="hand2",
        )
        lbl_dz_baslik.pack(pady=(0, 4))
        self.lbl_dz_yol = tk.Label(
            dz_ic, text="Henüz kaynak seçilmedi",
            bg="#051120", fg=FG_MUTED, font=("Segoe UI", 8), wraplength=340, cursor="hand2",
        )
        self.lbl_dz_yol.pack()
        for dz_w in (drop_zone, dz_ic, lbl_dz_icon, lbl_dz_baslik, self.lbl_dz_yol):
            dz_w.bind("<Button-1>", lambda _e: self._yerel_dataset_sec())
            dz_w.bind("<Enter>", lambda _e, b=drop_zone: b.config(highlightbackground=FG_CYAN))
            dz_w.bind("<Leave>", lambda _e, b=drop_zone: b.config(highlightbackground="#21466e"))
        yol_bar = tk.Frame(sag_kart, bg=BG_KUTU)
        yol_bar.grid(row=2, column=0, sticky="ew")
        yol_bar.columnconfigure(0, weight=1)
        tk.Entry(
            yol_bar, textvariable=self.yerel_dataset_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 8),
            bd=1, highlightthickness=1, highlightbackground=BORDER,
        ).grid(row=0, column=0, sticky="ew", ipady=5, padx=(0, 8))
        tk.Button(
            yol_bar, text="Gözat", bg="#162e45", activebackground="#214466",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=14, pady=5, command=self._yerel_dataset_sec,
        ).grid(row=0, column=1)
        alt_bar = tk.Frame(up_box, bg=BG_KART)
        alt_bar.grid(row=2, column=0, sticky="ew")
        alt_bar.columnconfigure(0, weight=1)
        self.lbl_upload_durum = tk.Label(
            alt_bar, text="Hazır — Kaynak seçip yüklemeyi başlatın",
            bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8, "bold"), anchor="w",
        )
        self.lbl_upload_durum.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        self.upload_progress = ttk.Progressbar(alt_bar, orient="horizontal", mode="determinate")
        self.upload_progress.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.btn_upload = tk.Button(
            alt_bar, text="🚀  Veri Setini Evren'e Yükle",
            bg="#d97706", activebackground="#f59e0b", fg="#040c17",
            font=("Segoe UI", 10, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=28, pady=9, command=self._dataset_yukle_baslat,
        )
        self.btn_upload.grid(row=2, column=0, sticky="e")
        self._upload_mod_gorsel_guncelle()
    def _yukle_ozetini_guncelle(self):
        proje_ad = "Seçilmedi"
        if self._selected_project_id:
            p = next((x for x in self._projects if x["id"] == self._selected_project_id), None)
            if p:
                proje_ad = p.get("name", "Seçilmedi")
        hedef_ds_ad = "Seçilmedi"
        if self.upload_hedef_mod_var.get() == "existing":
            ds_obj = self._yukle_secili_dataset_bul()
            if ds_obj:
                hedef_ds_ad = f"{ds_obj.get('name')} ({ds_obj.get('item_count', 0):,} görsel)"
            ozet_str = f"Mod: Mevcut Datasete Ekle  ·  Hedef: {hedef_ds_ad}"
        else:
            yeni_ad = self.yeni_ds_ad_var.get().strip() or "Yeni Veri Seti"
            ozet_str = f"Mod: Yeni Oluştur ({yeni_ad})  ·  Proje: {self.yukle_yeni_proje_var.get()}"
        if hasattr(self, "lbl_yukle_hedef_ozet"):
            self.lbl_yukle_hedef_ozet.config(text=ozet_str)
        if hasattr(self, "lbl_aktif_proje_bilgi"):
            self.lbl_aktif_proje_bilgi.config(
                text=f"Aktif Proje: {proje_ad}",
                fg=FG_CYAN if proje_ad != "Seçilmedi" else FG_MUTED,
            )
    def _yeni_versiyon_dialog(self, parent_dlg=None, on_success=None):
        did = self._selected_dataset_id
        dlg_parent = parent_dlg or self.dialog
        if not did:
            messagebox.showwarning("Veri Seti Yok", "Önce bir veri seti seçin.", parent=dlg_parent)
            return
        self.ver_redistribute_var.set(False)
        dlg = tk.Toplevel(dlg_parent)
        dlg.title("Yeni Sabit Versiyon Oluştur")
        dlg.geometry("520x360")
        pencereyi_ortala(dlg, dlg_parent)
        dlg.configure(bg=BG_PANEL)
        dlg.transient(dlg_parent)
        dlg.grab_set()
        box = tk.Frame(dlg, bg=BG_KART, padx=18, pady=16)
        box.pack(fill="both", expand=True)
        tk.Label(box, text="✨  Yeni Sabit Versiyon Oluştur", bg=BG_KART, fg=FG_SUCCESS, font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 10))
        tk.Label(box, text="Sürüm Etiketi:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Entry(box, textvariable=self.ver_tag_var, bg=BG_ENTRY, fg=FG_CYAN, font=("Segoe UI", 10, "bold"), insertbackground="white", bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER).pack(fill="x", ipady=4, pady=(2, 8))
        tk.Checkbutton(box, text="⚠️ Kümeleri Otomatik Dağıt (Önerilmez — ZIP küme yapısını bozar)", variable=self.ver_redistribute_var, bg=BG_KART, fg=FG_METIN, selectcolor=BG_ENTRY, font=("Segoe UI", 8)).pack(anchor="w", pady=(0, 8))
        tk.Label(box, text="Açıklama:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Entry(box, textvariable=self.ver_desc_var, bg=BG_ENTRY, fg="white", font=("Segoe UI", 9), insertbackground="white", bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER).pack(fill="x", ipady=4, pady=(2, 12))
        def _olustur():
            self._yeni_versiyon_olustur(on_success=on_success, parent_dlg=dlg_parent)
            dlg.destroy()
        btn_row = tk.Frame(box, bg=BG_KART)
        btn_row.pack(fill="x", side="bottom")
        tk.Button(btn_row, text="İptal", bg="#162e45", fg="white", font=("Segoe UI", 9), relief="flat", bd=0, padx=12, pady=5, command=dlg.destroy).pack(side="left")
        tk.Button(btn_row, text="➕ Versiyon Oluştur", bg="#059669", activebackground="#10b981", fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, padx=16, pady=5, command=_olustur).pack(side="right")
    def _on_egitim_versiyon_secildi(self, _e=None):
        if not hasattr(self, "cb_egitim_versiyon"):
            return
        sel_val = self.train_version_var.get() or self.cb_egitim_versiyon.get()
        if not sel_val:
            return
        v = next((x for x in self._versions if x.get("version_tag") == sel_val), None)
        if v:
            self._selected_version_id = v["id"]
            if hasattr(self, "tree_versions"):
                try:
                    self.tree_versions.selection_set(v["id"])
                except Exception:
                    pass
            self._egitim_ozetini_guncelle()
    def _hp_parametreleri_yukle(self):
        """Excel (.xlsx), CSV, TXT veya JSON dosyasından hiperparametreleri okur ve kokpite uygular.
        Eksik veya değeri girilmemiş parametrelerin kutusunu sarı (uyarı) ile vurgular.
        """
        dosya = filedialog.askopenfilename(
            parent=self.dialog,
            title="Hiperparametreleri Yükle (Excel / CSV / TXT / JSON)",
            filetypes=[
                ("Desteklenen Dosyalar (*.xlsx;*.csv;*.txt;*.json)", "*.xlsx;*.csv;*.txt;*.json"),
                ("Excel Çalışma Kitabı (*.xlsx)", "*.xlsx"),
                ("CSV Dosyaları (*.csv)", "*.csv"),
                ("Metin Dosyaları (*.txt)", "*.txt"),
                ("JSON Dosyaları (*.json)", "*.json"),
                ("Tüm Dosyalar (*.*)", "*.*"),
            ],
        )
        if not dosya:
            return
        p_dosya = Path(dosya)
        if not p_dosya.exists():
            messagebox.showerror("Hata", "Seçilen dosya bulunamadı.", parent=self.dialog)
            return
        yuklenen_sozluk: Dict[str, Any] = {}
        uzanti = p_dosya.suffix.lower()
        try:
            if uzanti == ".xlsx":
                yuklenen_sozluk = hiperparametreleri_excelden_oku(dosya)
            elif uzanti == ".json":
                with open(dosya, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    if "hyperparameters" in data and isinstance(data["hyperparameters"], dict):
                        yuklenen_sozluk = data["hyperparameters"]
                    elif "parameters" in data and isinstance(data["parameters"], dict):
                        yuklenen_sozluk = data["parameters"]
                    else:
                        yuklenen_sozluk = data
            elif uzanti in (".txt", ".yaml", ".yml", ".ini", ".conf"):
                with open(dosya, "r", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith("#") or line.startswith("//") or line.startswith(";"):
                            continue
                        if "=" in line:
                            parts = line.split("=", 1)
                        elif ":" in line:
                            parts = line.split(":", 1)
                        elif "\t" in line:
                            parts = line.split("\t", 1)
                        elif "," in line:
                            parts = line.split(",", 1)
                        else:
                            continue
                        k = parts[0].strip().strip('"').strip("'")
                        v = parts[1].strip().strip('"').strip("'")
                        if k:
                            yuklenen_sozluk[k] = v
            else:
                with open(dosya, "r", encoding="utf-8-sig", errors="replace") as f:
                    sample = f.read(4096)
                    f.seek(0)
                    sep = ";" if (sample.count(";") > sample.count(",")) else ","
                    reader = csv.reader(f, delimiter=sep)
                    header_checked = False
                    val_col_idx = 1
                    for row in reader:
                        if not row:
                            continue
                        k = row[0].strip().strip('"').strip("'")
                        if not k:
                            continue
                        if not header_checked and k.lower() in (
                            "parametre", "parameter", "key", "ad", "param", "parametre kodu", "parametre_kodu"
                        ):
                            header_checked = True
                            row_lower = [str(c).lower().strip() for c in row]
                            for col_cand in ("değer", "deger", "value", "val"):
                                if col_cand in row_lower:
                                    val_col_idx = row_lower.index(col_cand)
                                    break
                            continue
                        header_checked = True
                        if len(row) > val_col_idx:
                            v = row[val_col_idx].strip().strip('"').strip("'")
                        elif len(row) > 1:
                            v = row[1].strip().strip('"').strip("'")
                        else:
                            v = ""
                        yuklenen_sozluk[k] = v
        except Exception as e:
            self._log_ekle(f"Hiperparametre dosyası okuma hatası: {e}")
            messagebox.showerror("Okuma Hatası", f"Dosya formatı okunamadı:\n{e}", parent=self.dialog)
            return
        self._hp_tum_sarilari_temizle()
        yuklenen_sayisi = 0
        eksik_keys: List[str] = []
        for spec in EVREN_PARAM_SPECS:
            k = spec["key"]
            if k not in self.hp_vars:
                continue
            deger_var = False
            raw_val = None
            if k in yuklenen_sozluk:
                raw_val = yuklenen_sozluk[k]
                if raw_val is not None:
                    s_raw = str(raw_val).strip()
                    if s_raw != "" and s_raw.lower() not in ("none", "null", "nan", "nil", "undefined"):
                        deger_var = True
            if deger_var:
                try:
                    ptype = spec["type"]
                    if ptype in ("int", "int_combo"):
                        self.hp_vars[k].set(int(float(raw_val)))
                    elif ptype == "float":
                        self.hp_vars[k].set(float(raw_val))
                    elif ptype == "bool":
                        if isinstance(raw_val, bool):
                            self.hp_vars[k].set(raw_val)
                        else:
                            self.hp_vars[k].set(str(raw_val).strip().lower() in ("true", "1", "evet", "yes", "on", "açık", "acik"))
                    elif ptype == "cache":
                        sval = str(raw_val).strip().lower()
                        if sval in ("ram", "true"):
                            self.hp_vars[k].set("RAM")
                        elif sval in ("false", "kapalı", "kapali"):
                            self.hp_vars[k].set("Kapalı")
                        else:
                            self.hp_vars[k].set("Disk (NVMe)")
                    elif ptype == "choice" and k == "optimizer":
                        sval = str(raw_val).strip()
                        opt_val = "Otomatik" if sval.lower() in ("auto", "otomatik") else sval
                        self.hp_vars[k].set(opt_val)
                    else:
                        self.hp_vars[k].set(str(raw_val).strip())
                    yuklenen_sayisi += 1
                except Exception:
                    eksik_keys.append(f"{k} (Geçersiz format)")
                    self._hp_sari_vurgula(k)
            else:
                eksik_keys.append(k)
                self._hp_sari_vurgula(k)
        meta_run = yuklenen_sozluk.get("_run_name") or yuklenen_sozluk.get("run_name")
        if meta_run and hasattr(self, "run_name_var"):
            self.run_name_var.set(meta_run)
        meta_arch = yuklenen_sozluk.get("arch") or yuklenen_sozluk.get("_architecture")
        if meta_arch:
            for s_cand in ("n", "s", "m", "l", "x"):
                if meta_arch.endswith(s_cand) and len(meta_arch) > 2 and meta_arch[:-1] in ("yolo11", "yolo26", "yolov10", "yolov9", "yolov8"):
                    self.train_arch_var.set(meta_arch[:-1])
                    self.train_size_var.set(s_cand)
                    break
            else:
                if meta_arch in ("yolo11", "yolo26", "yolov10", "yolov9", "yolov8", "rtdetr", "rfdetr", "dfine"):
                    self.train_arch_var.set(meta_arch)
        meta_size = yuklenen_sozluk.get("size")
        if meta_size and meta_size in ("n", "s", "m", "l", "x"):
            self.train_size_var.set(meta_size)
        meta_proj = yuklenen_sozluk.get("_project_name") or yuklenen_sozluk.get("project_name")
        if meta_proj and hasattr(self, "cb_train_project") and meta_proj in self.cb_train_project["values"]:
            self.train_project_var.set(meta_proj)
        self._preset_active_key = "custom"
        for pk, card_data in getattr(self, "_preset_cards", {}).items():
            f = card_data["frame"]
            l_b = card_data["lbl_baslik"]
            l_a = card_data["lbl_alt"]
            f.config(bg="#081829", highlightbackground="#162e45", highlightthickness=1)
            l_b.config(bg="#081829", fg="#94a3b8", font=("Segoe UI", 8, "bold"))
            l_a.config(bg="#081829", fg="#64748b", font=("Segoe UI", 7))
        if hasattr(self, "lbl_step3_badge"):
            self.lbl_step3_badge.config(
                text="📁 Excel'den Yüklendi", bg="#064e3b", fg="#6ee7b7", padx=8, pady=1
            )
        self._egitim_ozetini_guncelle()
        try:
            self._egitim_maliyet_guncelle()
        except Exception:
            pass
        self._aktif_varsayilanlari_guncelle(f"Yüklenen: {p_dosya.name}")
        msg_title = "Parametre Yükleme Sonucu"
        if eksik_keys:
            uyari_metni = (
                f"📥 {yuklenen_sayisi} parametre başarıyla dosyadan yüklendi.\n\n"
                f"⚠️ DİKKAT: {len(eksik_keys)} adet parametre dosyada eksik veya değeri boş olduğu için "
                f"SARI renkle vurgulandı:\n• " + "\n• ".join(eksik_keys[:12])
            )
            if len(eksik_keys) > 12:
                uyari_metni += f"\n... ve {len(eksik_keys) - 12} parametre daha."
            uyari_metni += "\n\n👉 Lütfen sarı ile işaretlenen kutuları kontrol edip manuel olarak doldurunuz. Kutuya tıkladığınızda veya değer girdiğinizde sarı uyarı otomatik kalkacaktır."
            self._log_ekle(f"Parametreler yüklendi: {yuklenen_sayisi} başarılı, {len(eksik_keys)} eksik (sarı vurgulandı).")
            messagebox.showwarning(msg_title, uyari_metni, parent=self.dialog)
        else:
            self._log_ekle(f"Tüm hiperparametreler ({yuklenen_sayisi} adet) eksiksiz yüklendi: {p_dosya.name}")
            arch_gosterim = f"{self.train_arch_var.get()}{self.train_size_var.get()}"
            msg_body = (
                f"✅ Tüm hiperparametreler ({yuklenen_sayisi} adet) eksiksiz yüklendi ve kokpite uygulandı!\n\n"
                f"• Mimari: {arch_gosterim}\n"
                f"• Çözünürlük: {self.hp_imgsz.get()}px\n"
                f"• Batch: {self.hp_batch.get()}\n"
                f"• Epochs: {self.hp_epochs.get()}\n"
                f"• Optimizer: {self.hp_vars.get('optimizer', tk.StringVar()).get()}\n\n"
                f"Parametreler sol ve sağ kokpitte seçili ve hazır hale getirildi."
            )
            messagebox.showinfo(
                msg_title,
                msg_body,
                parent=self.dialog,
            )
    def _hp_sozlukten_kokpite_yukle(self, hp_dict: Dict[str, Any], meta_dict: Optional[Dict[str, Any]] = None):
        """Doğrudan verilen bir sözlükten (hyperparams ve meta) hiperparametreleri kokpite yükler."""
        if not hp_dict and not meta_dict:
            return
        sozluk = dict(hp_dict or {})
        if meta_dict:
            for mk, mv in meta_dict.items():
                if mk not in sozluk:
                    sozluk[mk] = mv
        for spec in EVREN_PARAM_SPECS:
            k = spec["key"]
            if k not in self.hp_vars or k not in sozluk:
                continue
            raw_val = sozluk[k]
            if raw_val is None or str(raw_val).strip() in ("", "None", "null", "nan"):
                continue
            try:
                ptype = spec["type"]
                if ptype in ("int", "int_combo"):
                    self.hp_vars[k].set(int(float(raw_val)))
                elif ptype == "float":
                    self.hp_vars[k].set(float(raw_val))
                elif ptype == "bool":
                    if isinstance(raw_val, bool):
                        self.hp_vars[k].set(raw_val)
                    else:
                        self.hp_vars[k].set(str(raw_val).strip().lower() in ("true", "1", "evet", "yes", "on", "açık", "acik"))
                elif ptype == "cache":
                    sval = str(raw_val).strip().lower()
                    if sval in ("ram", "true"):
                        self.hp_vars[k].set("RAM")
                    elif sval in ("false", "kapalı", "kapali"):
                        self.hp_vars[k].set("Kapalı")
                    else:
                        self.hp_vars[k].set("Disk (NVMe)")
                elif ptype == "choice" and k == "optimizer":
                    sval = str(raw_val).strip()
                    opt_val = "Otomatik" if sval.lower() in ("auto", "otomatik") else sval
                    self.hp_vars[k].set(opt_val)
                elif isinstance(raw_val, (list, tuple)):
                    self.hp_vars[k].set(", ".join(str(x).strip() for x in raw_val if str(x).strip()))
                else:
                    self.hp_vars[k].set(str(raw_val).strip())
            except Exception:
                pass
        meta_run = sozluk.get("_run_name") or sozluk.get("run_name")
        if meta_run and hasattr(self, "run_name_var"):
            self.run_name_var.set(meta_run)
        meta_arch = sozluk.get("arch") or sozluk.get("_architecture") or sozluk.get("architecture")
        if meta_arch:
            for s_cand in ("n", "s", "m", "l", "x"):
                if meta_arch.endswith(s_cand) and len(meta_arch) > 2 and meta_arch[:-1] in ("yolo11", "yolo26", "yolov10", "yolov9", "yolov8"):
                    self.train_arch_var.set(meta_arch[:-1])
                    self.train_size_var.set(s_cand)
                    break
            else:
                if meta_arch in ("yolo11", "yolo26", "yolov10", "yolov9", "yolov8", "rtdetr", "rfdetr", "dfine"):
                    self.train_arch_var.set(meta_arch)
        meta_size = sozluk.get("size")
        if meta_size and meta_size in ("n", "s", "m", "l", "x"):
            self.train_size_var.set(meta_size)
        meta_proj = sozluk.get("_project_name") or sozluk.get("project_name")
        if meta_proj and hasattr(self, "cb_train_project") and meta_proj in self.cb_train_project["values"]:
            self.train_project_var.set(meta_proj)
        self._preset_active_key = "custom"
        for pk, card_data in getattr(self, "_preset_cards", {}).items():
            f = card_data["frame"]
            l_b = card_data["lbl_baslik"]
            l_a = card_data["lbl_alt"]
            f.config(bg="#081829", highlightbackground="#162e45", highlightthickness=1)
            l_b.config(bg="#081829", fg="#94a3b8", font=("Segoe UI", 8, "bold"))
            l_a.config(bg="#081829", fg="#64748b", font=("Segoe UI", 7))
        if hasattr(self, "lbl_step3_badge"):
            self.lbl_step3_badge.config(
                text="📁 Modelden Aktarıldı", bg="#064e3b", fg="#6ee7b7", padx=8, pady=1
            )
        self._aktif_varsayilanlari_guncelle("Aktarılan Parametreler")
        self._egitim_ozetini_guncelle()
        try:
            self._egitim_maliyet_guncelle()
        except Exception:
            pass
    def _datasetleri_yukle(self):
        if not self.api_key_var.get().strip():
            return
        proje_secim = self.ds_proje_filtre_var.get() if hasattr(self, "ds_proje_filtre_var") else "Tüm Projeler"
        scope = TR_SCOPE.get(self.ds_scope_var.get(), self.ds_scope_var.get())
        sort = TR_SORT.get(self.ds_sort_var.get(), self.ds_sort_var.get())
        order = TR_ORDER.get(self.ds_order_var.get(), self.ds_order_var.get())
        health = self.ds_health_var.get()
        search = self.ds_search_var.get()
        proje_obj = next((p for p in self._projects if p["name"] == proje_secim), None) if proje_secim != "Tüm Projeler" else None
        def _w():
            try:
                if proje_obj:
                    ds = self.client.get_project_datasets(proje_obj["id"])
                    for item in ds:
                        cached = self._dataset_cache_map.get(item.get("id"))
                        if cached:
                            for key in ("class_count", "health_grade", "health_score", "split_distribution", "annotated_count", "annotation_count"):
                                if (item.get(key) is None or item.get(key) == 0) and cached.get(key):
                                    item[key] = cached[key]
                    if search.strip():
                        q = search.strip().lower()
                        ds = [d for d in ds if q in str(d.get("name", "")).lower()]
                    if health:
                        ds = [d for d in ds if (d.get("health_grade") or "") == health]
                    reverse = (order == "desc")
                    if sort == "name":
                        ds.sort(key=lambda d: str(d.get("name", "")).lower(), reverse=reverse)
                    elif sort == "item_count":
                        ds.sort(key=lambda d: int(d.get("item_count") or 0), reverse=reverse)
                    elif sort == "health_score":
                        ds.sort(key=lambda d: float(d.get("health_score") or 0), reverse=reverse)
                    else:
                        ds.sort(key=lambda d: str(d.get("created_at", "")), reverse=reverse)
                else:
                    ds = self.client.list_datasets(
                        scope=scope, sort=sort, order=order, health_grade=health, search=search, page_size=50,
                    )
                def _u():
                    self._datasets = ds
                    if hasattr(self, "lbl_ds_baslik_bilgi"):
                        if proje_obj:
                            self.lbl_ds_baslik_bilgi.config(
                                text=f"  —  📁 '{proje_obj['name']}' projesindeki veri setleri ({len(ds)} adet)",
                                fg=FG_CYAN,
                            )
                        else:
                            self.lbl_ds_baslik_bilgi.config(
                                text="  —  Sade görünüm · Tüm metrik ve sağlık bilgileri",
                                fg=FG_MUTED,
                            )
                    self._datasetleri_tabloya_bas()
                self.dialog.after(0, _u)
            except Exception as e:
                self.dialog.after(0, lambda err=e: messagebox.showerror("Veri Seti Hatası", str(err), parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
    def _datasetleri_tabloya_bas(self):
        if not hasattr(self, "ds_kart_frame") or not self.ds_kart_frame.winfo_exists():
            return
        for w in self.ds_kart_frame.winfo_children():
            w.destroy()
        self._ds_kart_referanslari = {}
        if not self._selected_project_id and self.ds_proje_filtre_var.get() != "Tüm Projeler":
            bos_kutu = tk.Frame(self.ds_kart_frame, bg=BG_ENTRY, pady=80)
            bos_kutu.pack(fill="both", expand=True)
            tk.Label(
                bos_kutu, text="👈", font=("Segoe UI", 42),
                bg=BG_ENTRY, fg=FG_VURGU,
            ).pack(pady=(0, 14))
            tk.Label(
                bos_kutu,
                text="İşlem yapmak istediğiniz projeyi soldan seçin\nveya yeni bir proje oluşturun.",
                bg=BG_ENTRY, fg=FG_METIN, font=("Segoe UI", 13, "bold"), justify="center",
            ).pack(pady=(0, 10))
            tk.Label(
                bos_kutu,
                text="Bir proje seçtiğinizde o projeye ait veri setleri burada listelenecektir.",
                bg=BG_ENTRY, fg=FG_MUTED, font=("Segoe UI", 9), justify="center",
            ).pack()
            return
        for col in range(2):
            self.ds_kart_frame.columnconfigure(col, weight=1, uniform="ds_col")
        if not self._datasets:
            bos_kutu = tk.Frame(self.ds_kart_frame, bg=BG_ENTRY, pady=70)
            bos_kutu.grid(row=0, column=0, columnspan=2, sticky="nsew")
            tk.Label(
                bos_kutu, text="🗂️", font=("Segoe UI", 36),
                bg=BG_ENTRY, fg=FG_CYAN,
            ).pack(pady=(0, 10))
            tk.Label(
                bos_kutu,
                text="Bu projede henüz bir veri seti bulunmuyor.",
                bg=BG_ENTRY, fg=FG_METIN, font=("Segoe UI", 12, "bold"), justify="center",
            ).pack(pady=(0, 8))
            tk.Label(
                bos_kutu,
                text="Sağ üstteki '+ Yeni Veri Seti' butonuna tıklayarak ilk veri setinizi yükleyebilirsiniz.",
                bg=BG_ENTRY, fg=FG_MUTED, font=("Segoe UI", 9), justify="center",
            ).pack()
            return
        if not self._selected_dataset_id or not any(d["id"] == self._selected_dataset_id for d in self._datasets):
            self._selected_dataset_id = self._datasets[0]["id"]
            self._on_dataset_secildi()
        for idx, d in enumerate(self._datasets):
            did = d["id"]
            ad = d.get("name", "Veri Seti")
            adet = d.get("item_count", 0)
            sinif = d.get("class_count", 0)
            is_pub = d.get("visibility") == "public"
            vis_str = "🌐 Açık" if is_pub else "🔒 Özel"
            vis_fg = "#94a3b8" if is_pub else "#fbbf24"
            secili = did == self._selected_dataset_id
            base_bg = "#071728"
            sec_bg = "#0c243d"
            kart_bg = sec_bg if secili else base_bg
            kart = tk.Frame(
                self.ds_kart_frame, bg=kart_bg, bd=1, relief="flat",
                highlightthickness=2 if secili else 1,
                highlightbackground="#0284c7" if secili else "#13253b",
                padx=16, pady=14, cursor="hand2",
            )
            kart.grid(row=idx // 2, column=idx % 2, sticky="nsew", padx=6, pady=6)
            ust = tk.Frame(kart, bg=kart_bg)
            ust.pack(fill="x")
            l_ad = tk.Label(
                ust, text=f"🗂️  {ad}", bg=kart_bg, fg="white" if secili else FG_METIN,
                font=("Segoe UI", 11, "bold"), anchor="w", justify="left", wraplength=280,
            )
            l_ad.pack(side="left", fill="x", expand=True)
            sag_ust = tk.Frame(ust, bg=kart_bg)
            sag_ust.pack(side="right")
            btn_del_sq = self._cop_butonu_olustur(
                sag_ust,
                command=lambda x=did, a=ad: self._dataset_sil(x, a),
                width=29,
                height=25,
            )
            btn_del_sq.pack(side="top", anchor="center", pady=(0, 4))
            l_vis = tk.Label(
                sag_ust, text=vis_str, bg="#07192b", fg=vis_fg,
                font=("Segoe UI", 8, "bold"), padx=5, pady=1,
            )
            l_vis.pack(side="top", anchor="center")
            orta = tk.Frame(kart, bg=kart_bg)
            orta.pack(fill="x", pady=(10, 12))
            pill_bg = "#040e1a"
            pill_frame = tk.Frame(orta, bg=pill_bg, padx=10, pady=5, bd=1, relief="flat",
                                  highlightthickness=1, highlightbackground="#162e4a")
            pill_frame.pack(side="left")
            l_bilgi = tk.Label(
                pill_frame, text=f"📷  {adet:,} Görsel    ·    🏷️  {sinif} Sınıf",
                bg=pill_bg, fg="#93c5fd" if secili else "#94a3b8", font=("Segoe UI", 9, "bold"),
            )
            l_bilgi.pack()
            alt = tk.Frame(kart, bg=kart_bg)
            alt.pack(fill="x", side="bottom")
            btn_satir = tk.Frame(alt, bg=kart_bg)
            btn_satir.pack(fill="x", pady=(0, 6))
            btn_veri_ekle = tk.Button(
                btn_satir, text="📦 Veri Ekle", bg="#162e45", activebackground="#214466",
                fg="#38bdf8", font=("Segoe UI", 8, "bold"),
                relief="flat", bd=0, padx=8, pady=5, cursor="hand2",
                command=lambda x=did: self._proje_ds_yukle_git(x),
            )
            btn_veri_ekle.pack(side="left", fill="x", expand=True, padx=(0, 4))
            btn_indir = tk.Button(
                btn_satir, text="📥 İndir (.zip)", bg="#162e45", activebackground="#214466",
                fg="#10b981", font=("Segoe UI", 8, "bold"),
                relief="flat", bd=0, padx=8, pady=5, cursor="hand2",
                command=lambda x=did: self._secili_dataseti_indir(x),
            )
            btn_indir.pack(side="left", fill="x", expand=True, padx=(0, 4))
            btn_surumler = tk.Button(
                btn_satir, text="🏷️ Sürümler", bg="#162e45", activebackground="#214466",
                fg="#f59e0b", font=("Segoe UI", 8, "bold"),
                relief="flat", bd=0, padx=8, pady=5, cursor="hand2",
                command=lambda x=did: self._ac_versiyon_yonetimi_dialog(x),
            )
            btn_surumler.pack(side="left", fill="x", expand=True)
            btn_egit = tk.Button(
                alt, text="🚀 Bu Veri Setiyle Model Eğit", bg="#059669", activebackground="#10b981",
                fg="white", font=("Segoe UI", 9, "bold"),
                relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
                command=lambda x=did: self._proje_ds_egitime_git(x),
            )
            btn_egit.pack(fill="x", expand=True)
            self._ds_kart_referanslari[did] = (kart, [ust, l_ad, sag_ust, l_vis, orta, pill_frame, l_bilgi, alt, btn_satir], base_bg, sec_bg)
            def _on_enter(_e, k=kart, s=secili):
                if not s:
                    k.config(highlightbackground="#0284c7")
            def _on_leave(_e, k=kart, s=secili):
                if not s:
                    k.config(highlightbackground="#13253b")
            for w in (kart, ust, l_ad, l_vis, orta, pill_frame, l_bilgi, alt):
                w.bind("<Button-1>", lambda _e, x=did: self._ds_kart_sec(x))
                w.bind("<Button-3>", lambda e, x=did, a=ad: self._dataset_menu(e, x, a))
                w.bind("<Enter>", _on_enter)
                w.bind("<Leave>", _on_leave)
    def _dataset_menu(self, event, did: str, ds_name: str):
        menu = tk.Menu(
            self.dialog, tearoff=0,
            bg="#0b1b2e", fg="#f8fafc", activebackground="#0284c7", activeforeground="white",
            font=("Segoe UI", 9),
        )
        menu.add_command(label=f"✏️ Veri Setini Yeniden Adlandır...", command=lambda: self._dataset_ad_degistir(did, ds_name))
        menu.add_command(label="📥 ZIP Olarak İndir", command=lambda: self._secili_dataseti_indir(did))
        menu.add_command(label="🏷️ Sürümleri Yönet", command=lambda: self._ac_versiyon_yonetimi_dialog(did))
        menu.add_separator()
        menu.add_command(label=f"🗑️ Veri Setini Sil ({ds_name})", command=lambda: self._dataset_sil(did, ds_name))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
    def _dataset_ad_degistir(self, did: str, eski_ad: str):
        yeni_ad = simpledialog.askstring(
            "Veri Setini Yeniden Adlandır",
            f"'{eski_ad}' için yeni veri seti adını girin:",
            initialvalue=eski_ad,
            parent=self.dialog,
        )
        if not yeni_ad or not yeni_ad.strip() or yeni_ad.strip() == eski_ad:
            return
        yeni_ad = self._temiz_evren_adi(yeni_ad.strip())
        if not yeni_ad:
            return
        def _w():
            try:
                self.client.update_dataset(did, name=yeni_ad)
                self._log_ekle(f"Veri seti yeniden adlandırıldı: {eski_ad} -> {yeni_ad}")
                def _u():
                    self._datasetleri_yukle()
                    messagebox.showinfo("Başarılı", f"Veri seti adı '{yeni_ad}' olarak güncellendi.", parent=self.dialog)
                self.dialog.after(0, _u)
            except Exception as e:
                self._log_ekle(f"[HATA] Veri seti adı değiştirilemedi: {e}")
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", f"Veri seti adı güncellenemedi:\n{err}", parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
    def _dataset_sil(self, did: str, ds_name: str):
        onay = messagebox.askyesno(
            "Veri Setini Sil",
            f"'{ds_name}' veri setini EVREN üzerinden tamamen silmek istediğinize emin misiniz?\n\nBu işlem geri alınamaz.",
            icon="warning",
            parent=self.dialog,
        )
        if not onay:
            return
        def _w():
            try:
                self.client.delete_dataset(did)
                self._log_ekle(f"Veri seti silindi: {ds_name}")
                def _u():
                    self._datasets = [d for d in self._datasets if d.get("id") != did]
                    if self._selected_dataset_id == did:
                        self._selected_dataset_id = None
                    self._datasetleri_yukle()
                    messagebox.showinfo("Başarılı", f"'{ds_name}' veri seti EVREN üzerinden başarıyla silindi.", parent=self.dialog)
                self.dialog.after(0, _u)
            except Exception as e:
                err_str = str(e)
                if "404" in err_str:
                    def _u_404():
                        self._datasets = [d for d in self._datasets if d.get("id") != did]
                        if self._selected_dataset_id == did:
                            self._selected_dataset_id = None
                        self._datasetleri_yukle()
                        messagebox.showinfo("Bilgi", f"'{ds_name}' veri seti sunucuda zaten mevcut değil, liste EVREN ile senkronize edildi.", parent=self.dialog)
                    self.dialog.after(0, _u_404)
                    return
                self._log_ekle(f"[HATA] Veri seti silinemedi: {e}")
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", f"Veri seti silinemedi:\n{err}", parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
    def _on_dataset_secildi(self, _e=None):
        did = self._selected_dataset_id
        if not did:
            return
        ds = next((d for d in self._datasets if d["id"] == did), None)
        if ds:
            if hasattr(self, "lbl_secili_ds_egitim"):
                self.lbl_secili_ds_egitim.config(
                    text=f"Aktif Veri Seti: {ds['name']}  ({ds.get('item_count', 0):,} görsel · {ds.get('class_count', 0)} sınıf)"
                )
            self._versiyonlari_yukle()
            self._egitim_ozetini_guncelle()
        self._yukle_ozetini_guncelle()
    def _datasetle_egitime_gec(self):
        if not self._selected_dataset_id:
            messagebox.showwarning("Seçim Yok", "Lütfen tablodan bir veri seti seçin.", parent=self.dialog)
            return
        self._on_dataset_secildi()
        self._sekme_degistir("tab2")
    def _upload_mod_gorsel_guncelle(self):
        mevcut_mu = self.upload_hedef_mod_var.get() == "existing"
        if hasattr(self, "btn_up_mod_new") and hasattr(self, "btn_up_mod_existing"):
            self.btn_up_mod_new.config(
                bg="#0c2d4d" if not mevcut_mu else BG_ENTRY,
                fg=FG_CYAN if not mevcut_mu else FG_MUTED,
            )
            self.btn_up_mod_existing.config(
                bg="#0c2d4d" if mevcut_mu else BG_ENTRY,
                fg=FG_CYAN if mevcut_mu else FG_MUTED,
            )
    def _upload_mod_degisti(self):
        self._upload_mod_gorsel_guncelle()
        if self.upload_hedef_mod_var.get() == "existing":
            self.yukle_yeni_frame.grid_forget()
            self.yukle_mevcut_frame.grid(row=0, column=0, sticky="ew")
            self._yukle_proje_seceneklerini_doldur()
            self._on_yukle_proje_secildi()
        else:
            self.yukle_mevcut_frame.grid_forget()
            self.yukle_yeni_frame.grid(row=0, column=0, sticky="ew")
        self._yukle_ozetini_guncelle()
    def _yukle_dataset_listesini_guncelle(self):
        etiketler = [
            f"{d.get('name', '-')} ({d.get('item_count', 0):,} görsel)"
            for d in self._yukle_proje_ds_listesi
        ]
        if hasattr(self, "cb_yukle_dataset"):
            self.cb_yukle_dataset.configure(values=etiketler if etiketler else ["(Bu projede dataset yok)"])
        hedef_idx = None
        target_id = self._yukle_hedef_dataset_id or self._selected_dataset_id
        if target_id:
            for idx, d in enumerate(self._yukle_proje_ds_listesi):
                if d.get("id") == target_id:
                    hedef_idx = idx
                    break
        if etiketler:
            sec_idx = hedef_idx if hedef_idx is not None else 0
            self.yukle_dataset_var.set(etiketler[sec_idx])
            self._yukle_hedef_dataset_id = self._yukle_proje_ds_listesi[sec_idx]["id"]
        else:
            self.yukle_dataset_var.set("(Bu projede dataset yok)")
            self._yukle_hedef_dataset_id = None
        self._yukle_ozetini_guncelle()
    def _on_yukle_dataset_secildi(self):
        ds_obj = self._yukle_secili_dataset_bul()
        if ds_obj:
            self._yukle_hedef_dataset_id = ds_obj["id"]
            self._selected_dataset_id = ds_obj["id"]
        self._yukle_ozetini_guncelle()
    def _yukle_secili_dataset_bul(self) -> Optional[Dict[str, Any]]:
        sec_txt = self.yukle_dataset_var.get()
        for d in self._yukle_proje_ds_listesi:
            if f"{d.get('name', '-')} ({d.get('item_count', 0):,} görsel)" == sec_txt:
                return d
        if self._yukle_hedef_dataset_id:
            m = next((d for d in self._yukle_proje_ds_listesi if d.get("id") == self._yukle_hedef_dataset_id), None)
            if m:
                return m
        if self._selected_dataset_id:
            return next((d for d in self._datasets if d.get("id") == self._selected_dataset_id), None)
        return None
    def _yerel_dataset_sec(self):
        """Kaynak seçimi: ZIP (hızlı) veya klasör. Tıklayınca küçük bir menü açılır."""
        menu = tk.Menu(
            self.dialog, tearoff=0, bg="#0b1728", fg="#f8fafc",
            activebackground="#d97706", activeforeground="white", font=("Segoe UI", 10, "bold"),
        )
        menu.add_command(label="🗜️  ZIP Dosyası Seç  (hızlı)", command=self._yerel_zip_sec)
        menu.add_command(label="📁  Klasör Seç  (otomatik ZIP)", command=self._yerel_klasor_sec)
        try:
            x, y = self.dialog.winfo_pointerx(), self.dialog.winfo_pointery()
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()
    def _yerel_zip_sec(self):
        yol = filedialog.askopenfilename(
            parent=self.dialog, title="Dataset ZIP Seçin",
            filetypes=[("ZIP Arşivi", "*.zip"), ("Tüm Dosyalar", "*.*")],
        )
        self._yerel_kaynak_ayarla(yol)
    def _yerel_klasor_sec(self):
        yol = filedialog.askdirectory(parent=self.dialog, title="Evren'e Yüklenecek Dataset Klasörünü Seçin")
        self._yerel_kaynak_ayarla(yol)
    def _yerel_kaynak_ayarla(self, yol):
        if yol:
            self.yerel_dataset_var.set(yol)
            if hasattr(self, "lbl_dz_yol"):
                p = Path(yol)
                tip = "ZIP Arşivi" if p.is_file() else "Klasör (Otomatik ZIP)"
                self.lbl_dz_yol.config(text=f"✓ {p.name}  ({tip})", fg=FG_SUCCESS)
            if not self.yeni_ds_ad_var.get().strip():
                self.yeni_ds_ad_var.set(Path(yol).stem)
            self._yukle_ozetini_guncelle()
    def _dataset_yukle_baslat(self):
        if not self.bagli_mi:
            messagebox.showwarning("Bağlantı Yok", "Önce EVREN platformuna bağlanın.", parent=self.dialog)
            return
        yerel = self.yerel_dataset_var.get().strip()
        if not yerel or not Path(yerel).exists():
            messagebox.showwarning("Yol Geçersiz", "Lütfen geçerli bir dataset klasörü veya ZIP dosyası seçin.", parent=self.dialog)
            return
        mod = self.upload_hedef_mod_var.get()
        hedef_ds_obj = None
        hedef_proje_id = None
        if mod == "new":
            if not self.yeni_ds_ad_var.get().strip():
                messagebox.showwarning("Ad Eksik", "Lütfen yeni veri seti için bir ad girin.", parent=self.dialog)
                return
            p_ad = self.yukle_yeni_proje_var.get()
            if p_ad and p_ad != "(Proje Bağlama)":
                p_obj = next((x for x in self._projects if x["name"] == p_ad), None)
                if p_obj:
                    hedef_proje_id = p_obj["id"]
        else:
            hedef_ds_obj = self._yukle_secili_dataset_bul()
            if not hedef_ds_obj:
                messagebox.showwarning(
                    "Dataset Seçilmedi",
                    "Lütfen proje ve içerisinden veri eklenecek hedef dataseti seçin.",
                    parent=self.dialog,
                )
                return
            p_ad = self.yukle_proje_var.get()
            if p_ad and p_ad != "Tüm Veri Setlerim":
                p_obj = next((x for x in self._projects if x["name"] == p_ad), None)
                if p_obj:
                    hedef_proje_id = p_obj["id"]
        yeni_ds_ad_deger = self.yeni_ds_ad_var.get().strip()
        yeni_ds_vis_deger = TR_VIS.get(self.yeni_ds_vis_var.get(), self.yeni_ds_vis_var.get())
        dedup_secili = bool(self.dedup_var.get())
        link_proj_secili = bool(self.link_project_after_upload_var.get())
        self.btn_upload.config(state="disabled", text="⏳ Hazırlanıyor & EVREN'e Yükleniyor...")
        self.upload_progress.configure(value=2)
        if hasattr(self, "lbl_upload_durum"):
            self.lbl_upload_durum.config(text="⏳ Yükleme hazırlanıyor...", fg=FG_VURGU)
        def _worker():
            gecici_zip = None
            try:
                p = Path(yerel)
                split_secimi = self.upload_split_target_var.get().lower()
                explicit_split = None
                if "test" in split_secimi:
                    explicit_split = "test"
                elif "val" in split_secimi:
                    explicit_split = "val"
                elif "train" in split_secimi:
                    explicit_split = "train"
                aktif_siniflar = ["ucak"]
                try:
                    if hedef_ds_obj:
                        st = self.client.get_dataset_stats(hedef_ds_obj["id"])
                        c_dist = st.get("class_distribution") or []
                        if c_dist:
                            aktif_siniflar = [c.get("name", "ucak") for c in c_dist]
                except Exception:
                    pass
                yaml_str = "names:\n" + "\n".join(f"  {idx}: {cname}" for idx, cname in enumerate(aktif_siniflar)) + f"\nnc: {len(aktif_siniflar)}\n"
                def _norm_entry(rel_str, container_name):
                    parts = rel_str.replace('\\', '/').strip('/').split('/')
                    if not parts or parts == ['']:
                        return None
                    lower_parts = [part.lower() for part in parts]
                    if lower_parts[-1] in ('data.yaml', 'data.yml', 'classes.txt', 'notes.json'):
                        return lower_parts[-1]
                    split_idx = -1
                    split_name = None
                    for idx, part in enumerate(lower_parts[:-1]):
                        if part in ('train', 'val', 'validation', 'test'):
                            split_name = 'val' if part == 'validation' else part
                            split_idx = idx
                            break
                    if split_name:
                        sub_parts = parts[split_idx+1:]
                        lower_sub = [s.lower() for s in sub_parts]
                        for s_idx, s in enumerate(lower_sub):
                            if s in ('images', 'labels'):
                                return f'{split_name}/{s}/' + '/'.join(sub_parts[s_idx+1:])
                        return f'{split_name}/' + '/'.join(sub_parts)
                    split = explicit_split
                    if not split:
                        c_lower = container_name.lower()
                        if 'test' in c_lower:
                            split = 'test'
                        elif 'val' in c_lower or 'valid' in c_lower:
                            split = 'val'
                        elif 'train' in c_lower:
                            split = 'train'
                    for idx, part in enumerate(lower_parts):
                        if part in ('images', 'labels'):
                            target_prefix = f'{split}/' if split else ''
                            return f'{target_prefix}{part}/' + '/'.join(parts[idx+1:])
                    return '/'.join(parts)
                if p.is_dir():
                    self._log_ekle(f"Klasör akıllı YOLO mimarisinde arşivleniyor: {p.name}")
                    self.dialog.after(0, lambda: (
                        self.upload_progress.configure(value=6),
                        self.lbl_upload_durum.config(text=f"📦 Klasör otomatik kümelere göre ZIP arşivine dönüştürülüyor: {p.name}...", fg=FG_CYAN),
                    ))
                    zip_base = str(p.parent / f"{p.name}_evren_upload.zip")
                    gecici_zip = Path(zip_base)
                    has_yaml = False
                    _STORED_EXT = ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif')
                    dosyalar = [fp for fp in p.rglob('*') if fp.is_file()]
                    toplam_dosya = max(1, len(dosyalar))
                    with zipfile.ZipFile(gecici_zip, 'w', zipfile.ZIP_STORED) as zout:
                        for n_i, file_path in enumerate(dosyalar):
                            rel_path = file_path.relative_to(p)
                            norm_name = _norm_entry(str(rel_path), p.name)
                            if norm_name:
                                if norm_name.lower().endswith(('data.yaml', 'data.yml', 'classes.txt')):
                                    has_yaml = True
                                ct = zipfile.ZIP_STORED if norm_name.lower().endswith(_STORED_EXT) else zipfile.ZIP_DEFLATED
                                zout.write(file_path, norm_name, compress_type=ct)
                            if n_i % 250 == 0:
                                pv = 6 + int((n_i / toplam_dosya) * 4)
                                self.dialog.after(0, lambda v=pv, a=n_i, t=toplam_dosya: (
                                    self.upload_progress.configure(value=v),
                                    self.lbl_upload_durum.config(text=f"📦 Arşivleniyor: {a:,}/{t:,} dosya", fg=FG_CYAN),
                                ))
                        if not has_yaml:
                            zout.writestr("data.yaml", yaml_str)
                    zip_path = gecici_zip
                else:
                    self._log_ekle(f"ZIP dosyası analiz ediliyor ve otomatik kümelere göre düzenleniyor: {p.name}")
                    self.dialog.after(0, lambda: (
                        self.upload_progress.configure(value=8),
                        self.lbl_upload_durum.config(text=f"📦 ZIP içeriği analiz ediliyor: {p.name}...", fg=FG_CYAN),
                    ))
                    gecici_zip = Path(str(p.parent / f"{p.stem}_evren_upload.zip"))
                    hizli_uygun = False
                    try:
                        with zipfile.ZipFile(p, 'r') as z_chk:
                            adlar = [i.filename for i in z_chk.infolist() if not i.is_dir()]
                        yaml_var = any(a.lower().endswith(('data.yaml', 'data.yml')) and '/' not in a.strip('/') for a in adlar)
                        degisen = any(_norm_entry(a, p.stem) != a.replace('\\', '/').strip('/') for a in adlar)
                        hizli_uygun = bool(adlar) and yaml_var and not degisen
                    except Exception:
                        hizli_uygun = False
                    if hizli_uygun:
                        self._log_ekle(f"ZIP zaten uygun yapıda, yeniden paketlenmeden doğrudan yükleniyor: {p.name}")
                        self.dialog.after(0, lambda: self.lbl_upload_durum.config(text="⚡ ZIP doğrudan yükleniyor (yeniden paketleme yok)...", fg=FG_CYAN))
                        gecici_zip = None
                        zip_path = p
                    else:
                      has_yaml = False
                      with zipfile.ZipFile(p, 'r') as zin, zipfile.ZipFile(gecici_zip, 'w', zipfile.ZIP_STORED) as zout:
                        for item in zin.infolist():
                            if item.is_dir():
                                continue
                            norm_name = _norm_entry(item.filename, p.stem)
                            if norm_name:
                                if norm_name.lower().endswith(('data.yaml', 'data.yml', 'classes.txt')):
                                    has_yaml = True
                                data = zin.read(item.filename)
                                ct = zipfile.ZIP_DEFLATED if norm_name.lower().endswith(('.txt', '.yaml', '.yml', '.json')) else zipfile.ZIP_STORED
                                zout.writestr(norm_name, data, compress_type=ct)
                        if not has_yaml:
                            zout.writestr("data.yaml", yaml_str)
                      zip_path = gecici_zip
                if mod == "new":
                    ds_ad = self._temiz_evren_adi(yeni_ds_ad_deger)
                    self._log_ekle(f"Yeni veri seti oluşturuluyor: {ds_ad}")
                    self.dialog.after(0, lambda: self.lbl_upload_durum.config(text=f"✨ EVREN'de veri seti oluşturuluyor: {ds_ad}...", fg=FG_CYAN))
                    created = self.client.create_dataset(
                        ds_ad, modality="VISION", visibility=yeni_ds_vis_deger,
                    )
                    dataset_id = created["id"]
                else:
                    dataset_id = hedef_ds_obj["id"]
                    ds_ad = hedef_ds_obj.get("name", dataset_id)
                    self._log_ekle(f"Mevcut veri setinin içine yükleniyor: {ds_ad}")
                def _pcb(pct, msg):
                    self.dialog.after(0, lambda v=pct, m=msg: (
                        self.upload_progress.configure(value=v),
                        self.lbl_upload_durum.config(text=f"⏳ {m}", fg=FG_CYAN),
                    ))
                    self._log_ekle(msg)
                imp_res = self.client.import_zip(
                    dataset_id, zip_path, deduplicate=dedup_secili, progress_cb=_pcb,
                )
                baglanacak_proje_id = hedef_proje_id or self._selected_project_id
                if mod == "new" and link_proj_secili and baglanacak_proje_id:
                    try:
                        self.client.link_dataset_to_project(baglanacak_proje_id, dataset_id)
                        self._log_ekle("Yeni veri seti seçili projeye bağlandı.")
                    except Exception:
                        pass
                new_cnt = imp_res.get("created", 0)
                ann_cnt = imp_res.get("annotations", 0)
                dup_cnt = imp_res.get("duplicate_files_skipped", 0)
                ozet_bilgi = f"Yeni Görsel: {new_cnt} | Etiket: {ann_cnt} | Atlanan Mükerrer: {dup_cnt}"
                def _done():
                    self.upload_progress.configure(value=100)
                    if hasattr(self, "lbl_upload_durum"):
                        self.lbl_upload_durum.config(text=f"✅ Yükleme Tamamlandı -> {ds_ad} ({ozet_bilgi})", fg=FG_SUCCESS)
                    self._selected_dataset_id = dataset_id
                    self._yukle_hedef_dataset_id = dataset_id
                    self._datasetleri_yukle()
                    self._on_proje_secildi()
                    self._on_yukle_proje_secildi()
                    gunluk_yaz(self.parent, f"[EVREN] Veri seti yüklendi: {ds_ad} ({ozet_bilgi})")
                    messagebox.showinfo(
                        "Yükleme Başarılı",
                        f"Veri seti EVREN platformuna gerçek zamanlı olarak eklendi!\n\n"
                        f"• Hedef Veri Seti: {ds_ad}\n"
                        f"• Eklenen Yeni Görsel: {new_cnt}\n"
                        f"• İçe Aktarılan Etiket: {ann_cnt}\n"
                        f"• Atlanan Mükerrer: {dup_cnt}",
                        parent=self.dialog,
                    )
                self.dialog.after(0, _done)
            except Exception as exc:
                self.dialog.after(0, lambda err=exc: (
                    self.lbl_upload_durum.config(text=f"❌ Yükleme Hatası: {err}", fg=FG_DANGER),
                    messagebox.showerror("Yükleme Hatası", str(err), parent=self.dialog),
                ))
                self._log_ekle(f"Yükleme Hatası: {exc}")
            finally:
                if gecici_zip and gecici_zip.exists():
                    try:
                        gecici_zip.unlink()
                    except Exception:
                        pass
                self.dialog.after(0, lambda: self.btn_upload.config(
                    state="normal", text="🚀 Veri Setini Evren'e Yükle (Klasör -> Otomatik ZIP & Import)",
                ))
        threading.Thread(target=_worker, daemon=True).start()
    def _versiyonlari_yukle(self):
        did = self._selected_dataset_id
        if not did or not self.bagli_mi:
            return
        def _w():
            try:
                vers = self.client.list_versions(did)
                def _u():
                    self._versions = vers
                    if hasattr(self, "tree_versions"):
                        for i in self.tree_versions.get_children():
                            self.tree_versions.delete(i)
                        for v in vers:
                            sc = v.get("split_config") or {}
                            split_str = f"{sc.get('train', 0)} / {sc.get('val', 0)} / {sc.get('test', 0)}"
                            tarih = str(v.get("created_at", ""))[:10]
                            self.tree_versions.insert(
                                "", "end", iid=v["id"],
                                values=(
                                    v.get("version_tag", "-"),
                                    f"{v.get('item_count', 0):,}",
                                    f"{v.get('annotated_item_count', 0):,}",
                                    split_str,
                                    tarih,
                                ),
                            )
                        children = self.tree_versions.get_children()
                        if children:
                            self.tree_versions.selection_set(children[0])
                    next_minor = len(vers)
                    self.ver_tag_var.set(f"v1.{next_minor}")
                    tags = [v.get("version_tag", "-") for v in vers]
                    if hasattr(self, "cb_egitim_versiyon"):
                        self.cb_egitim_versiyon["values"] = tags
                        if tags:
                            if hasattr(self, "train_version_var"):
                                self.train_version_var.set(tags[0])
                            self.cb_egitim_versiyon.set(tags[0])
                            self._selected_version_id = vers[0].get("id")
                        else:
                            if hasattr(self, "train_version_var"):
                                self.train_version_var.set("")
                            self.cb_egitim_versiyon.set("")
                            self._selected_version_id = None
                    elif vers:
                        self._selected_version_id = vers[0].get("id")
                    else:
                        self._selected_version_id = None
                    self._egitim_ozetini_guncelle()
                self.dialog.after(0, _u)
            except Exception as e:
                self._log_ekle(f"Versiyon listesi alınamadı: {e}")
        threading.Thread(target=_w, daemon=True).start()
    def _yeni_versiyon_olustur(self, on_success=None, parent_dlg=None):
        p_dlg = parent_dlg or self.dialog
        did = self._selected_dataset_id
        if not did:
            messagebox.showwarning("Dataset Yok", "Önce Sekme 1'den bir veri seti seçin.", parent=p_dlg)
            return
        tag = self.ver_tag_var.get().strip()
        if not tag:
            messagebox.showwarning("Etiket Eksik", "Versiyon etiketi (örn: v1.1) girin.", parent=p_dlg)
            return
        t, v, ts = self.ver_train_pct.get(), self.ver_val_pct.get(), self.ver_test_pct.get()
        tot = t + v + ts
        if tot <= 0:
            messagebox.showwarning("Oran Hatası", "Split oranları toplamı 0'dan büyük olmalıdır.", parent=p_dlg)
            return
        tr, vr, tsr = t / tot, v / tot, ts / tot
        desc = self.ver_desc_var.get().strip()
        redist = self.ver_redistribute_var.get()
        def _w():
            try:
                self.client.create_version(
                    did, tag, description=desc, redistribute=redist,
                    train_ratio=tr, val_ratio=vr, test_ratio=tsr,
                )
                def _u():
                    self.ver_desc_var.set("")
                    self._versiyonlari_yukle()
                    if callable(on_success):
                        try:
                            on_success()
                        except Exception:
                            pass
                    gunluk_yaz(self.parent, f"[EVREN] Yeni veri seti versiyonu oluşturuldu: {tag}")
                    messagebox.showinfo("Başarılı", f"'{tag}' versiyonu oluşturuldu!", parent=p_dlg)
                self.dialog.after(0, _u)
            except Exception as e:
                self.dialog.after(0, lambda err=e: messagebox.showerror("Versiyon Hatası", str(err), parent=p_dlg))
        threading.Thread(target=_w, daemon=True).start()
    def _versiyon_rollback(self, on_success=None, parent_dlg=None):
        did, vid = self._selected_dataset_id, self._selected_version_id
        parent_w = parent_dlg or self.dialog
        if not did or not vid:
            messagebox.showwarning("Seçim Yok", "Lütfen geri dönmek istediğiniz bir sürümü seçin.", parent=parent_w)
            return
        ver_obj = next((v for v in self._versions if v.get("id") == vid), None)
        v_tag = ver_obj.get("version_tag", "sürüm") if ver_obj else "sürüm"
        if not messagebox.askyesno(
            "Aktif Çalışma Seti Yap (Rollback)",
            f"Canlı çalışma seti '{v_tag}' sürümünün anlık görüntüsüne geri döndürülsün mü?\n\n"
            f"• Canlı veri seti '{v_tag}' sürümünün dondurulduğu haline döner.\n"
            f"• Diğer sürümler kesinlikle bundan etkilenmez.\n"
            f"• Bu sürüm üzerinden yeni veriler ekleyebilir veya model eğitebilirsiniz.",
            parent=parent_w,
        ):
            return
        def _w():
            try:
                self.client.rollback_version(did, vid)
                def _done():
                    self._datasetleri_yukle()
                    self._versiyonlari_yukle()
                    if callable(on_success):
                        try:
                            on_success()
                        except Exception:
                            pass
                    messagebox.showinfo("Başarılı", f"Canlı veri seti '{v_tag}' sürümüne geri alındı.", parent=parent_w)
                self.dialog.after(0, _done)
            except Exception as e:
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", str(err), parent=parent_w))
        threading.Thread(target=_w, daemon=True).start()
    def _versiyon_guncelle(self, did: str, vid: str, on_success=None, parent_dlg=None):
        parent_w = parent_dlg or self.dialog
        if not did or not vid:
            messagebox.showwarning("Seçim Yok", "Lütfen güncellemek istediğiniz sürümü seçin.", parent=parent_w)
            return
        ver_obj = next((v for v in self._versions if v.get("id") == vid), None)
        v_tag = ver_obj.get("version_tag", "sürüm") if ver_obj else "sürüm"
        onay = messagebox.askyesno(
            "Sürümü Güncelle (Re-Freeze)",
            f"Seçili '{v_tag}' sürümü, veri setindeki en güncel verilerle yeniden dondurulacaktır.\n\n"
            f"• Diğer sürümler (örn: v1.0) bundan kesinlikle ETKİLENMEZ ve eski haliyle kalır.\n"
            f"• '{v_tag}' sürümü yeni eklenen tüm görselleri içerecek şekilde güncellenir.\n\n"
            f"'{v_tag}' sürümünü güncellemek istiyor musunuz?",
            parent=parent_w,
        )
        if not onay:
            return
        def _w():
            try:
                try:
                    self.client.delete_version(did, vid)
                except Exception:
                    pass
                self.client.create_version(did, v_tag, redistribute=False)
                def _done():
                    self._datasetleri_yukle()
                    self._versiyonlari_yukle()
                    if callable(on_success):
                        try:
                            on_success()
                        except Exception:
                            pass
                    messagebox.showinfo(
                        "Başarılı",
                        f"'{v_tag}' sürümü güncel verilerle başarıyla donduruldu!\nDiğer sürümler değişmeden korundu.",
                        parent=parent_w,
                    )
                self.dialog.after(0, _done)
            except Exception as e:
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", f"Sürüm güncellenemedi:\n{err}", parent=parent_w))
        threading.Thread(target=_w, daemon=True).start()
    def _versiyon_sil(self, did: Optional[str] = None, vid: Optional[str] = None, on_success=None, parent_dlg=None):
        target_did = did or self._selected_dataset_id
        target_vid = vid or self._selected_version_id
        parent_w = parent_dlg or self.dialog
        if not target_did or not target_vid:
            messagebox.showwarning("Seçim Yok", "Lütfen listeden silmek istediğiniz bir sürümü seçin.", parent=parent_w)
            return
        if not messagebox.askyesno("Sürüm Sil", "Seçili sürüm kalıcı olarak silinsin mi?", parent=parent_w):
            return
        def _w():
            try:
                self.client.delete_version(target_did, target_vid)
                def _done():
                    self._versiyonlari_yukle()
                    if callable(on_success):
                        on_success()
                    messagebox.showinfo("Başarılı", "Sürüm başarıyla silindi.", parent=parent_w)
                self.dialog.after(0, _done)
            except Exception as e:
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", f"Sürüm silinemedi:\n{err}", parent=parent_w))
        threading.Thread(target=_w, daemon=True).start()
    def _ac_versiyon_yonetimi_dialog(self, did: str):
        """Veri seti kartından doğrudan çağrılan bağımsız Sürüm / Versiyon Yönetim Penceresi."""
        self._selected_dataset_id = did
        self._ds_kart_secim_vurgula()
        self._on_dataset_secildi()
        ds = next((d for d in self._datasets if d["id"] == did), None)
        ds_adi = ds.get("name", "Veri Seti") if ds else "Veri Seti"
        dlg = tk.Toplevel(self.dialog)
        dlg.title(f"Sürüm Yönetimi: {ds_adi}")
        dlg.geometry("940x520")
        dlg.minsize(840, 460)
        pencereyi_ortala(dlg, self.dialog)
        dlg.configure(bg=BG_PANEL)
        dlg.transient(self.dialog)
        root_v = tk.Frame(dlg, bg=BG_KART, padx=18, pady=16)
        root_v.pack(fill="both", expand=True)
        root_v.columnconfigure(0, weight=1)
        root_v.rowconfigure(1, weight=1)
        v_baslik = tk.Frame(root_v, bg=BG_KART)
        v_baslik.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        baslik_sol = tk.Frame(v_baslik, bg=BG_KART)
        baslik_sol.pack(side="left", fill="x", expand=True)
        tk.Label(
            baslik_sol, text=f"🏷️  {ds_adi}",
            bg=BG_KART, fg=FG_VURGU, font=("Segoe UI", 13, "bold"),
        ).pack(side="left")
        lbl_surum_sayisi = tk.Label(
            baslik_sol, text="0 Sürüm",
            bg="#0e2942", fg=FG_CYAN, font=("Segoe UI", 8, "bold"),
            padx=8, pady=2,
        )
        lbl_surum_sayisi.pack(side="left", padx=(10, 0))
        btn_yenile = tk.Button(
            v_baslik, text="🔄 Yenile", bg="#162e45", activebackground="#214466",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=12, pady=6,
        )
        btn_yenile.pack(side="right")
        btn_yukle_kisayol = tk.Button(
            v_baslik, text="📤 Veri Yükle", bg="#0284c7", activebackground="#0369a1",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=12, pady=6,
            command=lambda: self._veri_seti_yukle_dialog(did=did),
        )
        btn_yukle_kisayol.pack(side="right", padx=(0, 8))
        v_tree_box = tk.Frame(
            root_v, bg="#040d18", bd=0, relief="flat",
            highlightthickness=1, highlightbackground=BORDER, padx=1, pady=1,
        )
        v_tree_box.grid(row=1, column=0, sticky="nsew")
        v_tree_box.columnconfigure(0, weight=1)
        v_tree_box.rowconfigure(0, weight=1)
        tree = ttk.Treeview(
            v_tree_box, columns=("tag", "oge", "etk", "split", "tarih"),
            show="headings", style="Evren.Treeview", selectmode="browse",
        )
        tree.tag_configure("odd", background="#071525", foreground=FG_METIN)
        tree.tag_configure("even", background="#0a1c30", foreground=FG_METIN)
        for col, lbl, w, anc in [
            ("tag", "Sürüm", 110, "center"),
            ("oge", "Görsel", 100, "center"),
            ("etk", "Etiket", 100, "center"),
            ("split", "Eğitim / Doğrulama / Test", 240, "center"),
            ("tarih", "Oluşturma Tarihi", 140, "center"),
        ]:
            tree.heading(col, text=lbl)
            tree.column(col, width=w, anchor=anc)
        tree.grid(row=0, column=0, sticky="nsew")
        v_sc = ttk.Scrollbar(v_tree_box, orient="vertical", command=tree.yview)
        v_sc.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=v_sc.set)
        v_sel_bar = tk.Frame(
            root_v, bg="#071728", bd=0, relief="flat",
            highlightthickness=1, highlightbackground="#162e45", padx=12, pady=8,
        )
        v_sel_bar.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        lbl_sel_tag = tk.Label(
            v_sel_bar, text="Seçili Sürüm: —", bg="#071728", fg=FG_VURGU,
            font=("Segoe UI", 9, "bold"),
        )
        lbl_sel_tag.pack(side="left")
        lbl_sel_detay = tk.Label(
            v_sel_bar, text="", bg="#071728", fg=FG_MUTED,
            font=("Segoe UI", 9),
        )
        lbl_sel_detay.pack(side="left", padx=(14, 0))
        def _secili_ozet_guncelle():
            sel = tree.selection()
            vid = sel[0] if sel else self._selected_version_id
            ver = next((v for v in self._versions if v.get("id") == vid), None)
            if not ver:
                lbl_sel_tag.config(text="Seçili Sürüm: —")
                lbl_sel_detay.config(text="İşlem yapmak için listeden bir sürüm seçin.")
                return
            vtag = ver.get("version_tag", "-")
            oge = int(ver.get("item_count", 0) or 0)
            etk = int(ver.get("annotated_item_count", 0) or 0)
            sc = ver.get("split_config") or {}
            tr_c, va_c, te_c = sc.get("train", 0), sc.get("val", 0), sc.get("test", 0)
            lbl_sel_tag.config(text=f"📌 {vtag}")
            lbl_sel_detay.config(
                text=f"🖼️ {oge:,} Görsel   ·   🏷️ {etk:,} Etiket   ·   📊 {tr_c} / {va_c} / {te_c}"
            )
        def _popule_tree():
            for i in tree.get_children():
                tree.delete(i)
            for idx, v in enumerate(self._versions):
                sc = v.get("split_config") or {}
                split_str = f"{sc.get('train', 0)} / {sc.get('val', 0)} / {sc.get('test', 0)}"
                tarih = str(v.get("created_at", ""))[:10]
                row_tag = "even" if idx % 2 == 0 else "odd"
                tree.insert(
                    "", "end", iid=v["id"],
                    values=(
                        v.get("version_tag", "-"),
                        f"{v.get('item_count', 0):,}",
                        f"{v.get('annotated_item_count', 0):,}",
                        split_str,
                        tarih,
                    ),
                    tags=(row_tag,),
                )
            lbl_surum_sayisi.config(text=f"{len(self._versions)} Sürüm")
            children = tree.get_children()
            if children:
                tree.selection_set(children[0])
                self._selected_version_id = children[0]
            _secili_ozet_guncelle()
        def _on_dlg_tree_select(_e):
            sel = tree.selection()
            if sel:
                self._selected_version_id = sel[0]
            _secili_ozet_guncelle()
        tree.bind("<<TreeviewSelect>>", _on_dlg_tree_select)
        def _fetch_refresh():
            try:
                btn_yenile.config(text="⏳ Yükleniyor...", state="disabled")
            except Exception:
                pass
            def _w():
                try:
                    vers = self.client.list_versions(did)
                    self._versions = vers
                    def _done():
                        _popule_tree()
                        self._versiyonlari_yukle()
                        try:
                            btn_yenile.config(text="🔄 Yenile", state="normal")
                        except Exception:
                            pass
                    dlg.after(0, _done)
                except Exception:
                    def _err():
                        try:
                            btn_yenile.config(text="🔄 Yenile", state="normal")
                        except Exception:
                            pass
                    dlg.after(0, _err)
            threading.Thread(target=_w, daemon=True).start()
        btn_yenile.config(command=_fetch_refresh)
        v_act = tk.Frame(root_v, bg=BG_KART)
        v_act.grid(row=3, column=0, sticky="ew", pady=(12, 2))
        def _yeni_surum_ac():
            self._yeni_versiyon_dialog(parent_dlg=dlg, on_success=_fetch_refresh)
        def _surum_guncelle():
            sel = tree.selection()
            vid = sel[0] if sel else self._selected_version_id
            self._versiyon_guncelle(did=did, vid=vid, on_success=_fetch_refresh, parent_dlg=dlg)
        def _rollback():
            self._versiyon_rollback(on_success=_fetch_refresh, parent_dlg=dlg)
        def _sil():
            sel = tree.selection()
            vid = sel[0] if sel else self._selected_version_id
            self._versiyon_sil(did=did, vid=vid, on_success=_fetch_refresh, parent_dlg=dlg)
        def _surum_indir():
            sel = tree.selection()
            vid = sel[0] if sel else self._selected_version_id
            ver_obj = next((v for v in self._versions if v.get("id") == vid), None)
            v_tag = ver_obj.get("version_tag") if ver_obj else None
            self._secili_dataseti_indir(did, version_tag=v_tag, parent_dlg=dlg)
        ctx_menu = tk.Menu(dlg, tearoff=0, bg="#0b1728", fg="white", activebackground="#0284c7", activeforeground="white")
        ctx_menu.add_command(label="📥 Sürümü İndir", command=_surum_indir)
        ctx_menu.add_command(label="🔄 Sürümü Güncelle", command=_surum_guncelle)
        def _on_tree_right_click(event):
            row_id = tree.identify_row(event.y)
            if row_id:
                tree.selection_set(row_id)
                self._selected_version_id = row_id
                _secili_ozet_guncelle()
                ctx_menu.tk_popup(event.x_root, event.y_root)
        tree.bind("<Button-3>", _on_tree_right_click)
        v_act.columnconfigure((0, 1, 2), weight=1, uniform="surum_alt_btn")
        tk.Button(
            v_act, text="✨ Sürüm Oluştur", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=14, pady=9,
            command=_yeni_surum_ac,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        tk.Button(
            v_act, text="🔄 Sürümü Güncelle", bg="#d97706", activebackground="#f59e0b",
            fg="#040c17", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=14, pady=9,
            command=_surum_guncelle,
        ).grid(row=0, column=1, sticky="ew", padx=6)
        tk.Button(
            v_act, text="📥 Sürümü İndir", bg="#0284c7", activebackground="#0369a1",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=14, pady=9,
            command=_surum_indir,
        ).grid(row=0, column=2, sticky="ew", padx=(6, 0))
        _popule_tree()
        _fetch_refresh()
    def _secili_dataseti_indir(self, did: str, version_tag: Optional[str] = None, parent_dlg=None):
        """Veri setini (veya belirli versiyonunu) YOLO formatında ZIP olarak yerel diske indirme mekanizması."""
        parent_w = parent_dlg or self.dialog
        ds = next((d for d in self._datasets if d.get("id") == did), None)
        ds_name = ds.get("name", "dataset") if ds else "dataset"
        safe_name = "".join(c if (c.isalnum() or c in ("-", "_")) else "_" for c in ds_name).strip("_")
        vtag = version_tag
        if not vtag and self.bagli_mi:
            try:
                ds_versions = self.client.list_versions(did)
                if ds_versions:
                    vtag = ds_versions[0].get("version_tag")
            except Exception:
                pass
        dosya_adi = f"{safe_name}_{vtag}.zip" if vtag else f"{safe_name}.zip"
        varsayilan_dizin = Path(self.indirme_dizini_var.get().strip()).parent / "Evren_Indirilen_Verisetleri"
        varsayilan_dizin.mkdir(parents=True, exist_ok=True)
        kayit_yolu = filedialog.asksaveasfilename(
            parent=parent_w,
            title="Veri Seti ZIP Arşivini Kaydet",
            initialdir=str(varsayilan_dizin),
            initialfile=dosya_adi,
            defaultextension=".zip",
            filetypes=[("ZIP Arşivi", "*.zip"), ("Tüm Dosyalar", "*.*")],
        )
        if not kayit_yolu:
            return
        hedef_path = Path(kayit_yolu)
        if hedef_path.suffix.lower() != ".zip":
            hedef_path = hedef_path.with_name(f"{hedef_path.name}.zip")
        self._canli_dataset_indirici(
            dataset_id=did,
            hedef_dosya=hedef_path,
            dataset_adi=ds_name,
            version_tag=vtag,
            fmt="YOLO_TXT",
            parent_dlg=parent_w,
        )
    def _canli_dataset_indirici(
        self,
        dataset_id: str,
        hedef_dosya: Path,
        dataset_adi: str = "Veri Seti",
        version_tag: Optional[str] = None,
        fmt: str = "YOLO_TXT",
        parent_dlg=None,
    ):
        """Veri setini canlı ilerleme modal penceresiyle indirir."""
        parent_w = parent_dlg or self.dialog
        dl_key = f"ds_{dataset_id}_{version_tag or 'all'}"
        if not hasattr(self, "_aktif_indirmeler"):
            self._aktif_indirmeler = {}
        if dl_key in self._aktif_indirmeler:
            messagebox.showinfo("İndirme Devam Ediyor", f"'{dataset_adi}' veri seti indirmesi zaten devam ediyor.", parent=parent_w)
            return
        cancel_event = threading.Event()
        self._aktif_indirmeler[dl_key] = cancel_event
        win = tk.Toplevel(parent_w)
        win.title("Veri Seti İndirici · EVREN AI")
        win.configure(bg="#050e1a")
        win.geometry("560x410")
        win.minsize(540, 390)
        win.resizable(False, False)
        win.transient(parent_w)
        pencereyi_ortala(win, parent_w)
        main_frame = tk.Frame(win, bg="#050e1a", padx=18, pady=16)
        main_frame.pack(fill="both", expand=True)
        hdr_box = tk.Frame(main_frame, bg="#050e1a")
        hdr_box.pack(fill="x", pady=(0, 12))
        lbl_icon = tk.Label(hdr_box, text="📦", bg="#050e1a", fg="#10b981", font=("Segoe UI Emoji", 20))
        lbl_icon.pack(side="left", padx=(0, 10))
        title_inner = tk.Frame(hdr_box, bg="#050e1a")
        title_inner.pack(side="left", fill="x", expand=True)
        lbl_title = tk.Label(
            title_inner, text="Veri Seti İndiriliyor...",
            bg="#050e1a", fg="#10b981", font=("Segoe UI", 12, "bold"),
        )
        lbl_title.pack(anchor="w")
        lbl_sub = tk.Label(
            title_inner, text="EVREN AI Bulut Sunucusundan ZIP arşivi olarak bilgisayarınıza aktarılıyor.",
            bg="#050e1a", fg="#94a3b8", font=("Segoe UI", 8),
        )
        lbl_sub.pack(anchor="w")
        info_card = tk.Frame(
            main_frame, bg="#0a192c", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1e3a5f", padx=12, pady=10,
        )
        info_card.pack(fill="x", pady=(0, 12))
        r1 = tk.Frame(info_card, bg="#0a192c")
        r1.pack(fill="x", pady=(0, 3))
        tk.Label(r1, text="🗂️ Veri Seti:", bg="#0a192c", fg="#38bdf8", font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Label(r1, text=f" {dataset_adi}" + (f" ({version_tag})" if version_tag else ""), bg="#0a192c", fg="#f8fafc", font=("Segoe UI", 9, "bold")).pack(side="left")
        r2 = tk.Frame(info_card, bg="#0a192c")
        r2.pack(fill="x", pady=(0, 3))
        tk.Label(r2, text="📋 Format:", bg="#0a192c", fg="#94a3b8", font=("Segoe UI", 8)).pack(side="left")
        tk.Label(r2, text=f" YOLO / PyTorch (.zip)", bg="#0a192c", fg="#10b981", font=("Segoe UI", 8, "bold")).pack(side="left")
        r3 = tk.Frame(info_card, bg="#0a192c")
        r3.pack(fill="x")
        tk.Label(r3, text="💾 Hedef:", bg="#0a192c", fg="#94a3b8", font=("Segoe UI", 8)).pack(side="left")
        hedef_str = str(hedef_dosya)
        if len(hedef_str) > 58:
            hedef_str = "…" + hedef_str[-57:]
        tk.Label(r3, text=f" {hedef_str}", bg="#0a192c", fg="#cbd5e1", font=("Segoe UI", 8)).pack(side="left")
        prog_card = tk.Frame(main_frame, bg="#081424", bd=1, relief="flat", highlightthickness=1, highlightbackground="#162e4a", padx=12, pady=10)
        prog_card.pack(fill="x", pady=(0, 12))
        prog_top = tk.Frame(prog_card, bg="#081424")
        prog_top.pack(fill="x", pady=(0, 6))
        lbl_status = tk.Label(prog_top, text="🚀 Sunucuya bağlanılıyor...", bg="#081424", fg="#38bdf8", font=("Segoe UI", 9, "bold"))
        lbl_status.pack(side="left")
        lbl_pct = tk.Label(prog_top, text="%0", bg="#081424", fg="#10b981", font=("Segoe UI", 11, "bold"))
        lbl_pct.pack(side="right")
        prog_bar = ttk.Progressbar(prog_card, orient="horizontal", mode="determinate", maximum=100)
        prog_bar.pack(fill="x", pady=(0, 6))
        prog_bottom = tk.Frame(prog_card, bg="#081424")
        prog_bottom.pack(fill="x")
        lbl_bytes = tk.Label(prog_bottom, text="0.0 MB / -- MB", bg="#081424", fg="#94a3b8", font=("Segoe UI", 8))
        lbl_bytes.pack(side="left")
        lbl_speed = tk.Label(prog_bottom, text="-- MB/s", bg="#081424", fg="#64748b", font=("Segoe UI", 8))
        lbl_speed.pack(side="right")
        act_box = tk.Frame(main_frame, bg="#050e1a")
        act_box.pack(fill="x", side="bottom", pady=(4, 0))
        is_finished = [False]
        def _kapat():
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
        def _iptal_et():
            if is_finished[0]:
                _kapat()
                return
            cancel_event.set()
            lbl_status.config(text="İptal ediliyor...", fg="#ef4444")
            btn_cancel.config(state="disabled", text="İptal Ediliyor...")
        def _pencere_kapat_istegi():
            if is_finished[0] or cancel_event.is_set():
                _kapat()
            else:
                _iptal_et()
        btn_cancel = tk.Button(
            act_box, text="🛑 İptal Et", bg="#991b1b", activebackground="#b91c1c",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=16, pady=6, command=_iptal_et,
        )
        btn_cancel.pack(side="left")
        def _klasorde_goster():
            try:
                import subprocess
                if hedef_dosya.exists():
                    subprocess.Popen(f'explorer /select,"{str(hedef_dosya)}"')
                else:
                    import os
                    os.startfile(str(hedef_dosya.parent))
            except Exception as e:
                messagebox.showwarning("Klasör Açılamadı", str(e), parent=win)
        btn_open = tk.Button(
            act_box, text="📂 Klasörde Göster", bg="#0284c7", activebackground="#0369a1",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=14, pady=6, command=_klasorde_goster,
        )
        btn_close = tk.Button(
            act_box, text="✔ Tamam", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=18, pady=6, command=_kapat,
        )
        win.protocol("WM_DELETE_WINDOW", _pencere_kapat_istegi)
        def _worker():
            start_time = time.time()
            last_time = [start_time]
            last_bytes = [0]
            last_gui_update = [0.0]
            def _progress_callback(dl_bytes: int, total_bytes: int):
                now = time.time()
                if now - last_gui_update[0] < 0.07 and dl_bytes < total_bytes:
                    return
                last_gui_update[0] = now
                pct = (dl_bytes / total_bytes * 100.0) if total_bytes > 0 else 0.0
                dl_mb = dl_bytes / (1024 * 1024)
                tot_mb = total_bytes / (1024 * 1024) if total_bytes > 0 else 0.0
                dt = now - last_time[0]
                db = dl_bytes - last_bytes[0]
                speed_mb = (db / dt) / (1024 * 1024) if dt > 0.3 else 0.0
                if dt > 0.5:
                    last_time[0] = now
                    last_bytes[0] = dl_bytes
                def _update_ui():
                    if not win.winfo_exists():
                        return
                    if tot_mb > 0:
                        prog_bar.config(mode="determinate")
                        prog_bar["value"] = pct
                        lbl_pct.config(text=f"%{pct:.1f}")
                        lbl_bytes.config(text=f"{dl_mb:.1f} MB / {tot_mb:.1f} MB")
                    else:
                        prog_bar.config(mode="indeterminate")
                        prog_bar.step(2)
                        lbl_pct.config(text="Aktarılıyor...")
                        lbl_bytes.config(text=f"{dl_mb:.1f} MB indirildi")
                    lbl_status.config(text="📥 ZIP arşivi aktarılıyor...", fg="#38bdf8")
                    if speed_mb > 0:
                        if tot_mb > 0:
                            rem_bytes = max(0, total_bytes - dl_bytes)
                            rem_sec = int(rem_bytes / (speed_mb * 1024 * 1024))
                            lbl_speed.config(text=f"~{speed_mb:.1f} MB/s ({rem_sec}s kaldı)")
                        else:
                            lbl_speed.config(text=f"~{speed_mb:.1f} MB/s")
                    else:
                        lbl_speed.config(text="Hesaplanıyor...")
                self.dialog.after(0, _update_ui)
            try:
                self._log_ekle(f"EVREN veri seti indiriliyor: {dataset_adi} -> {hedef_dosya.name}")
                saved = self.client.download_dataset_zip(
                    dataset_id,
                    hedef_dosya,
                    fmt=fmt,
                    version_tag=version_tag,
                    progress_cb=_progress_callback,
                    cancel_event=cancel_event,
                )
                try:
                    self._indirilen_zipi_yolo_mimarisinde_duzenle(saved, dataset_id, dataset_adi, version_tag=version_tag)
                except Exception as _e_duzen:
                    self._log_ekle(f"[UYARI] YOLO düzenleme atlandı: {_e_duzen}")
                elapsed = time.time() - start_time
                sz_mb = saved.stat().st_size / (1024 * 1024) if saved.exists() else 0.0
                self._log_ekle(f"Veri seti başarıyla indirildi: {saved.name} ({sz_mb:.1f} MB, {elapsed:.1f}s)")
                def _success_ui():
                    is_finished[0] = True
                    if not win.winfo_exists():
                        return
                    win.protocol("WM_DELETE_WINDOW", _kapat)
                    lbl_icon.config(text="✅", fg="#10b981")
                    lbl_title.config(text="İndirme Tamamlandı!", fg="#10b981")
                    lbl_sub.config(text=f"Toplam {sz_mb:.1f} MB veri başarıyla kaydedildi.")
                    lbl_status.config(text="İndirme Başarılı", fg="#10b981")
                    lbl_pct.config(text="%100", fg="#10b981")
                    prog_bar["value"] = 100
                    lbl_bytes.config(text=f"{sz_mb:.1f} MB / {sz_mb:.1f} MB")
                    lbl_speed.config(text=f"Süre: {elapsed:.1f}s")
                    btn_cancel.pack_forget()
                    btn_open.pack(side="left", padx=(0, 8))
                    btn_close.pack(side="right")
                    btn_close.config(text="✔ Tamam", bg="#059669")
                self.dialog.after(0, _success_ui)
            except Exception as exc:
                is_cancelled = cancel_event.is_set()
                err_msg = "İndirme kullanıcı tarafından iptal edildi." if is_cancelled else str(exc)
                self._log_ekle(f"Veri seti indirme hatası: {err_msg}")
                def _fail_ui():
                    is_finished[0] = True
                    if not win.winfo_exists():
                        return
                    win.protocol("WM_DELETE_WINDOW", _kapat)
                    lbl_icon.config(text="⚠️" if is_cancelled else "❌", fg="#ef4444")
                    lbl_title.config(text="İndirme İptal Edildi" if is_cancelled else "İndirme Başarısız", fg="#ef4444")
                    lbl_sub.config(text=err_msg)
                    lbl_status.config(text="Hata Oluştu" if not is_cancelled else "İptal Edildi", fg="#ef4444")
                    btn_cancel.pack_forget()
                    btn_close.pack(side="right")
                    btn_close.config(text="Kapat", bg="#1e293b")
                self.dialog.after(0, _fail_ui)
            finally:
                self._aktif_indirmeler.pop(dl_key, None)
        threading.Thread(target=_worker, daemon=True).start()
    def _indirilen_zipi_yolo_mimarisinde_duzenle(
        self,
        zip_path: Path,
        dataset_id: str,
        dataset_adi: str,
        version_tag: Optional[str] = None,
    ):
        """İndirilen ZIP dosyasını inceler; train/val/test splitleri yoksa mevcut resim ve etiketleri
        EVREN platformundaki gerçek split (Eğitim/Doğrulama/Test) kayıtlarına göre tam olarak gruplar ve data.yaml ekler.
        """
        if not zip_path.exists() or not zipfile.is_zipfile(zip_path):
            return
        with zipfile.ZipFile(zip_path, 'r') as z_test:
            all_names = z_test.namelist()
        has_train = any(re.match(r'^(?:[^/]+/)?train/(images|labels)/', name, re.IGNORECASE) for name in all_names)
        has_val = any(re.match(r'^(?:[^/]+/)?(val|validation)/(images|labels)/', name, re.IGNORECASE) for name in all_names)
        has_test = any(re.match(r'^(?:[^/]+/)?test/(images|labels)/', name, re.IGNORECASE) for name in all_names)
        if has_train and has_val and has_test:
            return
        img_exts = ('.jpg', '.jpeg', '.png', '.bmp', '.webp', '.tif', '.tiff')
        img_entries = []
        lbl_entries = {}
        classes_data = None
        with zipfile.ZipFile(zip_path, 'r') as zin:
            for item in zin.infolist():
                if item.is_dir():
                    continue
                name_clean = item.filename.replace('\\', '/')
                lower = name_clean.lower()
                stem = Path(name_clean).stem
                if lower.endswith(img_exts) and ('images/' in lower or '/images' in lower or '/' not in name_clean):
                    img_entries.append(item.filename)
                elif lower.endswith('.txt') and ('labels/' in lower or '/labels' in lower):
                    lbl_entries[stem] = item.filename
                elif Path(name_clean).name.lower() in ('classes.txt', 'classes'):
                    classes_data = zin.read(item.filename).decode('utf-8', errors='ignore')
        if not img_entries:
            return
        img_entries.sort()
        n_tot = len(img_entries)
        evren_test_names = set()
        evren_val_names = set()
        try:
            cur = None
            while True:
                u = f"/datasets/{dataset_id}/items?split=test&limit=200"
                if cur:
                    u += f"&cursor={cur}"
                r = self.client._request("GET", u)
                items = r.get("items", []) if isinstance(r, dict) else []
                if not items:
                    break
                for it in items:
                    fn = it.get("original_filename")
                    if fn:
                        evren_test_names.add(fn.lower().strip())
                cur = r.get("next_cursor")
                if not cur:
                    break
            cur = None
            while True:
                u = f"/datasets/{dataset_id}/items?split=validation&limit=200"
                if cur:
                    u += f"&cursor={cur}"
                r = self.client._request("GET", u)
                items = r.get("items", []) if isinstance(r, dict) else []
                if not items:
                    break
                for it in items:
                    fn = it.get("original_filename")
                    if fn:
                        evren_val_names.add(fn.lower().strip())
                cur = r.get("next_cursor")
                if not cur:
                    break
        except Exception as _e_split:
            self._log_ekle(f"EVREN split eşleştirme uyarısı: {_e_split}")
        train_imgs = set()
        val_imgs = set()
        test_imgs = set()
        if evren_test_names or evren_val_names:
            for entry in img_entries:
                fname = Path(entry).name.lower().strip()
                if fname in evren_test_names:
                    test_imgs.add(entry)
                elif fname in evren_val_names:
                    val_imgs.add(entry)
                else:
                    train_imgs.add(entry)
        else:
            ver_obj = None
            if version_tag:
                try:
                    vers = getattr(self, "_versions", []) or self.client.list_versions(dataset_id)
                    ver_obj = next((v for v in vers if v.get("version_tag") == version_tag or v.get("id") == version_tag), None)
                except Exception:
                    pass
            sc = ver_obj.get("split_config", {}) if ver_obj else {}
            sc_tr = int(sc.get("train", 0))
            sc_va = int(sc.get("val", 0))
            sc_te = int(sc.get("test", 0))
            if sc_tr > 0 and (sc_va > 0 or sc_te > 0):
                n_tr = min(sc_tr, n_tot)
                n_va = min(sc_va, n_tot - n_tr)
                n_te = min(sc_te, n_tot - (n_tr + n_va))
                train_imgs = set(img_entries[:n_tr])
                val_imgs = set(img_entries[n_tr:n_tr + n_va])
                test_imgs = set(img_entries[n_tr + n_va:n_tr + n_va + n_te])
            else:
                n_tr = max(1, int(round(n_tot * 0.70)))
                n_va = max(1, int(round(n_tot * 0.20)))
                n_te = max(0, n_tot - (n_tr + n_va))
                train_imgs = set(img_entries[:n_tr])
                val_imgs = set(img_entries[n_tr:n_tr + n_va])
                test_imgs = set(img_entries[n_tr + n_va:])
        siniflar = []
        if classes_data:
            siniflar = [line.strip() for line in classes_data.splitlines() if line.strip()]
        if not siniflar:
            try:
                st = self.client.get_dataset_stats(dataset_id)
                c_dist = st.get("class_distribution") or []
                if c_dist:
                    siniflar = [c.get("name", "nesne") for c in c_dist]
            except Exception:
                pass
        if not siniflar:
            siniflar = ["nesne"]
        yaml_content = f"# YOLO v8/v11/v26 Dataset Configuration - {dataset_adi}\n"
        yaml_content += "train: train/images\n"
        yaml_content += "val: val/images\n"
        if len(test_imgs) > 0:
            yaml_content += "test: test/images\n"
        yaml_content += f"\nnc: {len(siniflar)}\nnames:\n"
        for idx, cname in enumerate(siniflar):
            yaml_content += f"  {idx}: {cname}\n"
        temp_zip_path = zip_path.with_name(f"{zip_path.stem}__yolo_tmp.zip")
        with zipfile.ZipFile(zip_path, 'r') as zin, zipfile.ZipFile(temp_zip_path, 'w', zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                if item.is_dir():
                    continue
                orig_name = item.filename
                data = zin.read(orig_name)
                stem = Path(orig_name).stem
                lower = orig_name.lower().replace('\\', '/')
                if orig_name in train_imgs:
                    target_name = f"train/images/{Path(orig_name).name}"
                    zout.writestr(target_name, data)
                    if stem in lbl_entries:
                        lbl_orig = lbl_entries[stem]
                        lbl_data = zin.read(lbl_orig)
                        zout.writestr(f"train/labels/{stem}.txt", lbl_data)
                elif orig_name in val_imgs:
                    target_name = f"val/images/{Path(orig_name).name}"
                    zout.writestr(target_name, data)
                    if stem in lbl_entries:
                        lbl_orig = lbl_entries[stem]
                        lbl_data = zin.read(lbl_orig)
                        zout.writestr(f"val/labels/{stem}.txt", lbl_data)
                elif orig_name in test_imgs:
                    target_name = f"test/images/{Path(orig_name).name}"
                    zout.writestr(target_name, data)
                    if stem in lbl_entries:
                        lbl_orig = lbl_entries[stem]
                        lbl_data = zin.read(lbl_orig)
                        zout.writestr(f"test/labels/{stem}.txt", lbl_data)
                elif lower.endswith('.txt') and ('labels/' in lower or '/labels' in lower):
                    continue
                elif lower.endswith(img_exts):
                    continue
                elif Path(orig_name).name.lower() in ('data.yaml', 'data.yml'):
                    continue
                else:
                    zout.writestr(Path(orig_name).name, data)
            zout.writestr("data.yaml", yaml_content)
        try:
            zip_path.unlink(missing_ok=True)
            temp_zip_path.rename(zip_path)
            self._log_ekle(f"Veri seti standart YOLO mimarisine uyarlandı: train ({len(train_imgs)}), val ({len(val_imgs)}), test ({len(test_imgs)}) + data.yaml")
        except Exception:
            if temp_zip_path.exists():
                shutil.move(str(temp_zip_path), str(zip_path))
    def _egitim_islerini_yukle(self):
        if not self.bagli_mi:
            return
        pname = self.job_filter_project_var.get()
        pid = next((p["id"] for p in self._projects if p["name"] == pname), None)
        raw_status = self.job_filter_status_var.get()
        status = TR_JOB_STATUS.get(raw_status, raw_status)
        search = self.job_search_var.get().strip()
        def _w():
            try:
                q_stat = self.client.get_queue_status()
                bal = self.client.get_balance()
                res = self.client.list_training_jobs(
                    project_id=pid, status=status, search=search, limit=40,
                )
                def _u():
                    if not self.dialog.winfo_exists():
                        return
                    self._queue_info = q_stat
                    self._balance_info = bal
                    gelen_jobs = res.get("items", [])
                    self._egitim_durum_bildirimlerini_kontrol_et(gelen_jobs)
                    self._jobs = gelen_jobs
                    self._ust_durumu_guncelle()
                    self._kpi_ve_isleri_ciz()
                self.dialog.after(0, _u)
            except Exception as e:
                self._log_ekle(f"Eğitim işleri alınamadı: {e}")
        threading.Thread(target=_w, daemon=True).start()
    def _secili_model_versiyonunu_tekrar_egit(self):
        """Kayıtlı modellerimdeki seçili sürümün hiperparametrelerini kokpite aktarır ve Sekme 2'ye geçer."""
        if not self._model_versions:
            messagebox.showwarning("Versiyon Yok", "Eğitilecek model sürümü bulunamadı.", parent=self.dialog)
            return
        idx = self.combo_s4_versiyon.current()
        if idx < 0 or idx >= len(self._model_versions):
            idx = 0
        ver = self._model_versions[idx]
        model = next((m for m in self._models if m["id"] == self._selected_model_id), None)
        if not ver or not model:
            return
        hp = ver.get("hyperparams") or {}
        m_name = model.get("name", "model")
        vtag = ver.get("version_tag", "v1")
        meta = {
            "run_name": f"{m_name}-{vtag}-v2",
            "arch": ver.get("architecture") or model.get("architecture") or hp.get("arch"),
            "project_name": model.get("project_name") or self._model_proje_kategorisi(model),
            "dataset_name": ver.get("dataset_name"),
        }
        ds_id = ver.get("dataset_id")
        ver_id = ver.get("dataset_version_id")
        if ds_id:
            self._selected_dataset_id = ds_id
        if ver_id:
            self._selected_version_id = ver_id
        self._sekme_degistir("tab2")
        self._hp_sozlukten_kokpite_yukle(hp, meta_dict=meta)
        self._log_ekle(f"🔁 '{m_name} ({vtag})' parametreleri eğitim kokpitine yüklendi.")
        messagebox.showinfo(
            "Eğitime Hazır",
            f"✅ '{m_name} ({vtag})' modelinin hiperparametreleri kokpite uygulandı!\n\n"
            f"Parametreler hazır hale getirildi, dilediğiniz ayarları yapıp eğitimi başlatabilirsiniz.",
            parent=self.dialog,
        )
    def _deneyleri_yukle(self):
        if not self.bagli_mi:
            return
        pname = self.exp_project_var.get()
        search = self.exp_search_var.get().strip().lower()
        target_projects = [p for p in self._projects if pname == "Tüm Projeler" or p.get("name") == pname]
        def _w():
            tum_deneyler: List[Dict[str, Any]] = []
            for p in target_projects:
                try:
                    res = self.client.list_experiments(p["id"], search=search)
                    for item in res.get("items", []):
                        item = dict(item)
                        item["_project_name"] = p.get("name", "-")
                        tum_deneyler.append(item)
                except Exception as exc:
                    self._log_ekle(f"Deney listesi alınamadı ({p.get('name')}): {exc}")
            tum_deneyler.sort(key=lambda x: str(x.get("updated_at") or x.get("created_at") or ""), reverse=True)
            def _u():
                if not self.dialog.winfo_exists():
                    return
                self._experiments = tum_deneyler
                self._deneyleri_tabloya_bas()
                if hasattr(self, "lbl_s4_ozet"):
                    self.lbl_s4_ozet.config(
                        text=f"🧪 {len(self._experiments)} Deney · 🧠 {len(self._models)} Model",
                        fg=FG_CYAN,
                    )
            self.dialog.after(0, _u)
        threading.Thread(target=_w, daemon=True).start()
    def _modelleri_yukle(self):
        if not self.bagli_mi:
            return
        search = self.model_search_var.get().strip()
        def _w():
            try:
                res = self.client.list_models(limit=50, search=search, scope="owned")
                items = res.get("items", []) if isinstance(res, dict) else []
                def _u():
                    if not self.dialog.winfo_exists():
                        return
                    self._models = items
                    self._modelleri_tabloya_bas()
                    if hasattr(self, "lbl_s4_ozet"):
                        self.lbl_s4_ozet.config(
                            text=f"🧪 {len(self._experiments)} Deney · 🧠 {len(self._models)} Model",
                            fg=FG_CYAN,
                        )
                self.dialog.after(0, _u)
            except Exception as exc:
                self._log_ekle(f"Modeller listelenemedi: {exc}")
        threading.Thread(target=_w, daemon=True).start()
    def _model_versiyonlarini_yukle_ve_sec(self):
        c_vals = []
        for v in self._model_versions:
            vtag = v.get("version_tag", "v1.0.0")
            sz = v.get("file_size_bytes") or 0
            mb = f"{sz / (1024 * 1024):.1f} MB" if sz else ""
            met = v.get("metrics") or {}
            m50 = self._pct_str(met.get("mAP50"))
            label = f"{vtag}"
            if mb:
                label += f" ({mb}"
                if m50 and m50 != "-":
                    label += f" · mAP@50: {m50}"
                label += ")"
            elif m50 and m50 != "-":
                label += f" (mAP@50: {m50})"
            c_vals.append(label)
        if not c_vals:
            c_vals = ["Varsayılan Sürüm (v1.0.0)"]
        self.combo_s4_versiyon.config(values=c_vals)
        self.combo_s4_versiyon.current(0)
        if hasattr(self, "s4_ver_pills_frame"):
            for w in self.s4_ver_pills_frame.winfo_children():
                w.destroy()
            self._s4_ver_pill_btns = []
            if self._model_versions:
                tk.Label(
                    self.s4_ver_pills_frame, text="Sürümler:", bg=BG_KART, fg=FG_MUTED,
                    font=("Segoe UI", 8, "bold"),
                ).pack(side="left", padx=(0, 6))
                for idx, v in enumerate(self._model_versions):
                    vtag = v.get("version_tag", f"v{idx + 1}.0.0")
                    met = v.get("metrics") or {}
                    m50 = self._pct_str(met.get("mAP50"))
                    pill_txt = f"{vtag} · {m50}" if (m50 and m50 != "-") else vtag
                    btn = tk.Button(
                        self.s4_ver_pills_frame, text=pill_txt,
                        bg="#0c1f35", activebackground="#d97706",
                        fg="#cbd5e1", activeforeground="#040c17",
                        font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
                        cursor="hand2", padx=9, pady=3,
                        command=lambda i=idx: self._s4_versiyon_hapi_sec(i),
                    )
                    btn.pack(side="left", padx=(0, 5))
                    self._s4_ver_pill_btns.append(btn)
        self._on_model_versiyon_combo_secildi()
    def _on_model_versiyon_combo_secildi(self, _e=None):
        if not self._model_versions:
            return
        idx = self.combo_s4_versiyon.current()
        if idx < 0 or idx >= len(self._model_versions):
            idx = 0
        ver = self._model_versions[idx]
        self._secili_versiyon_id = ver.get("id")
        for i, btn in enumerate(getattr(self, "_s4_ver_pill_btns", [])):
            try:
                if i == idx:
                    btn.config(bg="#d97706", fg="#040c17")
                else:
                    btn.config(bg="#0c1f35", fg="#cbd5e1")
            except Exception:
                pass
        vtag = ver.get("version_tag", "v1.0.0")
        self.lbl_s4_ver_badge.config(text=f"🏷️ {vtag}")
        met = ver.get("metrics") or {}
        sz = ver.get("file_size_bytes") or 0
        mb_str = f"{sz / (1024 * 1024):.1f} MB" if sz else "-"
        self.lbl_kpi_map50.config(text=self._pct_str(met.get("mAP50")))
        self.lbl_kpi_map5095.config(text=self._pct_str(met.get("mAP50_95")))
        self.lbl_kpi_f1.config(text=self._pct_str(met.get("f1")))
        self.lbl_kpi_size.config(text=mb_str)
        ds_name = f"{ver.get('dataset_name') or '-'} ({ver.get('dataset_version_tag') or '-'})"
        self.lbl_m_info_dataset.config(text=f"📦 Dataset: {ds_name}")
        best_ep = f"{met.get('best_epoch', '-')}/{met.get('total_epochs', '-')}" if met.get("best_epoch") is not None else "-"
        self.lbl_m_info_epochs.config(text=f"🔄 Best Epoch: {best_ep}")
        dur = f"{float(ver['training_duration_hours']):.2f} sa" if ver.get("training_duration_hours") is not None else "-"
        self.lbl_m_info_duration.config(text=f"⏱️ Training Duration: {dur}")
        fw = ver.get("framework", "pytorch")
        model = next((m for m in self._models if m["id"] == self._selected_model_id), None)
        arch = model.get("architecture", "-") if model else "-"
        self.lbl_m_info_arch.config(text=f"⚡ Architecture: {arch} ({fw})")
        self.btn_s4_indir.config(text=f"📥 {vtag} Modeli İndir")
        self.txt_model_card.config(state="normal")
        self.txt_model_card.delete("1.0", "end")
        if model and model.get("model_card"):
            self.txt_model_card.insert("end", f"{self._normalize_model_card_text(model['model_card'])}\n\n")
        hp = ver.get("hyperparams") or {}
        if hp:
            self.txt_model_card.insert("end", f"=== SÜRÜM ({vtag}) HYPERPARAMETERS ===\n")
            self.txt_model_card.insert("end", json.dumps(hp, ensure_ascii=False, indent=2) + "\n")
        per_cls = met.get("per_class")
        if per_cls:
            self.txt_model_card.insert("end", "\n=== CLASS METRICS ===\n")
            self.txt_model_card.insert("end", json.dumps(per_cls, ensure_ascii=False, indent=2) + "\n")
        self.txt_model_card.config(state="disabled")
    def _secili_model_versiyonunu_indir(self):
        if not self._model_versions:
            messagebox.showwarning("Versiyon Yok", "İndirilecek model sürümü bulunamadı.", parent=self.dialog)
            return
        idx = self.combo_s4_versiyon.current()
        if idx < 0 or idx >= len(self._model_versions):
            idx = 0
        ver = self._model_versions[idx]
        model = next((m for m in self._models if m["id"] == self._selected_model_id), None)
        if not ver or not model:
            return
        fmt_raw = self.model_dl_format_var.get()
        fmt = fmt_raw.split(" ")[0].strip()
        ext_map = {"pytorch": ".pt", "onnx": ".onnx", "tensorrt": ".engine", "tflite": ".tflite"}
        ext = ext_map.get(fmt, ".pt")
        safe_name = "".join(c if c.isalnum() or c in "-_." else "_" for c in model.get("name", "model"))
        vtag = ver.get("version_tag", "v1").replace(" ", "_")
        ana_indirme_klasoru = Path(self.indirme_dizini_var.get().strip())
        model_klasoru = ana_indirme_klasoru / f"{safe_name}_{vtag}"
        model_klasoru.mkdir(parents=True, exist_ok=True)
        hedef = model_klasoru / f"{safe_name}_{vtag}{ext}"
        self._canli_model_indirici(
            job_id=ver["id"],
            model_version_id=ver["id"],
            is_registry=True,
            registry_format=fmt,
            model_adi=f"{safe_name} ({vtag})",
            mimari=f"Format: {fmt.upper()}",
            hedef_dosya=hedef,
            trigger_btn=getattr(self, "btn_s4_indir", None),
        )
    def _secili_model_versiyonunu_sil(self):
        if not self._selected_model_id or not self._model_versions:
            messagebox.showwarning("Sürüm Yok", "Silinecek bir model sürümü bulunamadı.", parent=self.dialog)
            return
        idx = self.combo_s4_versiyon.current()
        if idx < 0 or idx >= len(self._model_versions):
            idx = 0
        ver = self._model_versions[idx]
        vid = ver.get("id")
        vtag = ver.get("version_tag", "v1.0.0")
        mid = self._selected_model_id
        model = next((m for m in self._models if m["id"] == mid), None)
        model_adi = model.get("name", "Model") if model else "Model"
        if len(self._model_versions) <= 1:
            soru = (
                f"'{model_adi}' modelinin yalnızca '{vtag}' sürümü mevcut.\n"
                f"Bu sürümü silmek modeli tamamen kaldırabilir.\n\n"
                f"'{vtag}' sürümünü kalıcı olarak silmek istediğinize emin misiniz?"
            )
        else:
            soru = f"'{model_adi}' modelinin '{vtag}' sürümünü kalıcı olarak silmek istediğinize emin misiniz?"
        if not messagebox.askyesno("Sürüm Sil", soru, parent=self.dialog, icon="warning"):
            return
        def _w():
            try:
                self.client.delete_model_version(mid, vid)
                self._log_ekle(f"Model sürümü silindi: {model_adi} - {vtag}")
                def _done():
                    messagebox.showinfo("Sürüm Silindi", f"'{vtag}' sürümü başarıyla silindi.", parent=self.dialog)
                    if len(self._model_versions) <= 1:
                        self._model_detay_panelini_temizle()
                        self._modelleri_yukle()
                    else:
                        self._on_model_secildi()
                        self._modelleri_yukle()
                self.dialog.after(0, _done)
            except Exception as e:
                err_msg = str(e)
                self._log_ekle(f"Sürüm silme hatası: {err_msg}")
                self.dialog.after(0, lambda: messagebox.showerror("Hata", f"Model sürümü silinemedi:\n{err_msg}", parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
