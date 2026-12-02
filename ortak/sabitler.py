"""POYRAZ genelinde paylaşılan sabitler."""

RESIM_UZANTILARI = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
ETIKET_UZANTILARI = {".txt"}

SPLIT_KAPALI = 0
SPLIT_TRAIN = 1
SPLIT_VAL = 2
SPLIT_TEST = 3

SPLIT_ISIMLERI = {
    SPLIT_TRAIN: "train",
    SPLIT_VAL: "val",
    SPLIT_TEST: "test",
}

SPLIT_RENKLERI = {
    SPLIT_TRAIN: {"bg": "#05c46b", "fg": "#1e272e", "text": "TRAIN"},
    SPLIT_VAL: {"bg": "#f39c12", "fg": "#1e272e", "text": "VAL"},
    SPLIT_TEST: {"bg": "#f1c40f", "fg": "#1e272e", "text": "TEST"},
    SPLIT_KAPALI: {"bg": "#485460", "fg": "#d2dae2", "text": "?"},
}

HAZIR_BOYUTLAR = [
    "960x960",
    "624x624",
    "768x768",
    "1152x1152",
    "1536x1536",
    "1920x1080",
    "2880x1620",
]
