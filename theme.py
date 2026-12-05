"""Color palettes used by the Tkinter interface."""
from config import config


THEMES = {
    "dark": {
        "bg": "#151923",
        "panel": "#1b202b",
        "card": "#242a35",
        "hover": "#303846",
        "accent": "#5877ad",
        "accent2": "#ec4899",
        "text": "#edf0f5",
        "subtext": "#9ba5b4",
        "ok": "#55bb83",
        "warn": "#e8b44d",
        "error": "#e87979",
        "console": "#0f131c",
        "console_text": "#0b0e15",
        "console_fg": "#d0d5df",
        "stop_fg": "#1a1d2e",
    },
    "tech": {
        "bg": "#060b10",
        "panel": "#0a121a",
        "card": "#0f1b26",
        "hover": "#16293a",
        "accent": "#22d3ee",
        "accent2": "#a3e635",
        "text": "#e8fbff",
        "subtext": "#7fa6b6",
        "ok": "#34d399",
        "warn": "#fbbf24",
        "error": "#fb7185",
        "console": "#03070b",
        "console_text": "#010406",
        "console_fg": "#b9e8f2",
        "stop_fg": "#04121a",
    },
    "light": {
        "bg": "#f4f6fa",
        "panel": "#e7ebf2",
        "card": "#ffffff",
        "hover": "#dce3ed",
        "accent": "#345b9a",
        "accent2": "#bd277a",
        "text": "#202938",
        "subtext": "#596779",
        "ok": "#267a4a",
        "warn": "#91600a",
        "error": "#b33b3b",
        "console": "#d8dee8",
        "console_text": "#f7f8fb",
        "console_fg": "#354153",
        "stop_fg": "#fafbfc",
    },
}

THEME_ORDER = ("dark", "tech", "light")


def get_theme(name=None):
    selected = name or config.get("theme")
    return THEMES.get(selected, THEMES["dark"])


def next_theme(name=None):
    selected = name or config.get("theme")
    if selected not in THEME_ORDER:
        return THEME_ORDER[0]
    index = THEME_ORDER.index(selected)
    return THEME_ORDER[(index + 1) % len(THEME_ORDER)]


def toggle_theme():
    selected = next_theme()
    config.set("theme", selected)
    return selected
