"""EVREN Eğitim İşleri (Jobs) & Canlı Takip Mixin'i."""
from __future__ import annotations
from uygulamalar.evren.sabitler import (
    threading,
    tk,
    messagebox,
    ttk,
    Any,
    Dict,
    List,
    Optional,
    Tuple,
    pencereyi_ortala,
    tuval_tekerlek_bagla,
    gunluk_yaz,
    BG_PANEL,
    BG_KART,
    BG_ENTRY,
    BORDER,
    FG_METIN,
    FG_CYAN,
    EVREN_PARAM_GROUPS,
    EVREN_PARAM_SPECS,
    TR_JOB_STATUS,
    STATUS_TR,
)
class EvrenIslerMixin:
    def _kur_s3_isler(self, parent: tk.Frame):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)
        _evren_sb_stil = "Vertical.TScrollbar"
        try:
            _st = ttk.Style()
            if "clam" in _st.theme_names():
                try:
                    _st.theme_use("clam")
                except Exception:
                    pass
            _evren_sb_stil = "EvrenDark.Vertical.TScrollbar"
            _st.configure(
                _evren_sb_stil,
                gripcount=0,
                background="#1c3554",
                darkcolor="#081728",
                lightcolor="#081728",
                troughcolor="#040d18",
                bordercolor="#0f243b",
                arrowcolor="#38bdf8",
                arrowsize=11,
                width=12,
            )
            _st.map(
                _evren_sb_stil,
                background=[("pressed", "#0284c7"), ("active", "#38bdf8")],
                arrowcolor=[("pressed", "#ffffff"), ("active", "#ffffff")],
            )
        except Exception:
            _evren_sb_stil = "Vertical.TScrollbar"
        self._evren_sb_stil = _evren_sb_stil
        flt_k = tk.Frame(parent, bg="#071728", padx=12, pady=7, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        flt_k.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.s3_proj_pills_frame = tk.Frame(flt_k, bg="#071728")
        self.s3_proj_pills_frame.pack(side="left")
        self._s3_proj_pill_btns: Dict[str, tk.Button] = {}
        self._secili_proje_adi: str = "__TUMU__"
        self._s3_proje_listesi: List[Tuple[str, str]] = [("__TUMU__", "Tümü (0)")]
        def _s3_proje_menusu_ac():
            menu = tk.Menu(
                self.dialog, tearoff=0, bg="#0b1728", fg="#e2e8f0",
                activebackground="#0284c7", activeforeground="#ffffff",
                font=("Segoe UI", 9, "bold"), bd=1, relief="solid",
            )
            for key, text in self._s3_proje_listesi:
                is_sel = (key == self._secili_proje_adi)
                prefix = "✓  " if is_sel else "    "
                menu.add_command(
                    label=f"{prefix}{text}",
                    command=lambda k=key: self._s3_proje_hapi_sec(k),
                )
            try:
                bx = self.btn_s3_proje_menu.winfo_rootx()
                by = self.btn_s3_proje_menu.winfo_rooty() + self.btn_s3_proje_menu.winfo_height() + 2
                menu.tk_popup(bx, by)
            finally:
                menu.grab_release()
        self.btn_s3_proje_menu = tk.Button(
            self.s3_proj_pills_frame,
            text="☰  Proje: Tümü (0)  ▾",
            bg="#0e2942", activebackground="#1b3f63",
            fg="#f8fafc", activeforeground="#ffffff",
            font=("Segoe UI", 9, "bold"), relief="flat", bd=1,
            highlightthickness=1, highlightbackground="#1e4063",
            cursor="hand2", padx=12, pady=4,
            command=_s3_proje_menusu_ac,
        )
        self.btn_s3_proje_menu.pack(side="left")
        sag_bar = tk.Frame(flt_k, bg="#071728")
        sag_bar.pack(side="right")
        cb_st = ttk.Combobox(
            sag_bar, textvariable=self.job_filter_status_var,
            values=tuple(TR_JOB_STATUS.keys()),
            state="readonly", width=11, font=("Segoe UI", 8), style="Evren.TCombobox",
        )
        cb_st.pack(side="left", padx=(0, 6))
        cb_st.bind("<<ComboboxSelected>>", lambda _e: self._egitim_islerini_yukle())
        tk.Button(
            sag_bar, text="🔄", bg="#0e2942", activebackground="#1e4063",
            fg="#38bdf8", font=("Segoe UI", 8, "bold"), relief="flat", bd=1,
            highlightthickness=1, highlightbackground="#1e3a5f", cursor="hand2", padx=8, pady=3,
            command=self._egitim_islerini_yukle,
        ).pack(side="left", padx=(0, 6))
        def _s3_ayarlar_menusu_ac():
            menu = tk.Menu(
                self.dialog, tearoff=0, bg="#0b1728", fg="#e2e8f0",
                activebackground="#0284c7", activeforeground="#ffffff",
                font=("Segoe UI", 9), bd=1, relief="solid",
            )
            menu.add_command(
                label="📁  İndirme Klasörünü Seç",
                command=self._indirme_dizini_sec,
            )
            menu.add_separator()
            bildirim_metin = (
                "🔔  Windows Bildirimleri: Açık (Kapat)"
                if self.bildirim_aktif_var.get()
                else "🔕  Windows Bildirimleri: Kapalı (Aç)"
            )
            menu.add_command(
                label=bildirim_metin,
                command=self._bildirim_durumu_degistir,
            )
            try:
                bx = self.btn_s3_ayarlar.winfo_rootx()
                by = self.btn_s3_ayarlar.winfo_rooty() + self.btn_s3_ayarlar.winfo_height() + 2
                menu.tk_popup(bx, by)
            finally:
                menu.grab_release()
        self.btn_s3_ayarlar = tk.Button(
            sag_bar, text="⚙️ Ayarlar ▾", bg="#082035", activebackground="#133657",
            fg="#cbd5e1", activeforeground="#ffffff", font=("Segoe UI", 8, "bold"), relief="flat", bd=1,
            highlightthickness=1, highlightbackground="#1b496d", cursor="hand2", padx=10, pady=3,
            command=_s3_ayarlar_menusu_ac,
        )
        self.btn_s3_ayarlar.pack(side="left")
        self.btn_bildirim_toggle = tk.Button(flt_k)
        self.kpi_labels: Dict[str, tk.Label] = {}
        self.kpi_labels["gpus"] = tk.Label(flt_k)
        self.kpi_labels["active"] = tk.Label(flt_k)
        self.kpi_labels["total_jobs"] = tk.Label(flt_k)
        self.kpi_labels["queued"] = tk.Label(flt_k)
        self.kpi_labels["completed"] = tk.Label(flt_k)
        self.kpi_labels["failed"] = tk.Label(flt_k)
        self.kpi_labels["cancelled"] = tk.Label(flt_k)
        self.cb_job_project = ttk.Combobox(flt_k)
        self.lbl_proj_sayisi = tk.Label(flt_k)
        self.s3_split = tk.Frame(parent, bg=BG_PANEL)
        self.s3_split.grid(row=1, column=0, sticky="nsew")
        self.s3_split.columnconfigure(0, weight=1, minsize=380)
        self.s3_split.columnconfigure(1, weight=1, minsize=0)
        self.s3_split.rowconfigure(0, weight=1)
        j_box = tk.Frame(self.s3_split, bg="#071728", bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER, padx=10, pady=10)
        j_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        j_box.columnconfigure(0, weight=1)
        j_box.rowconfigure(1, weight=1)
        j_hdr = tk.Frame(j_box, bg="#071728")
        j_hdr.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.lbl_modeller_baslik = tk.Label(j_hdr, text="Eğitim Modelleri", bg="#071728", fg="white", font=("Segoe UI", 10, "bold"))
        self.lbl_modeller_baslik.pack(side="left")
        self.lbl_modeller_sayisi = tk.Label(j_hdr, text="", bg="#071728", fg="#94a3b8", font=("Segoe UI", 8, "bold"))
        self.lbl_modeller_sayisi.pack(side="right")
        list_wrap = tk.Frame(j_box, bg="#051120", bd=0, relief="flat", highlightthickness=1, highlightbackground="#142942")
        list_wrap.grid(row=1, column=0, columnspan=2, sticky="nsew")
        list_wrap.columnconfigure(0, weight=1)
        list_wrap.rowconfigure(0, weight=1)
        self.jobs_list_canvas = tk.Canvas(list_wrap, bg="#051120", highlightthickness=0, bd=0)
        self.jobs_list_canvas.grid(row=0, column=0, sticky="nsew")
        j_sc = ttk.Scrollbar(list_wrap, orient="vertical", command=self.jobs_list_canvas.yview, style=self._evren_sb_stil)
        j_sc.grid(row=0, column=1, sticky="ns")
        self.jobs_list_canvas.configure(yscrollcommand=j_sc.set)
        self.jobs_list_inner = tk.Frame(self.jobs_list_canvas, bg="#051120", padx=6, pady=6)
        self._jobs_list_win_id = self.jobs_list_canvas.create_window((0, 0), window=self.jobs_list_inner, anchor="nw")
        self.jobs_list_canvas.bind(
            "<Configure>",
            lambda e: self.jobs_list_canvas.itemconfigure(self._jobs_list_win_id, width=e.width),
        )
        self.jobs_list_inner.bind(
            "<Configure>",
            lambda _e: self.jobs_list_canvas.configure(scrollregion=self.jobs_list_canvas.bbox("all")),
        )
        tuval_tekerlek_bagla(self.jobs_list_canvas, adim_piksel=48)
        self._job_row_cards: Dict[str, dict] = {}
        self.tree_jobs = None
        self.job_detail_panel = tk.Frame(
            self.s3_split, bg="#071728", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#0284c7", padx=14, pady=10,
        )
        self.job_detail_panel.grid(row=0, column=1, sticky="nsew")
        self.job_detail_panel.columnconfigure(0, weight=1)
        self.job_detail_panel.rowconfigure(4, weight=1)
        jd_hdr = tk.Frame(self.job_detail_panel, bg="#071728")
        jd_hdr.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        jd_hdr.columnconfigure(0, weight=1)
        jd_baslik_satir = tk.Frame(jd_hdr, bg="#071728")
        jd_baslik_satir.grid(row=0, column=0, sticky="ew")
        self.lbl_jd_baslik = tk.Label(
            jd_baslik_satir, text="Model Detayı", bg="#071728", fg="#7dd3fc",
            font=("Segoe UI", 11, "bold"), anchor="w",
        )
        self.lbl_jd_baslik.pack(side="left", fill="x", expand=True)
        self.lbl_jd_durum_badge = tk.Label(
            jd_baslik_satir, text="", bg="#06281e", fg="#34d399",
            font=("Segoe UI", 8, "bold"), padx=10, pady=2,
            highlightthickness=1, highlightbackground="#0e4f3a",
        )
        self.lbl_jd_durum_badge.pack(side="right", padx=(8, 0))
        self.lbl_jd_alt = None
        jd_kpi = tk.Frame(self.job_detail_panel, bg="#071728")
        jd_kpi.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        for ci in range(3):
            jd_kpi.columnconfigure(ci, weight=1, uniform="jd_kpi")
        self.jd_metric_labels: Dict[str, tk.Label] = {}
        self.jd_metric_cards: Dict[str, tuple] = {}
        self._metric_default_colors: Dict[str, str] = {}
        metric_configs = [
            (0, 0, "mAP50", "🎯 mAP@50", "#e2e8f0", "#081726", "#172e47"),
            (0, 1, "mAP50_95", "📈 mAP@50-95", "#7dd3fc", "#081726", "#172e47"),
            (0, 2, "f1", "⭐ F1-Score", "#e2e8f0", "#081726", "#172e47"),
            (1, 0, "precision", "🎯 Precision", "#e2e8f0", "#081726", "#172e47"),
            (1, 1, "recall", "🔍 Recall", "#e2e8f0", "#081726", "#172e47"),
            (1, 2, "best_ep", "🏆 En İyi Tur", "#cbd5e1", "#081726", "#172e47"),
        ]
        for ri, ci, mk, mlbl, mfg, mbg, mbd in metric_configs:
            self._metric_default_colors[mk] = mfg
            mkart = tk.Frame(jd_kpi, bg=mbg, padx=10, pady=6, bd=1, relief="flat", highlightthickness=1, highlightbackground=mbd)
            mkart.grid(row=ri, column=ci, sticky="nsew", padx=3, pady=2)
            lv = tk.Label(mkart, text="-", bg=mbg, fg=mfg, font=("Segoe UI", 12, "bold"))
            lv.pack(anchor="w")
            lt = tk.Label(mkart, text=mlbl, bg=mbg, fg="#94a3b8", font=("Segoe UI", 7, "bold"))
            lt.pack(anchor="w", pady=(1, 0))
            self.jd_metric_labels[mk] = lv
            self.jd_metric_cards[mk] = (mkart, lv, lt)
        self.lbl_jd_meta = None
        tab_nav = tk.Frame(self.job_detail_panel, bg="#071728")
        tab_nav.grid(row=3, column=0, sticky="ew", pady=(0, 4))
        self._jd_active_tab = "ozet"
        self.btn_jd_tab_ozet = tk.Button(
            tab_nav, text="📋 Model Karnesi", font=("Segoe UI", 8, "bold"),
            bg="#0e2942", fg=FG_CYAN, relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=lambda: self._jd_tab_degistir("ozet"),
        )
        self.btn_jd_tab_ozet.pack(side="left", padx=(0, 4))
        self.btn_jd_tab_hp = tk.Button(
            tab_nav, text="⚙️ Hiperparametreler", font=("Segoe UI", 8, "bold"),
            bg="#05101d", fg="#64748b", relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=lambda: self._jd_tab_degistir("hp"),
        )
        self.btn_jd_tab_hp.pack(side="left")
        self.btn_jd_hp_csv = tk.Button(
            tab_nav, text="📊 Parametreleri İndir (Excel / .xlsx)", font=("Segoe UI", 8, "bold"),
            bg="#064e3b", activebackground="#047857", fg="#34d399", relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self._secili_model_hp_csv_indir,
        )
        self.btn_jd_hp_csv.pack(side="right")
        self.btn_jd_not_ekle = tk.Button(
            tab_nav, text="📝 Not Ekle / Düzenle", font=("Segoe UI", 8, "bold"),
            bg="#0e2942", activebackground="#1e4063", fg="#38bdf8", relief="flat", bd=0, cursor="hand2", padx=8, pady=4,
            command=self._secili_is_not_duzenle,
        )
        self.btn_jd_not_ekle.pack(side="right", padx=(0, 6))
        jd_txt_wrap = tk.Frame(self.job_detail_panel, bg="#030b14", bd=1, relief="flat", highlightthickness=1, highlightbackground="#1e3a5f")
        jd_txt_wrap.grid(row=4, column=0, sticky="nsew", pady=(0, 8))
        jd_txt_wrap.columnconfigure(0, weight=1)
        jd_txt_wrap.rowconfigure(0, weight=1)
        self.txt_jd_sonuc = tk.Text(
            jd_txt_wrap, bg="#030b14", fg="#e2e8f0", font=("Segoe UI", 9),
            wrap="word", relief="flat", bd=0, padx=12, pady=8, state="disabled", height=6,
        )
        try:
            tuval_tekerlek_bagla(self.txt_jd_sonuc, adim_piksel=40)
        except Exception:
            pass
        self.txt_jd_sonuc.grid(row=0, column=0, sticky="nsew")
        jd_txt_sc = ttk.Scrollbar(jd_txt_wrap, orient="vertical", command=self.txt_jd_sonuc.yview, style=self._evren_sb_stil)
        jd_txt_sc.grid(row=0, column=1, sticky="ns")
        self.txt_jd_sonuc.configure(yscrollcommand=jd_txt_sc.set)
        jd_act = tk.Frame(self.job_detail_panel, bg="#071728")
        jd_act.grid(row=5, column=0, sticky="ew")
        jd_act.columnconfigure(0, weight=1)
        self.btn_jd_indir = tk.Button(
            jd_act, text="📥 Modeli İndir (.pt)", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=12, pady=7, command=self._secili_modeli_indir,
        )
        self.btn_jd_indir.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.btn_jd_tekrar_egit = tk.Button(
            jd_act, text="🔁 Tekrar Eğit", bg="#d97706", activebackground="#f59e0b",
            fg="#05101d", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=10, pady=7, command=self._secili_isi_tekrar_egit,
        )
        self.btn_jd_tekrar_egit.grid(row=0, column=1, padx=(0, 6))
        tk.Button(
            jd_act, text="🌐 Web", bg="#0e2942", activebackground="#1e4063",
            fg="#38bdf8", font=("Segoe UI", 8, "bold"), relief="flat", bd=1,
            highlightthickness=1, highlightbackground="#1e3a5f", cursor="hand2",
            padx=10, pady=7, command=self._secili_isi_webde_ac,
        ).grid(row=0, column=2, padx=(0, 6))
        self.btn_jd_durdur = tk.Button(
            jd_act, text="⏹️ Durdur", bg="#b45309", activebackground="#d97706",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=10, pady=7, command=self._secili_isi_durdur,
        )
        self.btn_jd_durdur.grid(row=0, column=3, padx=(0, 6))
        self.btn_jd_durdur.grid_remove()
        tk.Button(
            jd_act, text="🗑️ Sil", bg="#7f1d1d", activebackground="#991b1b",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=10, pady=7, command=self._secili_isi_sil,
        ).grid(row=0, column=4)
        self.job_detail_panel.grid_remove()
    def _log_ekle(self, mesaj: str):
        try:
            self.dialog.after(0, lambda m=mesaj: gunluk_yaz(self.parent, f"[EVREN] {m}"))
        except Exception:
            pass
    def _kpi_ve_isleri_ciz(self):
        q = self._queue_info
        total_cnt = q.get("total_jobs", len(self._jobs))
        self.kpi_labels["total_jobs"].config(text=f"Toplam: {total_cnt}")
        self.kpi_labels["active"].config(text=str(q.get("active", 0)))
        self.kpi_labels["queued"].config(text=str(q.get("queued", 0)))
        self.kpi_labels["gpus"].config(text=f"{q.get('available_gpus', '-')} / {q.get('total_gpus', '-')}")
        self.kpi_labels["completed"].config(text=str(q.get("completed", 0)))
        self.kpi_labels["failed"].config(text=str(q.get("failed", 0)))
        self.kpi_labels["cancelled"].config(text=f"İptal: {q.get('cancelled', 0)}")
        if hasattr(self, "jobs_list_inner") and self.jobs_list_inner.winfo_exists():
            for w in self.jobs_list_inner.winfo_children():
                w.destroy()
            self._job_row_cards = {}
        proje_ad_map = {p["id"]: p.get("name", "-") for p in self._projects if p.get("id")}
        gruplar: Dict[str, List[Dict[str, Any]]] = {}
        for j in self._jobs:
            pad = j.get("project_name") or proje_ad_map.get(j.get("project_id", ""), "Diğer")
            gruplar.setdefault(pad, []).append(j)
        if hasattr(self, "btn_s3_proje_menu") and self.btn_s3_proje_menu.winfo_exists():
            tum_projeler = list(gruplar.keys())
            for p in self._projects:
                p_ad = p.get("name", "")
                if p_ad and p_ad not in tum_projeler:
                    tum_projeler.append(p_ad)
            current_sel_proj = getattr(self, "_secili_proje_adi", "__TUMU__")
            if current_sel_proj != "__TUMU__" and current_sel_proj not in tum_projeler:
                current_sel_proj = "__TUMU__"
                self._secili_proje_adi = "__TUMU__"
            pill_listesi = [("__TUMU__", f"Tümü ({len(self._jobs)})")]
            for pad in tum_projeler:
                cnt = len(gruplar.get(pad, []))
                pill_listesi.append((pad, f"📁 {pad} ({cnt})"))
            self._s3_proje_listesi = pill_listesi
            secili_metin = next((t for k, t in pill_listesi if k == current_sel_proj), f"Tümü ({len(self._jobs)})")
            kisa_secili = secili_metin if len(secili_metin) <= 28 else (secili_metin[:26] + "…")
            self.btn_s3_proje_menu.config(text=f"☰  Proje: {kisa_secili}  ▾")
            self._secili_projeye_gore_modelleri_goster(current_sel_proj)
    def _job_satir_secim_vurgula(self, secili_jid: Optional[str]):
        """Sol listedeki seçili model kartını görsel olarak vurgular."""
        for jid, refs in getattr(self, "_job_row_cards", {}).items():
            aktif = (jid == secili_jid)
            bg_c = "#0c4a6e" if aktif else refs["base_bg"]
            bd_c = "#38bdf8" if aktif else refs["base_bd"]
            try:
                refs["frame"].config(bg=bg_c, highlightbackground=bd_c)
                refs["lbl_icon"].config(bg=bg_c)
                refs["lbl_name"].config(bg=bg_c)
                refs["lbl_arch"].config(bg=bg_c)
            except Exception:
                pass
    def _on_job_kart_tiklandi(self, jid: str):
        job = next((j for j in self._jobs if j["id"] == jid), None)
        if not job:
            return
        self._selected_job_id = jid
        self._job_satir_secim_vurgula(jid)
        self._is_detay_paneli_ac(job)
    def _on_job_kart_cift_tiklandi(self, jid: str):
        job = next((j for j in self._jobs if j["id"] == jid), None)
        if not job:
            return
        self._selected_job_id = jid
        self._job_satir_secim_vurgula(jid)
        if job.get("status") == "COMPLETED":
            self._secili_modeli_indir()
        else:
            self._is_detay_paneli_ac(job)
    def _secili_is_bul(self) -> Optional[Dict[str, Any]]:
        jid = getattr(self, "_selected_job_id", None)
        if not jid:
            messagebox.showwarning("İş Seçilmedi", "Lütfen listeden bir model seçin.", parent=self.dialog)
            return None
        return next((j for j in self._jobs if j["id"] == jid), None)
    def _is_detay_paneli_kapat(self):
        if hasattr(self, "job_detail_panel"):
            self.job_detail_panel.grid_remove()
            self.s3_split.columnconfigure(1, weight=0, minsize=0)
    def _is_detay_paneli_ac(self, job: Dict[str, Any], sessiz: bool = False):
        jid = job["id"]
        self._selected_job_id = jid
        self.s3_split.columnconfigure(1, weight=1, minsize=460)
        self.job_detail_panel.grid()
        if not sessiz:
            self._is_detay_icerigi_doldur(job, epoch_metrics=None, yukleniyor=True)
        if not self.bagli_mi:
            return
        def _w():
            try:
                detay = self.client.get_training_job(jid)
                metrics = self.client.get_training_metrics(jid)
                def _u():
                    if not self.dialog.winfo_exists() or self._selected_job_id != jid:
                        return
                    merged = dict(job)
                    if isinstance(detay, dict):
                        merged.update(detay)
                    self._is_detay_icerigi_doldur(merged, epoch_metrics=metrics, yukleniyor=False)
                self.dialog.after(0, _u)
            except Exception as exc:
                self._log_ekle(f"Detay alınamadı: {exc}")
                self.dialog.after(0, lambda: (
                    self._is_detay_icerigi_doldur(job, epoch_metrics=[], yukleniyor=False)
                    if self.dialog.winfo_exists() and self._selected_job_id == jid else None
                ))
        threading.Thread(target=_w, daemon=True).start()
    def _is_detay_icerigi_doldur(
        self,
        job: Dict[str, Any],
        epoch_metrics: Optional[List[Dict[str, Any]]] = None,
        yukleniyor: bool = False,
    ):
        self._jd_son_job = job
        self._jd_son_epoch_metrics = epoch_metrics
        hp = job.get("hyperparams") or {}
        st_raw = job.get("status", "")
        aktif_egitiliyor = st_raw in ("TRAINING", "QUEUED", "EXPORTING")
        fm = self._normalize_metric_dict(job.get("final_metrics") or {})
        for k_sub in ("latest_metrics", "current_metrics", "metrics"):
            sub_m = job.get(k_sub)
            if isinstance(sub_m, dict):
                norm_sub = self._normalize_metric_dict(sub_m)
                for mk in ("mAP50", "mAP50_95", "precision", "recall", "f1"):
                    if (mk not in fm or fm[mk] is None) and norm_sub.get(mk) is not None:
                        fm[mk] = norm_sub[mk]
        son_epoch_no = None
        if epoch_metrics and isinstance(epoch_metrics, list) and len(epoch_metrics) > 0:
            for em in reversed(epoch_metrics):
                if isinstance(em, dict):
                    if son_epoch_no is None and em.get("epoch") is not None:
                        son_epoch_no = em.get("epoch")
                    norm_em = self._normalize_metric_dict(em)
                    for mk in ("mAP50", "mAP50_95", "precision", "recall", "f1"):
                        if (mk not in fm or fm[mk] is None) and norm_em.get(mk) is not None:
                            fm[mk] = norm_em[mk]
        if son_epoch_no is None and epoch_metrics and isinstance(epoch_metrics, list) and len(epoch_metrics) > 0:
            son_epoch_no = len(epoch_metrics)
        run_name = hp.get("run_name") or job.get("experiment_name") or job.get("architecture", "-")
        proj = job.get("project_name") or "-"
        arch = job.get("architecture") or "-"
        ds_ver = f"{job.get('dataset_name') or '-'} / {job.get('version_tag') or '-'}"
        durum_map = {
            "COMPLETED": "✅ Tamamlandı",
            "TRAINING": "🔥 Eğitiliyor",
            "QUEUED": "⏳ Kuyrukta",
            "EXPORTING": "📦 Hazırlanıyor",
            "FAILED": "❌ Hata",
            "CANCELLED": "🚫 İptal",
        }
        st_tr = durum_map.get(st_raw, STATUS_TR.get(st_raw, st_raw))
        for emoji in ("✅", "⏳", "🔥", "📦", "❌", "🚫"):
            if st_tr.startswith(f"{emoji} {emoji}"):
                st_tr = st_tr.replace(f"{emoji} {emoji}", emoji)
        self.lbl_jd_baslik.config(text=f"🧠  {run_name}")
        if self.lbl_jd_alt is not None:
            self.lbl_jd_alt.config(text=f"Proje: {proj}  ·  Mimari: {arch}\nVeri Seti: {ds_ver}")
        if hasattr(self, "lbl_jd_durum_badge"):
            if st_raw == "COMPLETED":
                b_bg, b_fg, b_bd = "#06281e", "#34d399", "#0e4f3a"
            elif st_raw in ("TRAINING", "QUEUED", "EXPORTING"):
                b_bg, b_fg, b_bd = "#2a1e08", "#fbbf24", "#5c3f0e"
            elif st_raw in ("FAILED", "CANCELLED"):
                b_bg, b_fg, b_bd = "#2a0e14", "#f87171", "#5c1b28"
            else:
                b_bg, b_fg, b_bd = "#112236", "#cbd5e1", "#1e3a5f"
            self.lbl_jd_durum_badge.config(
                text=st_tr, bg=b_bg, fg=b_fg, highlightbackground=b_bd
            )
        best_ep = fm.get("best_epoch") or son_epoch_no or "-"
        tot_ep = fm.get("total_epochs") or hp.get("epochs") or "-"
        if hasattr(self, "jd_metric_labels"):
            m50_txt = self._pct_str(fm.get("mAP50")) if not yukleniyor else "..."
            m50_95_txt = self._pct_str(fm.get("mAP50_95")) if not yukleniyor else "..."
            f1_num = self._calc_f1(fm.get("precision"), fm.get("recall"), fm.get("f1") or fm.get("f1_score"))
            f1_text = f"%{f1_num:.2f}" if f1_num is not None else ("..." if yukleniyor else "-")
            p_txt = self._pct_str(fm.get("precision")) if not yukleniyor else "..."
            r_txt = self._pct_str(fm.get("recall")) if not yukleniyor else "..."
            ep_txt = f"{best_ep}/{tot_ep}" if (best_ep != "-" or tot_ep != "-") else ("..." if yukleniyor else "-")
            val_map = {
                "mAP50": m50_txt,
                "mAP50_95": m50_95_txt,
                "f1": f1_text,
                "precision": p_txt,
                "recall": r_txt,
                "best_ep": ep_txt,
            }
            def _to_pct_num(v):
                if v is None:
                    return None
                try:
                    fv = float(v)
                    return fv * 100.0 if fv <= 1.0 else fv
                except Exception:
                    return None
            best_mk = None
            if not yukleniyor and not aktif_egitiliyor:
                num_map = {
                    "mAP50": _to_pct_num(fm.get("mAP50")),
                    "mAP50_95": _to_pct_num(fm.get("mAP50_95")),
                    "f1": f1_num,
                    "precision": _to_pct_num(fm.get("precision")),
                    "recall": _to_pct_num(fm.get("recall")),
                }
                valid_nums = {k: v for k, v in num_map.items() if v is not None}
                if valid_nums:
                    best_mk = max(valid_nums, key=lambda k: valid_nums[k])
            for mk, val_str in val_map.items():
                lbl = self.jd_metric_labels.get(mk)
                card_refs = getattr(self, "jd_metric_cards", {}).get(mk)
                if lbl:
                    lbl.config(text=val_str)
                    is_best = (mk == best_mk)
                    if aktif_egitiliyor:
                        lbl.config(fg="#ffffff")
                        if card_refs:
                            mkart, lv, lt = card_refs
                            mkart.config(bg="#081726", highlightbackground="#172e47", highlightthickness=1)
                            lv.config(bg="#081726", fg="#ffffff")
                            lt.config(bg="#081726", fg="#94a3b8")
                    elif is_best:
                        if card_refs:
                            mkart, lv, lt = card_refs
                            mkart.config(bg="#07251d", highlightbackground="#10b981", highlightthickness=2)
                            lv.config(bg="#07251d", fg="#34d399")
                            lt.config(bg="#07251d", fg="#6ee7b7")
                        else:
                            lbl.config(fg="#34d399")
                    else:
                        orig_fg = getattr(self, "_metric_default_colors", {}).get(mk, "#e2e8f0")
                        if card_refs:
                            mkart, lv, lt = card_refs
                            mkart.config(bg="#081726", highlightbackground="#172e47", highlightthickness=1)
                            lv.config(bg="#081726", fg=orig_fg)
                            lt.config(bg="#081726", fg="#94a3b8")
                        else:
                            lbl.config(fg=orig_fg)
        cr = job.get("actual_cr") if job.get("actual_cr") is not None else job.get("estimated_cr")
        cr_str = f"{float(cr):.2f} CR" if cr is not None else "-"
        gpu_h = job.get("actual_gpu_hours")
        gpu_str = f"{float(gpu_h):.2f} sa" if gpu_h is not None else "-"
        if self.lbl_jd_meta is not None:
            self.lbl_jd_meta.config(
                text=f"GPU: {job.get('gpu_count', 1)}x ({gpu_str})  ·  Maliyet: {cr_str}  ·  Batch: {hp.get('batch', '-')}  ·  {hp.get('imgsz', '-')}px"
            )
        tamam = st_raw == "COMPLETED"
        aktif_mi = st_raw in ("TRAINING", "QUEUED", "EXPORTING")
        self.btn_jd_indir.config(
            state="normal" if tamam else "disabled",
            bg="#059669" if tamam else "#1e293b",
            fg="white" if tamam else "#64748b",
            text="📥 Modeli İndir (.pt)" if tamam else f"⏳ İndirilemez ({st_raw})",
        )
        if hasattr(self, "btn_jd_tekrar_egit"):
            self.btn_jd_tekrar_egit.config(
                state="normal",
                bg="#d97706",
                fg="#05101d",
            )
        if hasattr(self, "btn_jd_durdur"):
            if aktif_mi:
                self.btn_jd_durdur.config(state="normal", bg="#b45309", fg="white")
                self.btn_jd_durdur.grid(row=0, column=3, padx=(0, 6))
            else:
                self.btn_jd_durdur.grid_remove()
        self._is_detay_metni_guncelle(job, epoch_metrics, yukleniyor=yukleniyor)
    def _get_job_description(self, job: Dict[str, Any]) -> str:
        """İşe ait kullanıcı notunu veya açıklamasını bulur."""
        if not isinstance(job, dict):
            return ""
        hp = job.get("hyperparams") or {}
        j_id = str(job.get("id") or "").strip()
        r_name = str(hp.get("run_name") or job.get("name") or "").strip()
        user_notes = getattr(self, "_job_user_notes", {})
        if j_id and j_id in user_notes and user_notes[j_id]:
            return user_notes[j_id]
        if r_name and r_name in user_notes and user_notes[r_name]:
            return user_notes[r_name]
        for k in ("description", "notes", "aciklama", "not"):
            val = job.get(k) or hp.get(k)
            if val and str(val).strip() and str(val).strip() not in ("-", "None", "null"):
                return str(val).strip()
        return ""
    def _secili_is_not_duzenle(self):
        job = getattr(self, "_jd_son_job", None) or self._secili_is_bul()
        if not job:
            messagebox.showwarning("Model Seçilmedi", "Lütfen önce not eklemek veya düzenlemek istediğiniz modeli seçin.", parent=self.dialog)
            return
        mevcut_not = self._get_job_description(job)
        j_id = str(job.get("id") or "").strip()
        hp = job.get("hyperparams") or {}
        r_name = str(hp.get("run_name") or job.get("name") or "Model").strip()
        dlg = tk.Toplevel(self.dialog)
        dlg.title(f"Not Düzenle - {r_name}")
        dlg.geometry("460x280")
        dlg.resizable(False, False)
        dlg.configure(bg="#0b1726")
        dlg.transient(self.dialog)
        dlg.grab_set()
        try:
            x = self.dialog.winfo_rootx() + (self.dialog.winfo_width() // 2) - 230
            y = self.dialog.winfo_rooty() + (self.dialog.winfo_height() // 2) - 140
            dlg.geometry(f"+{max(0, x)}+{max(0, y)}")
        except Exception:
            pass
        tk.Label(dlg, text="📝 Model Eğitim Notu / Açıklaması", font=("Segoe UI", 11, "bold"), fg="#f8fafc", bg="#0b1726").pack(anchor="w", padx=16, pady=(14, 4))
        tk.Label(dlg, text="Bu model karnesinde görüntülenecek açıklama veya notu girin:", font=("Segoe UI", 8), fg="#94a3b8", bg="#0b1726").pack(anchor="w", padx=16, pady=(0, 8))
        txt_e = tk.Text(dlg, height=5, bg="#081b2e", fg="#f8fafc", insertbackground="white", relief="solid", bd=1, highlightthickness=1, highlightcolor="#38bdf8", highlightbackground="#1e3a5f", font=("Segoe UI", 9), wrap="word")
        txt_e.pack(fill="x", padx=16, pady=4)
        if mevcut_not:
            txt_e.insert("1.0", mevcut_not)
        bf = tk.Frame(dlg, bg="#0b1726")
        bf.pack(fill="x", padx=16, pady=(10, 14), side="bottom")
        def _kaydet(event=None):
            yeni_not = txt_e.get("1.0", "end").strip()
            if j_id:
                self._job_user_notes[j_id] = yeni_not
            if r_name:
                self._job_user_notes[r_name] = yeni_not
            self._ayarlari_kaydet(sessiz=True)
            dlg.destroy()
            self._is_detay_metni_guncelle(job, getattr(self, "_jd_son_epoch_metrics", None))
        tk.Button(bf, text="İptal", command=dlg.destroy, bg="#1e293b", fg="#94a3b8", relief="flat", padx=12, pady=5, cursor="hand2").pack(side="left")
        tk.Button(bf, text="💾 Notu Kaydet", command=_kaydet, bg="#059669", fg="white", font=("Segoe UI", 9, "bold"), relief="flat", padx=14, pady=5, cursor="hand2").pack(side="right")
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.bind("<Control-Return>", _kaydet)
        txt_e.focus_set()
    def _is_detay_metni_guncelle(
        self,
        job: Dict[str, Any],
        epoch_metrics: Optional[List[Dict[str, Any]]] = None,
        yukleniyor: bool = False,
    ):
        hp = job.get("hyperparams") or {}
        fm = self._normalize_metric_dict(job.get("final_metrics") or {})
        for k_sub in ("latest_metrics", "current_metrics", "metrics"):
            sub_m = job.get(k_sub)
            if isinstance(sub_m, dict):
                norm_sub = self._normalize_metric_dict(sub_m)
                for mk in ("mAP50", "mAP50_95", "precision", "recall", "f1", "fitness"):
                    if (mk not in fm or fm[mk] is None) and norm_sub.get(mk) is not None:
                        fm[mk] = norm_sub[mk]
        if epoch_metrics and isinstance(epoch_metrics, list) and len(epoch_metrics) > 0:
            for em in reversed(epoch_metrics):
                if isinstance(em, dict):
                    norm_em = self._normalize_metric_dict(em)
                    for mk in ("mAP50", "mAP50_95", "precision", "recall", "f1", "fitness"):
                        if (mk not in fm or fm[mk] is None) and norm_em.get(mk) is not None:
                            fm[mk] = norm_em[mk]
                    for lk in (
                        "val/box_loss", "val_box_loss", "train/box_loss", "box_loss",
                        "val/cls_loss", "val_cls_loss", "train/cls_loss", "cls_loss",
                        "val/dfl_loss", "val_dfl_loss", "train/dfl_loss", "dfl_loss"
                    ):
                        if lk in em and (lk not in fm or fm[lk] is None):
                            fm[lk] = em[lk]
        tab = getattr(self, "_jd_active_tab", "ozet")
        if tab == "hp":
            txt = self.txt_jd_sonuc
            txt.config(state="normal")
            txt.delete("1.0", "end")
            txt.tag_configure("hp_grp", foreground="#fbbf24", font=("Segoe UI", 9, "bold"))
            txt.tag_configure("hp_sep", foreground="#1e3a5f", font=("Consolas", 8))
            txt.tag_configure("hp_key", foreground="#94a3b8", font=("Consolas", 9))
            txt.tag_configure("hp_val", foreground="#34d399", font=("Consolas", 9, "bold"))
            txt.tag_configure("hp_def", foreground="#475569", font=("Consolas", 8))
            gosterilen_keys = set()
            for g_idx, (grp_key, grp_title) in enumerate(EVREN_PARAM_GROUPS):
                grp_specs = [s for s in EVREN_PARAM_SPECS if s["group"] == grp_key]
                if not grp_specs:
                    continue
                if g_idx > 0:
                    txt.insert("end", "\n")
                txt.insert("end", f"{grp_title}\n", "hp_grp")
                txt.insert("end", "──────────────────────────────────────────\n", "hp_sep")
                for spec in grp_specs:
                    k = spec["key"]
                    gosterilen_keys.add(k)
                    etiket = f"  • {spec['label']} ({k})"
                    if k == "arch":
                        val = job.get("architecture") or hp.get("arch")
                        var_mi = val is not None
                    elif k in hp and hp[k] is not None:
                        val = hp[k]
                        var_mi = True
                    else:
                        val = spec.get("default", "-")
                        var_mi = False
                    if isinstance(val, list):
                        val_str = ", ".join(str(x) for x in val) if val else "-"
                    elif isinstance(val, bool):
                        val_str = "Açık (True)" if val else "Kapalı (False)"
                    else:
                        val_str = str(val)
                    txt.insert("end", f"{etiket:<34}: ", "hp_key")
                    if var_mi:
                        txt.insert("end", f"{val_str}\n", "hp_val")
                    else:
                        txt.insert("end", f"{val_str} (varsayılan)\n", "hp_def")
            haric = {"run_name", "task", "project_name", "experiment_id", "project_id"}
            ekstra_keys = [k for k in sorted(hp.keys()) if k not in gosterilen_keys and k not in haric]
            if ekstra_keys:
                txt.insert("end", "\n📌 Diğer EVREN Parametreleri\n", "hp_grp")
                txt.insert("end", "──────────────────────────────────────────\n", "hp_sep")
                for k in ekstra_keys:
                    txt.insert("end", f"  • {k:<30}: ", "hp_key")
                    txt.insert("end", f"{hp[k]}\n", "hp_val")
            txt.config(state="disabled")
            return
        else:
            txt = self.txt_jd_sonuc
            txt.config(state="normal")
            txt.delete("1.0", "end")
            txt.tag_configure("k_sec_hdr", foreground="#38bdf8", font=("Segoe UI", 9, "bold"))
            txt.tag_configure("k_sec_sep", foreground="#1e3a5f", font=("Consolas", 8))
            txt.tag_configure("k_note", foreground="#f8fafc", font=("Segoe UI", 9))
            txt.tag_configure("k_note_empty", foreground="#64748b", font=("Segoe UI", 9, "italic"))
            txt.tag_configure("k_key", foreground="#94a3b8", font=("Segoe UI", 9))
            txt.tag_configure("k_val", foreground="#f8fafc", font=("Segoe UI", 9, "bold"))
            txt.tag_configure("k_val_accent", foreground="#34d399", font=("Segoe UI", 9, "bold"))
            txt.tag_configure("k_loss", foreground="#fbbf24", font=("Consolas", 8, "bold"))
            txt.tag_configure("k_err", foreground="#f87171", font=("Segoe UI", 9, "bold"))
            def _hdr(title: str):
                txt.insert("end", f"{title}\n", "k_sec_hdr")
                txt.insert("end", "──────────────────────────────────────────\n", "k_sec_sep")
            def _row(k: str, v: str, val_tag: str = "k_val"):
                txt.insert("end", f"  • {k:<18}: ", "k_key")
                txt.insert("end", f"{v}\n", val_tag)
            _hdr("📝 Model Eğitimi Açıklaması / Notu")
            aciklama = self._get_job_description(job)
            if aciklama:
                txt.insert("end", f"  {aciklama}\n\n", "k_note")
            else:
                txt.insert("end", "  (Bu model için özel bir açıklama eklenmedi)\n\n", "k_note_empty")
            _hdr("📅 Oluşturma & Temel Bilgiler")
            tarih_ham = job.get("created_at") or job.get("started_at") or job.get("updated_at")
            tarih_str = self._format_tarih_str(tarih_ham)
            _row("Oluşturma Tarihi", tarih_str, "k_val_accent")
            run_name = job.get("name") or hp.get("run_name") or "Model"
            _row("Model / Çalışma", str(run_name))
            proj = job.get("project_name") or "-"
            _row("Hedef Proje", str(proj))
            arch = job.get("architecture") or hp.get("arch") or "-"
            _row("Model Mimarisi", f"YOLO {arch}")
            ds_name = job.get("dataset_name") or "-"
            ver_tag = job.get("version_tag") or job.get("dataset_version_tag") or "-"
            ds_ver = f"{ds_name} (v{ver_tag})" if ver_tag and ver_tag != "-" else ds_name
            _row("Veri Seti", str(ds_ver))
            if job.get("item_count") is not None:
                _row("Toplam Görsel", f"{job.get('item_count'):,} Görsel")
            st_raw = job.get("status") or "-"
            durum_map = {
                "COMPLETED": "✅ Tamamlandı",
                "TRAINING": "🔥 Eğitiliyor",
                "QUEUED": "⏳ Kuyrukta",
                "EXPORTING": "📦 Hazırlanıyor",
                "FAILED": "❌ Hata",
                "CANCELLED": "🚫 İptal",
            }
            st_tr = durum_map.get(st_raw, STATUS_TR.get(st_raw, st_raw))
            _row("Eğitim Durumu", str(st_tr))
            txt.insert("end", "\n")
            _hdr("⚡ Eğitim Süresi & Donanım")
            dur_txt = "-"
            if job.get("duration_seconds"):
                dur_m = int(job.get("duration_seconds", 0)) // 60
                dur_s = int(job.get("duration_seconds", 0)) % 60
                if dur_m >= 60:
                    dur_h = dur_m // 60
                    dur_m = dur_m % 60
                    dur_txt = f"{dur_h} saat {dur_m} dk"
                else:
                    dur_txt = f"{dur_m} dk {dur_s} sn"
            elif job.get("actual_gpu_hours"):
                dur_txt = f"{float(job['actual_gpu_hours']):.2f} GPU saati"
            _row("Eğitim Süresi", dur_txt)
            gpu_c = job.get("gpu_count", 1)
            _row("GPU Donanımı", f"{gpu_c}x GPU Kümesi")
            cr = job.get("actual_cr") if job.get("actual_cr") is not None else job.get("estimated_cr")
            if cr is not None:
                _row("Harcanan Kredi", f"{float(cr):.2f} CR")
            txt.insert("end", "\n")
            _hdr("🏆 Başarı & Performans Derecesi")
            m50_v = fm.get("mAP50")
            if m50_v is not None:
                v_val = float(m50_v) * 100 if float(m50_v) <= 1.0 else float(m50_v)
                if v_val >= 90:
                    kalite_notu = f"⭐ Mükemmel Başarı (%{v_val:.1f})"
                elif v_val >= 75:
                    kalite_notu = f"🟢 Çok İyi Başarı (%{v_val:.1f})"
                elif v_val >= 50:
                    kalite_notu = f"🟡 Orta Düzey (%{v_val:.1f})"
                else:
                    kalite_notu = f"🟠 Geliştirilmeli (%{v_val:.1f})"
            else:
                kalite_notu = "⏳ Eğitiliyor / Henüz Değerlendirilmedi"
            _row("Genel Başarı", kalite_notu, "k_val_accent")
            if fm.get("fitness") is not None:
                try:
                    _row("Fitness Skoru", f"{float(fm['fitness']):.4f}")
                except Exception:
                    pass
            losses = []
            for lk, ltitle in [
                ("val/box_loss", "Val Box"), ("val_box_loss", "Val Box"), ("train/box_loss", "Train Box"), ("box_loss", "Box"),
                ("val/cls_loss", "Val Cls"), ("val_cls_loss", "Val Cls"), ("train/cls_loss", "Train Cls"), ("cls_loss", "Cls"),
                ("val/dfl_loss", "Val DFL"), ("val_dfl_loss", "Val DFL"), ("train/dfl_loss", "Train DFL"), ("dfl_loss", "DFL"),
            ]:
                if lk in fm and fm[lk] is not None:
                    try:
                        losses.append(f"{ltitle}: {float(fm[lk]):.4f}")
                    except Exception:
                        pass
            if losses:
                txt.insert("end", "\n  📉 Model Kayıp Değerleri (Losses):\n", "k_sec_hdr")
                txt.insert("end", "  • " + "  ·  ".join(losses[:3]) + "\n", "k_loss")
                if len(losses) > 3:
                    txt.insert("end", "  • " + "  ·  ".join(losses[3:6]) + "\n", "k_loss")
            per_cls = fm.get("per_class") or {}
            if isinstance(per_cls, dict) and per_cls:
                txt.insert("end", "\n  🏷️ Sınıf Bazlı Detaylı Başarı:\n", "k_sec_hdr")
                for cname, cvals in per_cls.items():
                    if isinstance(cvals, dict):
                        parts = []
                        if "ap50" in cvals or "mAP50" in cvals:
                            parts.append(f"mAP@50: {self._pct_str(cvals.get('ap50') or cvals.get('mAP50'))}")
                        if "ap" in cvals or "mAP50_95" in cvals:
                            parts.append(f"mAP@50-95: {self._pct_str(cvals.get('ap') or cvals.get('mAP50_95'))}")
                        if "precision" in cvals or "p" in cvals:
                            parts.append(f"Precision: {self._pct_str(cvals.get('precision') or cvals.get('p'))}")
                        if "recall" in cvals or "r" in cvals:
                            parts.append(f"Recall: {self._pct_str(cvals.get('recall') or cvals.get('r'))}")
                        if "f1" in cvals:
                            parts.append(f"F1: {self._pct_str(cvals.get('f1'))}")
                        sub_str = "  ·  ".join(parts) if parts else self._pct_str(cvals.get("ap50"))
                        txt.insert("end", f"  • {cname:<14}: ", "k_key")
                        txt.insert("end", f"{sub_str}\n", "k_val")
            if epoch_metrics and len(epoch_metrics) > 1:
                txt.insert("end", f"\n  📈 Epoch İlerleme Özeti ({len(epoch_metrics)} Epoch Kaydedildi):\n", "k_sec_hdr")
                first_ep = epoch_metrics[0]
                last_ep = epoch_metrics[-1]
                ep1_map = self._pct_str(first_ep.get("mAP50"))
                eplast_map = self._pct_str(last_ep.get("mAP50"))
                son_no = last_ep.get('epoch', len(epoch_metrics))
                txt.insert("end", f"  • İlk Ep: mAP@50={ep1_map}  ➔  Son Ep ({son_no}): mAP@50={eplast_map}\n", "k_val")
            if job.get("error_message"):
                txt.insert("end", f"\n⚠️ Hata Detayı: {job['error_message']}\n", "k_err")
            txt.config(state="disabled")
            return
    def _yeni_deney_diyalogu(self):
        if not self.bagli_mi or not self._projects:
            messagebox.showwarning("Bağlantı Gerekli", "Önce EVREN platformuna bağlanın.", parent=self.dialog)
            return
        win = tk.Toplevel(self.dialog)
        win.title("Yeni EVREN Deneyi Oluştur")
        win.configure(bg=BG_KART)
        win.geometry("460x310")
        win.transient(self.dialog)
        win.grab_set()
        pencereyi_ortala(win, self.dialog)
        frm = tk.Frame(win, bg=BG_KART, padx=16, pady=14)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(1, weight=1)
        p_var = tk.StringVar(value=self._projects[0]["name"])
        if self.exp_project_var.get() != "Tüm Projeler":
            p_var.set(self.exp_project_var.get())
        ad_var = tk.StringVar()
        hip_var = tk.StringVar()
        acik_var = tk.StringVar()
        tk.Label(frm, text="Proje:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w", pady=4)
        ttk.Combobox(frm, textvariable=p_var, values=[p["name"] for p in self._projects], state="readonly", style="Evren.TCombobox").grid(row=0, column=1, sticky="ew", pady=4)
        tk.Label(frm, text="Deney Adı:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 9, "bold")).grid(row=1, column=0, sticky="w", pady=4)
        tk.Entry(frm, textvariable=ad_var, bg=BG_ENTRY, fg="white", insertbackground="white", relief="flat", bd=1, highlightthickness=1, highlightbackground=BORDER).grid(row=1, column=1, sticky="ew", ipady=4, pady=4)
        tk.Label(frm, text="Hipotez:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 9, "bold")).grid(row=2, column=0, sticky="w", pady=4)
        tk.Entry(frm, textvariable=hip_var, bg=BG_ENTRY, fg="white", insertbackground="white", relief="flat", bd=1, highlightthickness=1, highlightbackground=BORDER).grid(row=2, column=1, sticky="ew", ipady=4, pady=4)
        tk.Label(frm, text="Açıklama:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 9, "bold")).grid(row=3, column=0, sticky="w", pady=4)
        tk.Entry(frm, textvariable=acik_var, bg=BG_ENTRY, fg="white", insertbackground="white", relief="flat", bd=1, highlightthickness=1, highlightbackground=BORDER).grid(row=3, column=1, sticky="ew", ipady=4, pady=4)
        def _kaydet():
            ad = ad_var.get().strip()
            if not ad:
                messagebox.showwarning("Eksik Bilgi", "Lütfen deney adını girin.", parent=win)
                return
            proj = next((p for p in self._projects if p["name"] == p_var.get()), None)
            if not proj:
                return
            acik_deger = acik_var.get()
            hip_deger = hip_var.get()
            def _w():
                try:
                    created = self.client.create_experiment(
                        proj["id"], ad, description=acik_deger, hypothesis=hip_deger,
                    )
                    def _u():
                        if created.get("id"):
                            self._selected_experiment_id = created["id"]
                        win.destroy()
                        self._deneyleri_yukle()
                        self._log_ekle(f"Yeni EVREN deneyi oluşturuldu: {ad}")
                    self.dialog.after(0, _u)
                except Exception as exc:
                    self.dialog.after(0, lambda err=exc: messagebox.showerror("Deney Oluşturulamadı", str(err), parent=win))
            threading.Thread(target=_w, daemon=True).start()
        btn_b = tk.Frame(frm, bg=BG_KART)
        btn_b.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(16, 0))
        tk.Button(btn_b, text="İptal", bg="#334155", fg="white", relief="flat", padx=14, pady=6, command=win.destroy).pack(side="left")
        tk.Button(btn_b, text="➕ Deneyi EVREN'de Oluştur", bg="#059669", fg="white", font=("Segoe UI", 9, "bold"), relief="flat", padx=14, pady=6, command=_kaydet).pack(side="right")
