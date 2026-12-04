"""EVREN Deneyler, Grafikler & Birebir VS Karşılaştırma Mixin'i."""
from __future__ import annotations
from uygulamalar.evren.sabitler import (
    json,
    re,
    shutil,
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
    Set,
    Tuple,
    pencereyi_ortala,
    tuval_tekerlek_bagla,
    DEFAULT_WEB_URL,
    BG_PANEL,
    BG_KART,
    BG_ENTRY,
    BORDER,
    FG_VURGU,
    FG_METIN,
    FG_MUTED,
    FG_CYAN,
    EVREN_PARAM_GROUPS,
    EVREN_PARAM_SPECS,
    EVREN_SPEC_BY_KEY,
    EVREN_KEY_TO_LABEL,
    STATUS_TR,
)
class EvrenDeneylerMixin:
    def _deney_parametresi_sec(self, param_key: str, user_triggered: bool = True):
        if user_triggered and param_key and self.sweep_param_key_var.get() == param_key:
            self.sweep_param_key_var.set("")
            self.sweep_param_var.set("")
            self._hp_kartlari_guncelle("")
            self._egitim_buton_durumu_guncelle()
            return
        if not param_key:
            self.sweep_param_key_var.set("")
            self.sweep_param_var.set("")
            self._hp_kartlari_guncelle("")
            self._egitim_buton_durumu_guncelle()
            return
        spec = EVREN_SPEC_BY_KEY.get(param_key)
        if not spec:
            return
        if not user_triggered:
            self.sweep_param_key_var.set(param_key)
            self.sweep_param_var.set(EVREN_KEY_TO_LABEL[param_key])
            self._hp_kartlari_guncelle(param_key)
            self._egitim_buton_durumu_guncelle()
            return
        onceki_key = self.sweep_param_key_var.get()
        self.sweep_param_key_var.set(param_key)
        self.sweep_param_var.set(EVREN_KEY_TO_LABEL[param_key])
        self._hp_kartlari_guncelle(param_key)
        cur_vals = self.sweep_values_var.get().strip()
        ornek = spec.get("example", "")
        if ornek and (not cur_vals or cur_vals == self._last_auto_sweep_vals):
            self.sweep_values_var.set(ornek)
            self._last_auto_sweep_vals = ornek
        if not self.exp_name_var.get().strip() or self.exp_name_var.get().startswith("Deney-"):
            self.exp_name_var.set(f"Deney-{param_key}")
        onaylandi = self._deney_ayar_penceresi_ac(param_key)
        if not onaylandi:
            self._deney_parametresi_sec(onceki_key if onceki_key and onceki_key != param_key else "", user_triggered=False)
        else:
            self._egitim_buton_durumu_guncelle()
    def _deney_ayar_penceresi_ac(self, param_key: str) -> bool:
        spec = EVREN_SPEC_BY_KEY.get(param_key, {"label": param_key, "example": ""})
        win = tk.Toplevel(self.dialog)
        win.title(f"Deney Ayarları — {spec['label']} ({param_key})")
        win.configure(bg=BG_PANEL)
        win.resizable(False, False)
        win.transient(self.dialog)
        win.grab_set()
        sonuc = {"ok": False}
        frm = tk.Frame(win, bg=BG_KART, padx=18, pady=16, bd=1, relief="flat", highlightthickness=1, highlightbackground="#10b981")
        frm.pack(fill="both", expand=True, padx=12, pady=12)
        frm.columnconfigure(1, weight=1)
        tk.Label(
            frm,
            text=f"🧪  {spec['label']} [{param_key}] — Deney Ayarları",
            bg=BG_KART, fg="#34d399", font=("Segoe UI", 11, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))
        tmp_name = tk.StringVar(value=self.exp_name_var.get())
        tmp_hyp = tk.StringVar(value=self.exp_hyp_var.get())
        mevcut_vals = self._parse_sweep_values(self.sweep_values_var.get())
        if len(mevcut_vals) < 2:
            mevcut_vals = self._parse_sweep_values(spec.get("example", ""))
        v1_def = mevcut_vals[0] if len(mevcut_vals) >= 1 else ""
        v2_def = mevcut_vals[1] if len(mevcut_vals) >= 2 else ""
        tmp_v1 = tk.StringVar(value=v1_def)
        tmp_v2 = tk.StringVar(value=v2_def)
        tmp_extra = tk.StringVar(value=", ".join(mevcut_vals[2:]) if len(mevcut_vals) > 2 else "")
        tk.Label(frm, text="Deney Adı:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 9, "bold")).grid(
            row=1, column=0, sticky="w", padx=(0, 10), pady=5,
        )
        en_name = tk.Entry(
            frm, textvariable=tmp_name, bg=BG_ENTRY, fg="#34d399",
            insertbackground="white", relief="flat", font=("Segoe UI", 9, "bold"),
            bd=1, highlightthickness=1, highlightbackground=BORDER,
        )
        en_name.grid(row=1, column=1, sticky="ew", ipady=5, pady=5)
        tk.Label(frm, text="Hipotez / Not:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 9, "bold")).grid(
            row=2, column=0, sticky="w", padx=(0, 10), pady=5,
        )
        en_hyp = tk.Entry(
            frm, textvariable=tmp_hyp, bg=BG_ENTRY, fg=FG_METIN,
            insertbackground="white", relief="flat", font=("Segoe UI", 9),
            bd=1, highlightthickness=1, highlightbackground=BORDER,
        )
        en_hyp.grid(row=2, column=1, sticky="ew", ipady=5, pady=5)
        tk.Label(frm, text="2 Model Kıyas:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 9, "bold")).grid(
            row=3, column=0, sticky="w", padx=(0, 10), pady=5,
        )
        k_row = tk.Frame(frm, bg=BG_KART)
        k_row.grid(row=3, column=1, sticky="ew", pady=5)
        k_row.columnconfigure(0, weight=1)
        k_row.columnconfigure(2, weight=1)
        en_v1 = tk.Entry(
            k_row, textvariable=tmp_v1, bg=BG_ENTRY, fg="#34d399",
            insertbackground="white", relief="flat", font=("Segoe UI", 9, "bold"),
            bd=1, highlightthickness=1, highlightbackground="#10b981",
        )
        en_v1.grid(row=0, column=0, sticky="ew", ipady=5)
        tk.Label(k_row, text="vs", bg=BG_KART, fg=FG_VURGU, font=("Segoe UI", 9, "bold"), padx=8).grid(row=0, column=1)
        en_v2 = tk.Entry(
            k_row, textvariable=tmp_v2, bg=BG_ENTRY, fg=FG_CYAN,
            insertbackground="white", relief="flat", font=("Segoe UI", 9, "bold"),
            bd=1, highlightthickness=1, highlightbackground=FG_CYAN,
        )
        en_v2.grid(row=0, column=2, sticky="ew", ipady=5)
        tk.Label(frm, text="Ek Değerler (ops.):", bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8)).grid(
            row=4, column=0, sticky="w", padx=(0, 10), pady=4,
        )
        en_extra = tk.Entry(
            frm, textvariable=tmp_extra, bg=BG_ENTRY, fg=FG_MUTED,
            insertbackground="white", relief="flat", font=("Segoe UI", 8),
            bd=1, highlightthickness=1, highlightbackground=BORDER,
        )
        en_extra.grid(row=4, column=1, sticky="ew", ipady=4, pady=4)
        lbl_ozet = tk.Label(
            frm, text="", bg="#041e16", fg="#34d399", font=("Segoe UI", 8, "bold"),
            anchor="w", padx=10, pady=8, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#065f46", wraplength=490, justify="left",
        )
        lbl_ozet.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(10, 12))
        def _degerleri_topla():
            vals = []
            for s in (tmp_v1.get().strip(), tmp_v2.get().strip()):
                if s:
                    vals.append(s)
            vals.extend(self._parse_sweep_values(tmp_extra.get()))
            return vals
        def _ozet_guncelle(*_args):
            vals = _degerleri_topla()
            ad = tmp_name.get().strip() or "(İsimsiz Deney)"
            if len(vals) < 2:
                lbl_ozet.config(
                    text=f"⚠️ Kıyaslama için en az 2 değer girin (Model 1 vs Model 2, ör: {spec.get('example', '0.001, 0.002')})",
                    fg=FG_VURGU,
                )
            else:
                kosum = "  |  ".join(f"Model {i}: {param_key}={v}" for i, v in enumerate(vals[:4], start=1))
                if len(vals) > 4:
                    kosum += f"  ... (+{len(vals) - 4})"
                lbl_ozet.config(
                    text=f"✅ '{ad}' → {len(vals)} model aynı anda eğitilip kıyaslanacak:\n{kosum} (Diğer tüm hiperparametreler sabit)",
                    fg="#34d399",
                )
        for w in (en_name, en_v1, en_v2, en_extra):
            w.bind("<KeyRelease>", _ozet_guncelle)
        _ozet_guncelle()
        btn_row = tk.Frame(frm, bg=BG_KART)
        btn_row.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(6, 2))
        def _iptal():
            sonuc["ok"] = False
            win.destroy()
        def _kaydet():
            ad = tmp_name.get().strip()
            vals = _degerleri_topla()
            if not ad:
                messagebox.showwarning("Deney Adı Eksik", "Lütfen deney için bir isim girin.", parent=win)
                en_name.focus_set()
                return
            if len(vals) < 2:
                messagebox.showwarning(
                    "En Az 2 Değer Gerekli",
                    f"Kıyaslama yapabilmek için Model 1 ve Model 2 değerlerini girin (ör: {spec.get('example', '0.001, 0.002')}).",
                    parent=win,
                )
                en_v2.focus_set()
                return
            self.exp_name_var.set(ad)
            self.exp_hyp_var.set(tmp_hyp.get().strip())
            self.sweep_values_var.set(", ".join(vals))
            sonuc["ok"] = True
            win.destroy()
        tk.Button(
            btn_row, text="İptal", bg="#162e45", activebackground="#214466",
            fg=FG_METIN, font=("Segoe UI", 9, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=18, pady=7, command=_iptal,
        ).pack(side="left")
        tk.Button(
            btn_row, text="✓ Onayla ve Deneyi Hazırla", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=20, pady=7, command=_kaydet,
        ).pack(side="right")
        win.protocol("WM_DELETE_WINDOW", _iptal)
        win.bind("<Escape>", lambda _e: _iptal())
        win.bind("<Return>", lambda _e: _kaydet())
        win.update_idletasks()
        w = max(590, win.winfo_reqwidth() + 20)
        h = max(445, win.winfo_reqheight() + 24)
        px = self.dialog.winfo_rootx() + max(0, (self.dialog.winfo_width() - w) // 2)
        py = self.dialog.winfo_rooty() + max(0, (self.dialog.winfo_height() - h) // 2)
        win.geometry(f"{w}x{h}+{px}+{py}")
        en_v1.focus_set()
        self.dialog.wait_window(win)
        return sonuc["ok"]
    def _deney_ozeti_guncelle(self):
        self._egitim_buton_durumu_guncelle()
    def _coklu_deney_baslat(self):
        if not self.bagli_mi:
            messagebox.showwarning("Bağlantı Yok", "Önce EVREN platformuna bağlanın.", parent=self.dialog)
            return
        pid = self._secili_proje_id_bul()
        if not pid or (not self._selected_dataset_id and not self._selected_version_id):
            messagebox.showwarning("Eksik Seçim", "Lütfen Proje, Veri Seti ve Versiyon seçimlerini tamamlayın.", parent=self.dialog)
            return
        if self.train_task_var.get().strip() == "Fine-Tuning" and not self._ft_base_version_id:
            messagebox.showwarning(
                "Baz Model Seçilmedi",
                "Lütfen Fine-Tuning yapılacak baz modeli ve sürümünü seçin.",
                parent=self.dialog,
            )
            return
        deney_adi = self.exp_name_var.get().strip()
        if not deney_adi:
            messagebox.showwarning("Deney Adı Eksik", "Lütfen deney için bir isim girin (ör: lr0-karsilastirma).", parent=self.dialog)
            return
        param = self.sweep_param_key_var.get().strip() or "lr0"
        spec = EVREN_SPEC_BY_KEY.get(param, {"label": param})
        vals = self._parse_sweep_values(self.sweep_values_var.get())
        if not vals:
            messagebox.showwarning(
                "Değer Eksik",
                f"En az bir karşılaştırma değeri girin (ör: {spec.get('example', '0.001, 0.002')}).",
                parent=self.dialog,
            )
            return
        try:
            planned = [
                (v, self._egitim_payload_olustur(override_param=param, override_val=v))
                for v in vals
            ]
        except Exception as exc:
            messagebox.showerror(
                "Geçersiz Değer",
                f"'{spec['label']}' ({param}) için girilen değerlerden biri geçersiz:\n{exc}",
                parent=self.dialog,
            )
            return
        hyp = self.exp_hyp_var.get().strip()
        if not messagebox.askyesno(
            "Gruplu Deney Başlatma Onayı",
            (
                f"Deney Adı: {deney_adi}\n"
                f"Seçili Yeşil Değişken: {spec['label']} ({param})\n"
                f"Test Değerleri ({len(vals)} model): {', '.join(vals)}\n\n"
                f"Diğer tüm eğitim ayarları ve hiperparametreler birebir aynı tutularak "
                f"{len(vals)} ayrı eğitim koşumu bu deney altında gruplanıp başlatılsın mı?"
            ),
            parent=self.dialog,
        ):
            return
        self.btn_start_train.config(state="disabled", text="⏳ Deney Oluşturuluyor...")
        desc = f"ModelGen-X Deneyi | Değişken: {spec['label']} ({param}) = {', '.join(vals)}"
        exp_hyp = hyp or f"{param} karşılaştırması: {' vs '.join(vals)} (diğer tüm parametreler sabit)"
        def _worker():
            exp_id = None
            ok_jobs: List[Dict[str, Any]] = []
            errors: List[str] = []
            try:
                exp = self.client.create_experiment(
                    pid, deney_adi, description=desc, hypothesis=exp_hyp,
                )
                exp_id = exp.get("id")
                self._log_ekle(f"🧪 Deney oluşturuldu: '{deney_adi}' (ID: {exp_id})")
            except Exception as exc:
                self.dialog.after(0, lambda err=exc: (
                    self.btn_start_train.config(state="normal"),
                    self._deney_ozeti_guncelle(),
                    messagebox.showerror("Deney Oluşturulamadı", str(err), parent=self.dialog),
                ))
                return
            lock = threading.Lock()
            def _submit_one(idx_v_p):
                idx, (v, payload) = idx_v_p
                try:
                    if exp_id:
                        payload["experiment_id"] = exp_id
                    job = self.client.start_training_job(pid, payload)
                    with lock:
                        ok_jobs.append(job)
                    self._log_ekle(f"[Deney '{deney_adi}' {idx}/{len(planned)}] Eşzamanlı başlatıldı: {param}={v} -> Job ID: {job.get('id')}")
                except Exception as exc:
                    err_msg = f"{param}={v}: {exc}"
                    with lock:
                        errors.append(err_msg)
                    self._log_ekle(f"[Deney '{deney_adi}' {idx}/{len(planned)}] HATA ({err_msg})")
            submitters = [
                threading.Thread(target=_submit_one, args=((idx, item),), daemon=True)
                for idx, item in enumerate(planned, start=1)
            ]
            for t in submitters:
                t.start()
            for t in submitters:
                t.join()
            def _done():
                if not self.dialog.winfo_exists():
                    return
                self.btn_start_train.config(state="normal")
                self._deney_ozeti_guncelle()
                if exp_id:
                    self._selected_experiment_id = exp_id
                self._sekme_degistir("tab4")
                if hasattr(self, "_s4_alt_degistir"):
                    self._s4_alt_degistir("s4_deneyler")
                self.auto_refresh_var.set(True)
                self._auto_refresh_degisti()
                self._egitim_islerini_yukle()
                self._deneyleri_yukle()
                ozet = f"Deney Adı: {deney_adi}\nBaşlatılan Model Sayısı: {len(ok_jobs)}/{len(planned)}"
                if errors:
                    ozet += "\n\nHatalar:\n" + "\n".join(errors)
                messagebox.showinfo("Deney Başlatıldı", ozet, parent=self.dialog)
            self.dialog.after(0, _done)
        threading.Thread(target=_worker, daemon=True).start()
    def _kosum_modeli_indir_baslat(self, run: Dict[str, Any], trigger_btn: Optional[tk.Button] = None):
        """Herhangi bir koşum modelinin indirilmesini başlatır."""
        if not run:
            return
        if run.get("status") != "COMPLETED":
            messagebox.showwarning(
                "Tamamlanmadı",
                "Sadece tamamlanmış (COMPLETED) eğitimlerin model ağırlıkları indirilebilir.",
                parent=self.dialog,
            )
            return
        run_id = run.get("id")
        if not run_id:
            messagebox.showerror("Hata", "Koşum kimliği (ID) bulunamadı.", parent=self.dialog)
            return
        hp = run.get("hyperparams") or {}
        run_name = (hp.get("run_name") or run.get("architecture") or "run").replace(" ", "_")
        arch = run.get("architecture", "yolo")
        ana_indirme_klasoru = Path(self.indirme_dizini_var.get().strip())
        model_klasoru = ana_indirme_klasoru / run_name
        model_klasoru.mkdir(parents=True, exist_ok=True)
        hedef = model_klasoru / f"{run_name}_{arch}_best.pt"
        self._canli_model_indirici(
            job_id=run_id,
            model_version_id=run.get("model_version_id"),
            model_adi=run_name,
            mimari=f"YOLO {arch}",
            hedef_dosya=hedef,
            trigger_btn=trigger_btn,
            job_bilgisi=run,
        )
    def _deney_bilgisi_bul(self, job_veya_ver: Dict[str, Any], model_meta: Optional[Dict[str, Any]] = None) -> tuple[bool, str]:
        """Bir model veya koşumun deney kapsamında eğitilip eğitilmediğini tespit eder."""
        hp = job_veya_ver.get("hyperparams") or {}
        exp_id = job_veya_ver.get("experiment_id") or hp.get("experiment_id")
        exp_name = str(job_veya_ver.get("experiment_name") or hp.get("experiment_name") or "").strip()
        if exp_id or exp_name:
            if not exp_name and exp_id:
                exp_obj = next((e for e in getattr(self, "_experiments", []) if e.get("id") == exp_id), None)
                if exp_obj:
                    exp_name = str(exp_obj.get("name") or "").strip()
            return True, exp_name
        m_name = str(
            (model_meta.get("name") if model_meta else "")
            or hp.get("run_name")
            or job_veya_ver.get("name")
            or ""
        ).strip()
        ver_id = job_veya_ver.get("id")
        for j in getattr(self, "_jobs", []) or []:
            j_exp_id = j.get("experiment_id")
            if not j_exp_id:
                continue
            j_hp = j.get("hyperparams") or {}
            if (ver_id and j.get("model_version_id") == ver_id) or (m_name and j_hp.get("run_name") == m_name):
                exp_obj = next((e for e in getattr(self, "_experiments", []) if e.get("id") == j_exp_id), None)
                en = str((exp_obj.get("name") if exp_obj else "") or j.get("experiment_name") or "").strip()
                return True, en
        return False, ""
    def _s4_alt_degistir(self, hedef: str):
        for key, btn in self.s4_alt_butonlari.items():
            aktif = key == hedef
            btn.config(
                bg="#d97706" if aktif else "#071321",
                fg="#05101d" if aktif else FG_MUTED,
                activebackground="#f59e0b",
                activeforeground="#05101d",
            )
        self.s4_frame_deneyler.grid_forget()
        self.s4_frame_modeller.grid_forget()
        if hedef == "s4_deneyler":
            self.s4_frame_deneyler.grid(row=0, column=0, sticky="nsew")
            if self.bagli_mi and not self._experiments:
                self._deneyleri_yukle()
        else:
            self.s4_frame_modeller.grid(row=0, column=0, sticky="nsew")
            if self.bagli_mi and not self._models:
                self._modelleri_yukle()
    def _kur_s4_deneyler(self, parent: tk.Frame):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)
        flt = tk.Frame(
            parent, bg="#081626", padx=12, pady=8, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        flt.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        tk.Label(flt, text="📁 Proje:", bg="#081626", fg="#f59e0b", font=("Segoe UI", 9, "bold")).pack(side="left")
        self.cb_exp_project = ttk.Combobox(
            flt, textvariable=self.exp_project_var, values=["Tüm Projeler"],
            state="readonly", width=18, font=("Segoe UI", 9), style="Evren.TCombobox",
        )
        self.cb_exp_project.pack(side="left", padx=(4, 12))
        self.cb_exp_project.bind("<<ComboboxSelected>>", lambda _e: self._deneyleri_yukle())
        tk.Label(flt, text="🔍 Ara:", bg="#081626", fg=FG_MUTED, font=("Segoe UI", 9, "bold")).pack(side="left")
        en_exp = tk.Entry(
            flt, textvariable=self.exp_search_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9), width=18,
            bd=1, highlightthickness=1, highlightbackground=BORDER,
        )
        en_exp.pack(side="left", ipady=3, padx=(4, 12))
        en_exp.bind("<KeyRelease>", lambda _e: self._deneyleri_tabloya_bas())
        tk.Button(
            flt, text="🔄 Yenile", bg="#162e45", activebackground="#214466",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=12, pady=4,
            command=self._deneyleri_yukle,
        ).pack(side="left")
        tk.Button(
            flt, text="📁 İndirme Klasörü", bg="#0a2540", activebackground="#143c66",
            fg=FG_CYAN, font=("Segoe UI", 8, "bold"), relief="flat", bd=1, cursor="hand2", padx=12, pady=4,
            highlightthickness=1, highlightbackground=BORDER, command=self._indirme_dizini_sec,
        ).pack(side="left", padx=(8, 0))
        tk.Button(
            flt, text="+ Yeni Deney Oluştur", bg="#d97706", activebackground="#f59e0b",
            fg="#040c17", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=14, pady=5,
            command=self._yeni_deney_diyalogu,
        ).pack(side="right")
        exp_split = tk.Frame(parent, bg=BG_PANEL)
        exp_split.grid(row=1, column=0, sticky="nsew")
        exp_split.columnconfigure(0, weight=0, minsize=380)
        exp_split.columnconfigure(1, weight=1)
        exp_split.rowconfigure(0, weight=1)
        exp_sol_box = tk.Frame(
            exp_split, bg=BG_KART, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER, padx=10, pady=10,
        )
        exp_sol_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        exp_sol_box.columnconfigure(0, weight=1)
        exp_sol_box.rowconfigure(1, weight=1)
        tk.Label(
            exp_sol_box, text="🧪  Deneylerim", bg=BG_KART, fg="#f59e0b",
            font=("Segoe UI", 11, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))
        exp_cols = ()
        self.tree_experiments = ttk.Treeview(
            exp_sol_box, columns=exp_cols, show="tree", style="Evren.Treeview", selectmode="browse",
        )
        self.tree_experiments.heading("#0", text="Deney Adı / Model", anchor="w")
        self.tree_experiments.column("#0", width=380, minwidth=280, anchor="w")
        self.tree_experiments.tag_configure("cat_hdr", background="#0d2238", foreground="#fbbf24", font=("Segoe UI", 9, "bold"))
        self.tree_experiments.tag_configure("exp_node", foreground="#38bdf8", font=("Segoe UI", 9, "bold"))
        self.tree_experiments.tag_configure("run_leaf", foreground="#cbd5e1", font=("Segoe UI", 8))
        self.tree_experiments.tag_configure("run_leaf_deleted", foreground="#9ca3af", font=("Segoe UI", 8))
        self.tree_experiments.grid(row=1, column=0, sticky="nsew")
        self.tree_experiments.bind("<<TreeviewSelect>>", self._on_deney_secildi)
        self.tree_experiments.bind("<Button-3>", self._on_deney_agaci_sag_tik)
        exp_sc = ttk.Scrollbar(exp_sol_box, orient="vertical", command=self.tree_experiments.yview)
        exp_sc.grid(row=1, column=1, sticky="ns")
        self.tree_experiments.configure(yscrollcommand=exp_sc.set)
        runs_box = tk.Frame(
            exp_split, bg=BG_KART, bd=1, relief="flat", highlightthickness=1,
            highlightbackground=BORDER, padx=14, pady=12,
        )
        runs_box.grid(row=0, column=1, sticky="nsew")
        runs_box.columnconfigure(0, weight=1)
        runs_box.rowconfigure(2, weight=1)
        runs_hdr = tk.Frame(runs_box, bg=BG_KART)
        runs_hdr.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        runs_hdr.columnconfigure(0, weight=1)
        sol_hdr = tk.Frame(runs_hdr, bg=BG_KART)
        sol_hdr.grid(row=0, column=0, sticky="w")
        self.lbl_secili_deney_baslik = tk.Label(
            sol_hdr, text="📋  Deney Seçilmedi",
            bg=BG_KART, fg="#f59e0b", font=("Segoe UI", 12, "bold"),
        )
        self.lbl_secili_deney_baslik.pack(anchor="w")
        sag_hdr = tk.Frame(runs_hdr, bg=BG_KART)
        sag_hdr.grid(row=0, column=1, sticky="e")
        tk.Button(
            sag_hdr, text="🌐 Web'de Aç", bg="#162e45", activebackground="#204363",
            fg=FG_CYAN, font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self._secili_deneyi_webde_ac,
        ).pack(side="left")
        self.lbl_secili_deney_alt = tk.Label(
            runs_hdr, text="Soldaki listeden bir deney seçerek sonuçlarını inceleyin.",
            bg=BG_KART, fg="#94a3b8", font=("Segoe UI", 8), anchor="w", justify="left",
        )
        self.lbl_secili_deney_alt.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 0))
        self.exp_subtab_var = tk.StringVar(value="vs")
        sub_tab_bar = tk.Frame(
            runs_box, bg="#071321", padx=4, pady=3, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        sub_tab_bar.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        self.exp_subtab_buttons: Dict[str, tk.Button] = {}
        for key, text in [
            ("vs", "🥊 Birebir Kıyaslama (VS)"),
            ("grafik", "📈 Başarı Grafikleri"),
        ]:
            btn = tk.Button(
                sub_tab_bar, text=text, font=("Segoe UI", 9, "bold"),
                relief="flat", bd=0, cursor="hand2", padx=14, pady=4,
                command=lambda k=key: self._exp_subtab_degistir(k),
            )
            btn.pack(side="left", padx=(0, 4))
            self.exp_subtab_buttons[key] = btn
        self.exp_subtab_container = tk.Frame(runs_box, bg=BG_KART)
        self.exp_subtab_container.grid(row=2, column=0, sticky="nsew")
        self.exp_subtab_container.columnconfigure(0, weight=1)
        self.exp_subtab_container.rowconfigure(0, weight=1)
        self.sub_pane_ozet = tk.Frame(self.exp_subtab_container, bg=BG_KART)
        self.sub_pane_ozet.columnconfigure(0, weight=1)
        self.box_winner = tk.Frame(
            self.sub_pane_ozet, bg="#081e14", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#10b981", padx=16, pady=12,
        )
        self.box_winner.pack(fill="x", pady=(0, 10))
        top_row = tk.Frame(self.box_winner, bg="#081e14")
        top_row.pack(fill="x", pady=(0, 2))
        tk.Label(
            top_row, text="🏆  EN BAŞARILI MODEL (ŞAMPİYON)",
            bg="#081e14", fg="#34d399", font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        self.lbl_winner_name = tk.Label(
            self.box_winner, text="Henüz bir deney seçilmedi",
            bg="#081e14", fg="white", font=("Segoe UI", 13, "bold"),
        )
        self.lbl_winner_name.pack(anchor="w", pady=(2, 6))
        self.frame_winner_pills = tk.Frame(self.box_winner, bg="#081e14")
        self.frame_winner_pills.pack(anchor="w", pady=(2, 8))
        self.lbl_win_map50 = tk.Label(
            self.frame_winner_pills, text="🎯 mAP@50: -",
            bg="#0c3a26", fg="#34d399", font=("Segoe UI", 9, "bold"),
            padx=10, pady=3, bd=1, relief="flat", highlightthickness=1, highlightbackground="#10b981",
        )
        self.lbl_win_map50.pack(side="left", padx=(0, 6))
        self.lbl_win_map5095 = tk.Label(
            self.frame_winner_pills, text="📈 mAP@50-95: -",
            bg="#0c253d", fg="#38bdf8", font=("Segoe UI", 9, "bold"),
            padx=10, pady=3, bd=1, relief="flat", highlightthickness=1, highlightbackground="#0284c7",
        )
        self.lbl_win_map5095.pack(side="left", padx=(0, 6))
        self.lbl_win_f1 = tk.Label(
            self.frame_winner_pills, text="⭐ F1-Score: -",
            bg="#2a1f05", fg="#f59e0b", font=("Segoe UI", 9, "bold"),
            padx=10, pady=3, bd=1, relief="flat", highlightthickness=1, highlightbackground="#d97706",
        )
        self.lbl_win_f1.pack(side="left", padx=(0, 6))
        self.lbl_win_pr = tk.Label(
            self.frame_winner_pills, text="🎯 Precision: - · Recall: -",
            bg="#0f1f33", fg="#93c5fd", font=("Segoe UI", 9, "bold"),
            padx=10, pady=3, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER,
        )
        self.lbl_win_pr.pack(side="left")
        btn_row_win = tk.Frame(self.box_winner, bg="#081e14")
        btn_row_win.pack(anchor="w", pady=(2, 0))
        self.btn_win_indir = tk.Button(
            btn_row_win, text="📥 İndir (.pt)",
            bg="#d97706", activebackground="#f59e0b", fg="#040c17",
            font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=16, pady=6, command=self._kazanan_kosum_modeli_indir,
        )
        self.btn_win_indir.pack(side="left", padx=(0, 8))
        tk.Button(
            btn_row_win, text="📁 İndirme Klasörünü Seç",
            bg="#0e3322", activebackground="#154932", fg="#34d399",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=1, cursor="hand2",
            highlightthickness=1, highlightbackground="#10b981",
            padx=10, pady=5, command=self._indirme_dizini_sec,
        ).pack(side="left")
        self.sub_pane_vs = tk.Frame(self.exp_subtab_container, bg=BG_KART)
        self.sub_pane_vs.columnconfigure(0, weight=1)
        self.sub_pane_vs.rowconfigure(0, weight=1)
        self.vs_canvas = tk.Canvas(self.sub_pane_vs, bg=BG_KART, highlightthickness=0, bd=0)
        self.vs_scrollbar = ttk.Scrollbar(self.sub_pane_vs, orient="vertical", command=self.vs_canvas.yview)
        self.vs_canvas.configure(yscrollcommand=self.vs_scrollbar.set)
        self.vs_canvas.grid(row=0, column=0, sticky="nsew")
        self.vs_scrollbar.grid(row=0, column=1, sticky="ns", padx=(2, 2))
        self.frame_vs_cards = tk.Frame(self.vs_canvas, bg=BG_KART)
        self.vs_window_id = self.vs_canvas.create_window((0, 0), window=self.frame_vs_cards, anchor="nw")
        self.frame_vs_cards.bind(
            "<Configure>",
            lambda _e: self.vs_canvas.configure(scrollregion=self.vs_canvas.bbox("all")),
        )
        self.vs_canvas.bind(
            "<Configure>",
            lambda e: self.vs_canvas.itemconfig(self.vs_window_id, width=e.width),
        )
        tuval_tekerlek_bagla(self.vs_canvas, adim_piksel=40)
        self.sub_pane_grafik = tk.Frame(self.exp_subtab_container, bg=BG_KART)
        self.sub_pane_grafik.columnconfigure(0, weight=1)
        self.sub_pane_grafik.rowconfigure(1, weight=1)
        grafik_hdr = tk.Frame(self.sub_pane_grafik, bg=BG_KART)
        grafik_hdr.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        tk.Label(
            grafik_hdr, text="📊  Metrik Karşılaştırma Çubukları & Epoch Öğrenme Eğrisi",
            bg=BG_KART, fg="#f59e0b", font=("Segoe UI", 9, "bold"), anchor="w",
        ).pack(side="left")
        tk.Label(
            grafik_hdr, text="  (Sol tık: yandaki grafikte kıyasla  |  Sağ tık: PNG & CSV indir)",
            bg=BG_KART, fg="#94a3b8", font=("Segoe UI", 8), anchor="w",
        ).pack(side="left")
        tk.Button(
            grafik_hdr, text="📥 Tüm Metrikleri İndir",
            bg="#059669", activebackground="#10b981", fg="white",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=10, pady=3, command=self._tum_metrikleri_indir,
        ).pack(side="right")
        self.exp_chart_canvas = tk.Canvas(
            self.sub_pane_grafik, bg="#040e18", highlightthickness=1,
            highlightbackground=BORDER, bd=0, height=270,
        )
        self.exp_chart_canvas.grid(row=1, column=0, sticky="nsew")
        self.exp_chart_canvas.bind("<Configure>", lambda _e: self._deney_grafiklerini_ciz())
        self.exp_chart_canvas.bind("<Button-1>", self._grafik_cubuk_sol_tiklandi)
        self.exp_chart_canvas.bind("<Button-3>", self._grafik_cubuk_sag_tiklandi)
        self.sub_pane_tablo = tk.Frame(self.exp_subtab_container, bg=BG_KART)
        self.sub_pane_tablo.columnconfigure(0, weight=1)
        self.sub_pane_tablo.rowconfigure(0, weight=1)
        run_cols = ("ad", "arch", "ds", "durum", "hp", "map50", "map5095", "precision", "recall", "f1", "cr_saat")
        self.tree_exp_runs = ttk.Treeview(
            self.sub_pane_tablo, columns=run_cols, show="headings", style="Evren.Treeview", selectmode="extended", height=8,
        )
        for col, lbl, w, anc in [
            ("ad", "Run Name", 160, "w"),
            ("arch", "Architecture", 85, "center"),
            ("ds", "Dataset / Version", 150, "w"),
            ("durum", "Status", 95, "center"),
            ("hp", "Hyperparameters", 180, "w"),
            ("map50", "mAP@50", 75, "center"),
            ("map5095", "mAP@50-95", 75, "center"),
            ("precision", "Precision", 75, "center"),
            ("recall", "Recall", 75, "center"),
            ("f1", "F1-Score", 75, "center"),
            ("cr_saat", "GPU / CR", 90, "center"),
        ]:
            self.tree_exp_runs.heading(col, text=lbl)
            self.tree_exp_runs.column(col, width=w, anchor=anc)
        self.tree_exp_runs.grid(row=0, column=0, sticky="nsew")
        run_sc = ttk.Scrollbar(self.sub_pane_tablo, orient="vertical", command=self.tree_exp_runs.yview)
        run_sc.grid(row=0, column=1, sticky="ns")
        self.tree_exp_runs.configure(yscrollcommand=run_sc.set)
        t_act = tk.Frame(self.sub_pane_tablo, bg=BG_KART, pady=8)
        t_act.grid(row=1, column=0, columnspan=2, sticky="ew")
        tk.Button(
            t_act, text="📥 Seçili Modeli İndir (.pt)", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=14, pady=5,
            command=self._secili_kosum_modeli_indir,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            t_act, text="🔍 Koşum Detaylarını Gör", bg="#0284c7", activebackground="#0ea5e9",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=14, pady=5,
            command=self._secili_kosum_detay_goster,
        ).pack(side="left")
        self._exp_subtab_degistir("vs")
    def _kur_s4_modeller(self, parent: tk.Frame):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        split = tk.Frame(parent, bg=BG_PANEL)
        split.grid(row=0, column=0, sticky="nsew", pady=4)
        split.columnconfigure(0, weight=4, uniform="mreg_split")
        split.columnconfigure(1, weight=6, uniform="mreg_split")
        split.rowconfigure(0, weight=1)
        sol = tk.Frame(
            split, bg=BG_KART, bd=1, relief="flat", highlightthickness=1,
            highlightbackground=BORDER, padx=12, pady=10,
        )
        sol.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        sol.columnconfigure(0, weight=1)
        sol.rowconfigure(2, weight=1)
        lbl_sol_hdr = tk.Frame(sol, bg=BG_KART)
        lbl_sol_hdr.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        tk.Label(
            lbl_sol_hdr, text="🧠 Kayıtlı Modellerim",
            bg=BG_KART, fg=FG_VURGU, font=("Segoe UI", 11, "bold"),
        ).pack(side="left")
        tk.Button(
            lbl_sol_hdr, text="🔄", bg="#162e45", activebackground="#214466",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=8, pady=2, command=self._modelleri_yukle,
        ).pack(side="right")
        flt_box = tk.Frame(sol, bg=BG_ENTRY, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        flt_box.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        tk.Label(flt_box, text="🔍", bg=BG_ENTRY, fg=FG_MUTED, font=("Segoe UI", 9)).pack(side="left", padx=(6, 2))
        en_m = tk.Entry(
            flt_box, textvariable=self.model_search_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9),
        )
        en_m.pack(side="left", fill="x", expand=True, ipady=4, padx=(2, 6))
        en_m.bind("<KeyRelease>", lambda _e: self._modelleri_tabloya_bas())
        en_m.bind("<Return>", lambda _e: self._modelleri_yukle())
        tree_f = tk.Frame(sol, bg=BG_KART)
        tree_f.grid(row=2, column=0, sticky="nsew")
        tree_f.columnconfigure(0, weight=1)
        tree_f.rowconfigure(0, weight=1)
        m_cols = ("arch", "vers")
        self.tree_models = ttk.Treeview(tree_f, columns=m_cols, show="tree headings", style="Evren.Treeview")
        self.tree_models.heading("#0", text="Model Adı / Grup", anchor="w")
        self.tree_models.heading("arch", text="Mimari", anchor="center")
        self.tree_models.heading("vers", text="Sürüm", anchor="center")
        self.tree_models.column("#0", width=180, minwidth=130, anchor="w")
        self.tree_models.column("arch", width=75, minwidth=60, anchor="center")
        self.tree_models.column("vers", width=50, minwidth=40, anchor="center")
        self.tree_models.tag_configure("cat_hdr", background="#0d2238", foreground="#fbbf24", font=("Segoe UI", 9, "bold"))
        self.tree_models.tag_configure("model_leaf", foreground="#f8fafc", font=("Segoe UI", 9))
        self.tree_models.grid(row=0, column=0, sticky="nsew")
        self.tree_models.bind("<<TreeviewSelect>>", self._on_model_secildi)
        self.menu_s4_model = tk.Menu(self.tree_models, tearoff=0, bg="#0b1728", fg="#f8fafc", activebackground="#dc2626", activeforeground="white")
        self.menu_s4_model.add_command(label="🔁 Bu Modeli Fine-Tune Et", command=self._model_surumunu_finetune_et)
        self.menu_s4_model.add_command(label="📥 Modeli İndir", command=self._secili_model_versiyonunu_indir)
        self.menu_s4_model.add_command(label="🌐 Web'de Aç", command=self._secili_modeli_webde_ac)
        self.menu_s4_model.add_command(label="🔄 Görünürlük Değiştir (Gizli / Açık)", command=self._secili_model_gorunurluk_degistir)
        self.menu_s4_model.add_separator()
        self.menu_s4_model.add_command(label="🗑️ Modeli Sil (Kalıcı)", command=self._secili_modeli_sil)
        def _on_tree_models_rclick(event):
            row_id = self.tree_models.identify_row(event.y)
            if row_id and not row_id.startswith("cat::"):
                self.tree_models.selection_set(row_id)
                self._on_model_secildi()
                self.menu_s4_model.post(event.x_root, event.y_root)
        def _on_tree_models_del_key(_e=None):
            sel = self.tree_models.selection()
            if sel and not sel[0].startswith("cat::"):
                self._secili_modeli_sil()
        self.tree_models.bind("<Button-3>", _on_tree_models_rclick)
        self.tree_models.bind("<Delete>", _on_tree_models_del_key)
        self.tree_models.bind("<BackSpace>", _on_tree_models_del_key)
        m_sc = ttk.Scrollbar(tree_f, orient="vertical", command=self.tree_models.yview)
        m_sc.grid(row=0, column=1, sticky="ns")
        self.tree_models.configure(yscrollcommand=m_sc.set)
        sol_ft = tk.Frame(sol, bg=BG_KART)
        sol_ft.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        tk.Button(
            sol_ft, text="📂 İndirme Klasörü", bg="#0c253d", activebackground="#143b61",
            fg=FG_CYAN, font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=8, pady=3,
            command=self._indirme_dizini_sec,
        ).pack(side="left")
        sag = tk.Frame(
            split, bg=BG_KART, bd=1, relief="flat", highlightthickness=1,
            highlightbackground=BORDER, padx=14, pady=12,
        )
        sag.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        sag.columnconfigure(0, weight=1)
        top_hdr = tk.Frame(sag, bg=BG_KART)
        top_hdr.pack(fill="x", pady=(0, 10))
        hdr_left = tk.Frame(top_hdr, bg=BG_KART)
        hdr_left.pack(side="left", fill="x", expand=True)
        self.lbl_s4_model_title = tk.Label(
            hdr_left, text="Model Seçilmedi", bg=BG_KART, fg="white",
            font=("Segoe UI", 13, "bold"), anchor="w",
        )
        self.lbl_s4_model_title.pack(anchor="w")
        self.lbl_s4_model_sub = tk.Label(
            hdr_left, text="Sol listeden bir model seçerek detayları ve indirme seçeneklerini görüntüleyin.",
            bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8), anchor="w",
        )
        self.lbl_s4_model_sub.pack(anchor="w", pady=(2, 0))
        top_hdr_btns = tk.Frame(top_hdr, bg=BG_KART)
        top_hdr_btns.pack(side="right", anchor="n")
        tk.Button(
            top_hdr_btns, text="🌐 Web'de Aç", bg="#162e45", activebackground="#204363",
            fg=FG_CYAN, font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self._secili_modeli_webde_ac,
        ).pack(side="left", padx=(0, 6))
        self.btn_s4_vis_toggle = tk.Button(
            top_hdr_btns, text="🔒 Gizli", bg="#1e293b", activebackground="#334155",
            fg="#94a3b8", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self._secili_model_gorunurluk_degistir,
        )
        self.btn_s4_vis_toggle.pack(side="left", padx=(0, 6))
        self.btn_s4_model_sil = tk.Button(
            top_hdr_btns, text="🗑️ Modeli Sil", bg="#7f1d1d", activebackground="#991b1b",
            fg="#fecaca", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self._secili_modeli_sil,
        )
        self.btn_s4_model_sil.pack(side="left")
        ver_bar = tk.Frame(
            sag, bg="#0d1b2a", bd=1, relief="flat", highlightthickness=1,
            highlightbackground=BORDER, padx=10, pady=8,
        )
        ver_bar.pack(fill="x", pady=(0, 6))
        tk.Label(ver_bar, text="Model Sürümü:", bg="#0d1b2a", fg="white", font=("Segoe UI", 9, "bold")).pack(side="left")
        self.combo_s4_versiyon = ttk.Combobox(
            ver_bar, state="readonly", width=30, font=("Segoe UI", 9), style="Evren.TCombobox",
        )
        self.combo_s4_versiyon.pack(side="left", padx=(8, 10))
        self.combo_s4_versiyon.bind("<<ComboboxSelected>>", self._on_model_versiyon_combo_secildi)
        self.lbl_s4_ver_badge = tk.Label(
            ver_bar, text="v1.0.0", bg="#1e293b", fg=FG_CYAN,
            font=("Segoe UI", 8, "bold"), padx=8, pady=2,
        )
        self.lbl_s4_ver_badge.pack(side="left")
        self.btn_s4_ver_sil = tk.Button(
            ver_bar, text="🗑️ Sürümü Sil", bg="#3f1414", activebackground="#591c1c",
            fg="#fca5a5", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=8, pady=2,
            command=self._secili_model_versiyonunu_sil,
        )
        self.btn_s4_ver_sil.pack(side="right")
        self.btn_s4_finetune = tk.Button(
            ver_bar, text="🔁 Fine-Tune Et", bg="#d97706", activebackground="#b45309",
            fg="#040c17", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=2,
            command=self._model_surumunu_finetune_et,
        )
        self.btn_s4_finetune.pack(side="right", padx=(0, 6))
        self.s4_ver_pills_frame = tk.Frame(sag, bg=BG_KART)
        self.s4_ver_pills_frame.pack(fill="x", pady=(0, 10))
        self._s4_ver_pill_btns: List[tk.Button] = []
        kpi_row = tk.Frame(sag, bg=BG_KART)
        kpi_row.pack(fill="x", pady=(0, 12))
        kpi_row.columnconfigure((0, 1, 2, 3), weight=1, uniform="m_kpi")
        self.lbl_kpi_map50 = self._kart_metrik_yap(kpi_row, 0, "mAP@50", "%0.00", "#10b981")
        self.lbl_kpi_map5095 = self._kart_metrik_yap(kpi_row, 1, "mAP@50-95", "%0.00", FG_CYAN)
        self.lbl_kpi_f1 = self._kart_metrik_yap(kpi_row, 2, "F1-Score", "%0.00", "#f59e0b")
        self.lbl_kpi_size = self._kart_metrik_yap(kpi_row, 3, "Model Size", "- MB", "white")
        info_card = tk.Frame(
            sag, bg="#081421", bd=1, relief="flat", highlightthickness=1,
            highlightbackground=BORDER, padx=12, pady=10,
        )
        info_card.pack(fill="x", pady=(0, 12))
        info_card.columnconfigure((0, 1), weight=1)
        self.lbl_m_info_dataset = tk.Label(info_card, text="📦 Dataset: -", bg="#081421", fg="#cbd5e1", font=("Segoe UI", 8), anchor="w")
        self.lbl_m_info_dataset.grid(row=0, column=0, sticky="w", pady=2)
        self.lbl_m_info_epochs = tk.Label(info_card, text="🔄 Best Epoch: -", bg="#081421", fg="#cbd5e1", font=("Segoe UI", 8), anchor="w")
        self.lbl_m_info_epochs.grid(row=0, column=1, sticky="w", pady=2)
        self.lbl_m_info_duration = tk.Label(info_card, text="⏱️ Training Duration: -", bg="#081421", fg="#cbd5e1", font=("Segoe UI", 8), anchor="w")
        self.lbl_m_info_duration.grid(row=1, column=0, sticky="w", pady=2)
        self.lbl_m_info_arch = tk.Label(info_card, text="⚡ Architecture: -", bg="#081421", fg="#cbd5e1", font=("Segoe UI", 8), anchor="w")
        self.lbl_m_info_arch.grid(row=1, column=1, sticky="w", pady=2)
        act_card = tk.Frame(
            sag, bg="#0d233a", bd=1, relief="flat", highlightthickness=1,
            highlightbackground="#1e3a5f", padx=14, pady=12,
        )
        act_card.pack(fill="x", pady=(0, 10))
        tk.Label(
            act_card, text="İndirme Formatı:", bg="#0d233a", fg="white",
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        ttk.Combobox(
            act_card, textvariable=self.model_dl_format_var,
            values=("pytorch (.pt)", "onnx (.onnx)", "tensorrt (.engine)", "tflite (.tflite)"),
            state="readonly", width=18, font=("Segoe UI", 9), style="Evren.TCombobox",
        ).pack(side="left", padx=(8, 14))
        self.btn_s4_indir = tk.Button(
            act_card, text="📥 Modeli İndir (.pt)", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=16, pady=6, command=self._secili_model_versiyonunu_indir,
        )
        self.btn_s4_indir.pack(side="left", padx=(0, 8))
        self.btn_s4_tekrar_egit = tk.Button(
            act_card, text="🔁 Modeli Tekrar Eğit", bg="#d97706", activebackground="#f59e0b",
            fg="#05101d", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2",
            padx=16, pady=6, command=self._secili_model_versiyonunu_tekrar_egit,
        )
        self.btn_s4_tekrar_egit.pack(side="left")
        note_hdr = tk.Frame(sag, bg=BG_KART)
        note_hdr.pack(fill="x", pady=(4, 4))
        tk.Label(
            note_hdr, text="📋 Model Kartı & Parametreler",
            bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8, "bold"),
        ).pack(side="left")
        self.txt_model_card = tk.Text(
            sag, bg="#040e18", fg="#94a3b8", font=("Consolas", 8),
            wrap="word", relief="flat", bd=1, highlightthickness=1, highlightbackground=BORDER,
            padx=8, pady=6, height=6,
        )
        self.txt_model_card.pack(fill="both", expand=True)
    def _kart_metrik_yap(self, parent, col, title, initial_val, color):
        k = tk.Frame(parent, bg="#0a1826", bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER, padx=8, pady=8)
        k.grid(row=0, column=col, sticky="nsew", padx=3)
        tk.Label(k, text=title, bg="#0a1826", fg=FG_MUTED, font=("Segoe UI", 7, "bold")).pack()
        lbl_v = tk.Label(k, text=initial_val, bg="#0a1826", fg=color, font=("Segoe UI", 12, "bold"))
        lbl_v.pack(pady=(2, 0))
        return lbl_v
    def _deneyleri_tabloya_bas(self):
        for i in self.tree_experiments.get_children():
            self.tree_experiments.delete(i)
        search = self.exp_search_var.get().strip().lower()
        shown = []
        for e in self._experiments:
            if search:
                hay = f"{e.get('name', '')} {e.get('hypothesis', '')} {e.get('description', '')} {e.get('_project_name', '')}".lower()
                if search not in hay:
                    continue
            shown.append(e)
        grup_modu = self.exp_group_by_var.get() if hasattr(self, "exp_group_by_var") else "Proje Bazında"
        kategoriler: Dict[str, List[Dict[str, Any]]] = {}
        for e in shown:
            sm = e.get("summary_metrics") or {}
            run_cnt = e.get("run_count") or sm.get("total_runs") or 0
            if grup_modu == "Durum Bazında":
                if sm.get("best_mAP50") is not None:
                    kat = "✅ Tamamlanan Deneyler"
                elif run_cnt > 0:
                    kat = "🔥 Aktif / Koşumlu Deneyler"
                else:
                    kat = "🧪 Taslak / Koşumsuz"
            else:
                kat = f"📁 {e.get('_project_name') or 'Genel'}"
            kategoriler.setdefault(kat, []).append(e)
        for kat_ad, items in kategoriler.items():
            cat_iid = f"cat::{kat_ad}"
            self.tree_experiments.insert(
                "", "end", iid=cat_iid, text=f"{kat_ad} ({len(items)})",
                open=True, tags=("cat_hdr",),
            )
            for e in items:
                exp_iid = f"exp::{e['id']}"
                self.tree_experiments.insert(
                    cat_iid, "end", iid=exp_iid, text=f"🧪 {e.get('name', '-')}",
                    open=True, tags=("exp_node",),
                )
        if shown:
            target_eid = (
                self._selected_experiment_id
                if self._selected_experiment_id and any(x["id"] == self._selected_experiment_id for x in shown)
                else shown[0]["id"]
            )
            target_iid = f"exp::{target_eid}"
            if self.tree_experiments.exists(target_iid):
                self.tree_experiments.selection_set(target_iid)
                self.tree_experiments.see(target_iid)
            self._on_deney_secildi()
    def _on_deney_agaci_sag_tik(self, event):
        item = self.tree_experiments.identify_row(event.y)
        if not item:
            return
        self.tree_experiments.selection_set(item)
        menu = tk.Menu(self.dialog, tearoff=0, bg="#0b1728", fg="#f8fafc", activebackground="#0284c7")
        if item.startswith("run::"):
            rid = item[5:]
            run = next((r for r in getattr(self, "_experiment_runs", []) if r.get("id") == rid), None)
            if run and run.get("_deleted"):
                menu.add_command(label="🔍 Ayrıntılar & Parametreler", command=lambda r=run: self._kosum_ayrinti_penceresi(r))
                menu.add_command(label="🔁 Bu Modeli Tekrar Eğit", command=lambda r=run: self._kosumu_tekrar_egit(r))
                menu.add_separator()
                menu.add_command(label="🧹 Silindi Kaydını Listeden Kaldır", command=lambda r=run: self._silinen_kosum_kaydini_kaldir(r))
            else:
                if run and run.get("status") == "COMPLETED":
                    menu.add_command(label="📥 Bu Modeli İndir (.pt)", command=lambda r=run: self._kosum_modeli_indir_baslat(r))
                if run:
                    menu.add_command(label="🔍 Ayrıntılar & Parametreler", command=lambda r=run: self._kosum_ayrinti_penceresi(r))
                    menu.add_command(label="🔁 Bu Modeli Tekrar Eğit", command=lambda r=run: self._kosumu_tekrar_egit(r))
                    menu.add_separator()
                    menu.add_command(label="🗑️ Bu Modeli Sil", command=lambda r=run: self._deney_kosumu_sil(r))
        elif item.startswith("exp::"):
            menu.add_command(label="🏆 Kazanan Modeli İndir (.pt)", command=self._kazanan_kosum_modeli_indir)
            menu.add_command(label="🌐 Web'de Aç", command=self._secili_deneyi_webde_ac)
            menu.add_separator()
            menu.add_command(label="🗑️ Deneyi Sil", command=lambda eid=item[5:]: self._deney_sil(eid))
        if menu.index("end") is not None:
            menu.tk_popup(event.x_root, event.y_root)
    def _on_deney_secildi(self, _e=None):
        sel = self.tree_experiments.selection()
        if not sel or str(sel[0]).startswith("cat::"):
            return
        raw_id = str(sel[0])
        selected_run_id = None
        if raw_id.startswith("exp::"):
            eid = raw_id[5:]
        elif raw_id.startswith("run::"):
            selected_run_id = raw_id[5:]
            parent_iid = self.tree_experiments.parent(raw_id)
            eid = parent_iid[5:] if parent_iid.startswith("exp::") else raw_id[5:]
        else:
            eid = raw_id
        self._selected_run_id = selected_run_id
        if getattr(self, "_selected_experiment_id", None) == eid and selected_run_id and getattr(self, "_experiment_runs", None):
            if hasattr(self, "tree_exp_runs") and self.tree_exp_runs.exists(selected_run_id):
                self.tree_exp_runs.selection_set(selected_run_id)
            return
        self._selected_experiment_id = eid
        self._vs_sel_idx_a = 0
        self._vs_sel_idx_b = 1
        exp = next((x for x in self._experiments if x["id"] == eid), None)
        if exp:
            if hasattr(self, "lbl_secili_deney_baslik"):
                self.lbl_secili_deney_baslik.config(text=f"🧪  {exp.get('name', '-')}")
            if hasattr(self, "lbl_secili_deney_alt"):
                hip = exp.get("hypothesis") or exp.get("description") or "Açıklama belirtilmedi."
                p_name = exp.get("_project_name", "-")
                self.lbl_secili_deney_alt.config(text=f"Proje: {p_name}  ·  Hipotez: {hip}")
        def _w():
            try:
                runs = self.client.get_experiment_runs(eid)
                metrics_map: Dict[str, List[Dict[str, Any]]] = {}
                lock = threading.Lock()
                def _fetch_m(rid: str):
                    try:
                        m = self.client.get_training_metrics(rid)
                        with lock:
                            metrics_map[rid] = m
                    except Exception:
                        pass
                m_threads = [
                    threading.Thread(target=_fetch_m, args=(r["id"],), daemon=True)
                    for r in runs[:6] if r.get("id")
                ]
                for t in m_threads:
                    t.start()
                for t in m_threads:
                    t.join(timeout=8.0)
                def _u():
                    if not self.dialog.winfo_exists() or self._selected_experiment_id != eid:
                        return
                    merged_runs = list(runs or [])
                    mevcut_idler = {str(x.get("id")) for x in merged_runs if x.get("id")}
                    for del_r in (getattr(self, "_deleted_exp_runs", {}).get(eid, []) or []):
                        del_copy = dict(del_r)
                        del_copy["_deleted"] = True
                        del_id = str(del_copy.get("id") or "")
                        if del_id and del_id not in mevcut_idler:
                            merged_runs.append(del_copy)
                            mevcut_idler.add(del_id)
                            ep_cache = del_copy.get("_epoch_metrics")
                            if isinstance(ep_cache, list) and del_id not in metrics_map:
                                metrics_map[del_id] = ep_cache
                    self._experiment_runs = merged_runs
                    self._exp_run_metrics = metrics_map
                    self._kosumlari_tabloya_bas()
                    self._deney_istatistiklerini_guncelle()
                    self._deney_grafiklerini_ciz()
                self.dialog.after(0, _u)
            except Exception as exc:
                self._log_ekle(f"Deney koşumları alınamadı: {exc}")
        threading.Thread(target=_w, daemon=True).start()
    def _kosum_indir_by_id(self, rid: str):
        run = next((r for r in getattr(self, "_experiment_runs", []) if r.get("id") == rid), None)
        if run:
            self._kosum_modeli_indir_baslat(run)
        else:
            if hasattr(self, "tree_exp_runs"):
                self.tree_exp_runs.selection_set(rid)
            self._secili_kosum_modeli_indir()
    def _deney_istatistiklerini_guncelle(self):
        runs = self._experiment_runs
        if not runs:
            if hasattr(self, "lbl_winner_name"):
                self.lbl_winner_name.config(text="Henüz Model Eğitilmedi")
            if hasattr(self, "lbl_win_map50"):
                self.lbl_win_map50.config(text="🎯 mAP@50: -")
            if hasattr(self, "lbl_win_map5095"):
                self.lbl_win_map5095.config(text="📈 mAP@50-95: -")
            if hasattr(self, "lbl_win_f1"):
                self.lbl_win_f1.config(text="⭐ F1-Score: -")
            if hasattr(self, "lbl_win_pr"):
                self.lbl_win_pr.config(text="🎯 Precision: - · Recall: -")
            if hasattr(self, "lbl_win_arch"):
                self.lbl_win_arch.config(text="⚡ Architecture: -")
            if hasattr(self, "lbl_win_durum"):
                self.lbl_win_durum.config(text="⏳ Koşum Yok")
            if getattr(self, "btn_win_indir", None) and self.btn_win_indir.winfo_exists():
                self.btn_win_indir.config(state="disabled", text="⏳ Model Yok", bg="#1e293b", fg="#64748b")
            if getattr(self, "btn_hdr_win_indir", None) and self.btn_hdr_win_indir.winfo_exists():
                self.btn_hdr_win_indir.config(state="disabled", bg="#1e293b", fg="#64748b")
            if hasattr(self, "frame_natural_summary"):
                for w in self.frame_natural_summary.winfo_children():
                    w.destroy()
                tk.Label(
                    self.frame_natural_summary,
                    text="Bu deney için henüz bir model eğitimi tamamlanmamış.",
                    bg=BG_KART, fg="#94a3b8", font=("Segoe UI", 9),
                ).pack(anchor="w", padx=12, pady=10)
            if hasattr(self, "frame_vs_cards"):
                for w in self.frame_vs_cards.winfo_children():
                    w.destroy()
                tk.Label(
                    self.frame_vs_cards,
                    text="Kıyaslama için bu deneyde en az 2 model eğitilmiş olmalıdır.",
                    bg=BG_KART, fg="#94a3b8", font=("Segoe UI", 9),
                ).pack(anchor="w", padx=12, pady=10)
            return
        def _num(val):
            try:
                v = float(val)
                return v * 100.0 if v <= 1.0 else v
            except Exception:
                return None
        skorlu = []
        for r in runs:
            fm = r.get("final_metrics") or r.get("metrics") or {}
            if not fm and r.get("id") in getattr(self, "_exp_run_metrics", {}):
                m_list = self._exp_run_metrics.get(r["id"]) or []
                if m_list:
                    fm = m_list[-1]
            m50 = _num(fm.get("mAP50") or fm.get("mAP_50") or fm.get("map50") or fm.get("map_50"))
            m5095 = _num(fm.get("mAP50_95") or fm.get("mAP_50_95") or fm.get("map50_95") or fm.get("map_50_95"))
            prec = _num(fm.get("precision") or fm.get("prec"))
            rec = _num(fm.get("recall") or fm.get("rec"))
            f1_val = self._calc_f1(prec, rec, fm.get("f1") or fm.get("f1_score"))
            hp = r.get("hyperparams") or {}
            ad = hp.get("run_name") or r.get("architecture") or r.get("id", "-")[:8]
            skorlu.append((r, ad, fm, hp, m50, m5095, prec, rec, f1_val))
        def _calc_model_score(item):
            m50 = item[4] or 0.0
            m95 = item[5] or 0.0
            prec = item[6] or 0.0
            rec = item[7] or 0.0
            f1 = item[8] or 0.0
            return (m50 * 0.35) + (m95 * 0.25) + (f1 * 0.20) + (prec * 0.10) + (rec * 0.10)
        tamamlanan = [x for x in skorlu if x[4] is not None]
        tamamlanan_sirali = sorted(tamamlanan, key=_calc_model_score, reverse=True)
        aktif_tamamlanan = [x for x in tamamlanan_sirali if not x[0].get("_deleted")]
        en_iyi = aktif_tamamlanan[0] if aktif_tamamlanan else None
        hepsi_silindi = bool(tamamlanan_sirali and not aktif_tamamlanan) or (bool(runs) and all(r.get("_deleted") for r in runs))
        if hasattr(self, "lbl_winner_name"):
            if en_iyi:
                r_win, ad_win, fm_win, hp_win, m50_win, m95_win, prec_win, rec_win, f1_win = en_iyi
                self.lbl_winner_name.config(text=f"🏆 {ad_win} (YOLO {r_win.get('architecture', '-')})")
                if hasattr(self, "lbl_win_map50"):
                    self.lbl_win_map50.config(text=f"🎯 mAP@50: %{m50_win:.2f}")
                if hasattr(self, "lbl_win_map5095"):
                    m95_str = f"%{m95_win:.2f}" if m95_win is not None else "-"
                    self.lbl_win_map5095.config(text=f"📈 mAP@50-95: {m95_str}")
                if hasattr(self, "lbl_win_f1"):
                    f1_str = f"%{f1_win:.2f}" if f1_win is not None else "-"
                    self.lbl_win_f1.config(text=f"⭐ F1-Score: {f1_str}")
                if hasattr(self, "lbl_win_pr"):
                    p_str = f"%{prec_win:.2f}" if prec_win is not None else "-"
                    r_str = f"%{rec_win:.2f}" if rec_win is not None else "-"
                    self.lbl_win_pr.config(text=f"🎯 Precision: {p_str} · Recall: {r_str}")
                if hasattr(self, "lbl_win_arch"):
                    self.lbl_win_arch.config(text=f"⚡ Architecture: YOLO {r_win.get('architecture', '-')}")
                if hasattr(self, "lbl_win_durum"):
                    self.lbl_win_durum.config(text="✅ Tamamlandı")
                if getattr(self, "btn_win_indir", None) and self.btn_win_indir.winfo_exists():
                    self.btn_win_indir.config(state="normal", text="📥 İndir (.pt)", bg="#d97706", fg="#040c17")
                if getattr(self, "btn_hdr_win_indir", None) and self.btn_hdr_win_indir.winfo_exists():
                    self.btn_hdr_win_indir.config(state="normal", text="📥 Kazanan Modeli İndir (.pt)", bg="#059669", fg="white")
            elif hepsi_silindi:
                self.lbl_winner_name.config(text="❌ Tüm Modeller Silindi")
                if hasattr(self, "lbl_win_map50"):
                    self.lbl_win_map50.config(text="🎯 mAP@50: -")
                if hasattr(self, "lbl_win_map5095"):
                    self.lbl_win_map5095.config(text="📈 mAP@50-95: -")
                if hasattr(self, "lbl_win_f1"):
                    self.lbl_win_f1.config(text="⭐ F1-Score: -")
                if hasattr(self, "lbl_win_pr"):
                    self.lbl_win_pr.config(text="🎯 Precision: - · Recall: -")
                if hasattr(self, "lbl_win_arch"):
                    self.lbl_win_arch.config(text=f"⚡ Architecture: YOLO {runs[0].get('architecture', '-')}")
                if hasattr(self, "lbl_win_durum"):
                    self.lbl_win_durum.config(text="❌ Tümü Silindi")
                if getattr(self, "btn_win_indir", None) and self.btn_win_indir.winfo_exists():
                    self.btn_win_indir.config(state="disabled", text="❌ Tüm Modeller Silindi", bg="#1e293b", fg="#64748b")
                if getattr(self, "btn_hdr_win_indir", None) and self.btn_hdr_win_indir.winfo_exists():
                    self.btn_hdr_win_indir.config(state="disabled", text="📥 Kazanan Modeli İndir (.pt)", bg="#1e293b", fg="#64748b")
            else:
                self.lbl_winner_name.config(text=f"⏳ {len(runs)} Koşum Devam Ediyor / Bekliyor")
                if hasattr(self, "lbl_win_map50"):
                    self.lbl_win_map50.config(text="🎯 mAP@50: Hesaplanıyor...")
                if hasattr(self, "lbl_win_map5095"):
                    self.lbl_win_map5095.config(text="📈 mAP@50-95: -")
                if hasattr(self, "lbl_win_f1"):
                    self.lbl_win_f1.config(text="⭐ F1-Score: -")
                if hasattr(self, "lbl_win_pr"):
                    self.lbl_win_pr.config(text="🎯 Precision: - · Recall: -")
                if hasattr(self, "lbl_win_arch"):
                    self.lbl_win_arch.config(text=f"⚡ Architecture: YOLO {runs[0].get('architecture', '-')}")
                if hasattr(self, "lbl_win_durum"):
                    self.lbl_win_durum.config(text="⏳ Devam Ediyor")
                if getattr(self, "btn_win_indir", None) and self.btn_win_indir.winfo_exists():
                    self.btn_win_indir.config(state="disabled", text="⏳ Tamamlanan Yok", bg="#1e293b", fg="#64748b")
                if getattr(self, "btn_hdr_win_indir", None) and self.btn_hdr_win_indir.winfo_exists():
                    self.btn_hdr_win_indir.config(state="disabled", bg="#1e293b", fg="#64748b")
        hp_keys = set()
        for x in skorlu:
            hp = x[3]
            hp_keys.update(k for k in hp.keys() if k != "run_name")
        farkli_hp = []
        for k in sorted(hp_keys):
            degerler = [x[3].get(k) for x in skorlu]
            if len({json.dumps(v, sort_keys=True, default=str) for v in degerler}) > 1:
                farkli_hp.append((k, degerler))
        self._ciz_birebir_vs_paneli(tamamlanan_sirali, farkli_hp, en_iyi)
    def _ciz_birebir_vs_paneli(self, tamamlanan_sirali, farkli_hp, en_iyi=None):
        if not hasattr(self, "frame_vs_cards"):
            return
        for w in self.frame_vs_cards.winfo_children():
            w.destroy()
        fvs = self.frame_vs_cards
        if len(tamamlanan_sirali) < 2:
            no_data_f = tk.Frame(fvs, bg=BG_KART, padx=16, pady=24)
            no_data_f.pack(fill="x")
            tk.Label(
                no_data_f, text="🥊  Birebir Model Karşılaştırması (VS)",
                bg=BG_KART, fg="#f59e0b", font=("Segoe UI", 11, "bold"),
            ).pack(anchor="w", pady=(0, 6))
            tk.Label(
                no_data_f,
                text="Birebir kıyaslama (VS) için bu deneyde en az 2 modelin eğitiminin tamamlanmış olması gerekmektedir.\nŞu anda tamamlanan model sayısı yetersizdir.",
                bg=BG_KART, fg="#94a3b8", font=("Segoe UI", 9), justify="left",
            ).pack(anchor="w")
            return
        def _calc_model_score(item):
            m50 = item[4] or 0.0
            m95 = item[5] or 0.0
            prec = item[6] or 0.0
            rec = item[7] or 0.0
            f1 = item[8] or 0.0
            return (m50 * 0.35) + (m95 * 0.25) + (f1 * 0.20) + (prec * 0.10) + (rec * 0.10)
        toplam_modeller = len(tamamlanan_sirali)
        if not hasattr(self, "_vs_sel_idx_a") or self._vs_sel_idx_a >= toplam_modeller:
            self._vs_sel_idx_a = 0
        if not hasattr(self, "_vs_sel_idx_b") or self._vs_sel_idx_b >= toplam_modeller:
            self._vs_sel_idx_b = 1
        if self._vs_sel_idx_a == self._vs_sel_idx_b and toplam_modeller > 1:
            self._vs_sel_idx_b = 1 if self._vs_sel_idx_a == 0 else 0
        top_hdr = tk.Frame(fvs, bg=BG_KART)
        top_hdr.pack(fill="x", padx=8, pady=(2, 8))
        tk.Label(
            top_hdr, text="🥊  Birebir Model Kıyaslaması (VS)",
            bg=BG_KART, fg="#f59e0b", font=("Segoe UI", 11, "bold"),
        ).pack(side="left")
        is_top2 = (self._vs_sel_idx_a == 0 and self._vs_sel_idx_b == 1)
        rozet_txt = f"🎯 {toplam_modeller} Model Arasından En Başarılı İlk İkisi Kıyaslanıyor (1. vs 2.)" if is_top2 else f"🔍 Özel Eşleşme ({toplam_modeller} Model İçinden)"
        tk.Label(
            top_hdr, text=rozet_txt,
            bg="#0f2942" if is_top2 else "#1e1b4b",
            fg="#38bdf8" if is_top2 else "#a5b4fc",
            font=("Segoe UI", 8, "bold"),
            padx=8, pady=3, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#0284c7" if is_top2 else "#4338ca",
        ).pack(side="left", padx=(12, 0))
        if toplam_modeller >= 3:
            sel_bar = tk.Frame(fvs, bg="#081726", padx=10, pady=6, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
            sel_bar.pack(fill="x", padx=8, pady=(0, 10))
            tk.Label(sel_bar, text="Kıyaslanan Modeller:", bg="#081726", fg="#94a3b8", font=("Segoe UI", 8, "bold")).pack(side="left", padx=(0, 8))
            ops = [
                f"#{i+1} {'[SİLİNDİ] ' if item[0].get('_deleted') else ''}{item[1]} (mAP50: %{(item[4] or 0.0):.2f})"
                for i, item in enumerate(tamamlanan_sirali)
            ]
            var_a = tk.StringVar(value=ops[self._vs_sel_idx_a])
            var_b = tk.StringVar(value=ops[self._vs_sel_idx_b])
            def _on_a_degisti(_e=None):
                val = var_a.get()
                idx = next((i for i, op in enumerate(ops) if op == val), 0)
                self._vs_sel_idx_a = idx
                self._ciz_birebir_vs_paneli(tamamlanan_sirali, farkli_hp, en_iyi)
            def _on_b_degisti(_e=None):
                val = var_b.get()
                idx = next((i for i, op in enumerate(ops) if op == val), 1)
                self._vs_sel_idx_b = idx
                self._ciz_birebir_vs_paneli(tamamlanan_sirali, farkli_hp, en_iyi)
            cb_a = ttk.Combobox(sel_bar, values=ops, textvariable=var_a, state="readonly", width=30)
            cb_a.pack(side="left", padx=(0, 6))
            cb_a.bind("<<ComboboxSelected>>", _on_a_degisti)
            tk.Label(sel_bar, text="vs", bg="#081726", fg="#f59e0b", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
            cb_b = ttk.Combobox(sel_bar, values=ops, textvariable=var_b, state="readonly", width=30)
            cb_b.pack(side="left", padx=(0, 8))
            cb_b.bind("<<ComboboxSelected>>", _on_b_degisti)
            def _reset_top2():
                self._vs_sel_idx_a = 0
                self._vs_sel_idx_b = 1
                self._ciz_birebir_vs_paneli(tamamlanan_sirali, farkli_hp, en_iyi)
            tk.Button(
                sel_bar, text="⚡ En İyi İlk 2'ye Dön",
                bg="#1e293b", fg="#38bdf8", activebackground="#0284c7", activeforeground="white",
                font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=8, pady=2,
                command=_reset_top2,
            ).pack(side="right")
        itemA = tamamlanan_sirali[self._vs_sel_idx_a]
        itemB = tamamlanan_sirali[self._vs_sel_idx_b]
        rA, adA, fmA, hpA, m50A, m95A, precA, recA, f1A = itemA
        rB, adB, fmB, hpB, m50B, m95B, precB, recB, f1B = itemB
        vs_diff_keys = set()
        for k in set(list((hpA or {}).keys()) + list((hpB or {}).keys())):
            if str((hpA or {}).get(k)) != str((hpB or {}).get(k)):
                vs_diff_keys.add(k)
        self._vs_aktif_farkli_hp = vs_diff_keys
        skorA = _calc_model_score(itemA)
        skorB = _calc_model_score(itemB)
        metrik_tanimlari = [
            ("mAP@50", "Genel Tespit Başarısı", m50A, m50B, "🎯",
             "Modelin hedef nesneleri doğru yakalama ve tespit etme başarısı."),
            ("Precision", "Kesinlik (Doğruluk)", precA, precB, "🔍",
             "Tespit edilen hedeflerin güvenilirliği. Yüksek olması yanlış pozitif (sahte alarm) oranını düşürür."),
            ("Recall", "Yakalama Oranı", recA, recB, "👁️",
             "Görseldeki tüm gerçek hedeflerin ne kadarının yakalandığı. Yüksek olması hedef kaçırmayı engeller."),
            ("F1-Score", "Harmonik Denge", f1A, f1B, "⭐",
             "Precision ve Recall dengesi. Modelin hem sahte üretmeme hem de kaçırmama dengesini ifade eder."),
            ("mAP@50-95", "Kutu Sıkılığı (IoU)", m95A, m95B, "📈",
             "Farklı IoU eşiklerinde kutuların hedef sınırlarına ne kadar milimetrik oturduğunun ölçüsü."),
        ]
        analizler = []
        zaferA = 0
        zaferB = 0
        for ad_m, kisa_tanim, vA, vB, ikon, aciklama in metrik_tanimlari:
            vA_num = vA if vA is not None else 0.0
            vB_num = vB if vB is not None else 0.0
            fark = vA_num - vB_num
            abs_fark = abs(fark)
            if fark > 0.05:
                kazanan = "A"
                zaferA += 1
            elif fark < -0.05:
                kazanan = "B"
                zaferB += 1
            else:
                kazanan = "TIE"
            analizler.append({
                "ad": ad_m,
                "tanim": kisa_tanim,
                "vA": vA,
                "vB": vB,
                "fark": fark,
                "abs_fark": abs_fark,
                "kazanan": kazanan,
                "ikon": ikon,
                "aciklama": aciklama,
            })
        if skorA >= skorB:
            genel_kazanan = "A"
            kazanan_skor = skorA
            zafer_kazanan = zaferA
        else:
            genel_kazanan = "B"
            kazanan_skor = skorB
            zafer_kazanan = zaferB
        skor_farki = abs(skorA - skorB)
        shortA = self._get_model_short_diff_name(itemA, itemB)
        shortB = self._get_model_short_diff_name(itemB, itemA)
        kazanan_kisa = shortA if genel_kazanan == "A" else shortB
        vs_row = tk.Frame(fvs, bg=BG_KART)
        vs_row.pack(fill="x", padx=8, pady=(0, 10))
        vs_row.columnconfigure(0, weight=1, uniform="vs_main")
        vs_row.columnconfigure(1, weight=0)
        vs_row.columnconfigure(2, weight=1, uniform="vs_main")
        def _kare_ikon_buton(parent, text, bg, hover_bg, fg, border_c, cmd, enabled=True):
            clean_text = str(text).replace("\ufe0f", "").replace("\ufe0e", "").strip()
            box = tk.Frame(
                parent, width=30, height=30, bg=bg,
                highlightthickness=1, highlightbackground=border_c,
                cursor="hand2" if enabled else "arrow",
            )
            box.pack_propagate(False)
            lbl = tk.Label(
                box, text=clean_text, bg=bg, fg=fg,
                font=("Segoe UI Emoji", 10),
                bd=0, padx=0, pady=0, anchor="center",
                cursor="hand2" if enabled else "arrow",
            )
            lbl.place(relx=0.5, rely=0.5, anchor="center")
            if enabled:
                def _enter(_e):
                    box.config(bg=hover_bg)
                    lbl.config(bg=hover_bg)
                def _leave(_e):
                    box.config(bg=bg)
                    lbl.config(bg=bg)
                def _click(_e):
                    if cmd:
                        cmd()
                for w in (box, lbl):
                    w.bind("<Enter>", _enter)
                    w.bind("<Leave>", _leave)
                    w.bind("<Button-1>", _click)
            return box
        def _kisa_tarih_cikar(run_obj: Dict[str, Any]) -> str:
            ham = run_obj.get("created_at") or run_obj.get("started_at") or run_obj.get("completed_at")
            if not ham:
                return ""
            s = str(ham).strip()
            if not s or s in ("-", "None", "null"):
                return ""
            try:
                if s.replace(".", "", 1).isdigit():
                    return time.strftime("%Y-%m-%d", time.localtime(float(s)))
                s_clean = s.replace("T", " ").split(".")[0].replace("Z", "").strip()
                if len(s_clean) >= 10 and s_clean[4] == "-" and s_clean[7] == "-":
                    return s_clean[:10]
                return s_clean[:10]
            except Exception:
                return ""
        def _ciz_model_karti(parent, item, is_A):
            r, ad, fm, hp, m50, m95, prec, rec, f1 = item
            r_zengin = self._run_bilgisi_zenginlestir(r, getattr(self, "_selected_experiment_id", None))
            is_deleted = bool(r_zengin.get("_deleted"))
            is_winner = (genel_kazanan == ("A" if is_A else "B"))
            skor_val = skorA if is_A else skorB
            sira_no = self._vs_sel_idx_a + 1 if is_A else self._vs_sel_idx_b + 1
            short_tag = shortA if is_A else shortB
            short_tag_disp = (short_tag[:13] + "…") if len(short_tag) > 14 else short_tag
            if is_deleted:
                bg_c = "#161b24"
                bd_c = "#4b5563"
            else:
                bg_c = "#062217" if is_winner else "#071f33"
                bd_c = "#10b981" if is_winner else "#0284c7"
            card = tk.Frame(
                parent, bg=bg_c, bd=1, relief="flat",
                highlightthickness=1, highlightbackground=bd_c, padx=8, pady=6,
            )
            ust = tk.Frame(card, bg=bg_c)
            ust.pack(fill="x", pady=(0, 3))
            if is_deleted:
                rozet_txt = f"❌ SİLİNDİ · {short_tag_disp}"
                r_bg, r_fg, r_bd = "#2a0a0e", "#ef4444", "#dc2626"
            elif is_winner:
                rozet_txt = f"🏆 #{sira_no} ŞAMPİYON · {short_tag_disp} (%{skor_val:.1f})"
                r_bg, r_fg, r_bd = "#0f2b20", "#34d399", "#10b981"
            else:
                rozet_txt = f"🥈 #{sira_no} ADAY · {short_tag_disp} (%{skor_val:.1f})"
                r_bg, r_fg, r_bd = "#0f2842", "#38bdf8", "#0284c7"
            tk.Label(
                ust, text=rozet_txt,
                bg=r_bg, fg=r_fg,
                font=("Segoe UI", 8, "bold"), padx=6, pady=2, bd=1, relief="flat",
                highlightthickness=1, highlightbackground=r_bd,
            ).pack(side="left", padx=(0, 6))
            act_box = tk.Frame(ust, bg=bg_c)
            act_box.pack(side="right")
            if is_deleted:
                btn_dl_sq = _kare_ikon_buton(
                    act_box, text="🔁",
                    bg="#2a1f05",
                    hover_bg="#d97706",
                    fg="#fbbf24",
                    border_c="#d97706",
                    cmd=lambda run_item=r_zengin: self._kosumu_tekrar_egit(run_item),
                    enabled=True,
                )
            else:
                btn_dl_sq = _kare_ikon_buton(
                    act_box, text="📥",
                    bg="#063020" if is_winner else "#0a2a47",
                    hover_bg="#059669" if is_winner else "#0284c7",
                    fg="#34d399" if is_winner else "#38bdf8",
                    border_c="#10b981" if is_winner else "#0284c7",
                    cmd=lambda rid=r_zengin["id"]: self._kosum_indir_by_id(rid),
                    enabled=True,
                )
            btn_dl_sq.pack(side="left", padx=(0, 6))
            btn_info_sq = _kare_ikon_buton(
                act_box, text="🔍",
                bg="#1f2937" if is_deleted else "#0f2942",
                hover_bg="#334155" if is_deleted else "#0284c7",
                fg="#e2e8f0" if is_deleted else "#38bdf8",
                border_c="#64748b" if is_deleted else "#0284c7",
                cmd=lambda run_item=r_zengin: self._kosum_ayrinti_penceresi(run_item, karsilastirilan_parametreler=vs_diff_keys),
                enabled=True,
            )
            btn_info_sq.pack(side="left", padx=(0, 6))
            btn_del_sq = _kare_ikon_buton(
                act_box, text="🗑️",
                bg="#1f2937" if is_deleted else "#3b111a",
                hover_bg="#dc2626",
                fg="#4b5563" if is_deleted else "#f87171",
                border_c="#374151" if is_deleted else "#ef4444",
                cmd=lambda run_item=r_zengin: self._deney_kosumu_sil(run_item),
                enabled=(not is_deleted),
            )
            btn_del_sq.pack(side="left")
            tk.Label(
                card, text=ad, bg=bg_c,
                fg="#9ca3af" if is_deleted else "#ffffff",
                font=("Segoe UI", 9, "bold"), anchor="w",
            ).pack(fill="x", pady=(2, 1))
            tk.Label(
                card,
                text=f"Mimari: YOLO {r_zengin.get('architecture', '-')}  ·  Epoch: {hp.get('epochs', '-')}  ·  Batch: {hp.get('batch', '-')}",
                bg=bg_c,
                fg="#6b7280" if is_deleted else "#94a3b8",
                font=("Segoe UI", 7), anchor="w",
            ).pack(fill="x", pady=(0, 4))
            grid_f = tk.Frame(card, bg=bg_c)
            grid_f.pack(fill="x", pady=(0, 2))
            grid_f.columnconfigure(0, weight=1, uniform="tile_col")
            grid_f.columnconfigure(1, weight=1, uniform="tile_col")
            grid_f.rowconfigure(0, weight=1, uniform="tile_row")
            grid_f.rowconfigure(1, weight=1, uniform="tile_row")
            grid_f.rowconfigure(2, weight=1, uniform="tile_row")
            for idx_m, m in enumerate(analizler):
                val = m["vA"] if is_A else m["vB"]
                is_metric_better = (m["kazanan"] == ("A" if is_A else "B"))
                val_txt = f"%{val:.2f}" if val is not None else "-"
                if is_deleted:
                    tile = tk.Frame(
                        grid_f, bg="#1c222d",
                        bd=1, relief="solid",
                        highlightthickness=1, highlightbackground="#374151",
                        padx=7, pady=3,
                    )
                    t_hdr = tk.Frame(tile, bg="#1c222d")
                    t_hdr.pack(fill="x")
                    tk.Label(t_hdr, text=f"{m['ikon']} {m['ad']}", bg="#1c222d", fg="#6b7280", font=("Segoe UI", 8, "bold")).pack(side="left")
                    tk.Label(tile, text=val_txt, bg="#1c222d", fg="#9ca3af", font=("Segoe UI", 11, "bold"), anchor="w").pack(fill="x", pady=(1, 0))
                    fark_txt = (
                        f"+%{m['abs_fark']:.2f} fark" if is_metric_better
                        else (f"-%{m['abs_fark']:.2f} geride" if m["abs_fark"] > 0.05 else "═ Eşit")
                    )
                    tk.Label(tile, text=fark_txt, bg="#1c222d", fg="#6b7280", font=("Segoe UI", 7), anchor="w").pack(fill="x")
                elif is_metric_better:
                    tile_bg = "#0a2a1e" if is_winner else "#0e263c"
                    tile = tk.Frame(
                        grid_f, bg=tile_bg,
                        bd=1, relief="solid",
                        highlightthickness=2, highlightbackground="#ffffff",
                        padx=7, pady=3,
                    )
                    t_hdr = tk.Frame(tile, bg=tile_bg)
                    t_hdr.pack(fill="x")
                    tk.Label(t_hdr, text=f"{m['ikon']} {m['ad']}", bg=tile_bg, fg="#34d399", font=("Segoe UI", 8, "bold")).pack(side="left")
                    tk.Label(t_hdr, text="★ DAHA İYİ", bg="#ffffff", fg="#04121e", font=("Segoe UI", 7, "bold"), padx=4, pady=0).pack(side="right")
                    tk.Label(tile, text=val_txt, bg=tile_bg, fg="#ffffff", font=("Segoe UI", 11, "bold"), anchor="w").pack(fill="x", pady=(1, 0))
                    tk.Label(tile, text=f"+%{m['abs_fark']:.2f} fark", bg=tile_bg, fg="#a7f3d0", font=("Segoe UI", 7), anchor="w").pack(fill="x")
                else:
                    tile = tk.Frame(
                        grid_f, bg="#0b1d30",
                        bd=1, relief="solid",
                        highlightthickness=2, highlightbackground="#1e3a5f",
                        padx=7, pady=3,
                    )
                    t_hdr = tk.Frame(tile, bg="#0b1d30")
                    t_hdr.pack(fill="x")
                    tk.Label(t_hdr, text=f"{m['ikon']} {m['ad']}", bg="#0b1d30", fg="#38bdf8", font=("Segoe UI", 8, "bold")).pack(side="left")
                    tk.Label(tile, text=val_txt, bg="#0b1d30", fg="#ffffff", font=("Segoe UI", 11, "bold"), anchor="w").pack(fill="x", pady=(1, 0))
                    fark_txt = f"-%{m['abs_fark']:.2f} geride" if m["abs_fark"] > 0.05 else "═ Eşit"
                    tk.Label(tile, text=fark_txt, bg="#0b1d30", fg="#94a3b8", font=("Segoe UI", 7), anchor="w").pack(fill="x")
                r_pos = idx_m // 2
                c_pos = idx_m % 2
                tile.grid(row=r_pos, column=c_pos, sticky="nsew", padx=3, pady=2)
            kisa_trh = _kisa_tarih_cikar(r_zengin)
            ds_nm = str(r_zengin.get("dataset_name") or "").strip()
            ds_kisa = (ds_nm[:16] + "…") if len(ds_nm) > 17 else ds_nm
            if kisa_trh:
                bilgi_orta = f"🕒 {kisa_trh}"
            elif ds_kisa and ds_kisa != "-":
                bilgi_orta = f"📁 {ds_kisa}"
            else:
                bilgi_orta = "📋 Hiperparametreler"
            if is_deleted:
                t6_bg, t6_bd, t6_hdr_fg, t6_val_fg, t6_act_fg = "#1c222d", "#4b5563", "#9ca3af", "#cbd5e1", "#f59e0b"
            else:
                t6_bg = "#08291d" if is_winner else "#0a2033"
                t6_bd = "#10b981" if is_winner else "#0284c7"
                t6_hdr_fg = "#34d399" if is_winner else "#38bdf8"
                t6_val_fg = "#ffffff"
                t6_act_fg = t6_hdr_fg
            tile6 = tk.Frame(
                grid_f, bg=t6_bg, bd=1, relief="solid",
                highlightthickness=1 if is_deleted else 2, highlightbackground=t6_bd,
                padx=7, pady=3, cursor="hand2",
            )
            t6_hdr = tk.Frame(tile6, bg=t6_bg, cursor="hand2")
            t6_hdr.pack(fill="x")
            l6_1 = tk.Label(t6_hdr, text="📅 Eğitim Bilgisi", bg=t6_bg, fg=t6_hdr_fg, font=("Segoe UI", 8, "bold"), cursor="hand2")
            l6_1.pack(side="left")
            l6_2 = tk.Label(tile6, text=bilgi_orta, bg=t6_bg, fg=t6_val_fg, font=("Segoe UI", 10, "bold"), anchor="w", cursor="hand2")
            l6_2.pack(fill="x", pady=(2, 0))
            l6_3 = tk.Label(tile6, text="🔍 Parametreleri Gör →", bg=t6_bg, fg=t6_act_fg, font=("Segoe UI", 7, "bold"), anchor="w", cursor="hand2")
            l6_3.pack(fill="x")
            def _ac_detay(_e=None, run_item=r_zengin):
                self._kosum_ayrinti_penceresi(run_item, karsilastirilan_parametreler=vs_diff_keys)
            for w6 in (tile6, t6_hdr, l6_1, l6_2, l6_3):
                w6.bind("<Button-1>", _ac_detay)
            tile6.grid(row=2, column=1, sticky="nsew", padx=3, pady=2)
            if is_deleted:
                stamp = tk.Frame(
                    grid_f, bg="#26090d",
                    highlightthickness=2, highlightbackground="#ef4444",
                    padx=16, pady=5,
                )
                tk.Label(
                    stamp, text="❌  SİLİNDİ",
                    bg="#26090d", fg="#ef4444",
                    font=("Segoe UI", 14, "bold"),
                ).pack()
                stamp.place(relx=0.5, rely=0.48, anchor="center")
            return card
        cA = _ciz_model_karti(vs_row, itemA, is_A=True)
        cA.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        vs_mid = tk.Frame(vs_row, bg=BG_KART, padx=4)
        vs_mid.grid(row=0, column=1, sticky="ns", padx=2)
        tk.Label(vs_mid, text="⚔️", bg=BG_KART, fg="#f59e0b", font=("Segoe UI Emoji", 18)).pack(pady=(10, 0))
        tk.Label(vs_mid, text="VS", bg=BG_KART, fg="#f59e0b", font=("Segoe UI", 14, "bold")).pack()
        skor_box = tk.Frame(vs_mid, bg="#0d1f33", padx=6, pady=4, bd=1, relief="flat", highlightthickness=1, highlightbackground="#0284c7")
        skor_box.pack(pady=4)
        tk.Label(skor_box, text=f"{zaferA} — {zaferB}", bg="#0d1f33", fg="#fbbf24", font=("Segoe UI", 12, "bold")).pack()
        tk.Label(skor_box, text="Zafer Skoru", bg="#0d1f33", fg="#94a3b8", font=("Segoe UI", 7)).pack()
        puan_box = tk.Frame(vs_mid, bg="#071321")
        puan_box.pack(pady=(2, 0))
        tk.Label(puan_box, text=f"%{skorA:.1f} vs %{skorB:.1f}", bg="#071321", fg="#38bdf8", font=("Segoe UI", 8, "bold")).pack()
        tk.Label(puan_box, text="Ağırlıklı Puan", bg="#071321", fg="#64748b", font=("Segoe UI", 7)).pack()
        cB = _ciz_model_karti(vs_row, itemB, is_A=False)
        cB.grid(row=0, column=2, sticky="nsew", padx=(4, 0))
        eval_box = tk.Frame(
            fvs, bg="#071829", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1e3a5f", padx=14, pady=10,
        )
        eval_box.pack(fill="x", padx=8, pady=(0, 6))
        hdr_eval = tk.Frame(eval_box, bg="#071829")
        hdr_eval.pack(fill="x", pady=(0, 6))
        tk.Label(
            hdr_eval, text="⚖️  Birebir Kıyaslama Özeti",
            bg="#071829", fg="#38bdf8", font=("Segoe UI", 10, "bold"),
        ).pack(side="left")
        win_badge = tk.Frame(hdr_eval, bg="#062e20", padx=10, pady=3, bd=1, relief="flat", highlightthickness=1, highlightbackground="#10b981")
        win_badge.pack(side="right")
        tk.Label(
            win_badge,
            text=f"🏆 Kazanan: {kazanan_kisa}  (Puan: %{kazanan_skor:.1f} · +%{skor_farki:.2f} Önde · {zafer_kazanan}/5 Metrikte Lider)",
            bg="#062e20", fg="#34d399", font=("Segoe UI", 8, "bold"),
        ).pack()
        tbl_f = tk.Frame(eval_box, bg="#051220", bd=1, relief="flat", highlightthickness=1, highlightbackground="#14263b", padx=12, pady=6)
        tbl_f.pack(fill="x", pady=(0, 6))
        tbl_f.columnconfigure(0, weight=0, minsize=28)
        tbl_f.columnconfigure(1, weight=2)
        tbl_f.columnconfigure(2, weight=3)
        tbl_f.columnconfigure(3, weight=3)
        for row_i, m in enumerate(analizler):
            m_ad = m["ad"]
            vA_val = f"%{m['vA']:.2f}" if m["vA"] is not None else "-"
            vB_val = f"%{m['vB']:.2f}" if m["vB"] is not None else "-"
            tk.Label(tbl_f, text=m["ikon"].replace("\ufe0f", ""), bg="#051220", fg="#e2e8f0", font=("Segoe UI Emoji", 9), anchor="center", width=2).grid(row=row_i, column=0, sticky="w", pady=2)
            tk.Label(tbl_f, text=m_ad, bg="#051220", fg="#e2e8f0", font=("Segoe UI", 9, "bold"), anchor="w").grid(row=row_i, column=1, sticky="w", pady=2)
            val_text = f"{shortA}: {vA_val}   vs   {shortB}: {vB_val}"
            tk.Label(tbl_f, text=val_text, bg="#051220", fg="#cbd5e1", font=("Segoe UI", 8), anchor="w").grid(row=row_i, column=2, sticky="w", pady=2, padx=8)
            if m["kazanan"] == "A":
                res_txt = f"✔ {shortA}  (+%{m['abs_fark']:.2f} daha iyi)"
                res_fg = "#34d399"
            elif m["kazanan"] == "B":
                res_txt = f"✔ {shortB}  (+%{m['abs_fark']:.2f} daha iyi)"
                res_fg = "#38bdf8"
            else:
                res_txt = "═ Başabaş / Eşit"
                res_fg = "#94a3b8"
            tk.Label(tbl_f, text=res_txt, bg="#051220", fg=res_fg, font=("Segoe UI", 8, "bold"), anchor="w").grid(row=row_i, column=3, sticky="w", pady=2)
        has_rec_diff = any(m["ad"] == "Recall" and m["kazanan"] != "TIE" for m in analizler)
        has_prec_diff = any(m["ad"] == "Precision" and m["kazanan"] != "TIE" for m in analizler)
        rec_winner = next((m for m in analizler if m["ad"] == "Recall"), {}).get("kazanan")
        prec_winner = next((m for m in analizler if m["ad"] == "Precision"), {}).get("kazanan")
        if has_rec_diff and has_prec_diff and rec_winner != prec_winner:
            rec_kisa = shortA if rec_winner == "A" else shortB
            prec_kisa = shortA if prec_winner == "A" else shortB
            karar_notu = (
                f"💡 Hızlı Karar: Genel dengeli tespit için '{kazanan_kisa}' önerilir. "
                f"Hedef yakalamayı önceliyorsanız '{rec_kisa}', sahte tespiti önlemeyi önceliyorsanız '{prec_kisa}' tercih edilebilir."
            )
        else:
            karar_notu = f"💡 Hızlı Karar: '{kazanan_kisa}' modeli temel tespit metriklerinde genel üstünlük sağladığı için birincil olarak önerilir."
        lbl_karar = tk.Label(
            eval_box, text=karar_notu, bg="#071829", fg="#facc15",
            font=("Segoe UI", 8), justify="left", anchor="w", wraplength=760,
        )
        lbl_karar.pack(fill="x")
    def _deney_grafiklerini_ciz(self):
        if not hasattr(self, "exp_chart_canvas"):
            return
        cv = self.exp_chart_canvas
        cv.delete("all")
        w = max(cv.winfo_width(), 680)
        h = max(cv.winfo_height(), 240)
        runs = self._experiment_runs[:6]
        if not runs:
            cv.create_text(
                w // 2, h // 2, text="Grafik için yukarıdan bir deney seçin",
                fill="#64748b", font=("Segoe UI", 9, "bold"),
            )
            return
        renkler = ["#10b981", "#38bdf8", "#a855f7", "#f59e0b", "#ef4444", "#ec4899"]
        def _pct_v(val):
            try:
                v = float(val)
                return v * 100.0 if v <= 1.0 else v
            except Exception:
                return 0.0
        lx = 14
        for idx, r in enumerate(runs):
            hp = r.get("hyperparams") or {}
            silindi_m = bool(r.get("_deleted"))
            ad = (hp.get("run_name") or r.get("architecture") or f"M{idx+1}")[:20]
            if silindi_m:
                ad = f"[SİLİNDİ] {ad}"
            col = "#6b7280" if silindi_m else renkler[idx % len(renkler)]
            cv.create_rectangle(lx, 8, lx + 10, 18, fill=col, outline="")
            tid = cv.create_text(
                lx + 15, 13, text=f"M{idx+1}: {ad}",
                fill="#9ca3af" if silindi_m else "#e2e8f0",
                font=("Segoe UI", 8, "bold"), anchor="w",
            )
            bb = cv.bbox(tid)
            lx = (bb[2] if bb else lx + 90) + 14
            if lx > w - 80:
                break
        metrik_etiket_haritasi = {
            "mAP50": "mAP@50",
            "mAP50_95": "mAP@50-95",
            "precision": "Precision",
            "recall": "Recall",
            "f1": "F1-Score",
        }
        metrikler = [
            ("mAP50", "mAP@50"),
            ("mAP50_95", "mAP@50-95"),
            ("precision", "Precision"),
            ("recall", "Recall"),
            ("f1", "F1-Score"),
        ]
        bar_vals: Dict[Tuple[int, int], float] = {}
        tum_bar_degerleri: List[float] = []
        for gi, (mk, _mlbl) in enumerate(metrikler):
            for ri, r in enumerate(runs):
                fm = r.get("final_metrics") or {}
                if mk == "f1":
                    f1_val = self._calc_f1(fm.get("precision"), fm.get("recall"), fm.get("f1") or fm.get("f1_score"))
                    v = max(0.0, min(100.0, f1_val or 0.0))
                else:
                    v = max(0.0, min(100.0, _pct_v(fm.get(mk))))
                bar_vals[(gi, ri)] = v
                if v > 0:
                    tum_bar_degerleri.append(v)
        if tum_bar_degerleri:
            b_min_raw = min(tum_bar_degerleri)
            b_max_raw = max(tum_bar_degerleri)
            b_span = max(2.0, b_max_raw - b_min_raw)
            bar_y_min = max(0.0, (int(max(0.0, b_min_raw - b_span * 0.25)) // 5) * 5)
            bar_y_max = min(100.0, max(bar_y_min + 5.0, b_max_raw + max(2.0, b_span * 0.15)))
        else:
            bar_y_min, bar_y_max = 0.0, 100.0
        mid_x = int(w * 0.47)
        bar_l, bar_r = 48, mid_x - 16
        bar_t, bar_b = 38, h - 34
        cv.create_text(
            (bar_l + bar_r) // 2, 26,
            text=f"Metrics Comparison (%{bar_y_min:.0f} – %{bar_y_max:.1f} Zoom)",
            fill="#94a3b8", font=("Segoe UI", 8, "bold"),
        )
        cv.create_line(bar_l, bar_t, bar_l, bar_b, fill="#1e3a5f")
        cv.create_line(bar_l, bar_b, bar_r, bar_b, fill="#1e3a5f")
        n_bar_ticks = 6
        for ti in range(n_bar_ticks + 1):
            val_t = bar_y_min + (bar_y_max - bar_y_min) * (ti / n_bar_ticks)
            yy = bar_b - (ti / n_bar_ticks) * (bar_b - bar_t)
            cv.create_line(bar_l, yy, bar_r, yy, fill="#0f233a", dash=(2, 3))
            cv.create_text(bar_l - 4, yy, text=f"{val_t:.1f}%", fill="#64748b", font=("Segoe UI", 7), anchor="e")
        self._chart_bar_hitboxes = []
        aktif_egri_metrik = getattr(self, "_chart_active_metric", "mAP50")
        grp_w = max(24, (bar_r - bar_l) / len(metrikler))
        n_r = len(runs)
        sub_w = min(24, max(6, (grp_w - 14) / max(1, n_r)))
        for gi, (mk, mlbl) in enumerate(metrikler):
            gx_c = bar_l + (gi + 0.5) * grp_w
            is_active = (mk == aktif_egri_metrik)
            cv.create_text(
                gx_c, bar_b + 11, text=mlbl,
                fill="#34d399" if is_active else "#cbd5e1",
                font=("Segoe UI", 8, "bold" if is_active else "normal"),
            )
            g_vals = [bar_vals[(gi, ri)] for ri in range(n_r) if bar_vals[(gi, ri)] > 0]
            if len(g_vals) >= 2:
                delta_g = max(g_vals) - min(g_vals)
                cv.create_text(
                    gx_c, bar_b + 23, text=f"Δ{delta_g:.2f}%",
                    fill="#fbbf24" if is_active else "#64748b",
                    font=("Segoe UI", 7, "bold" if is_active else "normal"),
                )
            start_x = gx_c - (n_r * sub_w) / 2
            for ri, r in enumerate(runs):
                v = bar_vals[(gi, ri)]
                norm_v = max(0.0, min(1.0, (v - bar_y_min) / max(1e-6, bar_y_max - bar_y_min)))
                x0 = start_x + ri * sub_w + 1
                x1 = x0 + sub_w - 2
                y1 = bar_b
                y0 = bar_b - norm_v * (bar_b - bar_t)
                col = "#6b7280" if r.get("_deleted") else renkler[ri % len(renkler)]
                cv.create_rectangle(
                    x0, y0, x1, y1, fill=col,
                    outline="#ffffff" if is_active else "",
                    width=1.5 if is_active else 0,
                )
                self._chart_bar_hitboxes.append((x0 - 2, bar_t, x1 + 2, bar_b + 26, ri, r, mk, mlbl))
                if v > 0 and sub_w >= 11:
                    cv.create_text(
                        (x0 + x1) / 2, max(bar_t + 6, y0 - 7),
                        text=f"{v:.2f}", fill="#f8fafc", font=("Segoe UI", 7, "bold"),
                    )
        ln_l, ln_r = mid_x + 48, w - 58
        ln_t, ln_b = 38, h - 34
        aktif_lbl = metrik_etiket_haritasi.get(aktif_egri_metrik, aktif_egri_metrik)
        def _epoch_metric_val(m_dict, mk_key):
            if mk_key == "f1":
                return self._calc_f1(m_dict.get("precision"), m_dict.get("recall"), m_dict.get("f1") or m_dict.get("f1_score"))
            v_raw = m_dict.get(mk_key)
            if v_raw is None:
                return None
            return _pct_v(v_raw)
        seriler = []
        max_ep = 1
        min_ep = 1
        tum_y_vals: List[float] = []
        for ri, r in enumerate(runs):
            m_list = self._exp_run_metrics.get(r["id"], [])
            pts = []
            for m in m_list:
                if m.get("epoch") is not None:
                    ev = _epoch_metric_val(m, aktif_egri_metrik)
                    if ev is not None:
                        pts.append((int(m["epoch"]), float(ev)))
            pts.sort(key=lambda x: x[0])
            if pts:
                max_ep = max(max_ep, pts[-1][0])
                min_ep = min(min_ep, pts[0][0]) if seriler else pts[0][0]
                tum_y_vals.extend([p[1] for p in pts])
                seriler.append((ri, pts))
        cv.create_line(ln_l, ln_t, ln_l, ln_b, fill="#1e3a5f")
        cv.create_line(ln_l, ln_b, ln_r, ln_b, fill="#1e3a5f")
        if not seriler:
            cv.create_text(
                (ln_l + ln_r) // 2, 26,
                text=f"Epoch Learning Curve ({aktif_lbl} %)",
                fill="#94a3b8", font=("Segoe UI", 8, "bold"),
            )
            cv.create_text(
                (ln_l + ln_r) // 2, (ln_t + ln_b) // 2,
                text="⏳ Gerçek epoch eğitim verisi bekleniyor / bulunamadı",
                fill="#64748b", font=("Segoe UI", 8),
            )
            return
        sorted_y = sorted(tum_y_vals)
        p10_idx = min(len(sorted_y) - 1, int(len(sorted_y) * 0.08))
        y_lo_ref = sorted_y[p10_idx] if len(sorted_y) >= 10 else sorted_y[0]
        y_hi_ref = sorted_y[-1]
        y_span = max(1.0, y_hi_ref - y_lo_ref)
        ln_y_min = max(0.0, y_lo_ref - max(1.0, y_span * 0.15))
        ln_y_max = min(100.0, max(ln_y_min + 2.0, y_hi_ref + max(0.5, y_span * 0.12)))
        cv.create_text(
            (ln_l + ln_r) // 2, 26,
            text=f"Gerçek Epoch Eğrisi: {aktif_lbl} (%{ln_y_min:.1f} – %{ln_y_max:.2f} Zoom)",
            fill="#38bdf8", font=("Segoe UI", 8, "bold"),
        )
        n_ln_ticks = 6
        for ti in range(n_ln_ticks + 1):
            val_t = ln_y_min + (ln_y_max - ln_y_min) * (ti / n_ln_ticks)
            yy = ln_b - (ti / n_ln_ticks) * (ln_b - ln_t)
            cv.create_line(ln_l, yy, ln_r, yy, fill="#0f233a", dash=(2, 3))
            cv.create_text(ln_l - 4, yy, text=f"{val_t:.2f}%", fill="#94a3b8", font=("Segoe UI", 7), anchor="e")
        ep_span = max(1, max_ep - min_ep)
        n_x_ticks = min(5, max(2, ep_span))
        for xi in range(n_x_ticks + 1):
            ep_t = int(round(min_ep + ep_span * (xi / n_x_ticks)))
            xx = ln_l + (xi / n_x_ticks) * (ln_r - ln_l)
            cv.create_line(xx, ln_t, xx, ln_b, fill="#0c1d30", dash=(2, 4))
            cv.create_text(xx, ln_b + 11, text=f"Ep {ep_t}", fill="#94a3b8", font=("Segoe UI", 7))
        ozet_parcalari = []
        for s_idx, (ri, pts) in enumerate(seriler):
            col = "#6b7280" if runs[ri].get("_deleted") else renkler[ri % len(renkler)]
            coords = []
            best_ep, best_val = max(pts, key=lambda p: p[1])
            last_ep, last_val = pts[-1]
            ozet_parcalari.append(f"M{ri+1}: Peak %{best_val:.2f} (Ep {best_ep}) | Son %{last_val:.2f}")
            for ep, val in pts:
                xx = ln_l + ((ep - min_ep) / max(1, ep_span)) * (ln_r - ln_l) if max_ep > min_ep else (ln_l + ln_r) / 2
                clamped = max(ln_y_min, min(ln_y_max, val))
                yy = ln_b - ((clamped - ln_y_min) / max(1e-6, ln_y_max - ln_y_min)) * (ln_b - ln_t)
                coords.extend([xx, yy])
            if len(coords) >= 4:
                cv.create_line(*coords, fill=col, width=2, smooth=False)
            elif len(coords) == 2:
                cv.create_oval(coords[0] - 3, coords[1] - 3, coords[0] + 3, coords[1] + 3, fill=col, outline="")
            bx = ln_l + ((best_ep - min_ep) / max(1, ep_span)) * (ln_r - ln_l) if max_ep > min_ep else (ln_l + ln_r) / 2
            by = ln_b - ((max(ln_y_min, min(ln_y_max, best_val)) - ln_y_min) / max(1e-6, ln_y_max - ln_y_min)) * (ln_b - ln_t)
            cv.create_oval(bx - 3.5, by - 3.5, bx + 3.5, by + 3.5, fill=col, outline="#ffffff", width=1)
            ly = ln_b - ((max(ln_y_min, min(ln_y_max, last_val)) - ln_y_min) / max(1e-6, ln_y_max - ln_y_min)) * (ln_b - ln_t)
            ly_adj = max(ln_t + 6, min(ln_b - 6, ly + (s_idx % 2) * 10 - 5))
            cv.create_text(ln_r + 4, ly_adj, text=f"{last_val:.2f}%", fill=col, font=("Segoe UI", 7, "bold"), anchor="w")
        if ozet_parcalari:
            cv.create_text(
                (ln_l + ln_r) // 2, ln_b + 23,
                text="   ·   ".join(ozet_parcalari[:3]),
                fill="#cbd5e1", font=("Segoe UI", 7, "bold"),
            )
    def _grafik_cubuk_sol_tiklandi(self, event):
        """Sol tık: seçilen metriğin gerçek epoch kıyasını yandaki grafikte gösterir (indirmez)."""
        for x0, y0, x1, y1, ri, run_obj, mk, mlbl in getattr(self, "_chart_bar_hitboxes", []):
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                self._chart_active_metric = mk
                self._deney_grafiklerini_ciz()
                return
    def _grafik_cubuk_sag_tiklandi(self, event):
        """Sağ tık: seçilen modelin o metriğinin detaylı gerçek epoch grafiğini PNG ve CSV olarak indirir."""
        for x0, y0, x1, y1, ri, run_obj, mk, mlbl in getattr(self, "_chart_bar_hitboxes", []):
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                self._chart_active_metric = mk
                self._deney_grafiklerini_ciz()
                self._tek_metrik_grafigi_indir(run_obj, mk, mlbl)
                return
    def _tek_metrik_grafigi_indir(self, run_obj: Dict[str, Any], mk: str, mlbl: str):
        """Belirli bir modelin seçilen metriğinin epoch bazlı detaylı grafiğini PNG ve CSV olarak indirir."""
        import csv
        hp = run_obj.get("hyperparams") or {}
        run_ad = re.sub(r"[^\w\-]+", "_", str(hp.get("run_name") or run_obj.get("architecture") or "model"))
        m_list = self._exp_run_metrics.get(run_obj.get("id"), [])
        def _pct_v(val):
            try:
                v = float(val)
                return v * 100.0 if v <= 1.0 else v
            except Exception:
                return None
        pts = []
        for m in m_list:
            ep = m.get("epoch")
            if ep is None:
                continue
            if mk == "f1":
                v = self._calc_f1(m.get("precision"), m.get("recall"), m.get("f1") or m.get("f1_score"))
            else:
                v = _pct_v(m.get(mk))
            if v is not None:
                pts.append((int(ep), float(v)))
        pts.sort(key=lambda x: x[0])
        if not pts:
            messagebox.showinfo(
                "Epoch Verisi Yok",
                f"'{run_ad}' modeli için epoch bazlı '{mlbl}' verisi bulunamadı.",
                parent=self.dialog,
            )
            return
        hedef_dir = Path(self.indirme_dizini_var.get().strip() or str(Path.home() / "Downloads")) / "EVREN_Metrik_Grafikleri"
        hedef_dir.mkdir(parents=True, exist_ok=True)
        taban = f"{run_ad}_{mk}"
        png_yol = hedef_dir / f"{taban}.png"
        csv_yol = hedef_dir / f"{taban}.csv"
        with open(csv_yol, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["epoch", mlbl])
            for ep, val in pts:
                w.writerow([ep, f"{val:.4f}"])
        kayit_mesaji = f"CSV kaydedildi: {csv_yol.name}"
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(9.5, 5.2), dpi=180)
            fig.patch.set_facecolor("#061320")
            ax.set_facecolor("#040e18")
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            best_ep, best_val = max(pts, key=lambda p: p[1])
            last_ep, last_val = pts[-1]
            ax.plot(xs, ys, color="#10b981", linewidth=2.0, marker="o", markersize=2.5, label=f"{mlbl} (Gerçek Eğitim)")
            ax.scatter([best_ep], [best_val], color="#fbbf24", s=55, zorder=5, label=f"En İyi: %{best_val:.2f} (Ep {best_ep})")
            ax.annotate(
                f"Peak: %{best_val:.2f} (Ep {best_ep})",
                xy=(best_ep, best_val),
                xytext=(0, 10),
                textcoords="offset points",
                ha="center",
                color="#fbbf24",
                fontsize=8.5,
                fontweight="bold",
            )
            sorted_y = sorted(ys)
            p10 = sorted_y[min(len(sorted_y) - 1, int(len(sorted_y) * 0.08))] if len(sorted_y) >= 10 else sorted_y[0]
            span = max(1.0, max(ys) - p10)
            ax.set_ylim(max(0.0, p10 - max(1.0, span * 0.15)), min(100.5, max(ys) + max(0.8, span * 0.18)))
            ax.set_title(
                f"{run_ad} — {mlbl} (Peak: %{best_val:.2f} @Ep {best_ep} | Son: %{last_val:.2f})",
                color="#f8fafc", fontsize=10.5, fontweight="bold",
            )
            ax.set_xlabel("Epoch", color="#94a3b8")
            ax.set_ylabel(f"{mlbl} (%)", color="#94a3b8")
            ax.minorticks_on()
            ax.grid(True, which="major", linestyle="--", alpha=0.30, color="#38bdf8")
            ax.grid(True, which="minor", linestyle=":", alpha=0.14, color="#38bdf8")
            ax.legend(facecolor="#081626", edgecolor="#1e3a5f", labelcolor="#f8fafc", fontsize=8.5)
            ax.tick_params(colors="#cbd5e1", labelsize=8.5)
            for sp in ax.spines.values():
                sp.set_color("#1e3a5f")
            fig.tight_layout()
            fig.savefig(str(png_yol), facecolor=fig.get_facecolor())
            plt.close(fig)
            kayit_mesaji = f"Grafik ve CSV indirildi:\n• {png_yol}\n• {csv_yol}"
        except Exception:
            pass
        self._log_ekle(f"📥 Metrik grafiği indirildi: {png_yol.name}")
        messagebox.showinfo("Metrik Grafiği İndirildi", kayit_mesaji, parent=self.dialog)
    def _tum_metrikleri_indir(self):
        """Seçili deneydeki tüm modellerin epoch bazlı tüm metriklerini CSV ve toplu PNG grafik olarak indirir."""
        import csv
        runs = getattr(self, "_experiment_runs", [])
        if not runs:
            messagebox.showwarning("Deney Seçilmedi", "İndirilecek metrik için önce bir deney seçin.", parent=self.dialog)
            return
        exp_ad = re.sub(r"[^\w\-]+", "_", str(getattr(self, "_selected_experiment_name", "") or "Deney"))
        hedef_dir = Path(self.indirme_dizini_var.get().strip() or str(Path.home() / "Downloads")) / "EVREN_Metrik_Grafikleri"
        hedef_dir.mkdir(parents=True, exist_ok=True)
        csv_yol = hedef_dir / f"{exp_ad}_tum_metrikler.csv"
        png_yol = hedef_dir / f"{exp_ad}_tum_metrikler.png"
        def _pct_v(val):
            try:
                v = float(val)
                return v * 100.0 if v <= 1.0 else v
            except Exception:
                return None
        metrik_listesi = [
            ("mAP50", "mAP@50"),
            ("mAP50_95", "mAP@50-95"),
            ("precision", "Precision"),
            ("recall", "Recall"),
            ("f1", "F1-Score"),
        ]
        toplam_satir = 0
        with open(csv_yol, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["model", "epoch", "mAP50", "mAP50_95", "precision", "recall", "f1"])
            for r in runs:
                hp = r.get("hyperparams") or {}
                r_ad = str(hp.get("run_name") or r.get("architecture") or r.get("id"))
                for m in sorted(self._exp_run_metrics.get(r["id"], []), key=lambda x: int(x.get("epoch") or 0)):
                    ep = m.get("epoch")
                    if ep is None:
                        continue
                    m50 = _pct_v(m.get("mAP50"))
                    m95 = _pct_v(m.get("mAP50_95"))
                    pr = _pct_v(m.get("precision"))
                    rc = _pct_v(m.get("recall"))
                    f1 = self._calc_f1(m.get("precision"), m.get("recall"), m.get("f1") or m.get("f1_score"))
                    w.writerow([
                        r_ad, int(ep),
                        f"{m50:.4f}" if m50 is not None else "",
                        f"{m95:.4f}" if m95 is not None else "",
                        f"{pr:.4f}" if pr is not None else "",
                        f"{rc:.4f}" if rc is not None else "",
                        f"{f1:.4f}" if f1 is not None else "",
                    ])
                    toplam_satir += 1
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            renkler = ["#10b981", "#38bdf8", "#a855f7", "#f59e0b", "#ef4444", "#ec4899"]
            fig, axes = plt.subplots(2, 3, figsize=(14, 7.5), dpi=150)
            fig.patch.set_facecolor("#061320")
            axes_flat = axes.flatten()
            for idx_m, (mk, mlbl) in enumerate(metrik_listesi):
                ax = axes_flat[idx_m]
                ax.set_facecolor("#040e18")
                for ri, r in enumerate(runs[:6]):
                    hp = r.get("hyperparams") or {}
                    r_ad = str(hp.get("run_name") or r.get("architecture") or f"M{ri+1}")[:20]
                    pts = []
                    for m in self._exp_run_metrics.get(r["id"], []):
                        if m.get("epoch") is None:
                            continue
                        v = self._calc_f1(m.get("precision"), m.get("recall"), m.get("f1") or m.get("f1_score")) if mk == "f1" else _pct_v(m.get(mk))
                        if v is not None:
                            pts.append((int(m["epoch"]), float(v)))
                    pts.sort(key=lambda x: x[0])
                    if pts:
                        ax.plot([p[0] for p in pts], [p[1] for p in pts], label=r_ad, color=renkler[ri % len(renkler)], linewidth=1.8)
                ax.set_title(f"{mlbl} (%)", color="#f8fafc", fontsize=10, fontweight="bold")
                ax.set_xlabel("Epoch", color="#94a3b8", fontsize=8)
                ax.set_ylim(0, 102)
                ax.grid(True, linestyle="--", alpha=0.22, color="#38bdf8")
                ax.tick_params(colors="#cbd5e1", labelsize=8)
                for sp in ax.spines.values():
                    sp.set_color("#1e3a5f")
                if idx_m == 0:
                    ax.legend(facecolor="#081726", edgecolor="#1e3a5f", labelcolor="#e2e8f0", fontsize=7)
            axes_flat[5].axis("off")
            fig.suptitle(f"{exp_ad} — Tüm Epoch Metrikleri", color="#f59e0b", fontsize=13, fontweight="bold")
            fig.tight_layout()
            fig.savefig(str(png_yol), facecolor=fig.get_facecolor())
            plt.close(fig)
        except Exception:
            pass
        self._log_ekle(f"📥 Tüm epoch metrikleri indirildi ({toplam_satir} satır): {hedef_dir}")
        messagebox.showinfo(
            "Tüm Metrikler İndirildi",
            f"✅ Tüm modellerin epoch bazlı metrikleri kaydedildi!\n\n• CSV: {csv_yol}\n• Grafik: {png_yol}",
            parent=self.dialog,
        )
    def _kazanan_kosum_modeli_indir(self):
        tamam = [
            r for r in getattr(self, "_experiment_runs", [])
            if r.get("status") == "COMPLETED" and not r.get("_deleted")
        ]
        if not tamam:
            messagebox.showwarning("Tamamlanan Yok", "Bu deneyde indirilebilecek tamamlanmış (silinmemiş) koşum yok.", parent=self.dialog)
            return
        kazanan = max(tamam, key=lambda r: float((r.get("final_metrics") or {}).get("mAP50") or 0.0))
        btn = getattr(self, "btn_win_indir", None) or getattr(self, "btn_hdr_win_indir", None)
        self._kosum_modeli_indir_baslat(kazanan, trigger_btn=btn)
    def _kosumlari_tabloya_bas(self):
        if hasattr(self, "tree_exp_runs"):
            for i in self.tree_exp_runs.get_children():
                self.tree_exp_runs.delete(i)
        eid = getattr(self, "_selected_experiment_id", None)
        if not eid:
            return
        exp_iid = f"exp::{eid}"
        if not self.tree_experiments.exists(exp_iid):
            return
        for child_iid in self.tree_experiments.get_children(exp_iid):
            self.tree_experiments.delete(child_iid)
        runs = self._experiment_runs
        if not runs:
            return
        all_hp_keys = set()
        for r in runs:
            hp = r.get("hyperparams") or {}
            all_hp_keys.update(hp.keys())
        farkli_anahtarlar = []
        for k in all_hp_keys:
            if k in ("run_name", "task", "project_name", "experiment_id", "project_id"):
                continue
            vals = set()
            for r in runs:
                hp = r.get("hyperparams") or {}
                vals.add(str(hp.get(k, "")))
            if len(vals) > 1:
                farkli_anahtarlar.append(k)
        for r in runs:
            hp = r.get("hyperparams") or {}
            run_name = hp.get("run_name") or r.get("architecture") or "Model"
            arch = r.get("architecture", "")
            diff_parts = []
            if farkli_anahtarlar:
                for fk in farkli_anahtarlar[:2]:
                    diff_parts.append(f"{fk}={hp.get(fk)}")
            elif arch:
                diff_parts.append(arch)
            fm = r.get("final_metrics") or {}
            m50_str = self._pct_str(fm.get("mAP50"))
            m95_str = self._pct_str(fm.get("mAP50_95"))
            prec_str = self._pct_str(fm.get("precision"))
            rec_str = self._pct_str(fm.get("recall"))
            f1_num = self._calc_f1(fm.get("precision"), fm.get("recall"), fm.get("f1") or fm.get("f1_score"))
            f1_str = f"%{f1_num:.2f}" if f1_num is not None else "-"
            kisa_ad = ", ".join(diff_parts) if diff_parts else run_name
            skor_ek = f"  ({m50_str})" if m50_str and m50_str != "-" else ""
            silindi_mi = bool(r.get("_deleted"))
            tam_etiket = f"  └ ❌ [SİLİNDİ] {kisa_ad}{skor_ek}" if silindi_mi else f"  └ 🧠 {kisa_ad}{skor_ek}"
            st = "❌ Silindi" if silindi_mi else STATUS_TR.get(r.get("status", ""), r.get("status", "-"))
            run_iid = f"run::{r['id']}"
            self.tree_experiments.insert(
                exp_iid, "end", iid=run_iid,
                text=tam_etiket,
                tags=("run_leaf_deleted",) if silindi_mi else ("run_leaf",),
            )
            if hasattr(self, "tree_exp_runs"):
                ds_name = r.get("dataset_name") or ""
                ds_ver_num = r.get("dataset_version")
                ds_ver = f"{ds_name} (v{ds_ver_num})" if ds_ver_num else ds_name
                hp_str = f"ep:{hp.get('epochs', '-')}, b:{hp.get('batch', '-')}, img:{hp.get('imgsz', '-')}"
                dur_sec = r.get("duration_seconds") or 0
                sa_str = f"{int(dur_sec) // 60}m"
                cr_str = f"{float(r.get('credits_consumed') or 0.0):.1f} CR"
                self.tree_exp_runs.insert(
                    "", "end", iid=r["id"],
                    values=(
                        run_name,
                        r.get("architecture", "-"),
                        ds_ver or "-",
                        st,
                        hp_str,
                        m50_str,
                        m95_str,
                        prec_str,
                        rec_str,
                        f1_str,
                        f"{sa_str} / {cr_str}",
                    ),
                )
        self.tree_experiments.item(exp_iid, open=True)
    def _secili_kosum_modeli_indir(self):
        sel = self.tree_exp_runs.selection() if hasattr(self, "tree_exp_runs") else []
        run_id = sel[0] if sel else getattr(self, "_selected_run_id", None)
        if not run_id:
            messagebox.showwarning("Koşum Seçilmedi", "Lütfen listeden bir koşum seçin.", parent=self.dialog)
            return
        run = next((r for r in getattr(self, "_experiment_runs", []) if r.get("id") == run_id), None)
        if not run:
            messagebox.showwarning("Koşum Bulunamadı", "Seçili koşumun detayları bulunamadı.", parent=self.dialog)
            return
        self._kosum_modeli_indir_baslat(run)
    def _secili_kosum_detay_goster(self):
        sel = self.tree_exp_runs.selection()
        if not sel:
            messagebox.showwarning("Koşum Seçilmedi", "Lütfen listeden bir koşum seçin.", parent=self.dialog)
            return
        run = next((r for r in self._experiment_runs if r["id"] == sel[0]), None)
        if not run:
            return
        win = tk.Toplevel(self.dialog)
        win.title("Koşum Hiperparametre & Metrik Detayı")
        win.configure(bg=BG_PANEL)
        win.geometry("640x480")
        pencereyi_ortala(win, self.dialog)
        txt = tk.Text(win, bg="#040e18", fg="#f8fafc", font=("Consolas", 9), wrap="word", padx=14, pady=12, relief="flat")
        txt.pack(fill="both", expand=True)
        ozet = {
            "id": run.get("id"),
            "architecture": run.get("architecture"),
            "status": run.get("status"),
            "dataset": f"{run.get('dataset_name')} ({run.get('version_tag')})",
            "final_metrics": run.get("final_metrics"),
            "hyperparams": run.get("hyperparams"),
        }
        txt.insert("end", json.dumps(ozet, ensure_ascii=False, indent=2))
        txt.config(state="disabled")
    def _secili_deneyi_webde_ac(self):
        eid = self._selected_experiment_id
        exp = next((x for x in self._experiments if x["id"] == eid), None)
        if exp and exp.get("project_id"):
            webbrowser.open(f"{DEFAULT_WEB_URL}/projects/{exp['project_id']}/experiments/{eid}")
        else:
            webbrowser.open(f"{DEFAULT_WEB_URL}/projects")
    def _deney_sil(self, experiment_id: str):
        exp = next((x for x in self._experiments if x.get("id") == experiment_id), None)
        exp_name = exp.get("name", "Deney") if exp else "Seçili Deney"
        if not messagebox.askyesno(
            "Deneyi Sil",
            f"'{exp_name}' deneyini ve tüm alt koşumlarını EVREN sunucusundan kalıcı olarak silmek istediğinize emin misiniz?",
            parent=self.dialog,
            icon="warning",
        ):
            return
        self._son_otomatik_yenileme = time.time()
        self._log_ekle(f"⏳ Deney siliniyor: {exp_name} ({experiment_id})...")
        def _w():
            try:
                self.client.delete_experiment(experiment_id)
                self._log_ekle(f"Deney silindi: {exp_name} ({experiment_id})")
                def _done():
                    if not self.dialog.winfo_exists():
                        return
                    self._deleted_exp_runs.pop(str(experiment_id), None)
                    self._ayarlari_kaydet(sessiz=True)
                    self._experiments = [
                        x for x in (self._experiments or [])
                        if str(x.get("id")) != str(experiment_id)
                    ]
                    if str(getattr(self, "_selected_experiment_id", "")) == str(experiment_id):
                        self._selected_experiment_id = None
                        self._experiment_runs = []
                        if hasattr(self, "lbl_secili_deney_baslik"):
                            self.lbl_secili_deney_baslik.config(text="📋  Deney Seçilmedi")
                        if hasattr(self, "lbl_secili_deney_alt"):
                            self.lbl_secili_deney_alt.config(text="Soldaki listeden bir deney seçerek sonuçlarını inceleyin.")
                    self._deneyleri_tabloya_bas()
                    self._deney_istatistiklerini_guncelle()
                    self._deney_grafiklerini_ciz()
                    messagebox.showinfo("Başarılı", f"'{exp_name}' deneyi başarıyla silindi.", parent=self.dialog)
                    self._deneyleri_yukle()
                self.dialog.after(0, _done)
            except Exception as e:
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", f"Deney silinemedi:\n{err}", parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
    def _deney_kosumu_sil(self, run: Dict[str, Any]):
        """Birebir kıyaslama veya koşum listesindeki seçili modeli/koşumu hem sunucudan hem yerelden siler;
        ayrıntılarını saklayarak kartı gri + kırmızı SİLİNDİ durumuna geçirir.
        """
        if not run or run.get("_deleted"):
            return
        rid = str(run.get("id") or "").strip()
        hp = run.get("hyperparams") or {}
        r_name = hp.get("run_name") or run.get("name") or run.get("architecture") or rid[:8]
        eid = str(run.get("experiment_id") or getattr(self, "_selected_experiment_id", "") or "").strip()
        if not messagebox.askyesno(
            "Modeli / Koşumu Sil",
            f"'{r_name}' modelini kalıcı olarak silmek istediğinize emin misiniz?\n\n"
            f"• EVREN platformundaki eğitim işi/koşumu (ve varsa kayıtlı modeli) sunucudan silinecektir.\n"
            f"• Bilgisayarınıza daha önce indirilmişse indirme klasöründeki yerel dosyaları temizlenecektir.\n"
            f"• Parametre ve eğitim bilgileri Ayrıntılar penceresinde saklanır; dilerseniz 'Tekrar Eğit' ile yeniden eğitebilirsiniz.",
            parent=self.dialog,
            icon="warning",
        ):
            return
        self._son_otomatik_yenileme = time.time()
        snapshot = self._run_bilgisi_zenginlestir(run, eid)
        ep_cache = (getattr(self, "_exp_run_metrics", {}) or {}).get(rid)
        if isinstance(ep_cache, list) and ep_cache:
            snapshot["_epoch_metrics"] = list(ep_cache)
        def _w():
            if self.bagli_mi and rid and (not snapshot.get("created_at") or not snapshot.get("dataset_id")):
                try:
                    job_detay = self.client.get_training_job(rid)
                    if isinstance(job_detay, dict):
                        for jk in (
                            "name", "architecture", "status", "created_at", "started_at", "completed_at",
                            "updated_at", "dataset_id", "dataset_name", "dataset_version_id", "version_id",
                            "version_tag", "dataset_version_tag", "dataset_version", "project_id",
                            "project_name", "duration_seconds", "actual_gpu_hours", "gpu_count",
                            "actual_cr", "credits_consumed", "model_id", "model_version_id",
                            "description", "notes", "item_count",
                        ):
                            if snapshot.get(jk) in (None, "", "-") and job_detay.get(jk) not in (None, ""):
                                snapshot[jk] = job_detay.get(jk)
                        j_hp = job_detay.get("hyperparams") or {}
                        if isinstance(j_hp, dict):
                            snap_hp = dict(snapshot.get("hyperparams") or {})
                            for hk, hv in j_hp.items():
                                if hk not in snap_hp or snap_hp.get(hk) in (None, ""):
                                    snap_hp[hk] = hv
                            snapshot["hyperparams"] = snap_hp
                except Exception:
                    pass
            snapshot["_deleted"] = True
            snapshot["_deleted_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            silme_hatasi = None
            try:
                if eid:
                    try:
                        self.client.delete_experiment_run(eid, rid)
                    except Exception as ex_run:
                        if "404" not in str(ex_run):
                            self.client.delete_training_job(rid)
                else:
                    self.client.delete_training_job(rid)
            except Exception as ex:
                if "404" not in str(ex):
                    silme_hatasi = str(ex)
            if not silme_hatasi:
                try:
                    m_id = snapshot.get("model_id")
                    v_id = snapshot.get("model_version_id")
                    if m_id and v_id:
                        self.client.delete_model_version(str(m_id), str(v_id))
                    else:
                        reg = self.client.list_models(limit=100)
                        items = reg.get("items", []) if isinstance(reg, dict) else []
                        for m in items:
                            if str(m.get("name") or "").strip().lower() == str(r_name).strip().lower():
                                self.client.delete_model(str(m["id"]))
                                break
                except Exception:
                    pass
            safe_r = str(r_name).replace(" ", "_")
            arch_str = str(snapshot.get("architecture") or run.get("architecture") or "yolo").strip()
            try:
                indir_str = self.indirme_dizini_var.get().strip()
                ana_indir = Path(indir_str) if indir_str else (Path.home() / "Downloads" / "Evren_Egitilen_Modeller")
                klasor_adaylari = [ana_indir / safe_r, ana_indir / str(r_name)]
                for d_p in klasor_adaylari:
                    if d_p.is_dir():
                        shutil.rmtree(str(d_p), ignore_errors=True)
                ek_uzantilar = (".pt", ".onnx", "-param.xlsx", "_param.xlsx", "-sonuçlar.xlsx", "_sonuclar.xlsx")
                if ana_indir.is_dir():
                    for item_p in ana_indir.iterdir():
                        if item_p.is_file() and item_p.name.startswith(safe_r) and item_p.name.endswith(ek_uzantilar):
                            item_p.unlink(missing_ok=True)
            except Exception:
                pass
            try:
                dl_dir = Path.home() / "Downloads"
                dl_adaylari = [
                    dl_dir / f"{safe_r}.pt",
                    dl_dir / f"{safe_r}_{arch_str}_best.pt",
                    dl_dir / f"{safe_r}-param.xlsx",
                    dl_dir / f"{safe_r}-sonuçlar.xlsx",
                    dl_dir / f"{safe_r}.onnx",
                ]
                for f_p in dl_adaylari:
                    if f_p.is_file():
                        f_p.unlink(missing_ok=True)
            except Exception:
                pass
            try:
                cfg_son = Path("ayarlar_son_modeller.json")
                if cfg_son.exists():
                    m_list = json.loads(cfg_son.read_text(encoding="utf-8"))
                    if isinstance(m_list, list):
                        hedef_stemler = {safe_r, str(r_name), f"{safe_r}_{arch_str}_best"}
                        yeni_list = [x for x in m_list if Path(str(x)).stem not in hedef_stemler]
                        cfg_son.write_text(json.dumps(yeni_list, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass
            def _done():
                if not self.dialog.winfo_exists():
                    return
                if silme_hatasi:
                    messagebox.showerror("Silme Hatası", f"Model sunucudan silinemedi:\n{silme_hatasi}", parent=self.dialog)
                    return
                key_eid = eid or "_genel"
                del_list = list(self._deleted_exp_runs.get(key_eid, []) or [])
                idx_existing = next((i for i, x in enumerate(del_list) if str(x.get("id")) == rid), None)
                if idx_existing is not None:
                    del_list[idx_existing] = snapshot
                else:
                    del_list.append(snapshot)
                self._deleted_exp_runs[key_eid] = del_list
                self._ayarlari_kaydet(sessiz=True)
                mevcut_runs = list(getattr(self, "_experiment_runs", []) or [])
                degisti = False
                for idx_r, mr in enumerate(mevcut_runs):
                    if str(mr.get("id")) == rid:
                        mevcut_runs[idx_r] = snapshot
                        degisti = True
                        break
                if not degisti:
                    mevcut_runs.append(snapshot)
                self._experiment_runs = mevcut_runs
                self._jobs = [j for j in (getattr(self, "_jobs", []) or []) if str(j.get("id")) != rid]
                self._log_ekle(f"🗑️ Model silindi (gri SİLİNDİ kaydı korundu): {r_name}")
                self._kosumlari_tabloya_bas()
                self._deney_istatistiklerini_guncelle()
                self._deney_grafiklerini_ciz()
                messagebox.showinfo(
                    "Model Silindi",
                    f"'{r_name}' EVREN ve yerel diskinizden silindi.\n\n"
                    f"Silinen model VS ekranında gri '❌ SİLİNDİ' olarak gösterilir; '🔍 Ayrıntılar' üzerinden "
                    f"parametrelerini inceleyebilir ve '🔁 Tekrar Eğit' ile yeniden eğitebilirsiniz.",
                    parent=self.dialog,
                )
            self.dialog.after(0, _done)
        threading.Thread(target=_w, daemon=True).start()
    def _silinen_kosum_kaydini_kaldir(self, run: Dict[str, Any]):
        """Silinmiş bir koşumun gri SİLİNDİ kaydını deney listesinden tamamen gizler."""
        if not run:
            return
        rid = str(run.get("id") or "").strip()
        eid = str(run.get("experiment_id") or getattr(self, "_selected_experiment_id", "") or "_genel").strip()
        if eid in self._deleted_exp_runs:
            kalan = [x for x in self._deleted_exp_runs[eid] if str(x.get("id")) != rid]
            if kalan:
                self._deleted_exp_runs[eid] = kalan
            else:
                del self._deleted_exp_runs[eid]
        self._experiment_runs = [x for x in (getattr(self, "_experiment_runs", []) or []) if str(x.get("id")) != rid]
        self._vs_sel_idx_a = 0
        self._vs_sel_idx_b = 1
        self._ayarlari_kaydet(sessiz=True)
        self._kosumlari_tabloya_bas()
        self._deney_istatistiklerini_guncelle()
        self._deney_grafiklerini_ciz()
    def _tespit_et_deney_parametreleri(self, info: Dict[str, Any], karsilastirilan_parametreler: Optional[Set[str]] = None) -> Set[str]:
        """Modelin ait olduğu deneyde kıyaslanan / deneyi yapılan hiperparametreleri tespit eder."""
        deney_parametreleri: Set[str] = set()
        if karsilastirilan_parametreler:
            for p in karsilastirilan_parametreler:
                if p:
                    deney_parametreleri.add(str(p).strip().lower())
        hp = info.get("hyperparams") or {}
        run_name = str(hp.get("run_name") or info.get("name") or "").lower()
        exp_name = str(info.get("_experiment_name") or info.get("experiment_name") or getattr(self, "_selected_experiment_name", "") or "").lower()
        exp_hyp = str(info.get("hypothesis") or getattr(self, "_selected_experiment_hypothesis", "") or "").lower()
        gecerli_param_keys = {spec["key"].lower(): spec["key"] for spec in EVREN_PARAM_SPECS}
        for k_low, k_orig in gecerli_param_keys.items():
            if f"deney-{k_low}" in exp_name or f"deney_{k_low}" in exp_name or exp_name == f"deney {k_low}" or exp_name.endswith(f"-{k_low}") or exp_name.endswith(f"_{k_low}"):
                deney_parametreleri.add(k_orig)
        for k_low, k_orig in gecerli_param_keys.items():
            pattern = rf"(?:^|[_\- ]){re.escape(k_low)}[_\- ]"
            if re.search(pattern, run_name) or run_name.endswith(f"_{k_low}") or run_name.endswith(f"-{k_low}"):
                deney_parametreleri.add(k_orig)
        for k_low, k_orig in gecerli_param_keys.items():
            if re.search(rf"\b{re.escape(k_low)}\b", exp_hyp):
                deney_parametreleri.add(k_orig)
        if hasattr(self, "_vs_aktif_farkli_hp") and self._vs_aktif_farkli_hp:
            for p in self._vs_aktif_farkli_hp:
                if p:
                    deney_parametreleri.add(str(p).strip())
        return deney_parametreleri
    def _kosum_ayrinti_penceresi(self, run: Dict[str, Any], karsilastirilan_parametreler: Optional[Set[str]] = None):
        """Modelin eğitim tarihini, veri setini, metriklerini ve tüm hiperparametrelerini gösteren
        ve doğrudan 'Tekrar Eğit' imkanı sunan ayrıntı penceresini açar.
        """
        if not run:
            return
        info = self._run_bilgisi_zenginlestir(run, getattr(self, "_selected_experiment_id", None))
        hp = info.get("hyperparams") or {}
        fm = info.get("final_metrics") or {}
        is_deleted = bool(info.get("_deleted"))
        ad = hp.get("run_name") or info.get("name") or info.get("architecture") or str(info.get("id") or "Model")[:12]
        deney_parametreleri = self._tespit_et_deney_parametreleri(info, karsilastirilan_parametreler)
        win = tk.Toplevel(self.dialog)
        win.title(f"Model Ayrıntıları — {ad}")
        win.configure(bg=BG_PANEL)
        win.geometry("720x620")
        win.minsize(640, 520)
        win.transient(self.dialog)
        win.grab_set()
        pencereyi_ortala(win, self.dialog)
        hdr = tk.Frame(
            win, bg="#071321", padx=16, pady=12, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#dc2626" if is_deleted else "#0284c7",
        )
        hdr.pack(fill="x", padx=14, pady=(12, 8))
        tk.Label(
            hdr, text=f"🔍  {ad}",
            bg="#071321", fg="#f8fafc", font=("Segoe UI", 12, "bold"),
        ).pack(side="left")
        if is_deleted:
            r_txt, r_bg, r_fg, r_bd = "❌  SİLİNDİ", "#2a0a0e", "#ef4444", "#dc2626"
        else:
            st_raw = str(info.get("status") or "COMPLETED")
            r_txt = "✅  Tamamlandı" if st_raw == "COMPLETED" else STATUS_TR.get(st_raw, st_raw)
            r_bg, r_fg, r_bd = "#062e20", "#34d399", "#10b981"
        tk.Label(
            hdr, text=r_txt, bg=r_bg, fg=r_fg,
            font=("Segoe UI", 9, "bold"), padx=10, pady=3,
            highlightthickness=1, highlightbackground=r_bd,
        ).pack(side="right")
        ozet_box = tk.Frame(
            win, bg=BG_KART, padx=14, pady=10, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        ozet_box.pack(fill="x", padx=14, pady=(0, 8))
        ozet_box.columnconfigure(0, weight=1, uniform="ozet_col")
        ozet_box.columnconfigure(1, weight=1, uniform="ozet_col")
        egitim_tarihi = self._format_tarih_str(
            info.get("created_at") or info.get("started_at") or info.get("completed_at")
        )
        if is_deleted and info.get("_deleted_at"):
            tarih_gosterim = f"{egitim_tarihi}  (Silindi: {self._format_tarih_str(info.get('_deleted_at'))})"
        else:
            tarih_gosterim = egitim_tarihi
        ds_name = str(info.get("dataset_name") or "-")
        ver_tag = info.get("version_tag") or info.get("dataset_version_tag") or (
            f"v{info['dataset_version']}" if info.get("dataset_version") else ""
        )
        ds_gosterim = f"{ds_name} ({ver_tag})" if ver_tag and ver_tag != "-" else ds_name
        proj_ad = str(info.get("project_name") or "-")
        exp_ad = str(info.get("_experiment_name") or info.get("experiment_name") or "-")
        arch_ad = str(info.get("architecture") or hp.get("arch") or "-")
        task_ad = str(hp.get("task") or "detect").upper()
        dur_sec = info.get("duration_seconds")
        if dur_sec:
            dk = int(dur_sec) // 60
            sn = int(dur_sec) % 60
            sure_str = f"{dk} dk {sn} sn"
        elif info.get("actual_gpu_hours"):
            sure_str = f"{float(info['actual_gpu_hours']):.2f} sa"
        else:
            sure_str = "-"
        gpu_str = f"{info.get('gpu_count', 1)}x GPU" if info.get("gpu_count") else "EVREN H200"
        cr_val = info.get("actual_cr") if info.get("actual_cr") is not None else info.get("credits_consumed")
        cr_str = f"{float(cr_val):.2f} CR" if cr_val is not None else "-"
        aciklama_not = self._get_job_description(info) or "-"
        ozet_alanlar = [
            ("Model / Koşum Adı:", str(ad)),
            ("Eğitim Tarihi:", tarih_gosterim),
            ("Eğitildiği Veri Seti:", ds_gosterim),
            ("Proje & Deney:", f"{proj_ad}  /  {exp_ad}"),
            ("Mimari & Görev:", f"YOLO {arch_ad}  ·  {task_ad}"),
            ("Süre / GPU / Kredi:", f"{sure_str}  ·  {gpu_str}  ·  {cr_str}"),
        ]
        for idx_o, (lbl_o, val_o) in enumerate(ozet_alanlar):
            r_o = idx_o // 2
            c_o = idx_o % 2
            cell_f = tk.Frame(ozet_box, bg=BG_KART)
            cell_f.grid(row=r_o, column=c_o, sticky="ew", padx=(0, 10) if c_o == 0 else (10, 0), pady=2)
            tk.Label(cell_f, text=lbl_o, bg=BG_KART, fg="#94a3b8", font=("Segoe UI", 8, "bold"), anchor="w").pack(anchor="w")
            tk.Label(cell_f, text=val_o, bg=BG_KART, fg="#ffffff", font=("Segoe UI", 9), anchor="w", wraplength=310, justify="left").pack(anchor="w")
        if aciklama_not and aciklama_not != "-":
            not_f = tk.Frame(ozet_box, bg="#061220", padx=8, pady=4, highlightthickness=1, highlightbackground=BORDER)
            not_f.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))
            tk.Label(not_f, text=f"📝 Açıklama / Not: {aciklama_not}", bg="#061220", fg="#cbd5e1", font=("Segoe UI", 8), anchor="w", wraplength=640, justify="left").pack(fill="x")
        met_bar = tk.Frame(win, bg=BG_PANEL)
        met_bar.pack(fill="x", padx=14, pady=(0, 8))
        for ci in range(5):
            met_bar.columnconfigure(ci, weight=1, uniform="met_pill")
        f1_calc = self._calc_f1(fm.get("precision"), fm.get("recall"), fm.get("f1") or fm.get("f1_score"))
        pill_defs = [
            ("🎯 mAP@50", self._pct_str(fm.get("mAP50") or fm.get("mAP_50") or fm.get("map50"))),
            ("📈 mAP@50-95", self._pct_str(fm.get("mAP50_95") or fm.get("mAP_50_95") or fm.get("map50_95"))),
            ("🔍 Precision", self._pct_str(fm.get("precision") or fm.get("prec"))),
            ("👁️ Recall", self._pct_str(fm.get("recall") or fm.get("rec"))),
            ("⭐ F1-Score", f"%{f1_calc:.2f}" if f1_calc is not None else "-"),
        ]
        for ci, (p_lbl, p_val) in enumerate(pill_defs):
            pf = tk.Frame(met_bar, bg="#081726", padx=8, pady=5, highlightthickness=1, highlightbackground="#1e3a5f")
            pf.grid(row=0, column=ci, sticky="nsew", padx=(0 if ci == 0 else 3, 0 if ci == 4 else 3))
            tk.Label(pf, text=p_lbl, bg="#081726", fg="#94a3b8", font=("Segoe UI", 7, "bold")).pack(anchor="w")
            tk.Label(pf, text=p_val, bg="#081726", fg="#ffffff", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        hp_frame = tk.Frame(
            win, bg=BG_KART, bd=1, relief="flat",
            highlightthickness=1, highlightbackground=BORDER,
        )
        hp_frame.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        hp_frame.columnconfigure(0, weight=1)
        hp_frame.rowconfigure(1, weight=1)
        hp_title_bar = tk.Frame(hp_frame, bg="#071321", padx=12, pady=6)
        hp_title_bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        tk.Label(
            hp_title_bar, text="⚙️  Tüm Eğitim Hiperparametreleri",
            bg="#071321", fg="#38bdf8", font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        tk.Label(
            hp_title_bar, text="🟢 Deneyde kıyaslanan parametre yeşil renkle vurgulanır",
            bg="#071321", fg="#34d399", font=("Segoe UI", 8, "bold"),
        ).pack(side="right")
        hp_cv = tk.Canvas(hp_frame, bg=BG_KART, highlightthickness=0, bd=0)
        hp_sc = ttk.Scrollbar(hp_frame, orient="vertical", command=hp_cv.yview)
        hp_cv.configure(yscrollcommand=hp_sc.set)
        hp_cv.grid(row=1, column=0, sticky="nsew")
        hp_sc.grid(row=1, column=1, sticky="ns")
        hp_inner = tk.Frame(hp_cv, bg=BG_KART, padx=10, pady=8)
        hp_win_id = hp_cv.create_window((0, 0), window=hp_inner, anchor="nw")
        hp_inner.bind("<Configure>", lambda _e: hp_cv.configure(scrollregion=hp_cv.bbox("all")))
        hp_cv.bind("<Configure>", lambda e: hp_cv.itemconfig(hp_win_id, width=e.width))
        tuval_tekerlek_bagla(hp_cv, adim_piksel=48)
        hp_inner.columnconfigure(0, weight=2, uniform="hp_pair")
        hp_inner.columnconfigure(1, weight=2, uniform="hp_pair")
        hp_inner.columnconfigure(2, weight=2, uniform="hp_pair")
        hp_inner.columnconfigure(3, weight=2, uniform="hp_pair")
        for ci, h_txt in enumerate(["Parametre", "Değer", "Parametre", "Değer"]):
            tk.Label(
                hp_inner, text=h_txt, bg="#0d2238", fg="#94a3b8",
                font=("Segoe UI", 8, "bold"), anchor="w", padx=8, pady=4,
            ).grid(row=0, column=ci, sticky="ew", padx=(1 if ci != 2 else 6, 1), pady=(0, 4))
        cur_row = 1
        gosterilen_keys = set()
        deney_param_low = {p.lower() for p in deney_parametreleri}
        def _cift_satir_yaz(cift_listesi):
            nonlocal cur_row
            for pair_idx in range(0, len(cift_listesi), 2):
                chunk = cift_listesi[pair_idx:pair_idx + 2]
                base_bg = "#081526" if (pair_idx // 2) % 2 == 0 else "#06111e"
                for slot, (k_key, v_txt) in enumerate(chunk):
                    col_k = slot * 2
                    col_v = slot * 2 + 1
                    is_exp = (k_key in deney_parametreleri) or (str(k_key).lower() in deney_param_low)
                    cell_bg = "#072a1e" if is_exp else base_bg
                    k_fg = "#34d399" if is_exp else "#cbd5e1"
                    v_fg = "#10b981" if is_exp else "#ffffff"
                    k_font = ("Consolas", 8, "bold") if is_exp else ("Consolas", 8)
                    v_font = ("Segoe UI", 9, "bold") if is_exp else ("Segoe UI", 8)
                    k_disp = f"★ {k_key}" if is_exp else k_key
                    tk.Label(
                        hp_inner, text=k_disp, bg=cell_bg, fg=k_fg, font=k_font,
                        anchor="w", padx=8, pady=3,
                    ).grid(row=cur_row, column=col_k, sticky="ew", padx=(6 if slot == 1 else 1, 1), pady=1)
                    tk.Label(
                        hp_inner, text=v_txt, bg=cell_bg, fg=v_fg, font=v_font,
                        anchor="w", padx=8, pady=3,
                    ).grid(row=cur_row, column=col_v, sticky="ew", padx=(1, 1), pady=1)
                cur_row += 1
        for grp_code, grp_title in EVREN_PARAM_GROUPS:
            grp_specs = [s for s in EVREN_PARAM_SPECS if s["group"] == grp_code]
            if not grp_specs:
                continue
            tk.Label(
                hp_inner, text=f"{grp_title}",
                bg="#0a1c30", fg="#f59e0b", font=("Segoe UI", 8, "bold"),
                anchor="w", padx=8, pady=4,
            ).grid(row=cur_row, column=0, columnspan=4, sticky="ew", pady=(6, 2))
            cur_row += 1
            satir_verisi = []
            for spec in grp_specs:
                k = spec["key"]
                gosterilen_keys.add(k)
                def_val = spec.get("default", "")
                if k == "arch":
                    raw_v = arch_ad if arch_ad != "-" else def_val
                elif k in hp and hp.get(k) is not None:
                    raw_v = hp.get(k)
                else:
                    raw_v = def_val
                val_str = ", ".join(map(str, raw_v)) if isinstance(raw_v, (list, tuple)) else str(raw_v)
                satir_verisi.append((k, val_str))
            _cift_satir_yaz(satir_verisi)
        ekstra_keys = [
            k for k in sorted(hp.keys())
            if k not in gosterilen_keys and k not in ("run_name", "task", "project_name", "experiment_id", "project_id")
        ]
        if ekstra_keys:
            tk.Label(
                hp_inner, text="⚙️ Diğer Parametreler",
                bg="#0a1c30", fg="#38bdf8", font=("Segoe UI", 8, "bold"),
                anchor="w", padx=8, pady=4,
            ).grid(row=cur_row, column=0, columnspan=4, sticky="ew", pady=(6, 2))
            cur_row += 1
            ekstra_verisi = []
            for ek in ekstra_keys:
                ev = hp.get(ek)
                ev_str = ", ".join(map(str, ev)) if isinstance(ev, (list, tuple)) else str(ev)
                ekstra_verisi.append((ek, ev_str))
            _cift_satir_yaz(ekstra_verisi)
        alt_bar = tk.Frame(win, bg=BG_PANEL, padx=14, pady=10)
        alt_bar.pack(fill="x")
        def _tekrar_egit_bas():
            win.destroy()
            self._kosumu_tekrar_egit(info)
        tk.Button(
            alt_bar, text="🔁  Bu Modeli Tekrar Eğit (EVREN H200 GPU)",
            bg="#d97706", activebackground="#f59e0b",
            fg="#040c17", activeforeground="#040c17",
            font=("Segoe UI", 9, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=14, pady=7,
            command=_tekrar_egit_bas,
        ).pack(side="left", padx=(0, 8))
        if (not is_deleted) and info.get("status") == "COMPLETED":
            tk.Button(
                alt_bar, text="📥 Modeli İndir (.pt)",
                bg="#059669", activebackground="#10b981",
                fg="white", font=("Segoe UI", 9, "bold"),
                relief="flat", bd=0, cursor="hand2", padx=12, pady=7,
                command=lambda r_item=info: (win.destroy(), self._kosum_modeli_indir_baslat(r_item)),
            ).pack(side="left", padx=(0, 8))
        if is_deleted:
            def _gizle_bas():
                if messagebox.askyesno(
                    "Kaydı Gizle",
                    f"'{ad}' silinmiş model kaydını listeden tamamen kaldırmak istiyor musunuz?",
                    parent=win,
                ):
                    win.destroy()
                    self._silinen_kosum_kaydini_kaldir(info)
            tk.Button(
                alt_bar, text="🧹 Kaydı Listeden Gizle",
                bg="#263040", activebackground="#334155",
                fg="#cbd5e1", font=("Segoe UI", 8, "bold"),
                relief="flat", bd=0, cursor="hand2", padx=10, pady=7,
                command=_gizle_bas,
            ).pack(side="left")
        tk.Button(
            alt_bar, text="Kapat",
            bg="#1e293b", activebackground="#334155",
            fg="#cbd5e1", font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, cursor="hand2", padx=14, pady=7,
            command=win.destroy,
        ).pack(side="right")
