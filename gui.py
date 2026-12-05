#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lunar Kitchen - Interface Grafica (GUI)
Inicie com ./lunar-kitchen. Requer python3-tk; PIL e opcional para o icone.
"""
import os
import sys
import shutil
import subprocess
import threading
import queue
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk, font as tkfont

import kitchen
import filesystems
from config import config
import theme as theme_manager
from i18n import t, get_lang, set_lang

IS_WINDOWS = os.name == "nt"


def _bundle_root():
    """Diretorio da aplicacao (funciona tambem quando empacotado)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


ROOT = _bundle_root()
ASSETS = os.path.join(ROOT, "tools", "assets")
LOGO = os.path.join(ASSETS, "lunar_logo.png")


def _default_data_root():
    """Diretorio gravavel para projetos e selecao do projeto atual.

    Em pacotes portateis fica ao lado da aplicacao. Em instalacoes do sistema
    (ex.: /opt via .deb) usa XDG_DATA_HOME para nao exigir root.
    """
    override = os.environ.get("LUNAR_KITCHEN_HOME")
    if override:
        return os.path.abspath(os.path.expanduser(override))
    if os.access(ROOT, os.W_OK):
        return ROOT
    share = os.environ.get("XDG_DATA_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "share"
    )
    return os.path.join(share, "lunar-kitchen")


DATA_ROOT = _default_data_root()
PROJECT_FILE = os.path.join(DATA_ROOT, "tools", "project")
PROJECTS_DIR = os.path.join(DATA_ROOT, "Projects")


def prepare_data_root():
    """Cria a area do usuario e conecta ferramentas/scripts somente leitura."""
    try:
        os.makedirs(PROJECTS_DIR, exist_ok=True)
        tools_dir = os.path.join(DATA_ROOT, "tools")
        os.makedirs(tools_dir, exist_ok=True)
        if not os.path.exists(PROJECT_FILE):
            open(PROJECT_FILE, "a").close()

        if os.path.abspath(DATA_ROOT) == os.path.abspath(ROOT) or IS_WINDOWS:
            return

        scripts_link = os.path.join(DATA_ROOT, "scripts")
        if not os.path.lexists(scripts_link):
            os.symlink(os.path.join(ROOT, "scripts"), scripts_link)

        source_tools = os.path.join(ROOT, "tools")
        if os.path.isdir(source_tools):
            for entry in os.listdir(source_tools):
                if entry == "project":
                    continue
                target = os.path.join(tools_dir, entry)
                if not os.path.lexists(target):
                    os.symlink(os.path.join(source_tools, entry), target)
    except OSError:
        # A interface ainda abre; erros de escrita aparecem nas operações.
        pass

# ----------------------------- Theme -----------------------------
_PALETTE = theme_manager.get_theme()
C_BG       = _PALETTE["bg"]
C_PANEL    = _PALETTE["panel"]
C_CARD     = _PALETTE["card"]
C_HOVER    = _PALETTE["hover"]
C_ACCENT   = _PALETTE["accent"]
C_ACCENT2  = _PALETTE["accent2"]
C_TEXT     = _PALETTE["text"]
C_SUBTEXT  = _PALETTE["subtext"]
C_OK       = _PALETTE["ok"]
C_WARN     = _PALETTE["warn"]
C_ERR      = _PALETTE["error"]

def get_sections():
    return [
        (t("section_project"), "#7c6cf0", [
            (t("new_project_btn"),    "new_project.sh",      False),
            (t("select_project_btn"), "select_project.sh",   False),
            (t("delete_project_btn"), "cleanup.sh",          True),
        ]),
        (t("section_unpack"), "#38bdf8", [
            ("Unpack super.img",   "unpack_super.sh",     True),
            ("Unpack AOSP ROM",    "unpack_AOSP_ROM.sh",  True),
            ("Unpack prism.img",   "unpack_prism.sh",     True),
            ("Unpack optics.img",  "unpack_optics.sh",    True),
            ("Unpack boot.img",    "unpack_boot.sh",      True),
            ("Unpack vendor.img",  "unpack_vendor.sh",    True),
        ]),
        (t("section_repack"), "#fbbf24", [
            ("Repack super.img",   "repack_super.sh",     True),
            ("Repack AOSP ROM",    "repack_AOSP_ROM.sh",  True),
            ("Repack boot.img",    "repack_boot.sh",      True),
            ("Package ROM",        "package_rom.sh",      True),
        ]),
        (t("section_misc"), "#f472b6", [
            ("Mount partitions",    "mount.sh",            True),
            ("Un-Mount partitions", "unmount.sh",          True),
            ("Resize partitions",   "resize_partition.sh", True),
            ("Disable vbmeta",      "disable_vbmeta.sh",   True),
            ("Debloater Tool",      "debloat_tool.sh",     True),
        ]),
    ]

# Backward-compatible name used by some code paths
SECTIONS = get_sections()


def read_project():
    try:
        with open(PROJECT_FILE) as f:
            p = f.read().strip()
        return p if p else "None"
    except FileNotFoundError:
        return "None"


class LunarGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        prepare_data_root()
        self.title(t("app_title"))
        self.geometry("1360x860")
        self.minsize(1000, 650)
        self.configure(bg=C_BG)

        self._icon()
        self._fonts()
        self._style()
        self.out_queue = queue.Queue()
        self.inp_queue = queue.Queue()
        self.current_proc = None
        self.operation_running = False
        self.active_section = "workspace"
        self.output_count = 0
        self._build_header()
        self._build_body()
        self._build_console()

        self.after(80, self._poll_queue)
        self.after(80, self._poll_input)
        self.refresh_project()

    # ------------------------- helpers visuais -------------------------
    def _icon(self):
        if os.path.exists(LOGO):
            try:
                self._logo_img = tk.PhotoImage(file=LOGO)
                self.iconphoto(True, self._logo_img)
            except Exception:
                pass

    def _fonts(self):
        base = "Segoe UI" if sys.platform.startswith("win") else "DejaVu Sans"
        mono = "Consolas" if sys.platform.startswith("win") else "DejaVu Sans Mono"
        self.f_title = tkfont.Font(family=base, size=16, weight="bold")
        self.f_sub   = tkfont.Font(family=base, size=9)
        self.f_sec   = tkfont.Font(family=base, size=10, weight="bold")
        self.f_btn   = tkfont.Font(family=base, size=9, weight="bold")
        self.f_mono  = tkfont.Font(family=mono, size=9)

    def _style(self):
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure(
            "Kitchen.Treeview",
            background=C_CARD,
            fieldbackground=C_CARD,
            foreground=C_TEXT,
            rowheight=27,
            borderwidth=0,
            font=self.f_sub,
        )
        s.configure(
            "Kitchen.Treeview.Heading",
            background=C_PANEL,
            foreground=C_SUBTEXT,
            relief="flat",
            font=self.f_sec,
        )
        s.map("Kitchen.Treeview", background=[("selected", C_ACCENT)])

    def _update_theme_button(self):
        current = config.get("theme")
        label_key = {
            "dark": "tech_theme", "tech": "light_theme", "light": "dark_theme",
        }.get(current, "tech_theme")
        if hasattr(self, "theme_btn"):
            self.theme_btn.configure(text=t(label_key))
        if hasattr(self, "tech_badge"):
            if current == "tech":
                self.tech_badge.pack(side="left", padx=(14, 0))
            else:
                self.tech_badge.pack_forget()

    def _toggle_theme(self):
        try:
            theme_manager.toggle_theme()
        except OSError as exc:
            messagebox.showerror(t("settings_title"), str(exc), parent=self)
            return
        self._apply_theme()
        self._refresh_texts()

    def _refresh_texts(self):
        self.title(t("app_title"))
        if hasattr(self, "subtitle_lbl"):
            self.subtitle_lbl.configure(text=t("app_subtitle"))
        if hasattr(self, "settings_btn"):
            self.settings_btn.configure(text=t("settings"))
        if hasattr(self, "_nav_items"):
            for icon, key, label_key in self._nav_items:
                btn = getattr(self, f"nav_{key}", None)
                if btn is not None:
                    btn.configure(text=f"{icon}\n{t(label_key)}")
        self._update_theme_button()
        # refresh visible section to re-render translated labels
        if hasattr(self, "active_section"):
            self._show_section(self.active_section)
        # refresh console labels
        if hasattr(self, "output_count_lbl"):
            self.output_count_lbl.configure(text=f"{getattr(self,'output_count',0)} {t('entries')}")
        if hasattr(self, "stop_btn"):
            self.stop_btn.configure(text=t("stop"))

    def _apply_theme(self):
        global C_BG, C_PANEL, C_CARD, C_HOVER, C_ACCENT, C_ACCENT2
        global C_TEXT, C_SUBTEXT, C_OK, C_WARN, C_ERR, _PALETTE
        old_palette = _PALETTE
        new_palette = theme_manager.get_theme()
        replacements = {
            old_palette[key]: new_palette[key]
            for key in old_palette
            if old_palette[key] != new_palette[key]
        }
        color_options = (
            "background", "foreground", "activebackground", "activeforeground",
            "insertbackground",
        )
        pending = [self]
        while pending:
            widget = pending.pop()
            pending.extend(widget.winfo_children())
            for option in color_options:
                try:
                    old_color = widget.cget(option)
                    new_color = replacements.get(old_color)
                    if new_color:
                        widget.configure(**{option: new_color})
                except tk.TclError:
                    continue

        _PALETTE = new_palette
        C_BG = new_palette["bg"]
        C_PANEL = new_palette["panel"]
        C_CARD = new_palette["card"]
        C_HOVER = new_palette["hover"]
        C_ACCENT = new_palette["accent"]
        C_ACCENT2 = new_palette["accent2"]
        C_TEXT = new_palette["text"]
        C_SUBTEXT = new_palette["subtext"]
        C_OK = new_palette["ok"]
        C_WARN = new_palette["warn"]
        C_ERR = new_palette["error"]
        self.configure(bg=C_BG)
        self._style()
        if hasattr(self, "console"):
            self.console.tag_config("ok", foreground=C_OK)
            self.console.tag_config("err", foreground=C_ERR)
            info_color = "#2879a5" if config.get("theme") == "light" else "#7dd3fc"
            self.console.tag_config("info", foreground=info_color)
            self.console.tag_config("cmd", foreground=C_WARN)
        self._update_theme_button()

    def _open_settings(self):
        if not self._require_idle():
            return
        dialog = tk.Toplevel(self)
        dialog.title(t("settings_title"))
        dialog.configure(bg=C_BG)
        dialog.transient(self)
        dialog.grab_set()
        dialog.resizable(False, False)

        form = tk.Frame(dialog, bg=C_BG, padx=16, pady=16)
        form.pack(fill="both", expand=True)
        theme_labels = {
            "dark": t("theme_dark"),
            "tech": t("theme_tech"),
            "light": t("theme_light"),
        }
        theme_reverse = {v: k for k, v in theme_labels.items()}
        current_theme = config.get("theme")
        theme_var = tk.StringVar(value=theme_labels.get(current_theme, t("theme_dark")))
        lang_labels = {"pt": "Português (BR)", "en": "English", "es": "Español"}
        lang_reverse = {v: k for k, v in lang_labels.items()}
        current_lang = get_lang()
        lang_var = tk.StringVar(value=lang_labels.get(current_lang, "Português (BR)"))
        cache_var = tk.BooleanVar(value=config.get("cache_enabled"))
        ttl_var = tk.StringVar(value=str(config.get("cache_ttl_hours")))

        tk.Label(form, text=t("theme"), fg=C_TEXT, bg=C_BG, font=self.f_sub).grid(
            row=0, column=0, sticky="w", pady=6,
        )
        ttk.Combobox(
            form, textvariable=theme_var, values=list(theme_labels.values()),
            state="readonly", width=18,
        ).grid(row=0, column=1, sticky="e", pady=6)

        tk.Label(form, text=t("language"), fg=C_TEXT, bg=C_BG, font=self.f_sub).grid(
            row=1, column=0, sticky="w", pady=6,
        )
        ttk.Combobox(
            form, textvariable=lang_var, values=list(lang_labels.values()),
            state="readonly", width=18,
        ).grid(row=1, column=1, sticky="e", pady=6)

        tk.Checkbutton(
            form, text=t("enable_cache"), variable=cache_var,
            bg=C_BG, fg=C_TEXT, activebackground=C_BG, activeforeground=C_TEXT,
            selectcolor=C_CARD, font=self.f_sub,
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=6)
        tk.Label(
            form, text=t("cache_hours"), fg=C_TEXT, bg=C_BG, font=self.f_sub,
        ).grid(row=3, column=0, sticky="w", pady=6)
        tk.Spinbox(
            form, textvariable=ttl_var, from_=1, to=720, width=8,
            bg=C_CARD, fg=C_TEXT, insertbackground=C_TEXT, relief="flat",
        ).grid(row=3, column=1, sticky="e", pady=6)
        form.grid_columnconfigure(0, weight=1)

        def clear_cache():
            try:
                kitchen.analysis_cache.clear()
            except OSError as exc:
                messagebox.showerror(t("clear_cache"), str(exc), parent=dialog)
                return
            self.write(t("cache_cleared"), "info")

        buttons = tk.Frame(dialog, bg=C_BG)
        buttons.pack(fill="x", padx=16, pady=16)
        tk.Button(
            buttons, text=t("clear_cache"), command=clear_cache, bg=C_CARD,
            fg=C_TEXT, relief="flat", font=self.f_btn, padx=10, pady=7,
        ).pack(side="left")

        def save():
            try:
                ttl = int(ttl_var.get())
                selected_lang = lang_reverse.get(lang_var.get(), "pt")
                selected_theme = theme_reverse.get(theme_var.get(), "dark")
                config.update({
                    "theme": selected_theme,
                    "language": selected_lang,
                    "cache_enabled": cache_var.get(),
                    "cache_ttl_hours": ttl,
                })
            except (TypeError, ValueError, OSError) as exc:
                messagebox.showerror(t("settings_title"), str(exc), parent=dialog)
                return
            self._apply_theme()
            self._refresh_texts()
            dialog.destroy()
            self.write(t("prefs_saved"), "ok")

        tk.Button(
            buttons, text=t("save"), command=save, bg=C_ACCENT, fg=C_TEXT,
            relief="flat", font=self.f_btn, padx=14, pady=7,
        ).pack(side="right")
        tk.Button(
            buttons, text=t("cancel"), command=dialog.destroy, bg=C_CARD,
            fg=C_TEXT, relief="flat", font=self.f_btn, padx=14, pady=7,
        ).pack(side="right", padx=(0, 8))
        dialog.wait_visibility()
        dialog.focus_set()

    def _build_header(self):
        self.tech_strip = tk.Frame(self, bg=C_ACCENT2, height=2)
        self.tech_strip.pack(fill="x")
        head = tk.Frame(self, bg=C_PANEL, height=62)
        head.pack(fill="x")
        head.pack_propagate(False)

        identity = tk.Frame(head, bg=C_PANEL)
        identity.pack(side="left", padx=18)
        if hasattr(self, "_logo_img"):
            try:
                self._logo_small = self._logo_img.subsample(5, 5)
            except Exception:
                self._logo_small = self._logo_img
            tk.Label(identity, image=self._logo_small, bg=C_PANEL).pack(side="left")
        else:
            tk.Label(identity, text="◈", font=("DejaVu Sans", 23),
                     fg=C_ACCENT, bg=C_PANEL).pack(side="left")
        self.brand_lbl = tk.Label(identity, text="LUNAR KITCHEN", font=self.f_title,
                 fg=C_TEXT, bg=C_PANEL)
        self.brand_lbl.pack(side="left", padx=(10, 0))

        self.subtitle_lbl = tk.Label(head, text=t("app_subtitle"), font=self.f_sub,
                 fg=C_SUBTEXT, bg=C_PANEL)
        self.subtitle_lbl.pack(side="left", padx=24)
        self.tech_badge = tk.Label(
            head, text=t("tech_badge"), font=self.f_btn,
            fg=C_ACCENT2, bg=C_PANEL,
        )
        if config.get("theme") == "tech":
            self.tech_badge.pack(side="left", padx=(14, 0))
        right = tk.Frame(head, bg=C_PANEL)
        right.pack(side="right", padx=16)
        self.settings_btn = tk.Button(
            right, text=t("settings"), command=self._open_settings,
            bg=C_CARD, fg=C_TEXT, activebackground=C_HOVER,
            relief="flat", font=self.f_btn, padx=10, pady=7, cursor="hand2",
        )
        self.settings_btn.pack(side="right", padx=(8, 0))
        self.theme_btn = tk.Button(
            right, text="", command=self._toggle_theme,
            bg=C_CARD, fg=C_TEXT, activebackground=C_HOVER,
            relief="flat", font=self.f_btn, padx=10, pady=7, cursor="hand2",
        )
        self.theme_btn.pack(side="right", padx=(8, 0))
        self.proj_lbl = tk.Label(right, text="", font=self.f_sec, fg=C_WARN,
                                 bg=C_CARD, padx=12, pady=8)
        self.proj_lbl.pack(side="left", padx=(0, 8))
        tk.Button(right, text="↻", command=self.refresh_project,
                  bg=C_CARD, fg=C_TEXT, activebackground=C_HOVER,
                  relief="flat", font=self.f_title, padx=10, pady=2,
                  cursor="hand2").pack(side="left")
        self._update_theme_button()

    def _build_body(self):
        body = tk.Frame(self, bg=C_BG)
        body.pack(fill="both", expand=True, padx=12, pady=12)

        self.sidebar = tk.Frame(body, bg=C_BG, width=70)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        self._nav_items = [
            ("⌂", "workspace", "nav_workspace"),
            ("▰", "project", "nav_project"),
            ("▤", "files", "nav_files"),
            ("▱", "unpack", "nav_unpack"),
            ("◆", "repack", "nav_repack"),
            ("▣", "build", "nav_build"),
            ("▦", "misc", "nav_tools"),
        ]
        for icon, key, label_key in self._nav_items:
            button = tk.Button(
                self.sidebar, text=f"{icon}\n{t(label_key)}", command=lambda k=key: self._show_section(k),
                bg=C_BG, fg=C_SUBTEXT, activebackground=C_CARD, activeforeground=C_TEXT,
                relief="flat", font=self.f_sub, width=8, height=3,
                cursor="hand2", bd=0,
            )
            button.pack(fill="x", pady=3)
            setattr(self, f"nav_{key}", button)

        self.main_column = tk.Frame(body, bg=C_BG)
        self.main_column.pack(side="left", fill="both", expand=True, padx=10)
        self.content = tk.Frame(self.main_column, bg=C_BG)
        self.content.pack(fill="both", expand=True)

        self.inspector = tk.Frame(body, bg=C_BG, width=260)
        self.inspector.pack(side="right", fill="y")
        self.inspector.pack_propagate(False)

    def _show_section(self, section):
        self.active_section = section
        for key in ("workspace", "project", "files", "unpack", "repack", "build", "misc"):
            button = getattr(self, f"nav_{key}")
            active = key == section
            button.configure(
                bg=C_CARD if active else C_BG,
                fg=C_TEXT if active else C_SUBTEXT,
            )
        for child in self.content.winfo_children():
            child.destroy()

        if section == "workspace":
            self._build_workspace()
        elif section == "project":
            self._page_heading(self.content, t("projects_title"), t("projects_sub"))
            self._build_project_manager()
        elif section == "files":
            self._page_heading(self.content, t("files_title"), t("files_sub"))
            self._build_file_browser()
        elif section == "build":
            self._build_fs_page()
        else:
            titles = {
                "unpack": (t("unpack_title"), t("unpack_sub")),
                "repack": (t("repack_title"), t("repack_sub")),
                "misc": (t("tools_title"), t("tools_sub")),
            }
            title, subtitle = titles[section]
            self._page_heading(self.content, title, subtitle)
            sections = get_sections()
            section_map = {"unpack": 1, "repack": 2, "misc": 3}
            idx = section_map.get(section)
            if idx is not None:
                section_data = sections[idx]
                self._build_action_grid(self.content, section_data[1], section_data[2])
        self._refresh_inspector()

    def _build_project_manager(self):
        controls = tk.Frame(self.content, bg=C_BG)
        controls.pack(fill="x", padx=10, pady=(0, 10))
        primary = tk.Frame(controls, bg=C_BG)
        primary.pack(fill="x")
        for label, callback, color in (
            (t("new_project"), self._create_project_dialog, C_ACCENT),
            (t("select_project"), self._select_project_from_tree, "#4c9bba"),
            (t("delete_project"), self._delete_project_from_tree, C_ERR),
        ):
            tk.Button(
                primary, text=label, command=callback,
                bg=C_CARD, fg=C_TEXT, activebackground=color,
                activeforeground=C_TEXT, relief="flat", font=self.f_btn,
                padx=12, pady=9, cursor="hand2",
            ).pack(side="left", padx=(0, 8))
        secondary = tk.Frame(controls, bg=C_BG)
        secondary.pack(fill="x", pady=(6, 0))
        for label, callback in (
            (t("favorite"), self._toggle_project_favorite),
            (t("notes"), self._edit_project_notes),
            (t("export_project"), self._export_project_dialog),
            (t("import_project"), self._import_project_dialog),
        ):
            tk.Button(
                secondary, text=label, command=callback,
                bg=C_CARD, fg=C_TEXT, activebackground=C_ACCENT,
                activeforeground=C_TEXT, relief="flat", font=self.f_btn,
                padx=10, pady=8, cursor="hand2",
            ).pack(side="left", padx=(0, 8))

        container = tk.Frame(self.content, bg=C_CARD, padx=8, pady=8)
        container.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.project_tree = ttk.Treeview(
            container, columns=("selected", "favorite", "recent", "folders"), show="tree headings",
            style="Kitchen.Treeview", selectmode="browse",
        )
        self.project_tree.heading("#0", text=t("project_col"))
        self.project_tree.heading("selected", text=t("status_col"))
        self.project_tree.heading("favorite", text=t("favorite_col"))
        self.project_tree.heading("recent", text=t("recent_col"))
        self.project_tree.heading("folders", text=t("folders_col"))
        self.project_tree.column("#0", width=220, anchor="w")
        self.project_tree.column("selected", width=130, anchor="w")
        self.project_tree.column("favorite", width=90, anchor="center")
        self.project_tree.column("recent", width=80, anchor="center")
        self.project_tree.column("folders", width=250, anchor="w")
        self.project_tree.pack(fill="both", expand=True)
        self.project_tree.bind("<Double-1>", lambda _event: self._select_project_from_tree())
        self._populate_project_tree()

    def _populate_project_tree(self):
        if not hasattr(self, "project_tree") or not self.project_tree.winfo_exists():
            return
        self.project_tree.delete(*self.project_tree.get_children())
        selected = read_project()
        favorites = set(config.get("favorite_projects"))
        recent = config.get("recent_projects")
        recent_order = {name: index + 1 for index, name in enumerate(recent)}
        names = kitchen.project_names(PROJECTS_DIR)
        names.sort(key=lambda name: (
            name not in favorites,
            recent_order.get(name, len(recent_order) + 1),
            name.casefold(),
        ))
        for name in names:
            folder_names = [
                area for area in kitchen.PROJECT_AREAS
                if os.path.isdir(os.path.join(PROJECTS_DIR, name, area))
            ]
            self.project_tree.insert(
                "", "end", iid=name,
                values=(
                    t("current") if name == selected else "",
                    "★" if name in favorites else "",
                    recent_order.get(name, ""),
                    "  ·  ".join(folder_names),
                ),
                text=name,
            )

    def _selected_project_row(self):
        if not hasattr(self, "project_tree"):
            return None
        selection = self.project_tree.selection()
        return selection[0] if selection else None

    def _create_project_dialog(self):
        if not self._require_idle():
            return
        name = simpledialog.askstring(t("new_project_btn"), t("project_name_prompt"), parent=self)
        if name is None:
            return
        name = name.strip()
        try:
            kitchen.create_project(PROJECTS_DIR, name)
            kitchen.select_project(PROJECTS_DIR, PROJECT_FILE, name)
            self._record_recent_project(name)
        except (ValueError, FileExistsError, OSError) as exc:
            messagebox.showerror(t("could_not_create"), str(exc), parent=self)
            return
        self.write(t("project_created", name=name), "ok")
        self.refresh_project()

    def _select_project_from_tree(self):
        if not self._require_idle():
            return
        name = self._selected_project_row()
        if name is None:
            messagebox.showinfo(t("select_project"), t("choose_from_list"), parent=self)
            return
        try:
            kitchen.select_project(PROJECTS_DIR, PROJECT_FILE, name)
            self._record_recent_project(name)
        except (ValueError, OSError) as exc:
            messagebox.showerror(t("could_not_select"), str(exc), parent=self)
            return
        self.write(t("project_selected", name=name), "ok")
        self.refresh_project()

    def _select_project_dialog(self):
        if not self._require_idle():
            return
        names = kitchen.project_names(PROJECTS_DIR)
        if not names:
            messagebox.showinfo(t("select_project"), t("create_first"), parent=self)
            return
        dialog = tk.Toplevel(self)
        dialog.title(t("select_project_btn"))
        dialog.configure(bg=C_BG)
        dialog.transient(self)
        dialog.grab_set()
        tk.Label(dialog, text=t("choose_project"), font=self.f_sec,
                 fg=C_TEXT, bg=C_BG).pack(anchor="w", padx=14, pady=(14, 8))
        listing = tk.Listbox(
            dialog, bg=C_CARD, fg=C_TEXT, selectbackground=C_ACCENT,
            relief="flat", font=self.f_sub, height=min(len(names), 12), width=36,
        )
        for name in names:
            listing.insert("end", name)
        listing.pack(fill="both", expand=True, padx=14)
        listing.selection_set(0)

        def choose(_event=None):
            selection = listing.curselection()
            if not selection:
                return
            name = names[selection[0]]
            try:
                kitchen.select_project(PROJECTS_DIR, PROJECT_FILE, name)
                self._record_recent_project(name)
            except (ValueError, OSError) as exc:
                messagebox.showerror(t("could_not_select"), str(exc), parent=dialog)
                return
            dialog.destroy()
            self.write(t("project_selected", name=name), "ok")
            self.refresh_project()

        buttons = tk.Frame(dialog, bg=C_BG)
        buttons.pack(fill="x", padx=14, pady=14)
        tk.Button(buttons, text=t("select"), command=choose, bg=C_ACCENT,
                  fg=C_TEXT, relief="flat", font=self.f_btn, padx=14, pady=7,
                  cursor="hand2").pack(side="right")
        tk.Button(buttons, text=t("cancel"), command=dialog.destroy, bg=C_CARD,
                  fg=C_TEXT, relief="flat", font=self.f_btn, padx=14, pady=7,
                  cursor="hand2").pack(side="right", padx=(0, 8))
        listing.bind("<Double-1>", choose)
        dialog.wait_visibility()
        dialog.focus_set()

    def _delete_project_from_tree(self):
        if not self._require_idle():
            return
        name = self._selected_project_row()
        if name is None:
            messagebox.showinfo(t("delete_project"), t("choose_from_list"), parent=self)
            return
        if not messagebox.askyesno(
            t("delete_project"),
            t("delete_confirm", name=name),
            parent=self,
        ):
            return
        try:
            kitchen.delete_project(PROJECTS_DIR, PROJECT_FILE, name)
        except (ValueError, FileNotFoundError, OSError) as exc:
            messagebox.showerror(t("could_not_delete"), str(exc), parent=self)
            return
        try:
            self._remove_project_metadata(name)
        except OSError as exc:
            messagebox.showerror(t("projects_title"), str(exc), parent=self)
        self.write(t("project_deleted", name=name), "info")
        self.refresh_project()

    def _record_recent_project(self, name):
        recent = [item for item in config.get("recent_projects") if item != name]
        try:
            config.set("recent_projects", [name, *recent[:9]])
        except OSError as exc:
            messagebox.showerror(t("projects_title"), str(exc), parent=self)

    def _remove_project_metadata(self, name):
        favorites = [item for item in config.get("favorite_projects") if item != name]
        notes = config.get("project_notes")
        notes.pop(name, None)
        recent = [item for item in config.get("recent_projects") if item != name]
        config.update({
            "favorite_projects": favorites,
            "project_notes": notes,
            "recent_projects": recent,
        })

    def _toggle_project_favorite(self):
        name = self._selected_project_row()
        if name is None:
            messagebox.showinfo(t("favorite"), t("choose_from_list"), parent=self)
            return
        favorites = set(config.get("favorite_projects"))
        if name in favorites:
            favorites.remove(name)
            label = t("fav_removed")
        else:
            favorites.add(name)
            label = t("fav_added")
        try:
            config.set("favorite_projects", sorted(favorites))
        except OSError as exc:
            messagebox.showerror(t("favorite"), str(exc), parent=self)
            return
        self.write(f"[project] {name} {label}.\n", "info")
        self._populate_project_tree()

    def _edit_project_notes(self):
        name = self._selected_project_row()
        if name is None:
            messagebox.showinfo(t("notes"), t("choose_from_list"), parent=self)
            return
        dialog = tk.Toplevel(self)
        dialog.title(t("notes_title", name=name))
        dialog.configure(bg=C_BG)
        dialog.transient(self)
        dialog.grab_set()
        tk.Label(
            dialog, text=t("notes_for", name=name), font=self.f_sec, fg=C_TEXT, bg=C_BG,
        ).pack(anchor="w", padx=14, pady=(14, 8))
        editor = tk.Text(
            dialog, width=54, height=10, bg=C_CARD, fg=C_TEXT,
            insertbackground=C_TEXT, relief="flat", font=self.f_sub, wrap="word",
        )
        editor.pack(fill="both", expand=True, padx=14)
        editor.insert("1.0", config.get("project_notes").get(name, ""))

        def save_notes():
            notes = config.get("project_notes")
            value = editor.get("1.0", "end-1c").strip()
            if value:
                notes[name] = value
            else:
                notes.pop(name, None)
            try:
                config.set("project_notes", notes)
            except OSError as exc:
                messagebox.showerror(t("notes"), str(exc), parent=dialog)
                return
            dialog.destroy()
            self.write(t("notes_saved", name=name), "ok")

        buttons = tk.Frame(dialog, bg=C_BG)
        buttons.pack(fill="x", padx=14, pady=14)
        tk.Button(
            buttons, text=t("save"), command=save_notes, bg=C_ACCENT,
            fg=C_TEXT, relief="flat", font=self.f_btn, padx=14, pady=7,
        ).pack(side="right")
        tk.Button(
            buttons, text=t("cancel"), command=dialog.destroy, bg=C_CARD,
            fg=C_TEXT, relief="flat", font=self.f_btn, padx=14, pady=7,
        ).pack(side="right", padx=(0, 8))
        dialog.wait_visibility()
        dialog.focus_set()

    def _export_project_dialog(self):
        if not self._require_idle():
            return
        name = self._selected_project_row()
        if name is None:
            messagebox.showinfo(t("export_project"), t("choose_from_list"), parent=self)
            return
        destination = filedialog.asksaveasfilename(
            parent=self, title=t("export_title"),
            initialfile=f"{name}.zip", defaultextension=".zip",
            filetypes=(("ZIP archive", "*.zip"),),
        )
        if destination:
            self._start_python_task(
                f"Export project {name}", self._export_project_worker, name, destination
            )

    def _export_project_worker(self, name, destination):
        archive = kitchen.export_project(PROJECTS_DIR, name, destination)
        self.out_queue.put(("line", t("exported_to", path=archive)))

    def _import_project_dialog(self):
        if not self._require_idle():
            return
        archive = filedialog.askopenfilename(
            parent=self, title=t("import_title"),
            filetypes=(("ZIP archive", "*.zip"), ("All files", "*")),
        )
        if not archive:
            return
        suggested_name = Path(archive).stem
        name = simpledialog.askstring(
            t("import_title"), t("import_name_prompt"), initialvalue=suggested_name, parent=self,
        )
        if name is not None:
            self._start_python_task(
                "Import project", self._import_project_worker, archive, name.strip()
            )

    def _import_project_worker(self, archive, name):
        project = kitchen.import_project(PROJECTS_DIR, archive, name)
        self.out_queue.put(("line", t("imported_to", path=project)))

    def _build_file_browser(self):
        project = read_project()
        project_path = os.path.join(PROJECTS_DIR, project)
        if project == "None" or not os.path.isdir(project_path):
            empty = tk.Frame(self.content, bg=C_CARD, padx=18, pady=18)
            empty.pack(fill="x", padx=10, pady=(0, 10))
            tk.Label(
                empty, text=t("select_project_to_browse"),
                font=self.f_sec, fg=C_TEXT, bg=C_CARD,
            ).pack(anchor="w", pady=(0, 10))
            tk.Button(
                empty, text=t("select_project_btn"), command=lambda: self._show_section("project"),
                bg=C_HOVER, fg=C_TEXT, activebackground=C_ACCENT,
                relief="flat", font=self.f_btn, padx=12, pady=7, cursor="hand2",
            ).pack(anchor="w")
            return

        toolbar = tk.Frame(self.content, bg=C_BG)
        toolbar.pack(fill="x", padx=10, pady=(0, 10))
        file_row = tk.Frame(toolbar, bg=C_BG)
        file_row.pack(fill="x")
        tk.Button(
            file_row, text=t("import_files"), command=self._import_project_files,
            bg=C_ACCENT, fg=C_TEXT, activebackground=C_HOVER,
            relief="flat", font=self.f_btn, padx=12, pady=8, cursor="hand2",
        ).pack(side="left")
        self.file_destination = tk.StringVar(value="Input")
        ttk.Combobox(
            file_row, textvariable=self.file_destination,
            values=kitchen.PROJECT_AREAS, state="readonly", width=10,
        ).pack(side="left", padx=8)
        tools_row = tk.Frame(toolbar, bg=C_BG)
        tools_row.pack(fill="x", pady=(6, 0))
        tk.Button(
            tools_row, text=t("remove_selected"), command=self._remove_selected_project_file,
            bg=C_CARD, fg=C_TEXT, activebackground=C_ERR,
            relief="flat", font=self.f_btn, padx=12, pady=8, cursor="hand2",
        ).pack(side="left")
        tk.Button(
            tools_row, text=t("compress"), command=self._compress_selected_file,
            bg=C_CARD, fg=C_TEXT, activebackground=C_ACCENT,
            relief="flat", font=self.f_btn, padx=12, pady=8, cursor="hand2",
        ).pack(side="left", padx=(8, 0))
        tk.Button(
            tools_row, text=t("read_hash"), command=self._verify_selected_file,
            bg=C_CARD, fg=C_TEXT, activebackground=C_ACCENT,
            relief="flat", font=self.f_btn, padx=12, pady=8, cursor="hand2",
        ).pack(side="left", padx=(8, 0))
        tk.Button(
            tools_row, text=t("information"), command=self._show_selected_file_info,
            bg=C_CARD, fg=C_TEXT, activebackground=C_ACCENT,
            relief="flat", font=self.f_btn, padx=12, pady=8, cursor="hand2",
        ).pack(side="left", padx=(8, 0))

        container = tk.Frame(self.content, bg=C_CARD, padx=8, pady=8)
        container.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.file_tree = ttk.Treeview(
            container, columns=("type", "size"), show="tree headings",
            style="Kitchen.Treeview", selectmode="browse",
        )
        self.file_tree.heading("#0", text=t("path_col"))
        self.file_tree.heading("type", text=t("type_col"))
        self.file_tree.heading("size", text=t("size_col"))
        self.file_tree.column("#0", width=320, anchor="w")
        self.file_tree.column("type", width=220, anchor="w")
        self.file_tree.column("size", width=100, anchor="e")
        self.file_tree.pack(fill="both", expand=True)
        self.file_tree.bind("<Double-1>", self._show_file_details)
        self._populate_file_tree(project_path)

    def _populate_file_tree(self, project_path):
        if not hasattr(self, "file_tree") or not self.file_tree.winfo_exists():
            return
        self.file_tree.delete(*self.file_tree.get_children())
        for entry in kitchen.list_project_files(project_path):
            size = self._format_file_size(entry["size"])
            self.file_tree.insert(
                "", "end", iid=entry["name"],
                text=entry["name"],
                values=(entry["type"], size),
            )

    @staticmethod
    def _format_file_size(size):
        if size is None:
            return "—"
        units = ("B", "KB", "MB", "GB", "TB")
        value = float(size)
        for unit in units:
            if value < 1024 or unit == units[-1]:
                return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
            value /= 1024

    def _import_project_files(self):
        if not self._require_idle():
            return
        sources = filedialog.askopenfilenames(
            parent=self,
            title=t("import_files"),
            filetypes=(("Android images and archives", "*.img *.zip *.tar *.bin *.dat"),
                       ("All files", "*")),
        )
        if not sources:
            return
        project = read_project()
        try:
            copied = kitchen.import_files(
                os.path.join(PROJECTS_DIR, project), sources, self.file_destination.get()
            )
        except (FileNotFoundError, OSError, ValueError) as exc:
            messagebox.showerror(t("could_not_import"), str(exc), parent=self)
            return
        self.write(t("files_imported", count=len(copied), dest=self.file_destination.get()), "ok")
        self._populate_file_tree(os.path.join(PROJECTS_DIR, project))

    def _remove_selected_project_file(self):
        if not self._require_idle():
            return
        selection = self.file_tree.selection() if hasattr(self, "file_tree") else ()
        if not selection:
            messagebox.showinfo(t("remove_file"), t("choose_from_list"), parent=self)
            return
        relative_path = selection[0]
        if not messagebox.askyesno(
            t("remove_file"),
            t("remove_file_confirm", name=relative_path),
            parent=self,
        ):
            return
        project = read_project()
        try:
            kitchen.remove_project_file(
                os.path.join(PROJECTS_DIR, project), relative_path
            )
        except (OSError, ValueError) as exc:
            messagebox.showerror(t("could_not_remove"), str(exc), parent=self)
            return
        self.write(t("file_removed", name=relative_path), "info")
        self._populate_file_tree(os.path.join(PROJECTS_DIR, project))

    def _show_file_details(self, event):
        row = self.file_tree.identify_row(event.y)
        if not row:
            return
        project = read_project()
        path = Path(PROJECTS_DIR) / project / row
        try:
            info = kitchen.image_info(path)
        except OSError as exc:
            messagebox.showerror(t("file_info"), str(exc), parent=self)
            return
        messagebox.showinfo(
            t("file_details"),
            t("file_info_body", path=info['path'], type=info['type'], size=self._format_file_size(info['size'])),
            parent=self,
        )

    def _selected_file_path(self):
        if not hasattr(self, "file_tree"):
            return None
        selection = self.file_tree.selection()
        if not selection:
            messagebox.showinfo(t("files_title"), t("choose_from_list"), parent=self)
            return None
        project = read_project()
        path = (Path(PROJECTS_DIR) / project / selection[0]).resolve()
        project_root = (Path(PROJECTS_DIR) / project).resolve()
        if project_root not in path.parents or not path.is_file():
            messagebox.showerror(t("files_title"), t("script_not_found", path=str(path)), parent=self)
            return None
        return path

    def _show_selected_file_info(self):
        path = self._selected_file_path()
        if path is None:
            return
        try:
            info = kitchen.image_info(path)
        except OSError as exc:
            messagebox.showerror(t("file_info"), str(exc), parent=self)
            return
        messagebox.showinfo(
            t("file_info"),
            t("file_info_body", path=info['path'], type=info['type'], size=self._format_file_size(info['size'])),
            parent=self,
        )

    def _verify_selected_file(self):
        path = self._selected_file_path()
        if path is not None:
            self._start_python_task(t("read_hash"), self._verify_image_worker, path)

    def _verify_image_worker(self, path):
        self.out_queue.put(("line", t("reading_hashes", path=path)))
        hashes = kitchen.verify_image(path)
        self.out_queue.put(("line", t("hash_done")))
        for name, value in hashes.items():
            self.out_queue.put(("line", f"{name}: {value}\n"))

    def _compress_selected_file(self):
        path = self._selected_file_path()
        if path is None:
            return
        dialog = tk.Toplevel(self)
        dialog.title(t("compress_title"))
        dialog.configure(bg=C_BG)
        dialog.transient(self)
        dialog.grab_set()
        tk.Label(
            dialog, text=t("compress_sub"),
            font=self.f_sec, fg=C_TEXT, bg=C_BG,
        ).pack(anchor="w", padx=14, pady=(14, 8))

        action = tk.StringVar(value="gzip")
        ttk.Combobox(
            dialog, textvariable=action,
            values=("gzip", "gunzip", "lz4", "unlz4"),
            state="readonly", width=18,
        ).pack(anchor="w", padx=14)
        output_path = tk.StringVar()
        output_row = tk.Frame(dialog, bg=C_BG)
        output_row.pack(fill="x", padx=14, pady=10)
        output_entry = tk.Entry(
            output_row, textvariable=output_path, bg=C_CARD, fg=C_TEXT,
            insertbackground=C_TEXT, relief="flat", font=self.f_sub,
        )
        output_entry.pack(side="left", fill="x", expand=True, ipady=5)

        def choose_output():
            operation = action.get()
            suffix = {"gzip": ".gz", "gunzip": "", "lz4": ".lz4", "unlz4": ""}[operation]
            default_name = path.name + suffix if suffix else path.stem
            destination = filedialog.asksaveasfilename(
                parent=dialog, title=t("output_file"),
                initialfile=default_name,
            )
            if destination:
                output_path.set(destination)

        tk.Button(
            output_row, text=t("browse"), command=choose_output,
            bg=C_CARD, fg=C_TEXT, relief="flat", font=self.f_btn, padx=10,
        ).pack(side="left", padx=(8, 0))

        def start():
            destination = output_path.get().strip()
            if not destination:
                messagebox.showerror(t("output_file"), t("choose_output"), parent=dialog)
                return
            dialog.destroy()
            self._start_python_task(
                f"{action.get()} image",
                self._compress_image_worker,
                path,
                destination,
                action.get(),
            )

        buttons = tk.Frame(dialog, bg=C_BG)
        buttons.pack(fill="x", padx=14, pady=(0, 14))
        tk.Button(
            buttons, text=t("run_action"), command=start, bg=C_ACCENT, fg=C_TEXT,
            relief="flat", font=self.f_btn, padx=14, pady=7,
        ).pack(side="right")
        tk.Button(
            buttons, text=t("cancel"), command=dialog.destroy, bg=C_CARD,
            fg=C_TEXT, relief="flat", font=self.f_btn, padx=14, pady=7,
        ).pack(side="right", padx=(0, 8))
        dialog.wait_visibility()
        dialog.focus_set()

    def _compress_image_worker(self, source, destination, action):
        result = kitchen.compress_image(source, destination, action)
        self.out_queue.put(("line", t("created", path=result)))
        self.out_queue.put(
            ("line", t("output_size", size=self._format_file_size(result.stat().st_size)))
        )

    def _build_fs_page(self):
        project = read_project()
        project_dir = os.path.join(PROJECTS_DIR, project) if project != "None" else ""

        self._page_heading(self.content, t("build_title"), t("build_sub"))

        status = filesystems.tools_status()
        tools_card = tk.Frame(self.content, bg=C_CARD, padx=16, pady=12)
        tools_card.pack(fill="x", padx=10, pady=(0, 12))
        tk.Label(tools_card, text=t("build_tools"), font=self.f_sec,
                 fg=C_SUBTEXT, bg=C_CARD).pack(anchor="w", pady=(0, 8))
        for filesystem in filesystems.FILESYSTEMS:
            row = tk.Frame(tools_card, bg=C_CARD)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=filesystem.upper(), font=self.f_mono,
                     fg=C_ACCENT, bg=C_CARD, width=8, anchor="w").pack(side="left")
            parts = []
            for tool, path in status[filesystem].items():
                parts.append(f"{tool} {'✓' if path else '✗'}")
            tk.Label(row, text="   ".join(parts), font=self.f_mono,
                     fg=C_OK if all(status[filesystem].values()) else C_ERR,
                     bg=C_CARD, anchor="w").pack(side="left")

        form = tk.Frame(self.content, bg=C_CARD, padx=16, pady=14)
        form.pack(fill="x", padx=10, pady=(0, 12))
        form.grid_columnconfigure(1, weight=1)

        partition_var = tk.StringVar(value=filesystems.PARTITIONS[0])
        filesystem_var = tk.StringVar(value="erofs")
        compression_var = tk.StringVar(value="lz4hc")
        level_var = tk.StringVar(value="9")

        def default_source(partition):
            if not project_dir:
                return ""
            for area in ("Build", "Input"):
                candidate = os.path.join(project_dir, area, partition)
                if os.path.isdir(candidate):
                    return candidate
            return os.path.join(project_dir, "Build", partition)

        def default_output(partition):
            if not project_dir:
                return ""
            return os.path.join(project_dir, "Output", f"{partition}.img")

        source_var = tk.StringVar(value=default_source(partition_var.get()))
        output_var = tk.StringVar(value=default_output(partition_var.get()))
        size_var = tk.StringVar(value="")

        def add_label(row, text):
            tk.Label(form, text=text, font=self.f_sub, fg=C_TEXT, bg=C_CARD).grid(
                row=row, column=0, sticky="w", pady=6, padx=(0, 12)
            )

        add_label(0, t("build_partition"))
        partition_box = ttk.Combobox(
            form, textvariable=partition_var, values=filesystems.PARTITIONS,
            state="readonly", width=16,
        )
        partition_box.grid(row=0, column=1, sticky="w", pady=6)

        add_label(1, t("build_filesystem"))
        filesystem_box = ttk.Combobox(
            form, textvariable=filesystem_var, values=filesystems.FILESYSTEMS,
            state="readonly", width=16,
        )
        filesystem_box.grid(row=1, column=1, sticky="w", pady=6)

        add_label(2, t("build_source"))
        source_row = tk.Frame(form, bg=C_CARD)
        source_row.grid(row=2, column=1, sticky="ew", pady=6)
        source_entry = tk.Entry(
            source_row, textvariable=source_var, bg=C_HOVER, fg=C_TEXT,
            insertbackground=C_TEXT, relief="flat", font=self.f_sub,
        )
        source_entry.pack(side="left", fill="x", expand=True, ipady=5)

        def browse_source():
            chosen = filedialog.askdirectory(
                parent=self, title=t("build_browse_source"),
                initialdir=source_var.get() or project_dir or os.path.expanduser("~"),
            )
            if chosen:
                source_var.set(chosen)

        tk.Button(
            source_row, text=t("build_browse_source"), command=browse_source,
            bg=C_CARD, fg=C_TEXT, activebackground=C_ACCENT, relief="flat",
            font=self.f_btn, padx=9, pady=4, cursor="hand2",
        ).pack(side="left", padx=(8, 0))

        add_label(3, t("build_output"))
        output_row = tk.Frame(form, bg=C_CARD)
        output_row.grid(row=3, column=1, sticky="ew", pady=6)
        output_entry = tk.Entry(
            output_row, textvariable=output_var, bg=C_HOVER, fg=C_TEXT,
            insertbackground=C_TEXT, relief="flat", font=self.f_sub,
        )
        output_entry.pack(side="left", fill="x", expand=True, ipady=5)

        def browse_output():
            chosen = filedialog.asksaveasfilename(
                parent=self, title=t("build_browse_output"),
                initialdir=os.path.dirname(output_var.get()) or project_dir or os.path.expanduser("~"),
                initialfile=os.path.basename(output_var.get()) or f"{partition_var.get()}.img",
                defaultextension=".img",
                filetypes=(("Android image", "*.img"), ("All files", "*")),
            )
            if chosen:
                output_var.set(chosen)

        tk.Button(
            output_row, text=t("build_browse_output"), command=browse_output,
            bg=C_CARD, fg=C_TEXT, activebackground=C_ACCENT, relief="flat",
            font=self.f_btn, padx=9, pady=4, cursor="hand2",
        ).pack(side="left", padx=(8, 0))

        add_label(4, t("build_size"))
        size_row = tk.Frame(form, bg=C_CARD)
        size_row.grid(row=4, column=1, sticky="w", pady=6)
        tk.Entry(
            size_row, textvariable=size_var, width=8, bg=C_HOVER, fg=C_TEXT,
            insertbackground=C_TEXT, relief="flat", font=self.f_sub,
        ).pack(side="left", ipady=5)
        tk.Label(
            size_row, text=f"  {t('build_auto')} · {t('build_size_hint')}",
            font=self.f_sub, fg=C_SUBTEXT, bg=C_CARD,
        ).pack(side="left")

        add_label(5, t("build_compression"))
        compression_row = tk.Frame(form, bg=C_CARD)
        compression_row.grid(row=5, column=1, sticky="w", pady=6)
        compression_box = ttk.Combobox(
            compression_row, textvariable=compression_var,
            values=filesystems.COMPRESSIONS, state="readonly", width=12,
        )
        compression_box.pack(side="left")
        tk.Label(
            compression_row, text=t("build_level"), font=self.f_sub,
            fg=C_SUBTEXT, bg=C_CARD,
        ).pack(side="left", padx=(12, 6))
        level_spin = tk.Spinbox(
            compression_row, textvariable=level_var, from_=0, to=12, width=5,
            bg=C_HOVER, fg=C_TEXT, insertbackground=C_TEXT, relief="flat",
        )
        level_spin.pack(side="left")

        status_lbl = tk.Label(
            form, text="", font=self.f_sub, fg=C_SUBTEXT, bg=C_CARD,
            wraplength=620, justify="left",
        )
        status_lbl.grid(row=6, column=0, columnspan=2, sticky="w", pady=(10, 4))

        def update_state(*_event):
            filesystem = filesystem_var.get()
            missing = filesystems.missing_tools(filesystem) if filesystem in filesystems.FILESYSTEMS else []
            erofs = filesystem == "erofs"
            compression_box.configure(state="readonly" if erofs else "disabled")
            level_spin.configure(state="normal" if erofs else "disabled")
            if missing:
                status_lbl.configure(
                    text=t("build_tools_missing", fs=filesystem, tools=", ".join(missing)),
                    fg=C_ERR,
                )
            elif project == "None":
                status_lbl.configure(text=t("build_no_project"), fg=C_WARN)
            else:
                status_lbl.configure(text=t("build_partition_hint"), fg=C_SUBTEXT)

        def sync_paths(*_event):
            partition = partition_var.get()
            source_var.set(default_source(partition))
            output_var.set(default_output(partition))
            update_state()

        filesystem_box.bind("<<ComboboxSelected>>", update_state)
        partition_box.bind("<<ComboboxSelected>>", sync_paths)
        update_state()

        actions = tk.Frame(form, bg=C_CARD)
        actions.grid(row=7, column=0, columnspan=2, sticky="w", pady=(8, 0))

        def start_build():
            if not self._require_idle():
                return
            partition = partition_var.get()
            filesystem = filesystem_var.get()
            source = source_var.get().strip()
            output = output_var.get().strip()
            if project == "None":
                messagebox.showwarning(t("build_title"), t("build_no_project"), parent=self)
                return
            if not source or not os.path.isdir(source):
                messagebox.showerror(t("build_title"), t("build_source_missing"), parent=self)
                return
            if not output:
                messagebox.showerror(t("build_title"), t("build_output_missing"), parent=self)
                return
            missing = filesystems.missing_tools(filesystem)
            if missing:
                messagebox.showerror(
                    t("build_title"),
                    t("build_tools_missing", fs=filesystem, tools=", ".join(missing)),
                    parent=self,
                )
                return
            size_text = size_var.get().strip()
            size_mb = None
            if size_text:
                try:
                    size_mb = int(size_text)
                except ValueError:
                    size_mb = -1
                if not 1 <= size_mb <= filesystems.MAX_SIZE_MB:
                    messagebox.showerror(t("build_title"), t("build_invalid_size"), parent=self)
                    return
            overwrite = False
            if os.path.exists(output):
                if not messagebox.askyesno(t("build_title"), t("build_overwrite"), parent=self):
                    return
                overwrite = True
            try:
                level = int(level_var.get())
            except ValueError:
                level = 9
            self._start_python_task(
                t("build_running", partition=partition, fs=filesystem),
                self._build_fs_worker,
                partition,
                filesystem,
                source,
                output,
                size_mb,
                compression_var.get(),
                level,
                overwrite,
                cancellable=True,
            )

        tk.Button(
            actions, text=t("build_run"), command=start_build, bg=C_ACCENT,
            fg=C_TEXT, activebackground=C_HOVER, relief="flat",
            font=self.f_btn, padx=14, pady=9, cursor="hand2",
        ).pack(side="left")
        tk.Label(
            form, text=t("build_note"), font=self.f_sub, fg=C_SUBTEXT,
            bg=C_CARD, wraplength=620, justify="left",
        ).grid(row=8, column=0, columnspan=2, sticky="w", pady=(14, 0))

    def _build_fs_worker(
        self, partition, filesystem, source, output, size_mb,
        compression, level, overwrite,
    ):
        result = filesystems.build_filesystem(
            partition,
            filesystem,
            source,
            output,
            size_mb=size_mb,
            compression=compression,
            level=level,
            overwrite=overwrite,
            on_line=lambda line: self.out_queue.put(("line", f"{line}\n")),
            on_process=lambda process: setattr(self, "current_proc", process),
        )
        self.out_queue.put(("line", t("build_done", path=result)))

    def _require_idle(self):
        if not self.operation_running:
            return True
        messagebox.showwarning(
            t("op_in_progress"),
            t("wait_op"),
            parent=self,
        )
        return False

    def _page_heading(self, parent, title, subtitle):
        header = tk.Frame(parent, bg=C_BG)
        header.pack(fill="x", padx=10, pady=(8, 14))
        tk.Label(header, text=title, font=self.f_title,
                 fg=C_TEXT, bg=C_BG).pack(anchor="w")
        tk.Label(header, text=subtitle, font=self.f_sub,
                 fg=C_SUBTEXT, bg=C_BG).pack(anchor="w", pady=(3, 0))

    def _make_metric(self, parent, label, value, color=C_TEXT):
        card = tk.Frame(parent, bg=C_CARD, padx=14, pady=12)
        tk.Label(card, text=label, font=self.f_sub,
                 fg=C_SUBTEXT, bg=C_CARD).pack(anchor="w")
        tk.Label(card, text=value, font=self.f_title,
                 fg=color, bg=C_CARD).pack(anchor="w", pady=(5, 0))
        return card

    def _build_workspace(self):
        self._page_heading(self.content, t("workspace_title"), t("workspace_sub"))

        projects = kitchen.project_names(PROJECTS_DIR)
        project = read_project()
        build_dir = os.path.join(ROOT, "Projects", project, "Build")
        build_files = len(os.listdir(build_dir)) if os.path.isdir(build_dir) else 0
        metrics = tk.Frame(self.content, bg=C_BG)
        metrics.pack(fill="x", padx=10, pady=(0, 12))
        values = [
            (t("projects"), str(len(projects)), C_TEXT),
            (t("build_files"), str(build_files), C_TEXT),
            (t("operations"), str(sum(len(actions) for _, _, actions in get_sections())), C_OK),
        ]
        for index, (label, value, color) in enumerate(values):
            self._make_metric(metrics, label, value, color).grid(
                row=0, column=index, sticky="nsew", padx=(0 if index == 0 else 8, 0)
            )
            metrics.grid_columnconfigure(index, weight=1, uniform="metrics")

        project_card = tk.Frame(self.content, bg=C_CARD, padx=16, pady=14)
        project_card.pack(fill="x", padx=10, pady=(0, 12))
        title_row = tk.Frame(project_card, bg=C_CARD)
        title_row.pack(fill="x")
        tk.Label(title_row, text=f"▰  {t('current_project')}", font=self.f_sec,
                 fg=C_TEXT, bg=C_CARD).pack(side="left")
        status_color = C_OK if project != "None" else C_WARN
        tk.Label(title_row, text=t("active") if project != "None" else t("not_selected"),
                 font=self.f_sub, fg=status_color, bg=C_CARD).pack(side="right")
        tk.Button(
            title_row, text=t("browse_files"),
            command=lambda: self._show_section("files"),
            bg=C_HOVER, fg=C_TEXT, activebackground=C_ACCENT,
            relief="flat", font=self.f_btn, padx=9, pady=5,
            cursor="hand2",
        ).pack(side="right", padx=(0, 12))
        tk.Label(project_card, text=project, font=self.f_title,
                 fg=C_TEXT, bg=C_CARD).pack(anchor="w", pady=(14, 4))
        project_path = os.path.join(ROOT, "Projects", project)
        folders = []
        if project != "None" and os.path.isdir(project_path):
            folders = [name for name in ("Input", "Build", "Output")
                       if os.path.isdir(os.path.join(project_path, name))]
        detail = "  ·  ".join(folders) if folders else t("select_or_create")
        tk.Label(project_card, text=detail, font=self.f_sub,
                 fg=C_SUBTEXT, bg=C_CARD).pack(anchor="w")

        self._page_heading(self.content, t("kitchen_actions"), t("choose_workflow"))
        actions_frame = tk.Frame(self.content, bg=C_BG)
        actions_frame.pack(fill="x", padx=10)
        shortcuts = [
            (t("project_management"), t("project_management_desc"), "project", C_ACCENT),
            (t("unpack_images"), t("unpack_images_desc"), "unpack", "#4c9bba"),
            (t("repack_package"), t("repack_package_desc"), "repack", C_WARN),
            (t("quick_build_title"), t("quick_build_desc"), "build", C_ACCENT2),
            (t("utilities"), t("utilities_desc"), "misc", "#9d83c7"),
        ]
        for index, (title, subtitle, section, color) in enumerate(shortcuts):
            card = tk.Frame(actions_frame, bg=C_CARD, padx=12, pady=10)
            row, column = divmod(index, 2)
            span = 2 if index == len(shortcuts) - 1 and len(shortcuts) % 2 else 1
            card.grid(row=row, column=column, columnspan=span, sticky="nsew",
                      padx=(0, 8 if column == 0 and span == 1 else 0), pady=4)
            tk.Label(card, text=title, font=self.f_sec,
                     fg=C_TEXT, bg=C_CARD).pack(anchor="w")
            tk.Label(card, text=subtitle, font=self.f_sub,
                     fg=C_SUBTEXT, bg=C_CARD).pack(anchor="w", pady=(3, 7))
            tk.Button(card, text=t("open"), command=lambda s=section: self._show_section(s),
                      bg=C_HOVER, fg=color, activebackground=color,
                      activeforeground=C_TEXT, relief="flat", font=self.f_btn,
                      padx=10, pady=5, cursor="hand2").pack(anchor="w")
            actions_frame.grid_columnconfigure(column, weight=1, uniform="actions")

    def _build_action_grid(self, parent, color, actions):
        grid = tk.Frame(parent, bg=C_BG)
        grid.pack(fill="both", expand=True, padx=10)
        for index, (label, script, need_proj) in enumerate(actions):
            row, column = divmod(index, 2)
            card = tk.Frame(grid, bg=C_CARD, padx=14, pady=12)
            card.grid(row=row, column=column, sticky="nsew",
                      padx=(0, 8 if column == 0 else 0), pady=5)
            tk.Frame(card, bg=color, height=3).pack(fill="x", pady=(0, 9))
            tk.Label(card, text=label, font=self.f_sec, fg=C_TEXT,
                     bg=C_CARD, anchor="w").pack(fill="x")
            description = t("requires_project") if need_proj else t("project_mgmt")
            tk.Label(card, text=description, font=self.f_sub, fg=C_SUBTEXT,
                     bg=C_CARD, anchor="w").pack(fill="x", pady=(3, 9))
            tk.Button(
                card, text=t("run"), command=lambda s=script, needs=need_proj, name=label:
                self.run_script(s, needs, name),
                bg=C_HOVER, fg=C_TEXT, activebackground=color,
                activeforeground="#ffffff", relief="flat", font=self.f_btn,
                padx=11, pady=6, cursor="hand2",
            ).pack(anchor="w")
            grid.grid_columnconfigure(column, weight=1, uniform="operation")
            grid.grid_rowconfigure(row, weight=1)

    def _refresh_inspector(self):
        for child in self.inspector.winfo_children():
            child.destroy()
        self._inspector_heading(t("inspector_project"))
        project = read_project()
        project_card = tk.Frame(self.inspector, bg=C_CARD, padx=14, pady=14)
        project_card.pack(fill="x", pady=(0, 12))
        tk.Label(project_card, text=t("current_project").upper(), font=self.f_sub,
                 fg=C_SUBTEXT, bg=C_CARD).pack(anchor="w")
        tk.Label(project_card, text=project, font=self.f_sec,
                 fg=C_OK if project != "None" else C_WARN,
                 bg=C_CARD, wraplength=220, justify="left").pack(anchor="w", pady=(8, 12))
        tk.Button(project_card, text=t("refresh_project"), command=self.refresh_project,
                  bg=C_HOVER, fg=C_TEXT, activebackground=C_ACCENT,
                  relief="flat", font=self.f_btn, padx=9, pady=7,
                  cursor="hand2").pack(fill="x")

        self._inspector_heading(t("inspector_quick"))
        for label, callback, color in (
            (t("new_project_btn"), self._create_project_dialog, C_ACCENT),
            (t("select_project_btn"), self._select_project_dialog, "#4c9bba"),
            (t("browse_project_files"), lambda: self._show_section("files"), "#9d83c7"),
        ):
            tk.Button(
                self.inspector, text=f"▰  {label}",
                command=callback,
                bg=C_CARD, fg=C_TEXT, activebackground=color,
                activeforeground=C_TEXT, relief="flat", font=self.f_btn,
                anchor="w", padx=12, pady=11, cursor="hand2",
            ).pack(fill="x", pady=3)
        self._inspector_heading(t("inspector_workspace"))
        tk.Label(self.inspector, text=t("stored_in"),
                 font=self.f_sub, fg=C_SUBTEXT, bg=C_BG,
                 justify="left").pack(anchor="w", pady=(0, 8))

    def _inspector_heading(self, title):
        row = tk.Frame(self.inspector, bg=C_BG)
        row.pack(fill="x", pady=(8, 8))
        tk.Label(row, text=title, font=self.f_sec,
                 fg=C_TEXT, bg=C_BG).pack(side="left")
        tk.Label(row, text="⌄", font=self.f_sec,
                 fg=C_SUBTEXT, bg=C_BG).pack(side="right")

    def _build_console(self):
        bottom = tk.Frame(self.main_column, bg=_PALETTE["console"])
        bottom.pack(fill="x", side="bottom", pady=(8, 0))

        bar = tk.Frame(bottom, bg=_PALETTE["console"])
        bar.pack(fill="x", padx=10)
        tk.Label(bar, text=t("output"), font=self.f_sec, fg=C_TEXT,
                 bg=_PALETTE["console"], pady=8).pack(side="left")
        self.output_count_lbl = tk.Label(bar, text=f"0 {t('entries')}", font=self.f_sub,
                                         fg=C_SUBTEXT, bg=_PALETTE["console"])
        self.output_count_lbl.pack(side="left", padx=(8, 0))
        self.stop_btn = tk.Button(bar, text=t("stop"), command=self.stop_process,
                                  bg=C_ERR, fg=_PALETTE["stop_fg"], relief="flat",
                                  font=self.f_btn, padx=10, state="disabled",
                                  cursor="hand2")
        self.stop_btn.pack(side="right", padx=8, pady=4)
        tk.Button(bar, text=t("clear"), command=self.clear_console,
                  bg=C_HOVER, fg=C_TEXT, relief="flat",
                  font=self.f_btn, padx=10, cursor="hand2").pack(side="right", pady=4)
        tk.Button(bar, text=t("copy"), command=self.copy_console,
                  bg=C_HOVER, fg=C_TEXT, relief="flat",
                  font=self.f_btn, padx=10, cursor="hand2").pack(side="right", padx=(0, 6), pady=4)

        output = tk.Frame(bottom, bg=_PALETTE["console"])
        output.pack(fill="both", expand=True, padx=8)
        self.console = tk.Text(
            output, height=8, bg=_PALETTE["console_text"],
            fg=_PALETTE["console_fg"], insertbackground=C_TEXT,
            relief="flat", font=self.f_mono, wrap="word", state="disabled",
        )
        self.console.pack(side="left", fill="both", expand=True)
        sb = tk.Scrollbar(output, command=self.console.yview)
        self.console.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.console.tag_config("ok", foreground=C_OK)
        self.console.tag_config("err", foreground=C_ERR)
        info_color = "#2879a5" if config.get("theme") == "light" else "#7dd3fc"
        self.console.tag_config("info", foreground=info_color)
        self.console.tag_config("cmd", foreground=C_WARN)

        inp = tk.Frame(bottom, bg=_PALETTE["console_text"])
        inp.pack(fill="x")
        tk.Label(inp, text=">", fg=C_WARN, bg=_PALETTE["console_text"],
                 font=self.f_mono).pack(side="left", padx=(6, 2))
        self.entry = tk.Entry(
            inp, bg=_PALETTE["console_text"], fg=C_TEXT, relief="flat",
            insertbackground=C_TEXT, font=self.f_mono,
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(2, 6), ipady=4)
        self.entry.bind("<Return>", self.send_input)
        self.entry.bind("<KeyRelease>", self._maybe_echo)
        self._last_entry_len = 0

    # ------------------------- logica -------------------------
    def refresh_project(self):
        p = read_project()
        self.proj_lbl.configure(text=f"▰  {p}",
                                fg=C_OK if p != "None" else C_WARN)
        if hasattr(self, "inspector"):
            self._show_section(self.active_section)
        self.write(t("project_refreshed", name=p), "info")

    def clear_console(self):
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")
        self.output_count = 0
        self.output_count_lbl.configure(text=f"0 {t('entries')}")

    def copy_console(self):
        text = self.console.get("1.0", "end-1c")
        self.clipboard_clear()
        self.clipboard_append(text)

    def write(self, text, tag=None):
        self.console.configure(state="normal")
        self.console.insert("end", text, tag or ())
        self.console.see("end")
        self.console.configure(state="disabled")
        self.output_count += text.count("\n") or 1
        self.output_count_lbl.configure(text=f"{self.output_count} {t('entries')}")

    def run_script(self, script, need_proj, label):
        if self.operation_running:
            self.write(t("task_running"), "err")
            return
        if IS_WINDOWS:
            messagebox.showinfo(
                t("linux_only_title"), t("linux_only_message"), parent=self
            )
            return
        if script == "new_project.sh":
            self._create_project_dialog()
            return
        if script == "select_project.sh":
            self._select_project_dialog()
            return
        if script == "cleanup.sh":
            self._show_section("project")
            return
        if script == "unpack_super.sh":
            self._unpack_super_dialog()
            return
        if need_proj and read_project() == "None":
            self.write(t("no_project_selected"), "err")
            return
        path = os.path.join(ROOT, "scripts", script)
        if not os.path.exists(path):
            self.write(t("script_not_found", path=path), "err")
            return
        self.write(f"\n===== {label} ($ bash scripts/{script}) =====\n", "cmd")
        self.operation_running = True
        self.stop_btn.configure(state="normal")
        t = threading.Thread(target=self._worker, args=(path,), daemon=True)
        t.start()

    def _unpack_super_dialog(self):
        if IS_WINDOWS:
            messagebox.showinfo(
                t("linux_only_title"), t("linux_only_message"), parent=self
            )
            return
        project = read_project()
        if project == "None":
            messagebox.showerror(t("unpack_super_title"), t("select_project_first_unpack"), parent=self)
            return
        source = filedialog.askopenfilename(
            parent=self,
            title=t("select_super"),
            filetypes=(("Android images", "*.img *.bin"), ("All files", "*")),
        )
        if not source:
            return
        self._start_python_task(
            t("unpack_super_title"),
            self._unpack_super_worker,
            source,
            os.path.join(PROJECTS_DIR, project),
            cancellable=True,
        )

    def _start_python_task(self, label, worker, *args, cancellable=False):
        if self.operation_running:
            self.write(t("task_running"), "err")
            return
        self.operation_running = True
        self.stop_btn.configure(state="normal" if cancellable else "disabled")
        self.write(f"\n===== {label} (Python) =====\n", "cmd")
        threading.Thread(
            target=self._python_task_worker, args=(worker, args), daemon=True
        ).start()

    def _python_task_worker(self, worker, args):
        try:
            worker(*args)
            self.out_queue.put(("rc", "0"))
        except Exception as exc:
            self.out_queue.put(("line", f"[erro] {exc}\n"))
            self.out_queue.put(("rc", "1"))
        finally:
            self.out_queue.put(("done", ""))

    def _unpack_super_worker(self, source, project_dir):
        output_files = kitchen.unpack_super_image(
            source,
            project_dir,
            os.path.join(ROOT, "tools", "super_to_raw", "lpunpack"),
            on_line=lambda line: self.out_queue.put(("line", f"{line}\n")),
            on_process=lambda process: setattr(self, "current_proc", process),
        )
        for path in output_files:
            self.out_queue.put(("line", f"[output] {path}\n"))

    def _worker(self, path):
        env = dict(os.environ)
        env["TERM"] = "dumb"          # evita codigos ANSI de terminal completo
        env["COLUMNS"] = "90"         # prompts/read do bash usam este valor
        try:
            proc = subprocess.Popen(
                ["bash", "-T", path], cwd=DATA_ROOT, env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                bufsize=1, universal_newlines=True)
        except FileNotFoundError:
            self.out_queue.put(("line", t("script_not_found", path="bash") + "\n"))
            self.out_queue.put(("done", ""))
            return
        self.current_proc = proc
        try:
            for line in proc.stdout:
                self.out_queue.put(("line", line))
        except Exception:
            pass
        proc.wait()
        self.out_queue.put(("rc", str(proc.returncode)))
        self.out_queue.put(("done", ""))

    def send_input(self, _event=None):
        """Envia a linha digitada para o stdin do script em execucao."""
        text = self.entry.get()
        self.entry.delete(0, "end")
        self._last_entry_len = 0
        if self.current_proc is None or self.current_proc.poll() is not None:
            self.write(t("no_task_input"), "info")
            return
        try:
            self.current_proc.stdin.write(text + "\n")
            self.current_proc.stdin.flush()
            self.write(f"> {text}\n", "info")
        except Exception as e:
            self.write(t("input_failed", err=e), "err")

    def _maybe_echo(self, event):
        # Enter no Entry ja tratado acima; impede newline duplicado
        if event.keysym == "Return":
            return

    def _poll_input(self):
        self.after(200, self._poll_input)

    def _poll_queue(self):
        try:
            while True:
                kind, data = self.out_queue.get_nowait()
                if kind == "line":
                    self.write(data)
                elif kind == "rc":
                    ok = data == "0"
                    self.write(t("finished_code", code=data),
                               "ok" if ok else "err")
                elif kind == "done":
                    self.current_proc = None
                    self.operation_running = False
                    self.stop_btn.configure(state="disabled")
                    self.refresh_project()
        except queue.Empty:
            pass
        self.after(80, self._poll_queue)

    def stop_process(self):
        if self.current_proc is not None:
            try:
                self.current_proc.terminate()
                self.write(t("stopped_by_user"), "info")
            except OSError as exc:
                self.write(t("could_not_stop", err=exc), "err")


def main():
    if not os.path.exists(LOGO) and not getattr(sys, "frozen", False):
        # tenta gerar o logo automaticamente se PIL estiver disponivel
        gen = os.path.join(ROOT, "scripts", "make_logo.py")
        if os.path.exists(gen):
            try:
                import PIL  # noqa
                subprocess.run([sys.executable, gen], check=False)
            except ImportError:
                pass
    app = LunarGUI()
    app.mainloop()


if __name__ == "__main__":
    main()
