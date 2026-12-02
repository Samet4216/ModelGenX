"""EVREN & Yerel GPU YOLO Egitim Motoru.

Evren platformundaki tum egitim parametrelerini gercek Ultralytics YOLO
argumanlarina esler ve izole alt surec icinde gercek GPU/CPU egitimi yurutur.
Canli epoch, loss ve mAP metriklerini stdout uzerinden JSON satirlari olarak
arayuze aktarir; egitim bitiminde en iyi agirlik dosyasini (best.pt)
kullanicinin belirledigi klasore kopyalar.
"""

import argparse
import json
import os
import shutil
import sys
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml


def _json_yay(olay: str, **veri: Any) -> None:
    """Arayuzun yakalamasi icin stdout'a tek satirlik JSON olay mesaji basar."""
    payload = {"event": olay, **veri}
    print(f"@@JSON@@{json.dumps(payload, ensure_ascii=False)}", flush=True)


def data_yaml_coz(yol_str: str) -> Tuple[Optional[Path], Dict[str, Any], str]:
    """Secilen klasor veya dosya yolundan gecerli YOLO data.yaml dosyasini bulur.

    Donus: (yaml_yolu, meta_bilgi_sozlugu, hata_veya_durum_mesaji)
    """
    temiz = (yol_str or "").strip()
    if not temiz:
        return None, {}, "Veri seti yolu bos."

    p = Path(temiz)
    if not p.exists():
        return None, {}, f"Yol bulunamadi: {p}"

    yaml_yolu: Optional[Path] = None
    if p.is_file():
        if p.suffix.lower() in (".yaml", ".yml"):
            yaml_yolu = p
        else:
            return None, {}, "Secilen dosya .yaml / .yml uzantili degil."
    elif p.is_dir():
        for aday_ad in ("data.yaml", "dataset.yaml"):
            aday = p / aday_ad
            if aday.is_file():
                yaml_yolu = aday
                break
        if yaml_yolu is None:
            bulunanlar = sorted(list(p.glob("*.yaml")) + list(p.glob("*.yml")))
            if bulunanlar:
                yaml_yolu = bulunanlar[0]
            else:
                # 1 seviye alt klasorlerde ara (ZIP cikisi ic ice olabilir)
                alt_bulunanlar = sorted(list(p.glob("*/data.yaml")) + list(p.glob("*/dataset.yaml")))
                if alt_bulunanlar:
                    yaml_yolu = alt_bulunanlar[0]

    if yaml_yolu is None or not yaml_yolu.is_file():
        return None, {}, "Klasor icinde data.yaml / dataset.yaml bulunamadi."

    try:
        icerik = yaml.safe_load(yaml_yolu.read_text(encoding="utf-8")) or {}
    except Exception as exc:
        return None, {}, f"YAML okunamadi: {exc}"

    if not isinstance(icerik, dict):
        return None, {}, "Gecersiz YAML formati."

    names = icerik.get("names", {})
    if isinstance(names, dict):
        sinif_listesi = [str(v) for _, v in sorted(names.items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else str(kv[0]))]
    elif isinstance(names, list):
        sinif_listesi = [str(n) for n in names]
    else:
        sinif_listesi = []

    nc = icerik.get("nc") or len(sinif_listesi)
    meta = {
        "yaml_yolu": str(yaml_yolu.resolve()),
        "nc": int(nc) if nc else len(sinif_listesi),
        "names": sinif_listesi,
        "train": str(icerik.get("train", "")),
        "val": str(icerik.get("val", "")),
    }
    return yaml_yolu.resolve(), meta, "OK"


def _sayi_cevir(deger: Any, tip: type, varsayilan: Any) -> Any:
    if deger is None or deger == "":
        return varsayilan
    try:
        return tip(deger)
    except Exception:
        return varsayilan


def ultralytics_argumanlarini_hazirla(ayar: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Arayuz/Evren parametrelerini kurulu Ultralytics surumune uygun train()
    argumanlarina donusturur. Kurulu surumde desteklenmeyen alanlari guvenle atlar.
    """
    from ultralytics.cfg import get_cfg

    gecerli_anahtarlar = set(vars(get_cfg()).keys())
    uyarilar: List[str] = []

    batch_ham = str(ayar.get("batch", "-1")).strip()
    if "otomatik" in batch_ham.lower() or batch_ham == "-1":
        batch_val = -1
    else:
        batch_val = _sayi_cevir(batch_ham, int, 16)

    cache_ham = str(ayar.get("cache", "disk")).strip().lower()
    if "disk" in cache_ham:
        cache_val: Any = "disk"
    elif "ram" in cache_ham:
        cache_val = "ram"
    else:
        cache_val = False

    freeze_val = _sayi_cevir(ayar.get("freeze", 0), int, 0)
    freeze_arg = None if freeze_val <= 0 else freeze_val

    multi_scale_aktif = bool(ayar.get("multi_scale", False))
    multi_scale_val = 0.25 if multi_scale_aktif else 0.0

    device_ham = str(ayar.get("device", "auto")).strip()
    if not device_ham or device_ham.lower().startswith("auto"):
        import torch
        device_val: Any = 0 if torch.cuda.is_available() else "cpu"
    else:
        device_val = device_ham

    aday_kwargs: Dict[str, Any] = {
        "data": str(ayar.get("data_yaml", "")),
        "epochs": _sayi_cevir(ayar.get("epochs", 100), int, 100),
        "batch": batch_val,
        "imgsz": _sayi_cevir(ayar.get("imgsz", 640), int, 640),
        "patience": _sayi_cevir(ayar.get("patience", 50), int, 50),
        "workers": _sayi_cevir(ayar.get("workers", 8), int, 8),
        "seed": _sayi_cevir(ayar.get("seed", 0), int, 0),
        "save_period": _sayi_cevir(ayar.get("save_period", -1), int, -1),
        "val": True,
        "freeze": freeze_arg,
        "optimizer": str(ayar.get("optimizer", "auto")).strip() or "auto",
        "lr0": _sayi_cevir(ayar.get("lr0", 0.01), float, 0.01),
        "lrf": _sayi_cevir(ayar.get("lrf", 0.01), float, 0.01),
        "momentum": _sayi_cevir(ayar.get("momentum", 0.937), float, 0.937),
        "weight_decay": _sayi_cevir(ayar.get("weight_decay", 0.0005), float, 0.0005),
        "warmup_epochs": _sayi_cevir(ayar.get("warmup_epochs", 3), float, 3.0),
        "warmup_momentum": _sayi_cevir(ayar.get("warmup_momentum", 0.8), float, 0.8),
        "warmup_bias_lr": _sayi_cevir(ayar.get("warmup_bias_lr", 0.1), float, 0.1),
        "cos_lr": bool(ayar.get("cos_lr", False)),
        "amp": bool(ayar.get("amp", True)),
        "box": _sayi_cevir(ayar.get("box", 7.5), float, 7.5),
        "cls": _sayi_cevir(ayar.get("cls", 0.5), float, 0.5),
        "dfl": _sayi_cevir(ayar.get("dfl", 1.5), float, 1.5),
        "label_smoothing": _sayi_cevir(ayar.get("label_smoothing", 0.0), float, 0.0),
        "rect": bool(ayar.get("rect", False)),
        "cache": cache_val,
        "multi_scale": multi_scale_val,
        "single_cls": bool(ayar.get("single_cls", False)),
        "fraction": max(0.01, min(1.0, _sayi_cevir(ayar.get("fraction", 1.0), float, 1.0))),
        "mosaic": max(0.0, min(1.0, _sayi_cevir(ayar.get("mosaic", 1.0), float, 1.0))),
        "mixup": max(0.0, min(1.0, _sayi_cevir(ayar.get("mixup", 0.0), float, 0.0))),
        "degrees": _sayi_cevir(ayar.get("degrees", 0.0), float, 0.0),
        "fliplr": max(0.0, min(1.0, _sayi_cevir(ayar.get("fliplr", 0.5), float, 0.5))),
        "device": device_val,
        "project": str(ayar.get("runs_project", "runs/evren_egitim")),
        "name": str(ayar.get("run_name", "deney")),
        "exist_ok": True,
        "verbose": True,
    }

    gecerli_kwargs: Dict[str, Any] = {}
    for k, v in aday_kwargs.items():
        if k in gecerli_anahtarlar:
            gecerli_kwargs[k] = v
        else:
            uyarilar.append(f"'{k}' parametresi bu Ultralytics surumunde desteklenmiyor, atlandi.")

    return gecerli_kwargs, uyarilar


def egitimi_yurut(config_dosyasi: Path, stop_dosyasi: Optional[Path] = None) -> int:
    """JSON konfigurasyon dosyasini okuyarak gercek YOLO egitimini baslatir."""
    try:
        ayar = json.loads(config_dosyasi.read_text(encoding="utf-8"))
        model_yolu = str(ayar.get("model", "yolo11n.pt")).strip()
        hedef_dosya = Path(str(ayar.get("hedef_dosya", "best.pt")))
        hedef_dosya.parent.mkdir(parents=True, exist_ok=True)

        train_kwargs, uyarilar = ultralytics_argumanlarini_hazirla(ayar)
        for u in uyarilar:
            _json_yay("warn", message=u)

        import torch
        from ultralytics import YOLO

        donanim_bilgi = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
        _json_yay(
            "init",
            model=model_yolu,
            device=donanim_bilgi,
            epochs=train_kwargs.get("epochs", 100),
            data=train_kwargs.get("data", ""),
        )

        model = YOLO(model_yolu)

        def _on_train_start(trainer):
            _json_yay(
                "start",
                epochs=int(getattr(trainer, "epochs", train_kwargs.get("epochs", 100))),
                save_dir=str(getattr(trainer, "save_dir", "")),
            )

        val_period = _sayi_cevir(ayar.get("val_period", 0), int, 0)

        def _on_train_epoch_end(trainer):
            if val_period > 1:
                ep_num = int(getattr(trainer, "epoch", 0)) + 1
                toplam = int(getattr(trainer, "epochs", 0))
                trainer.args.val = (ep_num % val_period == 0) or (ep_num >= toplam)

        def _on_train_batch_end(trainer):
            if stop_dosyasi and stop_dosyasi.exists():
                trainer.stop = True

        def _on_fit_epoch_end(trainer):
            if stop_dosyasi and stop_dosyasi.exists():
                trainer.stop = True

            ep = int(getattr(trainer, "epoch", 0)) + 1
            toplam_ep = int(getattr(trainer, "epochs", 0))
            metrics = getattr(trainer, "metrics", {}) or {}

            map50 = metrics.get("metrics/mAP50(B)", 0.0)
            map50_95 = metrics.get("metrics/mAP50-95(B)", 0.0)
            precision = metrics.get("metrics/precision(B)", 0.0)
            recall = metrics.get("metrics/recall(B)", 0.0)

            loss_items = getattr(trainer, "loss_items", None)
            box_l = cls_l = dfl_l = 0.0
            if loss_items is not None and len(loss_items) >= 3:
                try:
                    box_l = float(loss_items[0])
                    cls_l = float(loss_items[1])
                    dfl_l = float(loss_items[2])
                except Exception:
                    pass

            _json_yay(
                "epoch",
                epoch=ep,
                total_epochs=toplam_ep,
                map50=round(float(map50), 4),
                map50_95=round(float(map50_95), 4),
                precision=round(float(precision), 4),
                recall=round(float(recall), 4),
                box_loss=round(box_l, 4),
                cls_loss=round(cls_l, 4),
                dfl_loss=round(dfl_l, 4),
            )

        model.add_callback("on_train_start", _on_train_start)
        model.add_callback("on_train_epoch_end", _on_train_epoch_end)
        model.add_callback("on_train_batch_end", _on_train_batch_end)
        model.add_callback("on_fit_epoch_end", _on_fit_epoch_end)

        results = model.train(**train_kwargs)

        trainer = getattr(model, "trainer", None)
        save_dir = Path(getattr(trainer, "save_dir", "")) if trainer else None
        best_pt = getattr(trainer, "best", None) if trainer else None
        last_pt = getattr(trainer, "last", None) if trainer else None

        kaynak_pt: Optional[Path] = None
        for aday_pt in (best_pt, last_pt):
            if aday_pt and Path(aday_pt).is_file():
                kaynak_pt = Path(aday_pt)
                break
        if kaynak_pt is None and save_dir:
            for alt_ad in ("weights/best.pt", "weights/last.pt"):
                if (save_dir / alt_ad).is_file():
                    kaynak_pt = save_dir / alt_ad
                    break

        if kaynak_pt is not None:
            shutil.copy2(kaynak_pt, hedef_dosya)

        son_map50 = 0.0
        if results and hasattr(results, "results_dict"):
            son_map50 = float(results.results_dict.get("metrics/mAP50(B)", 0.0))
        elif trainer and getattr(trainer, "metrics", None):
            son_map50 = float(trainer.metrics.get("metrics/mAP50(B)", 0.0))

        durduruldu = bool(stop_dosyasi and stop_dosyasi.exists())
        _json_yay(
            "done",
            stopped=durduruldu,
            best_pt=str(hedef_dosya) if hedef_dosya.exists() else "",
            save_dir=str(save_dir) if save_dir else "",
            map50=round(son_map50, 4),
        )
        return 0
    except Exception as exc:
        _json_yay("error", message=str(exc), traceback=traceback.format_exc())
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="ModelGen-X EVREN YOLO Egitim Motoru")
    parser.add_argument("--config", required=True, help="Egitim ayar JSON dosyasi")
    parser.add_argument("--stop-file", required=False, default="", help="Durdurma bayrak dosyasi")
    args = parser.parse_args()

    os.environ.setdefault("YOLO_VERBOSE", "False")
    stop_p = Path(args.stop_file) if args.stop_file else None
    return egitimi_yurut(Path(args.config), stop_p)


if __name__ == "__main__":
    sys.exit(main())
