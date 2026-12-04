"""EVREN Proje Yönetimi, API & Bağlantı Mixin'i."""
from __future__ import annotations
from uygulamalar.evren.sabitler import (
    re,
    threading,
    tk,
    Path,
    Image,
    ImageOps,
    ImageTk,
    filedialog,
    messagebox,
    simpledialog,
    Any,
    Dict,
    List,
    Optional,
    gunluk_yaz,
    normalize_api_url,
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
)
class EvrenProjelerMixin:
    def _toggle_api_popover(self):
        if getattr(self, "_api_popover_acik", False):
            self._api_popover.place_forget()
            self._api_popover_acik = False
        else:
            self._api_popover.place(relx=1.0, x=-14, y=42, anchor="ne")
            self._api_popover.lift()
            self._api_popover_acik = True
            if hasattr(self, "lbl_popover_durum"):
                ad = self._user_info.get("full_name") or self._user_info.get("email")
                if self.bagli_mi and ad:
                    self.lbl_popover_durum.config(text=f"🟢 Bağlı ({ad})", fg=FG_SUCCESS)
                else:
                    self.lbl_popover_durum.config(text="⚪ Çevrimdışı / Bağlantı Bekleniyor", fg=FG_MUTED)
    def _kur_api_popover(self, pop: tk.Frame):
        pop.columnconfigure(0, weight=1)
        hdr = tk.Frame(pop, bg="#071526")
        hdr.pack(fill="x", pady=(0, 6))
        tk.Label(
            hdr, text="🔐  EVREN Platform API Bağlantısı",
            bg="#071526", fg=FG_CYAN, font=("Segoe UI", 10, "bold"),
        ).pack(side="left")
        tk.Button(
            hdr, text="✕", bg="#162e45", activebackground="#7f1d1d",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=6, pady=1, command=self._toggle_api_popover,
        ).pack(side="right")
        tk.Label(
            pop, text="API anahtarınız ile EVREN GPU kümesine bağlanın.",
            bg="#071526", fg=FG_MUTED, font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(0, 6))
        tk.Label(pop, text="API URL:", bg="#071526", fg=FG_METIN, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Entry(
            pop, textvariable=self.api_url_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9),
            bd=1, highlightthickness=1, highlightbackground=BORDER,
        ).pack(fill="x", ipady=3, pady=(2, 6))
        tk.Label(pop, text="API Key (X-API-Key):", bg="#071526", fg=FG_METIN, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        key_box = tk.Frame(pop, bg="#071526")
        key_box.pack(fill="x", pady=(2, 6))
        key_box.columnconfigure(0, weight=1)
        self._api_key_show_var = tk.BooleanVar(value=False)
        self.en_pop_api_key = tk.Entry(
            key_box, textvariable=self.api_key_var, show="•",
            bg=BG_ENTRY, fg=FG_CYAN, insertbackground="white", relief="flat",
            font=("Segoe UI", 9, "bold"), bd=1, highlightthickness=1, highlightbackground=BORDER,
        )
        self.en_pop_api_key.grid(row=0, column=0, sticky="ew", ipady=3, padx=(0, 4))
        def _toggle_key():
            if self._api_key_show_var.get():
                self.en_pop_api_key.config(show="•")
                self._api_key_show_var.set(False)
            else:
                self.en_pop_api_key.config(show="")
                self._api_key_show_var.set(True)
        tk.Button(
            key_box, text="👁", bg="#162e45", activebackground="#214466",
            fg="white", font=("Segoe UI", 8), relief="flat", bd=0, cursor="hand2", padx=6, pady=2,
            command=_toggle_key,
        ).grid(row=0, column=1)
        self.lbl_popover_durum = tk.Label(
            pop, text="⚪ Çevrimdışı", bg="#071526", fg=FG_MUTED, font=("Segoe UI", 8, "bold"),
        )
        self.lbl_popover_durum.pack(anchor="w", pady=(0, 8))
        btn_bar = tk.Frame(pop, bg="#071526")
        btn_bar.pack(fill="x")
        tk.Button(
            btn_bar, text="💾 Kaydet", bg="#162e45", activebackground="#214466",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=10, pady=4, command=lambda: self._ayarlari_kaydet(sessiz=False),
        ).pack(side="left")
        tk.Button(
            btn_bar, text="⚡ Bağlan & Senkronize Et", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
            cursor="hand2", padx=12, pady=4, command=self._baglanti_ve_senkronize_baslat,
        ).pack(side="right")
    def _toggle_yeni_proje_kutusu(self):
        if getattr(self, "_yeni_proje_acik", False):
            self.yeni_proje_kutusu.grid_remove()
            self._yeni_proje_acik = False
            self.btn_yeni_proje_toggle.config(text="➕ Yeni", bg="#059669")
        else:
            self.yeni_proje_kutusu.grid()
            self._yeni_proje_acik = True
            self.btn_yeni_proje_toggle.config(text="✕ Kapat", bg="#162e45")
    def _proje_sec(self, pid):
        self._selected_project_id = pid
        if pid:
            proje = next((p for p in self._projects if p["id"] == pid), None)
            if proje:
                self.ds_proje_filtre_var.set(proje["name"])
                self.train_project_var.set(proje["name"])
                if hasattr(self, "lbl_ds_proje_baslik"):
                    self.lbl_ds_proje_baslik.config(text=f"📁 {proje['name']}")
                if hasattr(self, "lbl_aktif_proje_bilgi"):
                    self.lbl_aktif_proje_bilgi.config(text=f"Proje: {proje['name']}", fg=FG_CYAN)
                if hasattr(self, "btn_ds_projeye_bagla"):
                    self.btn_ds_projeye_bagla.pack_forget()
        else:
            self.ds_proje_filtre_var.set("Tüm Projeler")
            if hasattr(self, "lbl_ds_proje_baslik"):
                self.lbl_ds_proje_baslik.config(text="📁 Tüm Veri Setlerim")
            if hasattr(self, "lbl_aktif_proje_bilgi"):
                self.lbl_aktif_proje_bilgi.config(text="Filtre: Tüm Projeler", fg=FG_MUTED)
            if hasattr(self, "btn_ds_projeye_bagla"):
                self.btn_ds_projeye_bagla.pack(side="right")
        self._proje_kartlarini_ciz()
        self._yukle_ozetini_guncelle()
        self._datasetleri_yukle()
    def _proje_listesine_don(self):
        self._proje_gorunum_durumu = "liste"
        self.prj_view_detay.grid_forget()
        self.prj_view_liste.grid(row=0, column=0, sticky="nsew")
        self._proje_kartlarini_ciz()
    def _proje_ikon_yukle(self, pid: str):
        yol = self.proje_ikonlari.get(pid)
        if not yol:
            return None
        p = Path(yol)
        if not p.is_file():
            return None
        try:
            with Image.open(p) as im:
                im_conv = im.convert("RGBA")
                fitted = ImageOps.fit(im_conv, (96, 96), method=Image.Resampling.LANCZOS)
                tk_img = ImageTk.PhotoImage(fitted)
                self._proje_ikon_resimleri[pid] = tk_img
                return tk_img
        except Exception:
            return None
    def _proje_ikon_ayarla_menu(self, event, pid: str):
        p_obj = next((x for x in self._projects if x["id"] == pid), None)
        p_name = p_obj.get("name", "Proje") if p_obj else "Proje"
        menu = tk.Menu(
            self.dialog, tearoff=0,
            bg="#0b1b2e", fg="#f8fafc", activebackground="#0284c7", activeforeground="white",
            font=("Segoe UI", 9),
        )
        menu.add_command(label=f"✏️ Projeyi Yeniden Adlandır...", command=lambda: self._proje_ad_degistir(pid, p_name))
        menu.add_command(label="🖼️ İkon Ayarla (Resim Seç)...", command=lambda: self._proje_resim_sec(pid))
        if pid in self.proje_ikonlari:
            menu.add_command(label="🔄 Varsayılan İkona Dön", command=lambda: self._proje_ikon_sifirla(pid))
        menu.add_separator()
        menu.add_command(label=f"🗑️ Projeyi Sil ({p_name})", command=lambda: self._proje_sil(pid, p_name))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
    def _proje_ad_degistir(self, pid: str, eski_ad: str):
        yeni_ad = simpledialog.askstring(
            "Projeyi Yeniden Adlandır",
            f"'{eski_ad}' için yeni proje adını girin:",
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
                self.client.update_project(pid, name=yeni_ad)
                self._log_ekle(f"Proje yeniden adlandırıldı: {eski_ad} -> {yeni_ad}")
                def _u():
                    self._projeleri_yukle()
                    messagebox.showinfo("Başarılı", f"Proje adı '{yeni_ad}' olarak güncellendi.", parent=self.dialog)
                self.dialog.after(0, _u)
            except Exception as e:
                self._log_ekle(f"[HATA] Proje adı değiştirilemedi: {e}")
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", f"Proje adı güncellenemedi:\n{err}", parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
    def _proje_sil(self, pid: str, p_name: str):
        onay = messagebox.askyesno(
            "Projeyi Sil",
            f"'{p_name}' projesini EVREN üzerinden silmek istediğinize emin misiniz?\n\nBu işlem geri alınamaz.",
            icon="warning",
            parent=self.dialog,
        )
        if not onay:
            return
        def _w():
            try:
                self.client.delete_project(pid)
                self._log_ekle(f"Proje silindi: {p_name}")
                def _u():
                    if self._selected_project_id == pid:
                        self._selected_project_id = None
                    self._projeleri_yukle()
                    messagebox.showinfo("Başarılı", f"'{p_name}' projesi başarıyla silindi.", parent=self.dialog)
                self.dialog.after(0, _u)
            except Exception as e:
                self._log_ekle(f"[HATA] Proje silinemedi: {e}")
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", f"Proje silinemedi:\n{err}", parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
    def _proje_resim_sec(self, pid: str):
        yol = filedialog.askopenfilename(
            parent=self.dialog,
            title="Proje İkonu İçin Resim Seçin",
            filetypes=[("Görsel Dosyaları", "*.png *.jpg *.jpeg *.webp *.ico *.bmp"), ("Tüm Dosyalar", "*.*")],
        )
        if not yol:
            return
        self.proje_ikonlari[pid] = yol
        self._ayarlari_kaydet(sessiz=True)
        self._proje_kartlarini_ciz()
    def _proje_ikon_sifirla(self, pid: str):
        self.proje_ikonlari.pop(pid, None)
        self._proje_ikon_resimleri.pop(pid, None)
        self._ayarlari_kaydet(sessiz=True)
        self._proje_kartlarini_ciz()
    def _proje_kartlarini_ciz(self):
        if not hasattr(self, "prj_kart_frame") or not self.prj_kart_frame.winfo_exists():
            return
        for w in self.prj_kart_frame.winfo_children():
            w.destroy()
        self.prj_kart_frame.columnconfigure(0, weight=1)
        q = self.proje_ara_var.get().strip().lower()
        filtreli = [p for p in self._projects if not q or q in p.get("name", "").lower()]
        tum_secili = (self._selected_project_id is None) or (self.ds_proje_filtre_var.get() == "Tüm Projeler")
        tum_bg = "#0d2744" if tum_secili else "#081526"
        tum_border = FG_CYAN if tum_secili else BORDER
        tum_item = tk.Frame(
            self.prj_kart_frame, bg=tum_bg, bd=1, relief="flat",
            highlightthickness=2 if tum_secili else 1, highlightbackground=tum_border,
            padx=12, pady=10, cursor="hand2",
        )
        tum_item.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        tum_item.columnconfigure(1, weight=1)
        tk.Label(
            tum_item, text="📁", bg=tum_bg, fg=FG_VURGU,
            font=("Segoe UI", 14), cursor="hand2",
        ).grid(row=0, column=0, rowspan=2, padx=(0, 10))
        l_tum_ad = tk.Label(
            tum_item, text="Tüm Veri Setlerim", bg=tum_bg,
            fg=FG_CYAN if tum_secili else FG_METIN, font=("Segoe UI", 10, "bold"),
            anchor="w", cursor="hand2",
        )
        l_tum_ad.grid(row=0, column=1, sticky="w")
        l_tum_alt = tk.Label(
            tum_item, text=f"Genel Katalog · {len(self._datasets)} Veri Seti", bg=tum_bg,
            fg=FG_MUTED, font=("Segoe UI", 8), anchor="w", cursor="hand2",
        )
        l_tum_alt.grid(row=1, column=1, sticky="w")
        for w in (tum_item, l_tum_ad, l_tum_alt):
            w.bind("<Button-1>", lambda _e: self._proje_sec(None))
            w.bind("<Enter>", lambda _e, f=tum_item: f.config(highlightbackground=FG_CYAN))
            w.bind("<Leave>", lambda _e, f=tum_item, s=tum_secili, b=tum_border: f.config(highlightbackground=b))
        if not filtreli and self._projects:
            tk.Label(
                self.prj_kart_frame, text=f"'{q}' ile eşleşen proje yok.",
                bg=BG_ENTRY, fg=FG_MUTED, font=("Segoe UI", 8), pady=20,
            ).grid(row=1, column=0, sticky="ew")
            return
        for idx, p in enumerate(filtreli):
            pid = p["id"]
            ad = p.get("name", "İsimsiz Proje")
            is_public = p.get("visibility") == "public"
            vis_txt = "🌐 Açık" if is_public else "🔒 Özel"
            vis_fg = FG_SUCCESS if is_public else FG_VURGU
            tarih = str(p.get("created_at", ""))[:10] or "-"
            secili = (pid == self._selected_project_id) and not tum_secili
            kenar_renk = FG_CYAN if secili else BORDER
            item_bg = "#0d2744" if secili else "#081526"
            kart = tk.Frame(
                self.prj_kart_frame, bg=item_bg, bd=1, relief="flat",
                highlightthickness=2 if secili else 1, highlightbackground=kenar_renk,
                padx=10, pady=9, cursor="hand2",
            )
            kart.grid(row=idx + 1, column=0, sticky="ew", pady=(0, 6))
            kart.columnconfigure(1, weight=1)
            ozel_img = self._proje_ikon_yukle(pid)
            if ozel_img is not None:
                ikon_w = tk.Label(kart, image=ozel_img, bg=item_bg, cursor="hand2")
                ikon_w.grid(row=0, column=0, rowspan=2, padx=(0, 10))
            else:
                ikon_w = tk.Label(
                    kart, text="📂" if secili else "📁", bg=item_bg,
                    fg=FG_CYAN if secili else FG_VURGU,
                    font=("Segoe UI", 14), cursor="hand2",
                )
                ikon_w.grid(row=0, column=0, rowspan=2, padx=(0, 10))
            l_ad = tk.Label(
                kart, text=ad, bg=item_bg, fg=FG_CYAN if secili else FG_METIN,
                font=("Segoe UI", 10, "bold"), anchor="w", justify="left", wraplength=168, cursor="hand2",
            )
            l_ad.grid(row=0, column=1, sticky="w")
            btn_del_prj = self._cop_butonu_olustur(
                kart,
                command=lambda i=pid, a=ad: self._proje_sil(i, a),
                width=27,
                height=25,
            )
            btn_del_prj.grid(row=0, column=2, rowspan=2, padx=(6, 0), sticky="e")
            info_row = tk.Frame(kart, bg=item_bg)
            info_row.grid(row=1, column=1, sticky="ew")
            l_vis = tk.Label(info_row, text=vis_txt, bg="#0c2038", fg=vis_fg, font=("Segoe UI", 8, "bold"), padx=5, pady=1)
            l_vis.pack(side="left", padx=(0, 6))
            l_trh = tk.Label(info_row, text=tarih, bg=item_bg, fg=FG_MUTED, font=("Segoe UI", 8))
            l_trh.pack(side="left")
            for w in (kart, l_ad, info_row, l_trh, ikon_w):
                w.bind("<Button-1>", lambda _e, i=pid: self._proje_sec(i))
                w.bind("<Button-3>", lambda e, i=pid: self._proje_ikon_ayarla_menu(e, i))
                w.bind("<Enter>", lambda _e, f=kart: f.config(highlightbackground=FG_CYAN))
                w.bind("<Leave>", lambda _e, f=kart, b=kenar_renk: f.config(highlightbackground=b))
    def _proje_ici_kartlari_ciz(self, ds_list, yukleniyor=False):
        if not hasattr(self, "prj_ds_kart_frame") or not self.prj_ds_kart_frame.winfo_exists():
            return
        for w in self.prj_ds_kart_frame.winfo_children():
            w.destroy()
        for col in range(3):
            self.prj_ds_kart_frame.columnconfigure(col, weight=1, uniform="prj_ds_col")
        if yukleniyor:
            tk.Label(
                self.prj_ds_kart_frame, text="⏳  Proje veri setleri yükleniyor...",
                bg=BG_ENTRY, fg=FG_CYAN, font=("Segoe UI", 11, "bold"), pady=60,
            ).grid(row=0, column=0, columnspan=3, sticky="nsew")
            return
        if not ds_list:
            bos_box = tk.Frame(self.prj_ds_kart_frame, bg=BG_ENTRY, pady=50)
            bos_box.grid(row=0, column=0, columnspan=3, sticky="nsew")
            tk.Label(
                bos_box, text="📂  Bu projede henüz bağlı bir veri seti bulunmuyor.",
                bg=BG_ENTRY, fg=FG_MUTED, font=("Segoe UI", 11, "bold"),
            ).pack(pady=(0, 12))
            btns = tk.Frame(bos_box, bg=BG_ENTRY)
            btns.pack()
            tk.Button(
                btns, text="🔗 Mevcut Veri Setlerinden Bağla", bg="#1e3a5f", fg="white",
                font=("Segoe UI", 9, "bold"), relief="flat", bd=0, padx=14, pady=6,
                cursor="hand2", command=lambda: self._alt_sekme_degistir("sub_veriseti"),
            ).pack(side="left", padx=6)
            tk.Button(
                btns, text="📦 Yeni Veri Seti Yükle", bg="#d97706", fg="#040c17",
                font=("Segoe UI", 9, "bold"), relief="flat", bd=0, padx=14, pady=6,
                cursor="hand2", command=lambda: self._alt_sekme_degistir("sub_yukle"),
            ).pack(side="left", padx=6)
            return
        for idx, d in enumerate(ds_list):
            did = d["id"]
            ad = d.get("name", "Veri Seti")
            adet = d.get("item_count", 0)
            score = d.get("health_score")
            hl_txt = f"Sağlık: %{score}" if score is not None else "Sağlık: -"
            hl_renk = FG_SUCCESS if (score or 0) >= 80 else (FG_VURGU if (score or 0) >= 60 else FG_MUTED)
            kart = tk.Frame(
                self.prj_ds_kart_frame, bg="#081526", bd=1, relief="flat",
                highlightthickness=1, highlightbackground=BORDER, padx=16, pady=14,
            )
            kart.grid(row=idx // 3, column=idx % 3, sticky="nsew", padx=6, pady=6)
            ust = tk.Frame(kart, bg="#081526")
            ust.pack(fill="x")
            tk.Label(ust, text="🗂️", bg="#081526", fg=FG_CYAN, font=("Segoe UI", 20)).pack(side="left")
            tk.Label(ust, text=hl_txt, bg="#0c2038", fg=hl_renk, font=("Segoe UI", 8, "bold"), padx=8, pady=3).pack(side="right", anchor="n")
            tk.Label(
                kart, text=ad, bg="#081526", fg=FG_METIN,
                font=("Segoe UI", 11, "bold"), anchor="w", justify="left", wraplength=250,
            ).pack(fill="x", pady=(8, 4))
            tk.Label(
                kart, text=f"🖼️ {adet:,} Görsel", bg="#081526", fg=FG_MUTED, font=("Segoe UI", 9), anchor="w",
            ).pack(fill="x", pady=(0, 12))
            btn_bar = tk.Frame(kart, bg="#081526")
            btn_bar.pack(fill="x", side="bottom")
            tk.Button(
                btn_bar, text="✨ Eğitime Git →", bg="#0284c7", activebackground="#0ea5e9",
                fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
                cursor="hand2", padx=10, pady=5,
                command=lambda x=did: self._proje_ds_egitime_git(x),
            ).pack(side="left", fill="x", expand=True, padx=(0, 4))
            tk.Button(
                btn_bar, text="📦 Veri Ekle", bg="#162e45", activebackground="#214466",
                fg=FG_CYAN, font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
                cursor="hand2", padx=10, pady=5,
                command=lambda x=did: self._proje_ds_yukle_git(x),
            ).pack(side="left", padx=(4, 0))
    def _proje_ds_egitime_git(self, did: str):
        self._selected_dataset_id = did
        self._ds_kart_secim_vurgula()
        self._on_dataset_secildi()
        if self._selected_project_id:
            p = next((x for x in self._projects if x["id"] == self._selected_project_id), None)
            if p:
                self.train_project_var.set(p["name"])
        elif hasattr(self, "_datasets"):
            ds = next((d for d in self._datasets if d["id"] == did), None)
            if ds and ds.get("project_name"):
                self.train_project_var.set(ds["project_name"])
        self._sekme_degistir("tab2")
    def _proje_ds_yukle_git(self, did: str):
        self._selected_dataset_id = did
        self._ds_kart_secim_vurgula()
        self._yukle_ozetini_guncelle()
        self._veri_seti_yukle_dialog(did=did)
    def _baglanti_ve_senkronize_baslat(self):
        key = self.api_key_var.get().strip()
        url = normalize_api_url(self.api_url_var.get())
        self.api_url_var.set(url)
        if not key:
            messagebox.showwarning(
                "API Anahtarı Gerekli",
                "Evren platformuna bağlanmak için lütfen API Anahtarınızı (evren_pl...) girin.",
                parent=self.dialog,
            )
            return
        self.client.configure(key, url)
        self.lbl_global_durum.config(text="⏳ Bağlanıyor...", fg=FG_VURGU)
        ds_scope = TR_SCOPE.get(self.ds_scope_var.get(), self.ds_scope_var.get())
        ds_sort = TR_SORT.get(self.ds_sort_var.get(), self.ds_sort_var.get())
        ds_order = TR_ORDER.get(self.ds_order_var.get(), self.ds_order_var.get())
        ds_health = self.ds_health_var.get()
        ds_search = self.ds_search_var.get()
        def _worker():
            try:
                info = self.client.test_connection()
                projects = self.client.list_projects()
                datasets = self.client.list_datasets(
                    scope=ds_scope,
                    sort=ds_sort,
                    order=ds_order,
                    health_grade=ds_health,
                    search=ds_search,
                    page_size=50,
                )
                tiers = self.client.get_compute_tiers()
                presets = self.client.get_presets()
                jobs_res = self.client.list_training_jobs(limit=30)
                def _ui():
                    if not self.dialog.winfo_exists():
                        return
                    self.bagli_mi = True
                    self._user_info = info.get("user", {})
                    self._balance_info = info.get("balance", {})
                    self._queue_info = info.get("queue_status", {})
                    self._projects = projects
                    self._datasets = datasets
                    for d in datasets:
                        if isinstance(d, dict) and d.get("id"):
                            self._dataset_cache_map[d["id"]] = d
                    self._compute_tiers = tiers
                    self._presets = presets
                    self._jobs = jobs_res.get("items", [])
                    self._ust_durumu_guncelle()
                    self._projeleri_tabloya_bas()
                    self._datasetleri_tabloya_bas()
                    self._egitim_seceneklerini_doldur()
                    self._kpi_ve_isleri_ciz()
                    self._deneyleri_yukle()
                    self._modelleri_yukle()
                    self._ayarlari_kaydet(sessiz=True)
                    gunluk_yaz(self.parent, f"[EVREN] Bağlantı kuruldu: {self._user_info.get('email', '')}")
                    self._log_ekle(f"Bağlantı başarılı · {len(projects)} proje, {len(datasets)} veri seti, {len(self._jobs)} eğitim işi senkronize edildi.")
                self.dialog.after(0, _ui)
            except Exception as exc:
                def _err(hata_msg=str(exc)):
                    if not self.dialog.winfo_exists():
                        return
                    self.bagli_mi = False
                    self.lbl_global_durum.config(text="🔴 Bağlantı Hatası", fg=FG_DANGER)
                    if hasattr(self, "lbl_alt_baglanti_ozet"):
                        self.lbl_alt_baglanti_ozet.config(text="🔴 Bağlantı Hatası", fg=FG_DANGER)
                    gunluk_yaz(self.parent, f"[EVREN HATA] {hata_msg}")
                self.dialog.after(0, _err)
        threading.Thread(target=_worker, daemon=True).start()
    def _projeleri_yukle(self):
        if not self.api_key_var.get().strip():
            return
        def _w():
            try:
                projects = self.client.list_projects()
                def _u():
                    self._projects = projects
                    self._projeleri_tabloya_bas()
                    self._egitim_seceneklerini_doldur()
                self.dialog.after(0, _u)
            except Exception as e:
                self.dialog.after(0, lambda err=e: messagebox.showerror("Proje Hatası", str(err), parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
    def _projeleri_tabloya_bas(self):
        self._proje_kartlarini_ciz()
        if not hasattr(self, "_proje_baslangic_ayarlandi"):
            self._proje_baslangic_ayarlandi = True
            self._proje_sec(None)
        elif self._selected_project_id and not any(p["id"] == self._selected_project_id for p in self._projects):
            self._proje_sec(None)
    def _on_proje_secildi(self, _e=None):
        pid = self._selected_project_id
        if not pid:
            return
        proje = next((p for p in self._projects if p["id"] == pid), None)
        if proje:
            is_public = proje.get("visibility") == "public"
            self.lbl_proje_bagli_baslik.config(text=f"📁  Evren Projeleri  ›  {proje['name']}")
            if hasattr(self, "lbl_proje_detay_vis"):
                self.lbl_proje_detay_vis.config(
                    text="🌐 Açık" if is_public else "🔒 Özel",
                    fg=FG_SUCCESS if is_public else FG_VURGU,
                )
            self.train_project_var.set(proje["name"])
        self._yukle_ozetini_guncelle()
        if getattr(self, "_proje_gorunum_durumu", "liste") == "detay":
            self._proje_ici_kartlari_ciz([], yukleniyor=True)
        def _fetch_ds():
            try:
                ds_list = self.client.get_project_datasets(pid)
                def _u():
                    if getattr(self, "_proje_gorunum_durumu", "liste") == "detay" and self._selected_project_id == pid:
                        self._proje_ici_kartlari_ciz(ds_list, yukleniyor=False)
                self.dialog.after(0, _u)
            except Exception:
                def _err_u():
                    if getattr(self, "_proje_gorunum_durumu", "liste") == "detay":
                        self._proje_ici_kartlari_ciz([], yukleniyor=False)
                self.dialog.after(0, _err_u)
        threading.Thread(target=_fetch_ds, daemon=True).start()
    def _yeni_proje_olustur(self):
        ham_ad = self.yeni_proje_ad_var.get().strip()
        ad = self._temiz_evren_adi(ham_ad)
        if not ad:
            messagebox.showwarning("Eksik Bilgi", "Lütfen yeni proje adını girin.", parent=self.dialog)
            return
        vis = TR_VIS.get(self.yeni_proje_vis_var.get(), self.yeni_proje_vis_var.get())
        def _w():
            try:
                created = self.client.create_project(ad, visibility=vis)
                projects = self.client.list_projects()
                def _u():
                    self._projects = projects
                    self.yeni_proje_ad_var.set("")
                    if created.get("id"):
                        self._selected_project_id = created["id"]
                    self._projeleri_tabloya_bas()
                    self._on_proje_secildi()
                    self._egitim_seceneklerini_doldur()
                    gunluk_yaz(self.parent, f"[EVREN] Yeni proje oluşturuldu: {ad}")
                    messagebox.showinfo("Başarılı", f"'{ad}' projesi EVREN'de oluşturuldu.", parent=self.dialog)
                self.dialog.after(0, _u)
            except Exception as e:
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", str(err), parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
    def _on_ds_proje_filtre_degisti(self):
        secilen = self.ds_proje_filtre_var.get()
        if secilen and secilen != "Tüm Projeler":
            p = next((x for x in self._projects if x["name"] == secilen), None)
            if p:
                self._selected_project_id = p["id"]
                self.train_project_var.set(p["name"])
                self._yukle_ozetini_guncelle()
        self._datasetleri_yukle()
    def _dataseti_projeye_bagla(self):
        if not self._selected_project_id or not self._selected_dataset_id:
            messagebox.showwarning("Eksik Seçim", "Lütfen hem bir proje hem de bir veri seti seçin.", parent=self.dialog)
            return
        pid, did = self._selected_project_id, self._selected_dataset_id
        def _w():
            try:
                self.client.link_dataset_to_project(pid, did)
                self.dialog.after(0, lambda: (
                    self._on_proje_secildi(),
                    messagebox.showinfo("Bağlandı", "Seçili veri seti aktif projeye bağlandı.", parent=self.dialog),
                ))
            except Exception as e:
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", str(err), parent=self.dialog))
        threading.Thread(target=_w, daemon=True).start()
    def _yukle_proje_seceneklerini_doldur(self):
        proje_adlari = [p["name"] for p in self._projects]
        if hasattr(self, "cb_yukle_yeni_proje"):
            vals_yeni = ["(Proje Bağlama)"] + proje_adlari
            self.cb_yukle_yeni_proje.configure(values=vals_yeni)
            if self.yukle_yeni_proje_var.get() not in vals_yeni:
                if self._selected_project_id:
                    p = next((x for x in self._projects if x["id"] == self._selected_project_id), None)
                    if p:
                        self.yukle_yeni_proje_var.set(p["name"])
                    else:
                        self.yukle_yeni_proje_var.set(proje_adlari[0] if proje_adlari else "(Proje Bağlama)")
                else:
                    self.yukle_yeni_proje_var.set(proje_adlari[0] if proje_adlari else "(Proje Bağlama)")
        if hasattr(self, "cb_yukle_proje"):
            vals_mevcut = ["Tüm Veri Setlerim"] + proje_adlari
            self.cb_yukle_proje.configure(values=vals_mevcut)
            if self.yukle_proje_var.get() not in vals_mevcut:
                self.yukle_proje_var.set("Tüm Veri Setlerim")
    def _on_yukle_proje_secildi(self):
        secilen_proje = self.yukle_proje_var.get()
        if secilen_proje == "Tüm Veri Setlerim" or not secilen_proje:
            self._yukle_proje_ds_listesi = list(self._datasets)
            self._yukle_dataset_listesini_guncelle()
            return
        proje = next((p for p in self._projects if p["name"] == secilen_proje), None)
        if not proje:
            self._yukle_proje_ds_listesi = list(self._datasets)
            self._yukle_dataset_listesini_guncelle()
            return
        pid = proje["id"]
        if hasattr(self, "cb_yukle_dataset"):
            self.cb_yukle_dataset.configure(values=["⏳ Projedeki veri setleri yükleniyor..."])
            self.yukle_dataset_var.set("⏳ Projedeki veri setleri yükleniyor...")
        def _fetch():
            try:
                ds_list = self.client.get_project_datasets(pid)
                def _u():
                    if not self.dialog.winfo_exists():
                        return
                    self._yukle_proje_ds_listesi = ds_list
                    self._yukle_dataset_listesini_guncelle()
                self.dialog.after(0, _u)
            except Exception as exc:
                self.dialog.after(0, lambda err=exc: self._log_ekle(f"Proje datasetleri alınamadı: {err}"))
        threading.Thread(target=_fetch, daemon=True).start()
    def _on_train_project_degisti(self, _e=None):
        """Kullanıcı hedef projeyi değiştirdiğinde projenin mevcut görünürlük durumunu yansıtır."""
        pname = self.train_project_var.get()
        p = next((x for x in getattr(self, "_projects", []) if x.get("name") == pname), None)
        if p and p.get("visibility"):
            self._set_model_visibility(p.get("visibility"))
    def _secili_proje_id_bul(self) -> Optional[str]:
        pname = self.train_project_var.get()
        p = next((x for x in self._projects if x["name"] == pname), None)
        return p["id"] if p else self._selected_project_id
    @staticmethod
    def _sonraki_versiyon_hesapla(versiyonlar: List[Dict[str, Any]]) -> str:
        """Mevcut model sürümlerinden en yüksek ana sürümü bulur ve +1 artırır (v1.0 -> v2.0 -> v3.0)."""
        import re
        max_major = 0
        for v in versiyonlar:
            tag = str(v.get("version_tag") or "")
            m = re.search(r"v?(\d+)", tag, re.IGNORECASE)
            if m:
                try:
                    max_major = max(max_major, int(m.group(1)))
                except Exception:
                    pass
        if max_major <= 0:
            max_major = max(1, len(versiyonlar))
        return f"v{max_major + 1}.0"
    def _dry_run_hesapla(self):
        if not self.bagli_mi:
            messagebox.showwarning("Bağlantı Yok", "Önce EVREN platformuna bağlanın.", parent=self.dialog)
            return
        if not self._selected_dataset_id and not self._selected_version_id:
            messagebox.showwarning("Veri Seti Yok", "Lütfen bir veri seti/versiyon seçin.", parent=self.dialog)
            return
        payload = self._egitim_payload_olustur()
        self.lbl_dry_run.config(text="⏳ Tahmini maliyet hesaplanıyor...", fg=FG_VURGU)
        def _w():
            try:
                res = self.client.dry_run_training(payload)
                def _u():
                    est = res.get("estimated_cr") or res.get("raw_cr") or "-"
                    wall_h = res.get("wall_hours")
                    wall_sec = res.get("estimated_wall_seconds") or 0
                    if wall_h:
                        dak = max(1, round(float(wall_h) * 60))
                    elif wall_sec:
                        dak = max(1, round(float(wall_sec) / 60))
                    else:
                        dak = "-"
                    valid = res.get("valid", True)
                    if valid:
                        msg = f"💎 Tahmini: ~{est} CR · ~{dak} dk"
                    else:
                        errs = res.get("errors") or []
                        err_txt = ", ".join(str(x) for x in errs) if errs else (res.get("message") or res.get("error") or "Geçersiz")
                        msg = f"⚠️ {err_txt}"
                    self.lbl_dry_run.config(text=msg, fg=FG_SUCCESS if valid else FG_DANGER)
                self.dialog.after(0, _u)
            except Exception as e:
                self.dialog.after(0, lambda err=e: self.lbl_dry_run.config(text=f"❌ {err}", fg=FG_DANGER))
        threading.Thread(target=_w, daemon=True).start()
    def _s3_proje_hapi_sec(self, proj_key: str):
        self._secili_proje_adi = proj_key
        if hasattr(self, "btn_s3_proje_menu") and self.btn_s3_proje_menu.winfo_exists():
            secili_metin = next(
                (t for k, t in getattr(self, "_s3_proje_listesi", []) if k == proj_key),
                "Tümü" if proj_key == "__TUMU__" else proj_key,
            )
            kisa_secili = secili_metin if len(secili_metin) <= 28 else (secili_metin[:26] + "…")
            self.btn_s3_proje_menu.config(text=f"☰  Proje: {kisa_secili}  ▾")
        self._secili_projeye_gore_modelleri_goster(proj_key)
    def _secili_projeye_gore_modelleri_goster(self, proj_adi: str):
        if hasattr(self, "jobs_list_inner") and self.jobs_list_inner.winfo_exists():
            for w in self.jobs_list_inner.winfo_children():
                w.destroy()
        self._job_row_cards = {}
        proje_ad_map = {p["id"]: p.get("name", "-") for p in self._projects if p.get("id")}
        if proj_adi == "__TUMU__":
            secili_jobs = list(self._jobs)
            baslik = "Tüm Eğitim Modelleri"
        else:
            secili_jobs = [
                j for j in self._jobs
                if (j.get("project_name") or proje_ad_map.get(j.get("project_id", ""), "Diğer")) == proj_adi
            ]
            baslik = f"'{proj_adi}' Modelleri"
        self.lbl_modeller_baslik.config(text=baslik)
        self.lbl_modeller_sayisi.config(text=f"{len(secili_jobs)} Model")
        if not secili_jobs:
            tk.Label(
                self.jobs_list_inner, text="Eğitilmiş model yok",
                bg="#051120", fg="#64748b", font=("Segoe UI", 9), pady=24,
            ).pack(fill="x")
            self._is_detay_paneli_kapat()
            return
        def _tarih_etiketi(j: Dict[str, Any]) -> str:
            raw = j.get("created_at") or j.get("started_at") or j.get("completed_at") or ""
            s = self._format_tarih_str(raw)
            return s.split(" ")[0] if s and s != "-" else "Tarih Bilinmiyor"
        aktif_jobs = [j for j in secili_jobs if j.get("status") in ("TRAINING", "QUEUED", "EXPORTING")]
        diger_jobs = [j for j in secili_jobs if j.get("status") not in ("TRAINING", "QUEUED", "EXPORTING")]
        sirali_jobs = aktif_jobs + diger_jobs
        def _tarih_ayirici_ekle(tarih_str: str):
            sep = tk.Frame(self.jobs_list_inner, bg="#051120", pady=4)
            sep.pack(fill="x", padx=2, pady=(4, 2))
            tk.Frame(sep, bg="#ef4444", height=1).pack(side="left", fill="x", expand=True, padx=(0, 6))
            tk.Label(
                sep, text=tarih_str, bg="#051120", fg="#f87171",
                font=("Segoe UI", 7),
            ).pack(side="left")
            tk.Frame(sep, bg="#ef4444", height=1).pack(side="left", fill="x", expand=True, padx=(6, 0))
        def _model_satiri_ekle(parent_box: tk.Frame, j: Dict[str, Any], is_exp_item: bool = False):
            jid = j["id"]
            st_raw = j.get("status", "")
            hp = j.get("hyperparams") or {}
            run_name = hp.get("run_name") or j.get("experiment_name") or j.get("architecture", "-")
            arch = j.get("architecture", "yolo")
            if st_raw in ("TRAINING", "QUEUED", "EXPORTING"):
                ikon, ikon_fg = "🔥", "#fbbf24"
            elif st_raw in ("CANCELLED", "FAILED"):
                ikon, ikon_fg = "✕", "#f87171"
            else:
                ikon, ikon_fg = "🧠", "#38bdf8"
            base_bg = "#091b30" if is_exp_item else "#08182b"
            base_bd = "#122a45" if is_exp_item else "#132942"
            row = tk.Frame(
                parent_box, bg=base_bg, padx=8, pady=6, bd=0, relief="flat",
                highlightthickness=1, highlightbackground=base_bd, cursor="hand2",
            )
            row.pack(fill="x", pady=2)
            lbl_i = tk.Label(row, text=ikon, bg=base_bg, fg=ikon_fg, font=("Segoe UI", 8, "bold"), cursor="hand2")
            lbl_i.pack(side="left", padx=(0, 6))
            lbl_n = tk.Label(
                row, text=run_name, bg=base_bg, fg="#f8fafc",
                font=("Segoe UI", 9, "bold"), anchor="w", cursor="hand2",
            )
            lbl_n.pack(side="left", fill="x", expand=True)
            lbl_a = tk.Label(
                row, text=f"({arch})", bg=base_bg, fg="#94a3b8",
                font=("Segoe UI", 8), cursor="hand2",
            )
            lbl_a.pack(side="right", padx=(6, 0))
            for w in (row, lbl_i, lbl_n, lbl_a):
                w.bind("<Button-1>", lambda _e, x=jid: self._on_job_kart_tiklandi(x))
                w.bind("<Double-1>", lambda _e, x=jid: self._on_job_kart_cift_tiklandi(x))
            self._job_row_cards[jid] = {
                "frame": row,
                "lbl_icon": lbl_i,
                "lbl_name": lbl_n,
                "lbl_arch": lbl_a,
                "base_bg": base_bg,
                "base_bd": base_bd,
            }
        exp_job_to_eid: Dict[str, str] = {}
        for exp in getattr(self, "_experiments", []) or []:
            e_id = exp.get("id")
            if not e_id:
                continue
            for r in (exp.get("runs") or exp.get("training_jobs") or exp.get("jobs") or []):
                rid = r.get("training_job_id") or r.get("job_id") or r.get("id")
                if rid:
                    exp_job_to_eid[str(rid)] = str(e_id)
        def _sweep_koku_bul(job: Dict[str, Any]) -> Optional[str]:
            ad = (job.get("run_name") or job.get("name") or "").strip()
            if not ad:
                return None
            m = re.match(r"^(.+_[a-zA-Z0-9]+)_[-+]?\d+(?:\.\d+)?$", ad)
            if m:
                return f"{_tarih_etiketi(job)}::{m.group(1)}"
            return None
        def _ham_eid_bul(job: Dict[str, Any]) -> Optional[str]:
            eid_val = (
                job.get("experiment_id")
                or (job.get("experiment") or {}).get("id")
                or (job.get("hyperparams") or {}).get("experiment_id")
                or exp_job_to_eid.get(str(job.get("id") or ""))
            )
            return str(eid_val) if eid_val else None
        kok_to_eid: Dict[str, str] = {}
        for j in sirali_jobs:
            eid_val = _ham_eid_bul(j)
            kok = _sweep_koku_bul(j)
            if eid_val and kok and kok not in kok_to_eid:
                kok_to_eid[kok] = eid_val
        def _grup_anahtari_bul(job: Dict[str, Any]) -> Optional[str]:
            eid_val = _ham_eid_bul(job)
            if eid_val:
                return f"exp::{eid_val}"
            kok = _sweep_koku_bul(job)
            if kok:
                if kok in kok_to_eid:
                    return f"exp::{kok_to_eid[kok]}"
                return f"sweep::{kok}"
            return None
        exp_sayilari: Dict[str, int] = {}
        for j in sirali_jobs:
            gkey = _grup_anahtari_bul(j)
            if gkey:
                exp_sayilari[gkey] = exp_sayilari.get(gkey, 0) + 1
        islenen_idler = set()
        son_tarih = None
        ilk_secilecek_id = None
        for j in sirali_jobs:
            jid = j["id"]
            if jid in islenen_idler:
                continue
            t_str = _tarih_etiketi(j)
            if t_str != son_tarih:
                _tarih_ayirici_ekle(t_str)
                son_tarih = t_str
            gkey = _grup_anahtari_bul(j)
            if gkey and exp_sayilari.get(gkey, 0) >= 2:
                exp_grubu = [
                    x for x in sirali_jobs
                    if x["id"] not in islenen_idler
                    and _grup_anahtari_bul(x) == gkey
                ]
                if len(exp_grubu) >= 2:
                    exp_box = tk.Frame(
                        self.jobs_list_inner, bg="#071525", padx=6, pady=5, bd=0, relief="flat",
                        highlightthickness=1, highlightbackground="#f59e0b",
                    )
                    exp_box.pack(fill="x", padx=2, pady=3)
                    for x in exp_grubu:
                        _model_satiri_ekle(exp_box, x, is_exp_item=True)
                        islenen_idler.add(x["id"])
                        if ilk_secilecek_id is None:
                            ilk_secilecek_id = x["id"]
                else:
                    for x in exp_grubu:
                        _model_satiri_ekle(self.jobs_list_inner, x, is_exp_item=False)
                        islenen_idler.add(x["id"])
                        if ilk_secilecek_id is None:
                            ilk_secilecek_id = x["id"]
            else:
                _model_satiri_ekle(self.jobs_list_inner, j, is_exp_item=False)
                islenen_idler.add(jid)
                if ilk_secilecek_id is None:
                    ilk_secilecek_id = jid
        if self._selected_job_id and self._selected_job_id in self._job_row_cards:
            self._job_satir_secim_vurgula(self._selected_job_id)
            secili_guncel = next((j for j in self._jobs if j["id"] == self._selected_job_id), None)
            if secili_guncel and secili_guncel.get("status") in ("TRAINING", "QUEUED", "EXPORTING"):
                self._is_detay_paneli_ac(secili_guncel, sessiz=True)
        elif ilk_secilecek_id and ilk_secilecek_id in self._job_row_cards:
            self._selected_job_id = ilk_secilecek_id
            self._job_satir_secim_vurgula(ilk_secilecek_id)
            secili_ilk = next((j for j in secili_jobs if j["id"] == ilk_secilecek_id), secili_jobs[0])
            self._is_detay_paneli_ac(secili_ilk)
    def _model_proje_kategorisi(self, m: Dict[str, Any]) -> str:
        p_name = m.get("project_name")
        if p_name:
            return str(p_name)
        proje_ad_map = {p["id"]: p.get("name", "") for p in getattr(self, "_projects", []) if p.get("id")}
        pid = m.get("project_id")
        if pid and pid in proje_ad_map and proje_ad_map[pid]:
            return str(proje_ad_map[pid])
        m_name = (m.get("name") or "").lower()
        for p in getattr(self, "_projects", []):
            pn = p.get("name", "")
            if not pn:
                continue
            pn_low = pn.lower()
            if pn_low in m_name:
                return pn
            if ("savaş" in pn_low or "savas" in pn_low) and ("poyraz" in m_name or "iha" in m_name or "gazebo" in m_name or "6kasım" in m_name or "06kasım" in m_name):
                return pn
            if "karayel" in pn_low and "karayel" in m_name:
                return pn
            if "bireysel" in pn_low and ("deneme" in m_name or "tank" in m_name):
                return pn
        if "poyraz" in m_name or "gazebo" in m_name or "6kasım" in m_name:
            return "SavaşanİHA"
        elif "karayel" in m_name:
            return "KARAYEL-Hava_Savunma_Sistemi"
        elif "deneme" in m_name or "tank" in m_name or "yolo26" in m_name:
            return "Bireysel"
        return "Genel / Diğer"
    def _s4_versiyon_hapi_sec(self, idx: int):
        if 0 <= idx < len(self._model_versions):
            self.combo_s4_versiyon.current(idx)
            self._on_model_versiyon_combo_secildi()
