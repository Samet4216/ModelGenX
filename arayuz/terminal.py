"""ModelGenX canlı log paneli: Akıllı log gruplama (iç içe akordeon), tür rozetleri, arama, filtreleme ve kalıcı geçmiş."""



import json

import queue

import re

import threading

from datetime import datetime

from pathlib import Path

from tkinter import filedialog



import customtkinter as ctk



from arayuz.tema import MONO, TEXT



# ModelGenX standart Türkçe log seviye ikonları, rozetleri ve canlı renkleri

LEVEL_CONFIG = {
    "BAŞ": {
        "icon": "✔",
        "badge": "✔ BAŞ",
        "tag": "bas",
        "color": "#10B981",  # Canlı Zümrüt Yeşili
        "text_color": "#D1FAE5",
    },
    "HTA": {
        "icon": "✖",
        "badge": "✖ HTA",
        "tag": "hta",
        "color": "#F43F5E",  # Canlı Mercan / Kırmızı
        "text_color": "#FFE4E6",
    },
    "UYR": {
        "icon": "⚠",
        "badge": "⚠ UYR",
        "tag": "uyr",
        "color": "#FBBF24",  # Canlı Kehribar / Sarı
        "text_color": "#FEF3C7",
    },
    "SİS": {
        "icon": "⚙",
        "badge": "⚙ SİS",
        "tag": "sis",
        "color": "#A855F7",  # Canlı Menekşe / Mor
        "text_color": "#F3E8FF",
    },
    "BİL": {
        "icon": "ℹ",
        "badge": "ℹ BİL",
        "tag": "bil",
        "color": "#38BDF8",  # Canlı Gökyüzü Mavisi / Cyan
        "text_color": "#E0F2FE",
    },
    "DTY": {
        "icon": "•",
        "badge": "• DTY",
        "tag": "dty",
        "color": "#94A3B8",  # Slate Grisi
        "text_color": "#CBD5E1",
    },
}



# Geriye dönük uyumluluk için sözlük

LEVEL_TAGS = {k: {"tag": v["tag"], "color": v["color"]} for k, v in LEVEL_CONFIG.items()}





class TerminalPanel(ctk.CTkFrame):

    HANDLE_WIDTH = 28

    CONTENT_WIDTH = 440

    TOTAL_WIDTH = HANDLE_WIDTH + CONTENT_WIDTH



    def __init__(self, master, on_toggle=None, on_step=None):

        super().__init__(

            master,

            width=self.HANDLE_WIDTH,

            fg_color="transparent",

            corner_radius=0,

        )

        self.pack_propagate(False)

        self.grid_propagate(False)

        self.on_toggle = on_toggle

        self.on_step = on_step

        self.is_open = False

        self._target_open = False

        self._current_width = self.HANDLE_WIDTH

        self._anim_job = None

        # Ham log geçmişi ve akıllı akordeon grupları

        self._log_history = []

        self._groups = []

        self._group_id_counter = 0

        self.MAX_LINES = 1000

        self._render_job = None



        # Kalıcı log geçmişi dosyası (logs/terminal_gecmisi.jsonl)

        self._log_history_file = (

            Path(__file__).resolve().parent.parent / "logs" / "terminal_gecmisi.jsonl"

        )

        self._log_history_file.parent.mkdir(parents=True, exist_ok=True)

        # Arka plan disk yazici kuyrugu (Disk I/O GUI thread'ini bloklamaz)

        self._disk_queue = queue.Queue()

        self._start_disk_writer()



        # 1. Kenardaki Açılır/Kapanır Tutamaç Konteyneri

        self.handle_container = ctk.CTkFrame(

            self,

            width=self.HANDLE_WIDTH,

            fg_color="transparent",

            corner_radius=0,

        )

        self.handle_container.pack(side="left", fill="y")

        self.handle_container.pack_propagate(False)



        # Açılır/Kapanır Tutamaç Butonu

        self.handle_btn = ctk.CTkButton(

            self.handle_container,

            text="◀",

            width=22,

            height=78,

            corner_radius=8,

            fg_color="#071324",

            hover_color="#0284c7",

            border_width=1,

            border_color="#1e3a5f",

            text_color="#38bdf8",

            font=("Segoe UI", 11, "bold"),

            command=self._handle_clicked,

        )

        self.handle_btn.place(relx=0.5, rely=0.5, anchor="center")



        # 2. Asıl Log İçerik Paneli

        self.content_frame = ctk.CTkFrame(

            self,

            width=self.CONTENT_WIDTH,

            corner_radius=10,

            fg_color="#050c18",

            border_width=1,

            border_color="#172b42",

        )

        self.content_frame.pack_propagate(False)



        # Log Üst Başlık Satırı (LOG PANELİ, 💾 İndir, 🗑 Temizle)

        header = ctk.CTkFrame(self.content_frame, height=46, corner_radius=9, fg_color="#081424")

        header.pack(fill="x", padx=2, pady=2)

        header.pack_propagate(False)



        title_lbl = ctk.CTkLabel(

            header,

            text="📟 LOG PANELİ",

            anchor="w",

            font=("Segoe UI", 12, "bold"),

            text_color="#38bdf8",

        )

        title_lbl.pack(side="left", padx=12, fill="y")



        ctk.CTkButton(

            header,

            text="🗑 Temizle",

            width=70,

            height=28,

            corner_radius=6,

            fg_color="#1b1219",

            hover_color="#be123c",

            border_width=1,

            border_color="#3b1722",

            text_color="#ff4d6d",

            font=("Segoe UI", 10, "bold"),

            command=self.clear_terminal,

        ).pack(side="right", padx=(4, 8), pady=8)



        ctk.CTkButton(

            header,

            text="💾 İndir",

            width=62,

            height=28,

            corner_radius=6,

            fg_color="#0d243b",

            hover_color="#0284c7",

            border_width=1,

            border_color="#184e77",

            text_color="#38bdf8",

            font=("Segoe UI", 10, "bold"),

            command=self.export_logs,

        ).pack(side="right", padx=2, pady=8)



        # 3. ModelGenX Arama ve Filtreleme Çubuğu

        search_box = ctk.CTkFrame(self.content_frame, fg_color="transparent", height=38)

        search_box.pack(fill="x", padx=10, pady=(6, 4))

        search_box.pack_propagate(False)



        self.search_entry = ctk.CTkEntry(

            search_box,

            placeholder_text="🔍 Loglarda filtrele veya ara...",

            font=("Segoe UI", 11),

            fg_color="#030812",

            border_color="#172b42",

            border_width=1,

            corner_radius=7,

            text_color=TEXT,

        )

        self.search_entry.pack(fill="both", expand=True)

        self.search_entry.bind("<KeyRelease>", self._on_search_changed)



        # 4. Monospace Log Metin Alanı
        self.textbox = ctk.CTkTextbox(
            self.content_frame,
            fg_color="#020408",
            text_color=TEXT,
            font=(MONO, 11),
            corner_radius=8,
            wrap="word",
            border_width=1,
            border_color="#0d1f33",
            scrollbar_button_color="#0d2238",
            scrollbar_button_hover_color="#38bdf8",
        )
        self.textbox.pack(fill="both", expand=True, padx=10, pady=(2, 6))

        # Textbox tag stil tanımlamaları
        self._configure_textbox_tags()



        # 5. Alt Bilgi Satırı

        footer = ctk.CTkFrame(self.content_frame, height=22, fg_color="transparent")

        footer.pack(fill="x", padx=12, pady=(0, 6))

        self.footer_lbl = ctk.CTkLabel(

            footer,

            text="● Canlı Akış  ·  Akıllı Gruplama Aktif",

            font=("Segoe UI", 8),

            text_color="#475569",

        )

        self.footer_lbl.pack(side="left")



        # Önceki oturum loglarını yükle ve yeni oturum ayracını ekle

        self._load_persistent_history()

        self.add_session_separator()



    def _configure_textbox_tags(self):
        """Metin kutusu için renk, rozet ve akordeon ağaç stillerini tanımlar."""
        # Seviye rozetleri ve metin renkleri
        for lvl, cfg in LEVEL_CONFIG.items():
            self.textbox.tag_config(f"{cfg['tag']}_badge", foreground=cfg["color"])
            self.textbox.tag_config(f"{cfg['tag']}_text", foreground=cfg["text_color"], spacing1=1, spacing3=2)
            # Geriye dönük uyumluluk
            self.textbox.tag_config(cfg["tag"], foreground=cfg["color"])

        # Ortak etiketler
        self.textbox.tag_config("time", foreground="#475569")
        self.textbox.tag_config("sep", foreground="#38BDF8")
        self.textbox.tag_config("sep_border", foreground="#172b42")

        # Akordeon gruplama stilleri
        self.textbox.tag_config("grp_arrow", foreground="#38BDF8")
        self.textbox.tag_config("grp_badge", foreground="#38BDF8")
        self.textbox.tag_config("grp_tree", foreground="#475569")
        self.textbox.tag_config("grp_header", foreground="#F1F5F9", spacing1=1, spacing3=2)



    # =========================================================================

    # Akıllı Benzerlik Tespiti ve Gruplama Motoru

    # =========================================================================

    def _classify_entry(self, entry):

        """Log girdisinin benzerlik anahtarını ve akordeon başlık özetini üretir."""

        if entry.get("type") == "separator":

            return "SEP_GIRIS_YAPILDI", "GİRİŞ YAPILDI - Oturum Başlangıçları"



        level = entry.get("level", "BİL")

        text = entry.get("text", "").strip()



        # 1. RAM & GPU Bellek Temizleme

        if "RAM ve GPU önbelleği temizlendi" in text:

            return f"{level}::RAM_CLEAN", "RAM ve GPU önbelleği temizlendi"



        # 2. Modül Henüz Eklenmedi Bildirimleri

        if "modülü henüz eklenmedi" in text:

            return f"{level}::MODUL_NOT_ADDED", "'Eklenecek' modülü henüz eklenmedi"



        # 3. Video İndiriliyor Bildirimleri

        m_dl = re.search(

            r"^(.*?)(?:\s*-\s*(?:P\.\d+|Part\s*\d+|Bölüm\s*\d+).*?)?\s+indiriliyor(?:\.\.\.)?$",

            text,

            re.IGNORECASE,

        )

        if m_dl:

            prefix = m_dl.group(1).strip()

            return f"{level}::DL::{prefix}", f"{prefix}... indiriliyor"



        # 4. Video İndirildi / Kaydedildi Bildirimleri

        m_dld = re.search(

            r"^(.*?)(?:\s*-\s*(?:P\.\d+|Part\s*\d+|Bölüm\s*\d+).*?)?\s+indirildi\b",

            text,

            re.IGNORECASE,

        )

        if m_dld:

            prefix = m_dld.group(1).strip()

            return f"{level}::DLD::{prefix}", f"{prefix}... indirildi"



        # 5. HTTP 403 ve Alternatif Akış Denemeleri

        if "HTTP 403" in text or "alternatif akis" in text or "alternatif akış" in text:

            return f"{level}::STREAM_RETRY", "HTTP 403 / Alternatif akış deneniyor"



        # 6. Bulut Senkronizasyonu

        if "bulut senkronizasyonu" in text or "Roboflow" in text:

            return f"{level}::CLOUD_SYNC", "Bulut senkronizasyon bildirimleri"



        # 7. Genel Şablon Normalizasyonu: Rakamları, yolları, tırnak içlerini grupla

        norm = re.sub(r"['\"`][^'\"`]+['\"`]", "<DEĞER>", text)

        norm = re.sub(

            r"\b\d+(?:[\.,]\d+)?(?:\s*(?:MB|GB|KB|B|px|%|sn|fps|ms))?\b",

            "#",

            norm,

            flags=re.IGNORECASE,

        )

        norm = re.sub(r"\s+", " ", norm).strip()



        # Temiz özet başlığı

        summary = norm.replace("<DEĞER>", "").replace("#", "").strip(" :·-|")

        if len(summary) < 5:

            summary = text[:45] + ("..." if len(text) > 45 else "")



        return f"{level}::{norm}", summary



    def _add_entry_to_groups(self, entry):

        """Girdiyi mevcut son gruba veya yeni bir benzerlik grubuna ekler."""

        key, summary = self._classify_entry(entry)

        level = entry.get("level", "BİL")



        if self._groups and self._groups[-1]["key"] == key:

            last_group = self._groups[-1]

            last_group["items"].append(entry)

            last_group["time"] = entry.get("time", last_group["time"])

            return last_group



        self._group_id_counter += 1

        new_group = {

            "id": self._group_id_counter,

            "key": key,

            "level": level,

            "summary": summary,

            "time": entry.get("time", ""),

            "expanded": False,

            "items": [entry],

            "type": entry.get("type", "log"),

        }

        self._groups.append(new_group)

        if len(self._groups) > self.MAX_LINES:

            self._groups.pop(0)

        return new_group



    def _toggle_group(self, group_id):

        """Akordeon grubunun açık/kapalı durumunu değiştirir ve görünümü günceller."""

        for g in self._groups:

            if g["id"] == group_id:

                g["expanded"] = not g["expanded"]

                break

        self._render_all()



    # =========================================================================

    # Görsel Render ve Akordeon Çizimi

    # =========================================================================

    def _render_all(self):

        """Mevcut log gruplarını ve filtreleri Textbox içine akordeon düzeninde çizer."""

        query = self.search_entry.get().strip().lower()



        # Kullanıcının mevcut kaydırma konumunu tespit et

        try:

            scroll_pos = self.textbox._textbox.yview()

            was_at_bottom = scroll_pos[1] >= 0.98 if scroll_pos else True

        except Exception:

            was_at_bottom = True



        self.textbox.configure(state="normal")

        self.textbox.delete("1.0", "end")



        for group in self._groups:

            count = len(group["items"])

            level = group.get("level", "BİL")

            cfg = LEVEL_CONFIG.get(level, LEVEL_CONFIG["BİL"])



            # Arama filtresi kontrolü

            if query:

                matched_items = [

                    it for it in group["items"]

                    if query in it.get("raw", "").lower()

                    or query in it.get("text", "").lower()

                    or query in group["summary"].lower()

                ]

                if not matched_items:

                    continue

                # Arama yapılıyorsa otomatik aç

                is_expanded = True

                display_items = matched_items

            else:

                is_expanded = group["expanded"]

                display_items = group["items"]



            # 1. Oturum Ayracı Grubu (Separator)

            if group.get("type") == "separator":

                if count == 1 and not query:

                    sep_border = "=" * 38

                    self.textbox.insert("end", f"\n{sep_border}\n", "sep_border")

                    self.textbox.insert(

                        "end", f"  GİRİŞ YAPILDI - {group['items'][0].get('time', '')}\n", "sep"

                    )

                    self.textbox.insert("end", f"{sep_border}\n\n", "sep_border")

                else:

                    gid = group["id"]

                    grp_tag = f"tag_grp_{gid}"

                    arrow = "▼ " if is_expanded else "▶ "

                    badge_info = f"[{count} oturum - gizle ▲]\n" if is_expanded else f"[+{count} oturum kaydı ▼]\n"



                    self.textbox.insert("end", arrow, ("grp_arrow", grp_tag))

                    self.textbox.insert("end", "[⚡ OTURUM] ", ("sep", grp_tag))

                    self.textbox.insert("end", f"{group['summary']}  ", ("grp_header", grp_tag))

                    self.textbox.insert("end", badge_info, ("grp_badge", grp_tag))



                    # Tıklanabilirlik ve el imleci (hand cursor)

                    self.textbox._textbox.tag_bind(

                        grp_tag, "<Button-1>", lambda e, gid=gid: self._toggle_group(gid)

                    )

                    self.textbox._textbox.tag_bind(

                        grp_tag, "<Enter>", lambda e: self.textbox._textbox.config(cursor="hand2")

                    )

                    self.textbox._textbox.tag_bind(

                        grp_tag, "<Leave>", lambda e: self.textbox._textbox.config(cursor="")

                    )



                    if is_expanded:

                        for idx, it in enumerate(display_items):

                            is_last = idx == len(display_items) - 1

                            tree_prefix = "   └─ " if is_last else "   ├─ "

                            self.textbox.insert("end", tree_prefix, "grp_tree")

                            self.textbox.insert("end", f"{it.get('text', '')}\n", "sep")

                continue



            # 2. Standart Tekli Log (Grupta tek mesaj varsa akordeonsuz düz gösterim)

            if count == 1 and not query:

                entry = group["items"][0]

                time_str = entry.get("time", "")

                text_str = entry.get("text", "")

                repeat = entry.get("repeat_count", 1)

                repeat_str = f"  (×{repeat})" if repeat > 1 else ""



                self.textbox.insert("end", f"[{time_str}] ", "time")

                self.textbox.insert("end", f"{cfg['badge']} ", f"{cfg['tag']}_badge")

                self.textbox.insert("end", f"{text_str}{repeat_str}\n", f"{cfg['tag']}_text")

                continue



            # 3. Akordeon Başlığı (Birden fazla benzer log olduğunda tıklanabilir başlık)

            gid = group["id"]

            grp_tag = f"tag_grp_{gid}"

            arrow = "▼ " if is_expanded else "▶ "

            badge_text = (

                f"[{count} log - gizle ▲]\n"

                if is_expanded

                else f"[+{count} benzer log - aç ▼]\n"

            )



            self.textbox.insert("end", arrow, ("grp_arrow", grp_tag))

            self.textbox.insert("end", f"[{group['time']}] ", ("time", grp_tag))

            self.textbox.insert("end", f"{cfg['badge']} ", (f"{cfg['tag']}_badge", grp_tag))

            self.textbox.insert("end", f"{group['summary']}  ", ("grp_header", grp_tag))

            self.textbox.insert("end", badge_text, ("grp_badge", grp_tag))



            # Başlık satırına tıklama ve fare imleci bağlama

            self.textbox._textbox.tag_bind(

                grp_tag, "<Button-1>", lambda e, gid=gid: self._toggle_group(gid)

            )

            self.textbox._textbox.tag_bind(

                grp_tag, "<Enter>", lambda e: self.textbox._textbox.config(cursor="hand2")

            )

            self.textbox._textbox.tag_bind(

                grp_tag, "<Leave>", lambda e: self.textbox._textbox.config(cursor="")

            )



            # 4. Açılır Ağaç Alt Dalları (İç İçe Gösterim)

            if is_expanded:

                for idx, it in enumerate(display_items):

                    is_last = idx == len(display_items) - 1

                    tree_prefix = "   └─ " if is_last else "   ├─ "

                    it_time = it.get("time", "")

                    it_text = it.get("text", "")

                    it_repeat = it.get("repeat_count", 1)

                    repeat_str = f" (×{it_repeat})" if it_repeat > 1 else ""



                    self.textbox.insert("end", tree_prefix, "grp_tree")

                    self.textbox.insert("end", f"[{it_time}] ", "time")

                    self.textbox.insert("end", f"{cfg['badge']} ", f"{cfg['tag']}_badge")

                    self.textbox.insert("end", f"{it_text}{repeat_str}\n", f"{cfg['tag']}_text")



        # Kaydırma pozisyonunu koru veya en alta kaydır

        if was_at_bottom:

            self.textbox.see("end")

        else:

            try:

                self.textbox._textbox.yview_moveto(scroll_pos[0])

            except Exception:

                pass



        self.textbox.configure(state="disabled")



    # =========================================================================

    # Genel İşlemler, Mesaj Yazma ve Arama

    # =========================================================================

    def add_session_separator(self, dt_str=None):

        """Uygulama açıldığında veya yeniden başlatıldığında belirgin oturum ayracı ekler."""

        if not dt_str:

            dt_str = datetime.now().strftime("%d.%m.%Y %H:%M")

        border = "=" * 38

        entry = {

            "type": "separator",

            "time": dt_str,

            "text": f"GİRİŞ YAPILDI - {dt_str}",

            "raw": f"{border}\n  GİRİŞ YAPILDI - {dt_str}\n{border}",

        }

        self._log_history.append(entry)

        if len(self._log_history) > self.MAX_LINES:

            self._log_history.pop(0)



        self._add_entry_to_groups(entry)

        self._schedule_render()

        self._persist_entry(entry)



    def _load_persistent_history(self):
        """Uygulama açıldığında önceki oturumların loglarını dosyadan okuyup gürültüyü ayıklayarak yükler."""
        if not self._log_history_file.exists():
            return
        try:
            with open(self._log_history_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            if len(lines) > self.MAX_LINES:
                lines = lines[-self.MAX_LINES:]
            temiz_satirlar = []
            degisti = False
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    if entry.get("type") != "separator" and self._is_noisy_log(
                        entry.get("text", "") or entry.get("raw", "")
                    ):
                        degisti = True
                        continue
                    self._log_history.append(entry)
                    self._add_entry_to_groups(entry)
                    temiz_satirlar.append(json.dumps(entry, ensure_ascii=False))
                except Exception:
                    pass
            if degisti:
                try:
                    icerik = ("\n".join(temiz_satirlar) + "\n") if temiz_satirlar else ""
                    self._log_history_file.write_text(icerik, encoding="utf-8")
                except Exception:
                    pass
            self._render_all()
        except Exception:
            pass



    def _start_disk_writer(self):

        """Logları arka planda bağımsız bir thread üzerinden diske yazar, GUI donmaz."""

        def _writer():

            while True:

                try:

                    entry = self._disk_queue.get()

                    if entry is None:

                        break

                    with open(self._log_history_file, "a", encoding="utf-8") as f:

                        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

                    self._disk_queue.task_done()

                except Exception:

                    pass

        threading.Thread(target=_writer, daemon=True).start()



    def _persist_entry(self, entry):

        """Log girdisini arka plan kuyruğuna atar; disk yazma gecikmesini sıfırlar."""

        try:

            self._disk_queue.put_nowait(entry)

        except Exception:

            pass



    def _schedule_render(self, delay_ms=35):

        """Yoğun log akışlarında (video indirme, frame çekme vb.) arayüzün donmaması için renderı debounceler."""

        if self._render_job is None:

            try:

                self._render_job = self.after(delay_ms, self._do_scheduled_render)

            except Exception:

                self._render_all()



    def _do_scheduled_render(self):

        self._render_job = None

        self._render_all()



    def _parse_level(self, message, explicit_tag=None):

        """Mesaj içeriğinden veya parametreden standart ModelGenX log seviyesini çıkarır."""

        tag_map = {

            "err": "HTA", "error": "HTA", "hta": "HTA", "hata": "HTA",

            "warn": "UYR", "warning": "UYR", "uyr": "UYR", "uyari": "UYR",

            "ok": "BAŞ", "success": "BAŞ", "bas": "BAŞ", "basari": "BAŞ",

            "info": "BİL", "bil": "BİL", "bilgi": "BİL",

            "sis": "SİS", "sys": "SİS", "cmd": "SİS", "sistem": "SİS",

            "dty": "DTY", "detay": "DTY", "trace": "DTY",

        }

        if explicit_tag and str(explicit_tag).lower() in tag_map:

            return tag_map[str(explicit_tag).lower()]

        if explicit_tag and explicit_tag.upper() in LEVEL_CONFIG:

            return explicit_tag.upper()



        msg_upper = str(message).upper()

        # Hailo ve çoklu bağlam geçiş bildirimleri olağan bir adımdır, hata değildir:
        if "RECOVERABLE" in msg_upper or "MULTI-CONTEXT" in msg_upper:
            return "BİL"

        # Hatalar ve başarısızlıklar öncelikli taranır
        if any(w in msg_upper for w in ("[!!]", "HATA", "ERR", "KRİTİK", "BAŞARISIZ", "FAILED", "EXCEPTION", "✗")):

            return "HTA"

        if any(w in msg_upper for w in ("[WARN]", "UYAR", "WARNING", "DİKKAT", "!")):

            return "UYR"

        if any(w in msg_upper for w in ("[OK]", "BAŞARILI", "BAŞARIYLA", "SUCCESS", "✓", "TAMAMLANDI", "BİTTİ")):

            return "BAŞ"

        if any(w in msg_upper for w in (">>", "SİS", "SYS", "BAŞLAT", "START")):

            return "SİS"

        if any(w in msg_upper for w in ("DETAY", "TRACE", "DEBUG")):

            return "DTY"

        return "BİL"



    @staticmethod
    def _is_noisy_log(text):
        """Gereksiz, spam ve tekrarlayan ara log mesajlarını tespit eder."""
        if not text:
            return True
        lower_msg = str(text).strip().lower().replace("\u0307", "")

        kesin_gurultu = (
            "[editor] kare reddedildi",
            "[editor] onaylandı ->",
            "kare reddedildi ve silindi:",
            "'dogrulanmis' klasörüne aktarıldı:",
            "güven eşiği (conf) artırıldı",
            "güven eşiği (conf) azaltıldı",
            "oynatma başladı. [space]:",
            "tablosu ciziliyor...",
            "atlandi (dahil degil)",
            "[analiz] [paket]",
            "dataset saglik ozeti",
            "--- nesne alan dağılımı ---",
            "--- piksel kenar dağılımı ---",
            "--- netlik & kalite ---",
            "--- çözünürlük ---",
            "--- renk & ışık (hsv) ---",
            "ram ve gpu önbelleği temizlendi",
            "[dry-run]",
            "ping",
            "heartbeat",
        )
        if any(kalip in lower_msg for kalip in kesin_gurultu):
            return True
        if lower_msg.startswith("[ilerleme]"):
            return True
        if len(lower_msg) >= 10 and set(lower_msg) == {"="}:
            return True

        # Modül açılma, kapanma gibi önemsiz UI loglarını filtrele
        if (
            lower_msg.startswith(">>")
            or "yükleniyor..." in lower_msg
            or lower_msg.endswith("açıldı.")
            or lower_msg.endswith("açıldı")
            or lower_msg.endswith("kapandı.")
            or lower_msg.endswith("kapandı")
            or "sıfırlandı" in lower_msg
            or "modüller seçildiklerinde yüklenecek" in lower_msg
            or "sistem çevrimiçi" in lower_msg
            or "log paneli hazır" in lower_msg
        ) and not any(
            k in lower_msg
            for k in ("hata", "uyarı", "kritik", "başarısız", "önizleme", "tamamlandı", "bitti", "kaydedildi")
        ):
            return True
        return False

    def write(self, message, tag=None):
        """Yeni bir log satırı yazar, gereksizleri eler, benzerleri gruplar."""
        if not message:
            return

        msg_str = str(message).strip()
        if self._is_noisy_log(msg_str):
            return



        time_str = datetime.now().strftime("%H:%M:%S")

        level = self._parse_level(message, tag)



        # Mesajın başındaki eski veya mükerrer etiket/simgeleri temizle

        clean_text = str(message).strip()

        prefixes_to_strip = (

            "[OK]", "[SUCCESS]", "[INFO]", "[!!]", "[ERROR]", "[HATA]",

            "[+]", "[WARN]", "[UYARI]", "[BİLGİ]", "[SİSTEM]", "[SİS]",

            "[FRAME ÇEK]", "[BULUT]", "[BAŞ]", "[HTA]", "[UYR]", "[BİL]", "[DTY]",

            "[✔ BAŞ]", "[✖ HTA]", "[⚠ UYR]", "[⚙ SİS]", "[ℹ BİL]", "[• DTY]",

            "✅", "❌", "⚠️", "⚠", "⏭️", "ℹ", "✓", "✗", "!", "►", ">>",

        )

        degisti = True

        while degisti:

            degisti = False

            for p in prefixes_to_strip:

                if clean_text.startswith(p):

                    clean_text = clean_text[len(p):].lstrip(" :]·-")

                    degisti = True



        clean_text = clean_text.strip()

        if not clean_text:

            return



        # Birebir aynı mesaj art arda geldiyse tekrar sayısını artır

        if (

            self._log_history

            and self._log_history[-1].get("type") == "log"

            and self._log_history[-1].get("text") == clean_text

            and self._log_history[-1].get("level") == level

        ):

            son_entry = self._log_history[-1]

            son_entry["repeat_count"] = son_entry.get("repeat_count", 1) + 1

            son_entry["time"] = time_str

            son_entry["raw"] = f"[{time_str}] [{level}] {clean_text} (×{son_entry['repeat_count']})"

            self._schedule_render()

            self._persist_entry(son_entry)

            return



        raw_line = f"[{time_str}] [{level}] {clean_text}"

        entry = {

            "type": "log",

            "time": time_str,

            "level": level,

            "text": clean_text,

            "raw": raw_line,

            "repeat_count": 1,

            "tag": LEVEL_CONFIG.get(level, LEVEL_CONFIG["BİL"])["tag"],

        }



        self._log_history.append(entry)

        if len(self._log_history) > self.MAX_LINES:

            self._log_history.pop(0)



        self._add_entry_to_groups(entry)

        self._schedule_render()

        self._persist_entry(entry)



    def _on_search_changed(self, event=None):

        """Arama kutusundaki girdi değiştikçe görünümü filtreler."""

        self._render_all()



    def clear_terminal(self):

        """Hem arayüzü hem de kalıcı log dosyasını sıfırlar."""

        self._log_history.clear()

        self._groups.clear()

        self._group_id_counter = 0

        self.search_entry.delete(0, "end")

        self.textbox.configure(state="normal")

        self.textbox.delete("1.0", "end")

        self.textbox.configure(state="disabled")

        try:

            if self._log_history_file.exists():

                self._log_history_file.write_text("", encoding="utf-8")

        except Exception:

            pass

        self.add_session_separator()



    def export_logs(self):

        """Tüm log geçmişini düz metin olarak dışa aktarır."""

        if not self._log_history:

            return

        path = filedialog.asksaveasfilename(

            title="Logları Kaydet",

            defaultextension=".txt",

            filetypes=[("Metin Dosyaları", "*.txt"), ("Log Dosyaları", "*.log"), ("Tüm Dosyalar", "*.*")],

        )

        if path:

            try:

                with open(path, "w", encoding="utf-8") as f:

                    for entry in self._log_history:

                        f.write(entry.get("raw", "") + "\n")

                self.write(f"Loglar başarıyla kaydedildi: {path}", "BAŞ")

            except Exception as e:

                self.write(f"Log kaydetme hatası: {e}", "HTA")



    # =========================================================================

    # Panel Boyutlandırma ve Açılma / Kapanma (Animasyonsuz, Anında Geçiş)

    # =========================================================================

    def _handle_clicked(self):

        self.toggle(animated=False)



    def scroll_to_bottom(self):
        """Log ekranini en son loga (en alta) kaydirir."""
        def _do_scroll():
            try:
                if hasattr(self, 'textbox') and self.textbox:
                    self.textbox.see('end')
                    if hasattr(self.textbox, '_textbox'):
                        self.textbox._textbox.yview_moveto(1.0)
            except Exception:
                pass
        _do_scroll()
        try:
            self.after(30, _do_scroll)
            self.after(120, _do_scroll)
        except Exception:
            pass

    def toggle(self, animated=False):

        """Paneli animasyonsuz, sıfır gecikmeyle anında açar veya kapatır."""

        self.set_open(not self._target_open, animated=False)



    def get_open_x(self):

        return -(max(self.winfo_reqwidth(), self.TOTAL_WIDTH) + 8)



    def get_closed_x(self):

        return -max(self.handle_btn.winfo_reqwidth(), self.HANDLE_WIDTH)



    def set_open(self, open_state, animated=False):
        """Paneli animasyonsuz doğrudan açar veya kapatır; ortadaki ekranı sıkıştırmaz ve donma yapmaz."""
        self._target_open = bool(open_state)
        if self._anim_job:
            try:
                self.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None

        self.is_open = self._target_open
        target_w = self.TOTAL_WIDTH if self._target_open else self.HANDLE_WIDTH
        self._current_width = target_w
        self.configure(width=target_w)

        if self.is_open:
            self.content_frame.place_forget()
            self.content_frame.pack(side="left", fill="both", expand=True, padx=(4, 0))
            self.handle_btn.configure(text="▶")
            self.lift()
            self.scroll_to_bottom()
        else:
            self.content_frame.pack_forget()
            self.content_frame.place_forget()
            self.handle_btn.configure(text="◀")
            self.lift()

        if self.on_step:
            try:
                self.on_step(target_w)
            except TypeError:
                self.on_step()

        if self.on_toggle:
            try:
                self.on_toggle(self.is_open)
            except TypeError:
                self.on_toggle()

