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


def get_theme(name=None):
    selected = name or config.get("theme")
    return THEMES.get(selected, THEMES["dark"])


def toggle_theme():
    selected = "light" if config.get("theme") == "dark" else "dark"
    config.set("theme", selected)
    return selected
