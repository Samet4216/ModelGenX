"""POYRAZ arayüzünün ortak renk ve tipografi değerleri."""
BG_APP = "#030712"
BG_SIDEBAR = "#050c18"
BG_TOPBAR = "#050c18"
BG_PANEL = "#09172a"
BG_PANEL_ALT = "#071222"
BG_HOVER = "#0e2a4a"
BG_ACTIVE = "#0284c7"
BG_TERMINAL = "#020408"
BORDER = "#162e4a"
CARD_BG = "#0c1b2f"
CARD_BORDER = "#1e3a5f"
ACCENT = "#38bdf8"
ACCENT_DARK = "#0284c7"
SUCCESS = "#10b981"
WARNING = "#fbbf24"
DANGER = "#f43f5e"
TEXT = "#ffffff"
TEXT_MUTED = "#94a3b8"
TEXT_DIM = "#64748b"
FONT = "Segoe UI"
MONO = "Consolas"
SECTION_COLORS = {
    "general": {
        "dot": "#38bdf8",
        "base": "#0284c7",
        "hover": "#0ea5e9",
        "active": "#38bdf8",
        "border": "#173b5e",
        "card_bg": "#081626",
    },
    "red": {
        "dot": "#ff4d6d",
        "base": "#be123c",
        "hover": "#e11d48",
        "active": "#f43f5e",
        "border": "#4a1525",
        "card_bg": "#140912",
    },
    "blue": {
        "dot": "#38bdf8",
        "base": "#0284c7",
        "hover": "#0ea5e9",
        "active": "#38bdf8",
        "border": "#173b5e",
        "card_bg": "#081626",
    },
    "purple": {
        "dot": "#c084fc",
        "base": "#7c3aed",
        "hover": "#9333ea",
        "active": "#a855f7",
        "border": "#3b1c54",
        "card_bg": "#120a1c",
    },
    "green": {
        "dot": "#34d399",
        "base": "#059669",
        "hover": "#10b981",
        "active": "#34d399",
        "border": "#133d2c",
        "card_bg": "#071712",
    },
    "orange": {
        "dot": "#fb923c",
        "base": "#c2410c",
        "hover": "#ea580c",
        "active": "#f97316",
        "border": "#4d1d08",
        "card_bg": "#150903",
    },
    "gray": {
        "dot": "#94a3b8",
        "base": "#334155",
        "hover": "#475569",
        "active": "#64748b",
        "border": "#1e293b",
        "card_bg": "#0c1117",
    },
    "helper": {
        "dot": "#94a3b8",
        "base": "#1e293b",
        "hover": "#334155",
        "active": "#475569",
        "border": "#1e293b",
        "card_bg": "#0a101d",
    },
}
MODULE_THEMES = {
    "blue": {
        "accent": "#38bdf8",
        "btn": "#0284c7",
        "btn_hover": "#0ea5e9",
        "btn_action": "#0284c7",
        "btn_action_hover": "#38bdf8",
        "border": "#0284c7",
        "active": "#0ea5e9",
    },
    "green": {
        "accent": "#10b981",
        "btn": "#059669",
        "btn_hover": "#10b981",
        "btn_action": "#059669",
        "btn_action_hover": "#34d399",
        "border": "#059669",
        "active": "#10b981",
    },
    "red": {
        "accent": "#f43f5e",
        "btn": "#be123c",
        "btn_hover": "#e11d48",
        "btn_action": "#e11d48",
        "btn_action_hover": "#fb7185",
        "border": "#be123c",
        "active": "#e11d48",
    },
    "purple": {
        "accent": "#a855f7",
        "btn": "#7c3aed",
        "btn_hover": "#9333ea",
        "btn_action": "#9333ea",
        "btn_action_hover": "#c084fc",
        "border": "#7c3aed",
        "active": "#9333ea",
    },
    "orange": {
        "accent": "#fb923c",
        "btn": "#ea580c",
        "btn_hover": "#f97316",
        "btn_action": "#ea580c",
        "btn_action_hover": "#fb923c",
        "border": "#ea580c",
        "active": "#f97316",
    },
    "gray": {
        "accent": "#94a3b8",
        "btn": "#334155",
        "btn_hover": "#475569",
        "btn_action": "#475569",
        "btn_action_hover": "#94a3b8",
        "border": "#475569",
        "active": "#64748b",
    },
    "general": {
        "accent": "#38bdf8",
        "btn": "#0284c7",
        "btn_hover": "#0ea5e9",
        "btn_action": "#0284c7",
        "btn_action_hover": "#38bdf8",
        "border": "#0284c7",
        "active": "#0ea5e9",
    },
}
def get_module_theme(theme_key):
    """Verilen tema anahtarına (blue, green, red, purple) göre renk paletini döndürür."""
    return MODULE_THEMES.get(theme_key, MODULE_THEMES["general"])
