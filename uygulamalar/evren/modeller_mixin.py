"""EVREN Model Havuzu & Canlı Model İndirici Mixin'i."""
from __future__ import annotations
from uygulamalar.evren.sabitler import (
    os,
    re,
    threading,
    time,
    tk,
    webbrowser,
    Path,
    filedialog,
    messagebox,
    ttk,
    Any,
    Dict,
    List,
    Optional,
    pencereyi_ortala,
    gunluk_yaz,
    DEFAULT_WEB_URL,
    BG_KART,
    BG_KOYU,
    BG_ENTRY,
    BORDER,
    FG_MUTED,
    FG_CYAN,
)
class EvrenModellerMixin:
    def _toggle_model_visibility(self):
        """Model görünürlük durumunu 'public' (Herkese Açık) ile 'private' (Gizli) arasında değiştirir."""
        cur = self.train_visibility_var.get().strip().lower()
        new_vis = "private" if cur in ("public", "açık", "acik") else "public"
        self._set_model_visibility(new_vis)
    def _set_model_visibility(self, vis: str):
        """Model görünürlük durumunu 'private' (Gizli) veya 'public' (Herkese Açık) olarak günceller."""
        vis = "public" if str(vis).strip().lower() in ("public", "açık", "acik", "true", "1") else "private"
        self.train_visibility_var.set(vis)
        if hasattr(self, "btn_model_visibility"):
            if vis == "public":
                self.btn_model_visibility.config(
                    text="🌐 Herkese Açık",
                    bg="#064e3b",
                    activebackground="#059669",
                    fg="#34d399",
                    activeforeground="white",
                    highlightthickness=1,
                    highlightbackground="#10b981",
                )
            else:
                self.btn_model_visibility.config(
                    text="🔒 Gizli (Özel)",
                    bg="#2d151e",
                    activebackground="#451a28",
                    fg="#fca5a5",
                    activeforeground="white",
                    highlightthickness=1,
                    highlightbackground="#f43f5e",
                )
    def _ft_modelleri_doldur(
        self,
        hedef_model_id: Optional[str] = None,
        hedef_version_id: Optional[str] = None,
        force_refresh: bool = False,
    ):
        """Kayıtlı EVREN modellerini Fine-Tuning seçicisine yükler."""
        def _uygula(models_list: List[Dict[str, Any]]):
            if not hasattr(self, "btn_ft_model_sec") or not self.btn_ft_model_sec.winfo_exists():
                return
            self._ft_models_map = {}
            secilecek_m = None
            target_mid = hedef_model_id or self._ft_base_model_id
            for m in models_list:
                ad = m.get("name") or "-"
                arch = m.get("architecture") or "yolo"
                vcnt = m.get("versions_count") or 1
                lbl = f"{ad} ({arch} · v{vcnt})"
                self._ft_models_map[lbl] = m
                if target_mid and m.get("id") == target_mid:
                    secilecek_m = m
            if not models_list:
                self.btn_ft_model_sec.config(text="(Henüz kayıtlı model yok)", fg=FG_MUTED)
                self.ft_model_var.set("")
                self.cb_ft_version.config(values=[])
                self.ft_version_var.set("")
                self._ft_base_model_id = None
                self._ft_base_version_id = None
                return
            if secilecek_m is None:
                secilecek_m = models_list[0]
            self._on_ft_model_secildi(secilen_model=secilecek_m, hedef_version_id=hedef_version_id)
        if getattr(self, "_models", None) and not force_refresh:
            _uygula(self._models)
            return
        if not self.bagli_mi:
            _uygula([])
            return
        if hasattr(self, "btn_ft_model_sec") and self.btn_ft_model_sec.winfo_exists():
            self.btn_ft_model_sec.config(text="⏳ Modeller yükleniyor...", fg=FG_MUTED)
        def _w():
            try:
                res = self.client.list_models(limit=100, scope="owned")
                items = res.get("items", []) if isinstance(res, dict) else []
                self.dialog.after(0, lambda: (setattr(self, "_models", items), _uygula(items)))
            except Exception as exc:
                self._log_ekle(f"Fine-Tuning modelleri alınamadı: {exc}")
        threading.Thread(target=_w, daemon=True).start()
    def _ft_model_secici_ac(self):
        """Fine-Tuning baz modelini proje gruplarına göre seçmek için pencere açar."""
        if not self.bagli_mi:
            messagebox.showwarning("Bağlantı Yok", "Önce EVREN platformuna bağlanın.", parent=self.dialog)
            return
        win = tk.Toplevel(self.dialog)
        win.title("Fine-Tuning Baz Model Seç")
        win.configure(bg=BG_KOYU)
        win.transient(self.dialog)
        win.grab_set()
        win.geometry("700x520")
        pencereyi_ortala(win, self.dialog)
        top = tk.Frame(win, bg=BG_KART, padx=14, pady=10, highlightthickness=1, highlightbackground=BORDER)
        top.pack(fill="x", padx=12, pady=(12, 8))
        hdr = tk.Frame(top, bg=BG_KART)
        hdr.pack(fill="x", pady=(0, 8))
        tk.Label(
            hdr, text="🔁 Fine-Tuning Yapılacak Baz Modeli Seçin",
            bg=BG_KART, fg="#fbbf24", font=("Segoe UI", 11, "bold"),
        ).pack(side="left")
        lbl_sayac = tk.Label(hdr, text="", bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8, "bold"))
        lbl_sayac.pack(side="right")
        ara_row = tk.Frame(top, bg=BG_KART)
        ara_row.pack(fill="x")
        tk.Label(ara_row, text="🔍", bg=BG_KART, fg=FG_CYAN, font=("Segoe UI", 10)).pack(side="left", padx=(0, 6))
        ara_var = tk.StringVar()
        ent_ara = tk.Entry(
            ara_row, textvariable=ara_var, bg=BG_ENTRY, fg="white", insertbackground="white",
            font=("Segoe UI", 9), relief="flat", highlightthickness=1, highlightbackground=BORDER,
        )
        ent_ara.pack(side="left", fill="x", expand=True, ipady=4)
        btn_yenile = tk.Button(
            ara_row, text="🔄 Yenile", bg="#132d48", activebackground="#1e4268",
            fg="#38bdf8", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
        )
        btn_yenile.pack(side="right", padx=(8, 0))
        orta = tk.Frame(win, bg=BG_KART, padx=10, pady=10, highlightthickness=1, highlightbackground=BORDER)
        orta.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        orta.columnconfigure(0, weight=1)
        orta.rowconfigure(0, weight=1)
        tree = ttk.Treeview(orta, columns=("arch", "vers"), show="tree headings", style="Evren.Treeview")
        tree.heading("#0", text="Model Adı / Proje Grubu", anchor="w")
        tree.heading("arch", text="Mimari", anchor="center")
        tree.heading("vers", text="Sürüm", anchor="center")
        tree.column("#0", width=400, minwidth=220, anchor="w")
        tree.column("arch", width=110, minwidth=80, anchor="center")
        tree.column("vers", width=70, minwidth=50, anchor="center")
        tree.tag_configure("cat_hdr", background="#0d2238", foreground="#fbbf24", font=("Segoe UI", 9, "bold"))
        tree.tag_configure("model_leaf", foreground="#f8fafc", font=("Segoe UI", 9))
        tree.grid(row=0, column=0, sticky="nsew")
        sc = ttk.Scrollbar(orta, orient="vertical", command=tree.yview)
        sc.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=sc.set)
        models_by_id: Dict[str, Dict[str, Any]] = {}
        def _doldur(_e=None):
            for ch in tree.get_children():
                tree.delete(ch)
            models_by_id.clear()
            q = ara_var.get().strip().lower()
            src = getattr(self, "_models", []) or []
            filtered = []
            for m in src:
                if q:
                    hay = f"{m.get('name', '')} {m.get('architecture', '')} {self._model_proje_kategorisi(m)}".lower()
                    if q not in hay:
                        continue
                filtered.append(m)
            lbl_sayac.config(text=f"{len(filtered)} model")
            kategoriler: Dict[str, List[Dict[str, Any]]] = {}
            for m in filtered:
                kat = self._model_proje_kategorisi(m)
                kategoriler.setdefault(kat, []).append(m)
            for kat_ad, items in kategoriler.items():
                cat_iid = f"cat::{kat_ad}"
                tree.insert(
                    "", "end", iid=cat_iid,
                    text=f"📁 {kat_ad} ({len(items)})",
                    values=("", ""),
                    open=True,
                    tags=("cat_hdr",),
                )
                for m in items:
                    mid = str(m.get("id", ""))
                    models_by_id[mid] = m
                    v_cnt = f"v{m.get('versions_count', 1)}"
                    vis_icon = "🌐 " if str(m.get("visibility", "")).lower() == "public" else "🔒 "
                    tree.insert(
                        cat_iid, "end", iid=mid,
                        text=f"{vis_icon}{m.get('name', '-')}",
                        values=(m.get("architecture", "-"), v_cnt),
                        tags=("model_leaf",),
                    )
            if self._ft_base_model_id and tree.exists(self._ft_base_model_id):
                tree.selection_set(self._ft_base_model_id)
                tree.see(self._ft_base_model_id)
        def _yenile_api():
            lbl_sayac.config(text="⏳ Yükleniyor...")
            def _w():
                try:
                    res = self.client.list_models(limit=100, scope="owned")
                    items = res.get("items", []) if isinstance(res, dict) else []
                    def _u():
                        if not win.winfo_exists():
                            return
                        self._models = items
                        _doldur()
                    win.after(0, _u)
                except Exception as exc:
                    win.after(0, lambda err=exc: lbl_sayac.config(text=f"Hata: {err}") if win.winfo_exists() else None)
            threading.Thread(target=_w, daemon=True).start()
        btn_yenile.config(command=_yenile_api)
        ara_var.trace_add("write", lambda *_: _doldur())
        def _onayla(_e=None):
            sel = tree.selection()
            if not sel:
                messagebox.showinfo("Seçim Yok", "Lütfen listeden bir model seçin.", parent=win)
                return
            iid = sel[0]
            if str(iid).startswith("cat::"):
                tree.item(iid, open=not tree.item(iid, "open"))
                return
            m = models_by_id.get(iid)
            if not m:
                return
            win.destroy()
            self._on_ft_model_secildi(secilen_model=m)
        tree.bind("<Double-1>", _onayla)
        tree.bind("<Return>", _onayla)
        win.bind("<Escape>", lambda _e: win.destroy())
        alt = tk.Frame(win, bg=BG_KOYU, padx=12, pady=0)
        alt.pack(fill="x", pady=(0, 12))
        tk.Label(
            alt, text="💡 Seçmek için modele çift tıklayın veya 'Modeli Seç' butonuna basın.",
            bg=BG_KOYU, fg=FG_MUTED, font=("Segoe UI", 8),
        ).pack(side="left")
        tk.Button(
            alt, text="İptal", bg="#1e293b", activebackground="#334155",
            fg="#cbd5e1", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=14, pady=6,
            command=win.destroy,
        ).pack(side="right")
        tk.Button(
            alt, text="✅ Modeli Seç", bg="#059669", activebackground="#047857",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=16, pady=6,
            command=_onayla,
        ).pack(side="right", padx=(0, 8))
        if getattr(self, "_models", None):
            _doldur()
        else:
            _yenile_api()
        ent_ara.focus_set()
    def _on_ft_model_secildi(self, _e=None, hedef_version_id: Optional[str] = None, secilen_model: Optional[Dict[str, Any]] = None):
        m = secilen_model
        if m is None:
            lbl = self.ft_model_var.get()
            m = self._ft_models_map.get(lbl)
        if not m:
            return
        mid = m.get("id")
        self._ft_base_model_id = mid
        ad = m.get("name") or "-"
        arch = m.get("architecture") or "yolo"
        vcnt = m.get("versions_count") or 1
        lbl = f"{ad} ({arch} · v{vcnt})"
        self.ft_model_var.set(lbl)
        self._ft_models_map[lbl] = m
        if hasattr(self, "btn_ft_model_sec") and self.btn_ft_model_sec.winfo_exists():
            kat = self._model_proje_kategorisi(m)
            self.btn_ft_model_sec.config(text=f"📁 {kat}  /  {ad} ({arch} · v{vcnt})  ▾", fg="#f8fafc")
        if m.get("name"):
            self.run_name_var.set(str(m["name"]))
        arch_base, sz, real_task = self._mimari_parcala(m.get("architecture", "yolo11s"))
        self._ft_base_task = real_task
        self.train_arch_var.set(arch_base)
        self.train_size_var.set(sz)
        self.cb_ft_version.config(values=["⏳ Yükleniyor..."])
        self.cb_ft_version.current(0)
        def _w():
            try:
                vers = self.client.list_model_versions(mid)
            except Exception:
                vers = []
            def _u():
                if not self.dialog.winfo_exists() or self._ft_base_model_id != mid:
                    return
                self._ft_versions_list = vers
                v_labels = []
                sel_idx = 0
                for idx, v in enumerate(vers):
                    vtag = v.get("version_tag", "v1.0.0")
                    met = v.get("metrics") or {}
                    m50 = self._pct_str(met.get("mAP50"))
                    v_labels.append(f"{vtag} (mAP@50: {m50})" if m50 != "-" else vtag)
                    if hedef_version_id and v.get("id") == hedef_version_id:
                        sel_idx = idx
                if not v_labels:
                    self.cb_ft_version.config(values=["Sürüm bulunamadı"])
                    self.cb_ft_version.current(0)
                    self._ft_base_version_id = None
                    return
                self.cb_ft_version.config(values=v_labels)
                self.cb_ft_version.current(sel_idx)
                self._ft_next_ver_str = self._sonraki_versiyon_hesapla(vers)
                if hasattr(self, "lbl_ft_next_ver"):
                    self.lbl_ft_next_ver.config(text=f"✨ Yeni Sürüm: {self._ft_next_ver_str}")
                self._on_ft_version_secildi()
            self.dialog.after(0, _u)
        threading.Thread(target=_w, daemon=True).start()
    def _model_surumunu_finetune_et(self):
        """Kayıtlı Modellerim'deki seçili model & sürümle doğrudan Tab 2 Fine-Tuning moduna geçer."""
        if not self._selected_model_id or not self._model_versions:
            messagebox.showwarning("Model Seçilmedi", "Önce sol listeden bir model seçin.", parent=self.dialog)
            return
        idx = self.combo_s4_versiyon.current()
        if idx < 0 or idx >= len(self._model_versions):
            idx = 0
        ver_id = self._model_versions[idx].get("id")
        mid = self._selected_model_id
        self._sekme_degistir("tab2")
        self.train_task_var.set("Fine-Tuning")
        if hasattr(self, "ft_box"):
            self.ft_box.grid()
        self._ft_modelleri_doldur(hedef_model_id=mid, hedef_version_id=ver_id)
    def _indirme_dizini_sec(self):
        mevcut = self.indirme_dizini_var.get().strip()
        if not mevcut or not os.path.exists(mevcut):
            mevcut = str(Path.home() / "Downloads" / "Evren_Egitilen_Modeller")
            Path(mevcut).mkdir(parents=True, exist_ok=True)
            self.indirme_dizini_var.set(mevcut)
            self._ayarlari_kaydet(sessiz=True)
        try:
            os.startfile(mevcut)
        except Exception:
            try:
                import subprocess
                subprocess.Popen(f'explorer "{mevcut}"')
            except Exception:
                pass
        if messagebox.askyesno(
            "İndirme Klasörü",
            f"Mevcut indirme klasörü:\n{mevcut}\n\nKlasör Windows Gezgini'nde açıldı.\nFarklı bir indirme klasörü seçmek ister misiniz?",
            parent=self.dialog.winfo_toplevel() if hasattr(self.dialog, "winfo_toplevel") else self.dialog,
        ):
            parent_w = self.dialog.winfo_toplevel() if hasattr(self.dialog, "winfo_toplevel") else self.dialog
            d = filedialog.askdirectory(parent=parent_w, initialdir=mevcut, title="Eğitilen Modellerin Kaydedileceği Klasörü Seçin")
            if d:
                self.indirme_dizini_var.set(d)
                self._ayarlari_kaydet(sessiz=True)
                self._log_ekle(f"📁 İndirme klasörü güncellendi: {d}")
                messagebox.showinfo("Klasör Güncellendi", f"Yeni indirme klasörü ayarlandı:\n\n{d}", parent=parent_w)
    def _canli_model_indirici(
        self,
        job_id: str,
        hedef_dosya: Path,
        model_adi: str = "Model",
        mimari: str = "YOLO",
        model_version_id: Optional[str] = None,
        is_registry: bool = False,
        registry_format: str = "pytorch",
        trigger_btn: Optional[tk.Button] = None,
        job_bilgisi: Optional[Dict[str, Any]] = None,
    ):
        """EVREN model ağırlıklarını gerçek zamanlı ilerleme ve görsel geri bildirimle indirir."""
        if not hasattr(self, "_aktif_indirmeler"):
            self._aktif_indirmeler = {}
        if job_id in self._aktif_indirmeler:
            messagebox.showinfo(
                "İndirme Devam Ediyor",
                f"'{model_adi}' için indirme işlemi zaten devam ediyor.\nLütfen açık olan ilerleme penceresini takip ediniz.",
                parent=self.dialog,
            )
            return
        cancel_event = threading.Event()
        self._aktif_indirmeler[job_id] = cancel_event
        orig_btn_props = {}
        if trigger_btn and trigger_btn.winfo_exists():
            orig_btn_props = {
                "text": trigger_btn.cget("text"),
                "state": trigger_btn.cget("state"),
                "bg": trigger_btn.cget("bg"),
                "cursor": trigger_btn.cget("cursor"),
            }
            try:
                trigger_btn.config(
                    text="⏳ %0 İndiriliyor...",
                    state="disabled",
                    bg="#b45309",
                    cursor="watch",
                )
            except Exception:
                pass
        win = tk.Toplevel(self.dialog)
        win.title("Model İndirici · EVREN AI")
        win.configure(bg="#050e1a")
        win.geometry("540x330")
        win.resizable(False, False)
        win.transient(self.dialog)
        pencereyi_ortala(win, self.dialog)
        main_frame = tk.Frame(win, bg="#050e1a", padx=18, pady=16)
        main_frame.pack(fill="both", expand=True)
        hdr_box = tk.Frame(main_frame, bg="#050e1a")
        hdr_box.pack(fill="x", pady=(0, 12))
        lbl_icon = tk.Label(hdr_box, text="📥", bg="#050e1a", fg="#f59e0b", font=("Segoe UI Emoji", 20))
        lbl_icon.pack(side="left", padx=(0, 10))
        title_inner = tk.Frame(hdr_box, bg="#050e1a")
        title_inner.pack(side="left", fill="x", expand=True)
        lbl_title = tk.Label(
            title_inner, text="Model Ağırlığı İndiriliyor...",
            bg="#050e1a", fg="#f59e0b", font=("Segoe UI", 12, "bold"),
        )
        lbl_title.pack(anchor="w")
        lbl_sub = tk.Label(
            title_inner, text="EVREN AI Bulut Sunucusundan yerel diskinize aktarılıyor.",
            bg="#050e1a", fg="#94a3b8", font=("Segoe UI", 8),
        )
        lbl_sub.pack(anchor="w")
        info_card = tk.Frame(
            main_frame, bg="#0a192c", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1e3a5f", padx=12, pady=10,
        )
        info_card.pack(fill="x", pady=(0, 12))
        row1 = tk.Frame(info_card, bg="#0a192c")
        row1.pack(fill="x", pady=(0, 3))
        tk.Label(row1, text="🧠 Model:", bg="#0a192c", fg="#38bdf8", font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Label(row1, text=f" {model_adi}", bg="#0a192c", fg="#f8fafc", font=("Segoe UI", 9, "bold")).pack(side="left")
        row2 = tk.Frame(info_card, bg="#0a192c")
        row2.pack(fill="x", pady=(0, 3))
        tk.Label(row2, text="⚡ Mimari:", bg="#0a192c", fg="#94a3b8", font=("Segoe UI", 8)).pack(side="left")
        tk.Label(row2, text=f" {mimari}", bg="#0a192c", fg="#cbd5e1", font=("Segoe UI", 8)).pack(side="left")
        row3 = tk.Frame(info_card, bg="#0a192c")
        row3.pack(fill="x")
        tk.Label(row3, text="📁 Hedef:", bg="#0a192c", fg="#94a3b8", font=("Segoe UI", 8)).pack(side="left")
        cur_hedef = [Path(hedef_dosya)]
        lbl_hedef_yol = tk.Label(row3, text="", bg="#0a192c", fg="#38bdf8", font=("Consolas", 8), anchor="w")
        lbl_hedef_yol.pack(side="left", fill="x", expand=True, padx=(4, 6))
        def _guncelle_hedef_yol():
            h_str = str(cur_hedef[0])
            lbl_hedef_yol.config(text=h_str if len(h_str) <= 44 else "..." + h_str[-41:])
        _guncelle_hedef_yol()
        def _diyalogdan_klasor_sec():
            d = filedialog.askdirectory(parent=win, title="Modelin İndirileceği Klasörü Seçin")
            if d:
                self.indirme_dizini_var.set(d)
                self._ayarlari_kaydet(sessiz=True)
                cur_hedef[0] = Path(d) / cur_hedef[0].name
                _guncelle_hedef_yol()
                self._log_ekle(f"📁 İndirme hedefi güncellendi: {cur_hedef[0]}")
        btn_hedef_degistir = tk.Button(
            row3, text="📁 Klasör Seç", bg="#162e45", activebackground="#204363",
            fg="#93c5fd", font=("Segoe UI", 7, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=8, pady=1, command=_diyalogdan_klasor_sec,
        )
        btn_hedef_degistir.pack(side="right")
        prog_card = tk.Frame(
            main_frame, bg="#081424", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#162e4a", padx=12, pady=10,
        )
        prog_card.pack(fill="x", pady=(0, 14))
        prog_top = tk.Frame(prog_card, bg="#081424")
        prog_top.pack(fill="x", pady=(0, 6))
        lbl_status = tk.Label(
            prog_top, text="🚀 Sunucuya bağlanılıyor...",
            bg="#081424", fg="#38bdf8", font=("Segoe UI", 9, "bold"),
        )
        lbl_status.pack(side="left")
        lbl_pct = tk.Label(
            prog_top, text="%0",
            bg="#081424", fg="#f59e0b", font=("Segoe UI", 11, "bold"),
        )
        lbl_pct.pack(side="right")
        prog_bar = ttk.Progressbar(prog_card, orient="horizontal", mode="determinate", maximum=100)
        prog_bar.pack(fill="x", pady=(0, 6))
        prog_bottom = tk.Frame(prog_card, bg="#081424")
        prog_bottom.pack(fill="x")
        lbl_bytes = tk.Label(
            prog_bottom, text="0.0 MB / -- MB",
            bg="#081424", fg="#94a3b8", font=("Segoe UI", 8),
        )
        lbl_bytes.pack(side="left")
        lbl_speed = tk.Label(
            prog_bottom, text="-- MB/s",
            bg="#081424", fg="#64748b", font=("Segoe UI", 8),
        )
        lbl_speed.pack(side="right")
        act_box = tk.Frame(main_frame, bg="#050e1a")
        act_box.pack(fill="x", side="bottom")
        def _iptal_et():
            cancel_event.set()
            lbl_status.config(text="İptal ediliyor...", fg="#ef4444")
            btn_cancel.config(state="disabled", text="İptal Ediliyor...")
        btn_cancel = tk.Button(
            act_box, text="🛑 İptal Et", bg="#991b1b", activebackground="#b91c1c",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=16, pady=5, command=_iptal_et,
        )
        btn_cancel.pack(side="left")
        def _klasorde_goster():
            try:
                import subprocess
                target = cur_hedef[0]
                if target.exists():
                    subprocess.Popen(f'explorer /select,"{str(target)}"')
                else:
                    import os
                    os.startfile(str(target.parent))
            except Exception as e:
                messagebox.showwarning("Klasör Açılamadı", str(e), parent=win)
        btn_open = tk.Button(
            act_box, text="📂 Klasörde Göster", bg="#0284c7", activebackground="#0369a1",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=14, pady=5, command=_klasorde_goster,
        )
        def _tekrar_dene():
            btn_retry.pack_forget()
            btn_close.pack_forget()
            btn_cancel.pack(side="left")
            btn_cancel.config(state="normal", text="🛑 İptal Et")
            lbl_icon.config(text="📥", fg="#f59e0b")
            lbl_title.config(text="Model Ağırlığı İndiriliyor...", fg="#f59e0b")
            lbl_sub.config(text="EVREN AI Bulut Sunucusundan yerel diskinize aktarılıyor.")
            lbl_status.config(text="🚀 Tekrar bağlanılıyor...", fg="#38bdf8")
            lbl_pct.config(text="%0", fg="#f59e0b")
            prog_bar["value"] = 0
            cancel_event.clear()
            self._aktif_indirmeler[job_id] = cancel_event
            threading.Thread(target=_worker, daemon=True).start()
        btn_retry = tk.Button(
            act_box, text="🔄 Tekrar Dene", bg="#d97706", activebackground="#f59e0b",
            fg="#040c17", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=14, pady=5, command=_tekrar_dene,
        )
        def _kapat():
            win.destroy()
        btn_close = tk.Button(
            act_box, text="✓ Tamam (Kapat)", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=16, pady=5, command=_kapat,
        )
        win.protocol("WM_DELETE_WINDOW", _iptal_et if not cancel_event.is_set() else _kapat)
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
                    prog_bar["value"] = pct
                    lbl_pct.config(text=f"%{pct:.1f}")
                    lbl_status.config(text="📥 Model ağırlığı sunucudan aktarılıyor...", fg="#38bdf8")
                    if tot_mb > 0:
                        lbl_bytes.config(text=f"{dl_mb:.1f} MB / {tot_mb:.1f} MB")
                        if speed_mb > 0:
                            rem_bytes = max(0, total_bytes - dl_bytes)
                            rem_sec = int(rem_bytes / (speed_mb * 1024 * 1024))
                            lbl_speed.config(text=f"~{speed_mb:.1f} MB/s ({rem_sec}s kaldı)")
                        else:
                            lbl_speed.config(text="Hesaplanıyor...")
                    else:
                        lbl_bytes.config(text=f"{dl_mb:.1f} MB")
                    if trigger_btn and trigger_btn.winfo_exists():
                        try:
                            trigger_btn.config(text=f"⏳ %{pct:.0f} İndiriliyor...")
                        except Exception:
                            pass
                self.dialog.after(0, _update_ui)
            try:
                target = cur_hedef[0]
                target.parent.mkdir(parents=True, exist_ok=True)
                self._log_ekle(f"EVREN model ağırlığı indiriliyor: {target.name}...")
                if is_registry:
                    saved = self.client.download_model_version(
                        job_id,
                        target,
                        fmt=registry_format,
                        progress_cb=_progress_callback,
                        cancel_event=cancel_event,
                    )
                else:
                    saved = self.client.download_job_weights(
                        job_id,
                        target,
                        model_version_id=model_version_id,
                        progress_cb=_progress_callback,
                        cancel_event=cancel_event,
                    )
                mb = saved.stat().st_size / (1024 * 1024)
                self._log_ekle(f"✅ EVREN Model indirildi ({mb:.1f} MB): {saved}")
                gunluk_yaz(self.parent, f"[EVREN MODEL] Başarıyla İndirildi: {saved.name} ({mb:.1f} MB)")
                csv_kaynagi = job_bilgisi or (getattr(self, "_jd_son_job", None) if not is_registry else None)
                if not csv_kaynagi and not is_registry:
                    csv_kaynagi = next((j for j in self._jobs if j.get("id") == job_id), None)
                if is_registry:
                    sel_model = next((m for m in self._models if m.get("id") == getattr(self, "_selected_model_id", None)), None)
                    v_item = next((v for v in self._model_versions if v.get("id") == job_id), None)
                    if v_item:
                        self._kaydet_model_hiperparametre_dosyalari(saved, v_item, sel_model)
                elif csv_kaynagi:
                    self._kaydet_model_hiperparametre_dosyalari(saved, csv_kaynagi)
                def _on_finish_success():
                    if win.winfo_exists():
                        lbl_icon.config(text="✅", fg="#10b981")
                        lbl_title.config(text="İndirme Tamamlandı!", fg="#10b981")
                        lbl_sub.config(text=f"Model ({mb:.1f} MB), Sonuç Metrikleri (-sonuçlar.xlsx) ve Parametreler (-param.xlsx) kaydedildi.")
                        lbl_status.config(text="Model ağırlığı, sonuç metrikleri ve parametreler Excel olarak yerel diske hazırlandı.", fg="#10b981")
                        lbl_pct.config(text="%100", fg="#10b981")
                        prog_bar["value"] = 100
                        lbl_bytes.config(text=f"{mb:.1f} MB / {mb:.1f} MB (Tamamlandı)")
                        lbl_speed.config(text="Tamamlandı")
                        btn_cancel.pack_forget()
                        btn_open.pack(side="left", padx=(0, 8))
                        btn_close.pack(side="left")
                        win.protocol("WM_DELETE_WINDOW", _kapat)
                    if trigger_btn and trigger_btn.winfo_exists():
                        try:
                            trigger_btn.config(state="normal", text="✅ İndirildi (.pt)", bg="#059669", cursor="hand2")
                            def _reset_btn():
                                if trigger_btn.winfo_exists() and orig_btn_props:
                                    try:
                                        trigger_btn.config(**orig_btn_props)
                                    except Exception:
                                        pass
                            self.dialog.after(4000, _reset_btn)
                        except Exception:
                            pass
                self.dialog.after(0, _on_finish_success)
            except Exception as exc:
                err_msg = str(exc)
                is_cancelled = cancel_event.is_set() or "iptal" in err_msg.lower()
                self._log_ekle(f"İndirme sonlandı: {err_msg}")
                def _on_finish_error():
                    if win.winfo_exists():
                        if is_cancelled:
                            lbl_icon.config(text="🛑", fg="#f87171")
                            lbl_title.config(text="İndirme İptal Edildi", fg="#f87171")
                            lbl_sub.config(text="İşlem kullanıcı tarafından durduruldu.")
                            lbl_status.config(text="Kısmi indirilen geçici dosya temizlendi.", fg="#f87171")
                        else:
                            lbl_icon.config(text="❌", fg="#ef4444")
                            lbl_title.config(text="İndirme Başarısız Oldu", fg="#ef4444")
                            lbl_sub.config(text="Sunucu veya bağlantı hatası oluştu.")
                            lbl_status.config(text=err_msg[:65], fg="#ef4444")
                            btn_retry.pack(side="left", padx=(0, 8))
                        btn_cancel.pack_forget()
                        btn_close.pack(side="left")
                        win.protocol("WM_DELETE_WINDOW", _kapat)
                    if trigger_btn and trigger_btn.winfo_exists() and orig_btn_props:
                        try:
                            trigger_btn.config(**orig_btn_props)
                        except Exception:
                            pass
                self.dialog.after(0, _on_finish_error)
            finally:
                if hasattr(self, "_aktif_indirmeler") and job_id in self._aktif_indirmeler:
                    del self._aktif_indirmeler[job_id]
        threading.Thread(target=_worker, daemon=True).start()
    def _secili_modeli_indir(self):
        job = self._secili_is_bul()
        if not job:
            return
        if job.get("status") != "COMPLETED":
            messagebox.showwarning("Henüz Tamamlanmadı", "Sadece tamamlanmış (COMPLETED) eğitimlerin best.pt ağırlığı indirilebilir.", parent=self.dialog)
            return
        hp = job.get("hyperparams") or {}
        run_name = (hp.get("run_name") or job.get("architecture") or "model").replace(" ", "_")
        arch = job.get("architecture", "yolo")
        ana_indirme_klasoru = Path(self.indirme_dizini_var.get().strip())
        model_klasoru = ana_indirme_klasoru / run_name
        model_klasoru.mkdir(parents=True, exist_ok=True)
        hedef = model_klasoru / f"{run_name}_{arch}_best.pt"
        self._canli_model_indirici(
            job_id=job["id"],
            model_version_id=job.get("model_version_id"),
            model_adi=run_name,
            mimari=f"YOLO {arch}",
            hedef_dosya=hedef,
            trigger_btn=getattr(self, "btn_jd_indir", None),
            job_bilgisi=job,
        )
    @staticmethod
    def _get_model_short_diff_name(item_target, item_other) -> str:
        """İki model arasındaki ayırt edici/değişen özelliği çıkartır (örn: degrees=15.0, degrees=7.5)."""
        r, ad, fm, hp, *_ = item_target
        _, ad_o, _, hp_o, *_ = item_other
        diffs = []
        ignore_keys = {
            "run_name", "project_name", "experiment_id", "project_id",
            "task", "device", "workers", "save_period", "val_period",
            "exist_ok", "plots", "verbose", "name", "project"
        }
        all_keys = (set(hp.keys()) | set(hp_o.keys())) - ignore_keys
        for k in sorted(all_keys):
            v_t = hp.get(k)
            v_o = hp_o.get(k)
            if v_t != v_o and v_t is not None:
                diffs.append(f"{k}={v_t}")
        if diffs:
            return ", ".join(diffs)
        pat = re.compile(r"([a-zA-Z0-9_\-]+?)[_=\-:]([0-9]+(?:\.[0-9]+)?)")
        matches_t = pat.findall(ad)
        matches_o = pat.findall(ad_o)
        if matches_t and matches_o:
            keys_o = {m[0].lower(): m[1] for m in matches_o}
            for k, v in matches_t:
                kl = k.lower()
                if kl in keys_o and keys_o[kl] != v:
                    return f"{k}={v}"
        if ad and ad_o:
            common_len = 0
            for c1, c2 in zip(ad, ad_o):
                if c1 == c2:
                    common_len += 1
                else:
                    break
            if common_len > 2:
                prefix = ad[:common_len]
                last_sep = max(prefix.rfind("_"), prefix.rfind("-"))
                if last_sep > 0:
                    diff_part = ad[last_sep + 1:].strip()
                    before_sep = ad[:last_sep].split("_")[-1].split("-")[-1]
                    if before_sep and not before_sep.isdigit() and len(before_sep) > 1:
                        return f"{before_sep}={diff_part}"
                    if diff_part:
                        return diff_part
        return ad
    @staticmethod
    def _normalize_model_card_text(text: str) -> str:
        if not text:
            return ""
        replacements = [
            ("Kesinlik", "Precision"),
            ("kesinlik", "precision"),
            ("Duyarlılık", "Recall"),
            ("duyarlılık", "recall"),
            ("Duyarlilik", "Recall"),
            ("duyarlilik", "recall"),
            ("En İyi Epoch", "Best Epoch"),
            ("En Iyi Epoch", "Best Epoch"),
            ("En İyi Tur", "Best Epoch"),
            ("En Iyi Tur", "Best Epoch"),
            ("Eğitim Süresi", "Training Duration"),
            ("Egitim Suresi", "Training Duration"),
            ("Metrik", "Metric"),
            ("metrik", "metric"),
            ("Deger", "Value"),
            ("deger", "value"),
            ("Değer", "Value"),
            ("değer", "value"),
            ("Hiperparametreler", "Hyperparameters"),
            ("hiperparametreler", "hyperparameters"),
        ]
        for old, new in replacements:
            text = text.replace(old, new)
        return text
    def _modelleri_tabloya_bas(self):
        for i in self.tree_models.get_children():
            self.tree_models.delete(i)
        search = self.model_search_var.get().strip().lower()
        filtered_models = []
        for m in self._models:
            if search:
                m_hay = f"{m.get('name', '')} {m.get('architecture', '')} {m.get('description', '')}".lower()
                if search not in m_hay:
                    continue
            filtered_models.append(m)
        kategoriler: Dict[str, List[Dict[str, Any]]] = {}
        for m in filtered_models:
            kat = self._model_proje_kategorisi(m)
            kategoriler.setdefault(kat, []).append(m)
        for kat_ad, items in kategoriler.items():
            cat_iid = f"cat::{kat_ad}"
            self.tree_models.insert(
                "", "end", iid=cat_iid,
                text=f"📁 {kat_ad} ({len(items)})",
                values=("", ""),
                open=True,
                tags=("cat_hdr",),
            )
            for m in items:
                v_cnt = f"v{m.get('versions_count', 1)}"
                vis_icon = "🌐 " if str(m.get("visibility", "")).lower() == "public" else "🔒 "
                self.tree_models.insert(
                    cat_iid, "end", iid=m["id"],
                    text=f"{vis_icon}{m.get('name', '-')}",
                    values=(
                        m.get("architecture", "-"),
                        v_cnt,
                    ),
                    tags=("model_leaf",),
                )
        if filtered_models:
            target_id = (
                self._selected_model_id
                if self._selected_model_id and any(x["id"] == self._selected_model_id for x in filtered_models)
                else filtered_models[0]["id"]
            )
            if self.tree_models.exists(target_id):
                self.tree_models.selection_set(target_id)
                self.tree_models.see(target_id)
                self._on_model_secildi()
        elif not self._models:
            self._model_detay_panelini_temizle()
    def _on_model_secildi(self, _e=None):
        sel = self.tree_models.selection()
        if not sel:
            return
        mid = sel[0]
        if str(mid).startswith("cat::"):
            children = self.tree_models.get_children(mid)
            if children:
                self.tree_models.selection_set(children[0])
                self.tree_models.see(children[0])
                self._on_model_secildi()
            return
        self._selected_model_id = mid
        model = next((x for x in self._models if x["id"] == mid), None)
        if model:
            arch = model.get("architecture", "yolo")
            stage = model.get("stage", "EXPERIMENTAL")
            vis = model.get("visibility", "PUBLIC")
            vis_str = "🌐 Herkese Açık" if str(vis).lower() == "public" else "🔒 Gizli (Özel)"
            self.lbl_s4_model_title.config(text=f"🧠 {model.get('name', '-')}")
            self.lbl_s4_model_sub.config(
                text=f"Mimari: {arch}  ·  Aşama: {stage}  ·  Erişim: {vis_str}  ·  Sahibi: {model.get('owner_display_name', '-')}"
            )
            if hasattr(self, "btn_s4_vis_toggle"):
                if str(vis).lower() == "public":
                    self.btn_s4_vis_toggle.config(
                        text="🌐 Herkese Açık", bg="#059669", activebackground="#047857", fg="white"
                    )
                else:
                    self.btn_s4_vis_toggle.config(
                        text="🔒 Gizli (Özel)", bg="#1e293b", activebackground="#334155", fg="#cbd5e1"
                    )
            self.combo_s4_versiyon.config(values=["Yükleniyor..."])
            self.combo_s4_versiyon.set("⏳ Veriler Evren API'den çekiliyor...")
            self.lbl_s4_ver_badge.config(text="⏳")
            if hasattr(self, "s4_ver_pills_frame"):
                for w in self.s4_ver_pills_frame.winfo_children():
                    w.destroy()
                self._s4_ver_pill_btns = []
            self.lbl_kpi_map50.config(text="...")
            self.lbl_kpi_map5095.config(text="...")
            self.lbl_kpi_f1.config(text="...")
            self.lbl_kpi_size.config(text="...")
            self.lbl_m_info_dataset.config(text="📦 Dataset: Loading...")
            self.lbl_m_info_epochs.config(text="🔄 Best Epoch: -")
            self.lbl_m_info_duration.config(text="⏱️ Training Duration: -")
            self.lbl_m_info_arch.config(text=f"⚡ Architecture: {arch}")
            self.btn_s4_indir.config(text="⏳ Yükleniyor...")
            self.txt_model_card.config(state="normal")
            self.txt_model_card.delete("1.0", "end")
            desc = model.get("model_card") or model.get("description") or "Model card and description not found."
            desc = self._normalize_model_card_text(desc)
            self.txt_model_card.insert("end", desc)
            self.txt_model_card.config(state="disabled")
        def _w():
            try:
                vers = self.client.list_model_versions(mid)
                def _u():
                    if not self.dialog.winfo_exists() or self._selected_model_id != mid:
                        return
                    self._model_versions = vers
                    self._model_versiyonlarini_yukle_ve_sec()
                self.dialog.after(0, _u)
            except Exception as exc:
                self._log_ekle(f"Model versiyonları alınamadı: {exc}")
                def _err():
                    if self._selected_model_id == mid:
                        self.combo_s4_versiyon.set("⚠️ Versiyonlar alınamadı")
                        self.lbl_kpi_map50.config(text="-")
                        self.lbl_kpi_map5095.config(text="-")
                        self.lbl_kpi_f1.config(text="-")
                        self.lbl_kpi_size.config(text="-")
                        self.btn_s4_indir.config(text="İndirilemez (Bağlantı Hatası)")
                self.dialog.after(0, _err)
        threading.Thread(target=_w, daemon=True).start()
    def _secili_modeli_webde_ac(self):
        model = next((m for m in self._models if m["id"] == self._selected_model_id), None)
        if model and model.get("slug"):
            webbrowser.open(f"{DEFAULT_WEB_URL}/models/{model['slug']}")
        else:
            webbrowser.open(f"{DEFAULT_WEB_URL}/models")
    def _secili_model_gorunurluk_degistir(self):
        mid = getattr(self, "_selected_model_id", None)
        if not mid or str(mid).startswith("cat::"):
            messagebox.showinfo("Model Seçilmedi", "Lütfen önce bir model seçin.", parent=self.dialog)
            return
        model = next((x for x in self._models if x.get("id") == mid), None)
        if not model:
            return
        cur_vis = str(model.get("visibility", "private")).lower()
        new_vis = "private" if cur_vis == "public" else "public"
        new_label = "🌐 Herkese Açık (Public)" if new_vis == "public" else "🔒 Gizli (Özel/Private)"
        msg = f"'{model.get('name', mid)}' modelinin görünürlüğünü\n\n➡ {new_label}\n\nolarak değiştirmek istiyor musunuz?"
        if not messagebox.askyesno("Model Görünürlüğü Değiştir", msg, parent=self.dialog):
            return
        def _worker():
            try:
                self.client.update_model(mid, visibility=new_vis)
                model["visibility"] = new_vis
                def _done():
                    self._log_ekle(f"Model görünürlüğü güncellendi: {model.get('name')} -> {new_vis}")
                    arch = model.get("architecture", "yolo")
                    stage = model.get("stage", "EXPERIMENTAL")
                    vis_str = "🌐 Herkese Açık" if new_vis == "public" else "🔒 Gizli (Özel)"
                    self.lbl_s4_model_sub.config(
                        text=f"Mimari: {arch}  ·  Aşama: {stage}  ·  Erişim: {vis_str}  ·  Sahibi: {model.get('owner_display_name', '-')}"
                    )
                    if hasattr(self, "btn_s4_vis_toggle"):
                        if new_vis == "public":
                            self.btn_s4_vis_toggle.config(
                                text="🌐 Herkese Açık", bg="#059669", activebackground="#047857", fg="white"
                            )
                        else:
                            self.btn_s4_vis_toggle.config(
                                text="🔒 Gizli (Özel)", bg="#1e293b", activebackground="#334155", fg="#cbd5e1"
                            )
                    try:
                        vis_icon = "🌐 " if new_vis == "public" else "🔒 "
                        if self.tree_models.exists(mid):
                            self.tree_models.item(mid, text=f"{vis_icon}{model.get('name', '-')}")
                    except Exception:
                        pass
                    messagebox.showinfo("Başarılı", f"Model erişim seviyesi '{new_label}' olarak güncellendi.", parent=self.dialog)
                self.dialog.after(0, _done)
            except Exception as e:
                def _err(err_msg=str(e)):
                    self._log_ekle(f"Model görünürlük güncelleme hatası: {err_msg}")
                    messagebox.showerror("Hata", f"Model görünürlüğü güncellenemedi:\n{err_msg}", parent=self.dialog)
                self.dialog.after(0, _err)
        threading.Thread(target=_worker, daemon=True).start()
    def _model_detay_panelini_temizle(self):
        self._selected_model_id = None
        self._model_versions = []
        self._secili_versiyon_id = None
        if hasattr(self, "lbl_s4_model_title"):
            self.lbl_s4_model_title.config(text="Model Seçilmedi")
        if hasattr(self, "lbl_s4_model_sub"):
            self.lbl_s4_model_sub.config(text="Sol listeden bir model seçerek detayları ve indirme seçeneklerini görüntüleyin.")
        if hasattr(self, "btn_s4_vis_toggle"):
            self.btn_s4_vis_toggle.config(text="🔒 Gizli", bg="#1e293b", fg="#94a3b8")
        if hasattr(self, "combo_s4_versiyon"):
            self.combo_s4_versiyon.config(values=[])
            self.combo_s4_versiyon.set("")
        if hasattr(self, "lbl_s4_ver_badge"):
            self.lbl_s4_ver_badge.config(text="-")
        if hasattr(self, "s4_ver_pills_frame"):
            for w in self.s4_ver_pills_frame.winfo_children():
                w.destroy()
            self._s4_ver_pill_btns = []
        if hasattr(self, "lbl_kpi_map50"):
            self.lbl_kpi_map50.config(text="%0.00")
        if hasattr(self, "lbl_kpi_map5095"):
            self.lbl_kpi_map5095.config(text="%0.00")
        if hasattr(self, "lbl_kpi_f1"):
            self.lbl_kpi_f1.config(text="%0.00")
        if hasattr(self, "lbl_kpi_size"):
            self.lbl_kpi_size.config(text="- MB")
        if hasattr(self, "lbl_m_info_dataset"):
            self.lbl_m_info_dataset.config(text="📦 Dataset: -")
        if hasattr(self, "lbl_m_info_epochs"):
            self.lbl_m_info_epochs.config(text="🔄 Best Epoch: -")
        if hasattr(self, "lbl_m_info_duration"):
            self.lbl_m_info_duration.config(text="⏱️ Training Duration: -")
        if hasattr(self, "lbl_m_info_arch"):
            self.lbl_m_info_arch.config(text="⚡ Architecture: -")
        if hasattr(self, "btn_s4_indir"):
            self.btn_s4_indir.config(text="📥 Modeli İndir (.pt)")
        if hasattr(self, "txt_model_card"):
            self.txt_model_card.config(state="normal")
            self.txt_model_card.delete("1.0", "end")
            self.txt_model_card.config(state="disabled")
    def _secili_modeli_sil(self, _e=None):
        if not self._selected_model_id:
            messagebox.showwarning("Model Seçilmedi", "Lütfen silmek istediğiniz bir modeli seçin.", parent=self.dialog)
            return
        mid = self._selected_model_id
        model = next((m for m in self._models if m["id"] == mid), None)
        model_adi = model.get("name", "Model") if model else "Seçili Model"
        if not messagebox.askyesno(
            "Modeli Kalıcı Olarak Sil",
            f"'{model_adi}' modelini ve bu modele ait tüm sürümleri/ağırlıkları EVREN sunucusundan kalıcı olarak silmek istediğinizden emin misiniz?\n\nBu işlem geri alınamaz!",
            parent=self.dialog,
            icon="warning",
        ):
            return
        def _w():
            try:
                self.client.delete_model(mid)
                self._log_ekle(f"Model başarıyla silindi: {model_adi} ({mid})")
                def _done():
                    messagebox.showinfo("Model Silindi", f"'{model_adi}' modeli başarıyla silindi.", parent=self.dialog)
                    self._model_detay_panelini_temizle()
                    self._modelleri_yukle()
                self.dialog.after(0, _done)
            except Exception as e:
                err_msg = str(e)
                self._log_ekle(f"Model silme hatası: {err_msg}")
                self.dialog.after(0, lambda: messagebox.showerror("Hata", f"Model silinemedi:\n{err_msg}", parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
