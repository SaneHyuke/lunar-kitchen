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
from config import config
import theme as theme_manager

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, "tools", "assets")
LOGO = os.path.join(ASSETS, "lunar_logo.png")
PROJECT_FILE = os.path.join(ROOT, "tools", "project")
PROJECTS_DIR = os.path.join(ROOT, "Projects")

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

SECTIONS = [
    ("PROJETO", "#7c6cf0", [
        ("New Project",        "new_project.sh",      False),
        ("Select Project",     "select_project.sh",   False),
        ("Delete Projects",    "cleanup.sh",          True),
    ]),
    ("DESPACOTAR (UNPACK)", "#38bdf8", [
        ("Unpack super.img",   "unpack_super.sh",     True),
        ("Unpack AOSP ROM",    "unpack_AOSP_ROM.sh",  True),
        ("Unpack prism.img",   "unpack_prism.sh",     True),
        ("Unpack optics.img",  "unpack_optics.sh",    True),
        ("Unpack boot.img",    "unpack_boot.sh",      True),
        ("Unpack vendor.img",  "unpack_vendor.sh",    True),
    ]),
    ("REPACOTAR (REPACK)", "#fbbf24", [
        ("Repack super.img",   "repack_super.sh",     True),
        ("Repack AOSP ROM",    "repack_AOSP_ROM.sh",  True),
        ("Repack boot.img",    "repack_boot.sh",      True),
        ("Package ROM",        "package_rom.sh",      True),
    ]),
    ("MISC", "#f472b6", [
        ("Mount partitions",   "mount.sh",            True),
        ("Un-Mount partitions","unmount.sh",          True),
        ("Resize partitions",  "resize_partition.sh", True),
        ("Disable vbmeta",     "disable_vbmeta.sh",   True),
        ("Debloater Tool",     "debloat_tool.sh",     True),
    ]),
]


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
        self.title("Lunar Kitchen")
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
        if hasattr(self, "theme_btn"):
            label = "☀ Light theme" if config.get("theme") == "dark" else "☾ Dark theme"
            self.theme_btn.configure(text=label)

    def _toggle_theme(self):
        try:
            theme_manager.toggle_theme()
        except OSError as exc:
            messagebox.showerror("Theme", str(exc), parent=self)
            return
        self._apply_theme()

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
        dialog = tk.Toplevel(self)
        dialog.title("Settings")
        dialog.configure(bg=C_BG)
        dialog.transient(self)
        dialog.grab_set()
        tk.Label(
            dialog, text="User settings", font=self.f_sec, fg=C_TEXT, bg=C_BG,
        ).pack(anchor="w", padx=16, pady=(16, 10))
        form = tk.Frame(dialog, bg=C_BG)
        form.pack(fill="x", padx=16)

        theme_var = tk.StringVar(value=config.get("theme"))
        cache_var = tk.BooleanVar(value=config.get("cache_enabled"))
        ttl_var = tk.StringVar(value=str(config.get("cache_ttl_hours")))
        tk.Label(form, text="Theme", fg=C_TEXT, bg=C_BG, font=self.f_sub).grid(
            row=0, column=0, sticky="w", pady=6,
        )
        ttk.Combobox(
            form, textvariable=theme_var, values=("dark", "light"),
            state="readonly", width=18,
        ).grid(row=0, column=1, sticky="e", pady=6)
        tk.Checkbutton(
            form, text="Enable image analysis cache", variable=cache_var,
            bg=C_BG, fg=C_TEXT, activebackground=C_BG, activeforeground=C_TEXT,
            selectcolor=C_CARD, font=self.f_sub,
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=6)
        tk.Label(
            form, text="Cache retention (hours)", fg=C_TEXT, bg=C_BG, font=self.f_sub,
        ).grid(row=2, column=0, sticky="w", pady=6)
        tk.Spinbox(
            form, textvariable=ttl_var, from_=1, to=720, width=8,
            bg=C_CARD, fg=C_TEXT, insertbackground=C_TEXT, relief="flat",
        ).grid(row=2, column=1, sticky="e", pady=6)
        form.grid_columnconfigure(0, weight=1)

        def clear_cache():
            try:
                kitchen.analysis_cache.clear()
            except OSError as exc:
                messagebox.showerror("Cache", str(exc), parent=dialog)
                return
            self.write("[cache] Image analysis cache cleared.\n", "info")

        buttons = tk.Frame(dialog, bg=C_BG)
        buttons.pack(fill="x", padx=16, pady=16)
        tk.Button(
            buttons, text="Clear cache", command=clear_cache, bg=C_CARD,
            fg=C_TEXT, relief="flat", font=self.f_btn, padx=10, pady=7,
        ).pack(side="left")

        def save():
            try:
                ttl = int(ttl_var.get())
                config.update({
                    "theme": theme_var.get(),
                    "cache_enabled": cache_var.get(),
                    "cache_ttl_hours": ttl,
                })
            except (TypeError, ValueError, OSError) as exc:
                messagebox.showerror("Settings", str(exc), parent=dialog)
                return
            self._apply_theme()
            dialog.destroy()
            self.write("[settings] Preferences saved.\n", "ok")

        tk.Button(
            buttons, text="Save", command=save, bg=C_ACCENT, fg=C_TEXT,
            relief="flat", font=self.f_btn, padx=14, pady=7,
        ).pack(side="right")
        tk.Button(
            buttons, text="Cancel", command=dialog.destroy, bg=C_CARD,
            fg=C_TEXT, relief="flat", font=self.f_btn, padx=14, pady=7,
        ).pack(side="right", padx=(0, 8))
        dialog.wait_visibility()
        dialog.focus_set()

    def _build_header(self):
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
        tk.Label(identity, text="LUNAR KITCHEN", font=self.f_title,
                 fg=C_TEXT, bg=C_PANEL).pack(side="left", padx=(10, 0))

        tk.Label(head, text="Android ROM Kitchen", font=self.f_sub,
                 fg=C_SUBTEXT, bg=C_PANEL).pack(side="left", padx=24)
        right = tk.Frame(head, bg=C_PANEL)
        right.pack(side="right", padx=16)
        self.settings_btn = tk.Button(
            right, text="⚙ Settings", command=self._open_settings,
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

        nav_items = [
            ("⌂", "workspace", "Workspace"),
            ("▰", "project", "Projects"),
            ("▤", "files", "Files"),
            ("▱", "unpack", "Unpack"),
            ("◆", "repack", "Repack"),
            ("▦", "misc", "Tools"),
        ]
        for icon, key, label in nav_items:
            button = tk.Button(
                self.sidebar, text=f"{icon}\n{label}", command=lambda k=key: self._show_section(k),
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
        for key in ("workspace", "project", "files", "unpack", "repack", "misc"):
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
            self._page_heading(self.content, "Projects", "Create, select, or clean up kitchen projects.")
            self._build_project_manager()
        elif section == "files":
            self._page_heading(self.content, "Project files", "Browse and import files into Input, Build, or Output.")
            self._build_file_browser()
        else:
            titles = {
                "unpack": ("Unpack", "Extract Android images and ROM packages."),
                "repack": ("Repack", "Rebuild images and package your ROM."),
                "misc": ("Tools", "Utilities for mounted and extracted partitions."),
            }
            title, subtitle = titles[section]
            self._page_heading(self.content, title, subtitle)
            section_data = next(
                (item for item in SECTIONS if
                 ("unpack" if item[0].startswith("DESPACOTAR") else
                  "repack" if item[0].startswith("REPACOTAR") else "misc") == section),
                None,
            )
            if section_data:
                self._build_action_grid(self.content, section_data[1], section_data[2])
        self._refresh_inspector()

    def _build_project_manager(self):
        controls = tk.Frame(self.content, bg=C_BG)
        controls.pack(fill="x", padx=10, pady=(0, 10))
        primary = tk.Frame(controls, bg=C_BG)
        primary.pack(fill="x")
        for label, callback, color in (
            ("＋  New project", self._create_project_dialog, C_ACCENT),
            ("✓  Select project", self._select_project_from_tree, "#4c9bba"),
            ("−  Delete project", self._delete_project_from_tree, C_ERR),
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
            ("★  Favorite", self._toggle_project_favorite),
            ("✎  Notes", self._edit_project_notes),
            ("Export project", self._export_project_dialog),
            ("Import project", self._import_project_dialog),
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
        self.project_tree.heading("#0", text="PROJECT")
        self.project_tree.heading("selected", text="STATUS")
        self.project_tree.heading("favorite", text="FAVORITE")
        self.project_tree.heading("recent", text="RECENT")
        self.project_tree.heading("folders", text="WORKSPACE FOLDERS")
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
                    "✓  Current" if name == selected else "",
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
        name = simpledialog.askstring("New project", "Project name:", parent=self)
        if name is None:
            return
        name = name.strip()
        try:
            kitchen.create_project(PROJECTS_DIR, name)
            kitchen.select_project(PROJECTS_DIR, PROJECT_FILE, name)
            self._record_recent_project(name)
        except (ValueError, FileExistsError, OSError) as exc:
            messagebox.showerror("Could not create project", str(exc), parent=self)
            return
        self.write(f"[project] Created and selected {name}\n", "ok")
        self.refresh_project()

    def _select_project_from_tree(self):
        if not self._require_idle():
            return
        name = self._selected_project_row()
        if name is None:
            messagebox.showinfo("Select project", "Choose a project from the list first.", parent=self)
            return
        try:
            kitchen.select_project(PROJECTS_DIR, PROJECT_FILE, name)
            self._record_recent_project(name)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Could not select project", str(exc), parent=self)
            return
        self.write(f"[project] Selected {name}\n", "ok")
        self.refresh_project()

    def _select_project_dialog(self):
        if not self._require_idle():
            return
        names = kitchen.project_names(PROJECTS_DIR)
        if not names:
            messagebox.showinfo("Select project", "Create a project first.", parent=self)
            return
        dialog = tk.Toplevel(self)
        dialog.title("Select project")
        dialog.configure(bg=C_BG)
        dialog.transient(self)
        dialog.grab_set()
        tk.Label(dialog, text="Choose a project", font=self.f_sec,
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
                messagebox.showerror("Could not select project", str(exc), parent=dialog)
                return
            dialog.destroy()
            self.write(f"[project] Selected {name}\n", "ok")
            self.refresh_project()

        buttons = tk.Frame(dialog, bg=C_BG)
        buttons.pack(fill="x", padx=14, pady=14)
        tk.Button(buttons, text="Select", command=choose, bg=C_ACCENT,
                  fg=C_TEXT, relief="flat", font=self.f_btn, padx=14, pady=7,
                  cursor="hand2").pack(side="right")
        tk.Button(buttons, text="Cancel", command=dialog.destroy, bg=C_CARD,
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
            messagebox.showinfo("Delete project", "Choose a project from the list first.", parent=self)
            return
        if not messagebox.askyesno(
            "Delete project",
            f"Delete '{name}' and all of its files? This cannot be undone.",
            parent=self,
        ):
            return
        try:
            kitchen.delete_project(PROJECTS_DIR, PROJECT_FILE, name)
        except (ValueError, FileNotFoundError, OSError) as exc:
            messagebox.showerror("Could not delete project", str(exc), parent=self)
            return
        try:
            self._remove_project_metadata(name)
        except OSError as exc:
            messagebox.showerror("Project preferences", str(exc), parent=self)
        self.write(f"[project] Deleted {name}\n", "info")
        self.refresh_project()

    def _record_recent_project(self, name):
        recent = [item for item in config.get("recent_projects") if item != name]
        try:
            config.set("recent_projects", [name, *recent[:9]])
        except OSError as exc:
            messagebox.showerror("Recent projects", str(exc), parent=self)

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
            messagebox.showinfo("Favorite project", "Choose a project from the list first.", parent=self)
            return
        favorites = set(config.get("favorite_projects"))
        if name in favorites:
            favorites.remove(name)
            label = "removed from favorites"
        else:
            favorites.add(name)
            label = "added to favorites"
        try:
            config.set("favorite_projects", sorted(favorites))
        except OSError as exc:
            messagebox.showerror("Favorite project", str(exc), parent=self)
            return
        self.write(f"[project] {name} {label}.\n", "info")
        self._populate_project_tree()

    def _edit_project_notes(self):
        name = self._selected_project_row()
        if name is None:
            messagebox.showinfo("Project notes", "Choose a project from the list first.", parent=self)
            return
        dialog = tk.Toplevel(self)
        dialog.title(f"Notes — {name}")
        dialog.configure(bg=C_BG)
        dialog.transient(self)
        dialog.grab_set()
        tk.Label(
            dialog, text=f"Notes for {name}", font=self.f_sec, fg=C_TEXT, bg=C_BG,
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
                messagebox.showerror("Project notes", str(exc), parent=dialog)
                return
            dialog.destroy()
            self.write(f"[project] Notes saved for {name}.\n", "ok")

        buttons = tk.Frame(dialog, bg=C_BG)
        buttons.pack(fill="x", padx=14, pady=14)
        tk.Button(
            buttons, text="Save", command=save_notes, bg=C_ACCENT,
            fg=C_TEXT, relief="flat", font=self.f_btn, padx=14, pady=7,
        ).pack(side="right")
        tk.Button(
            buttons, text="Cancel", command=dialog.destroy, bg=C_CARD,
            fg=C_TEXT, relief="flat", font=self.f_btn, padx=14, pady=7,
        ).pack(side="right", padx=(0, 8))
        dialog.wait_visibility()
        dialog.focus_set()

    def _export_project_dialog(self):
        if not self._require_idle():
            return
        name = self._selected_project_row()
        if name is None:
            messagebox.showinfo("Export project", "Choose a project from the list first.", parent=self)
            return
        destination = filedialog.asksaveasfilename(
            parent=self, title="Export project",
            initialfile=f"{name}.zip", defaultextension=".zip",
            filetypes=(("ZIP archive", "*.zip"),),
        )
        if destination:
            self._start_python_task(
                f"Export project {name}", self._export_project_worker, name, destination
            )

    def _export_project_worker(self, name, destination):
        archive = kitchen.export_project(PROJECTS_DIR, name, destination)
        self.out_queue.put(("line", f"Exported project to {archive}\n"))

    def _import_project_dialog(self):
        if not self._require_idle():
            return
        archive = filedialog.askopenfilename(
            parent=self, title="Import project",
            filetypes=(("ZIP archive", "*.zip"), ("All files", "*")),
        )
        if not archive:
            return
        suggested_name = Path(archive).stem
        name = simpledialog.askstring(
            "Import project", "Project name:", initialvalue=suggested_name, parent=self,
        )
        if name is not None:
            self._start_python_task(
                "Import project", self._import_project_worker, archive, name.strip()
            )

    def _import_project_worker(self, archive, name):
        project = kitchen.import_project(PROJECTS_DIR, archive, name)
        self.out_queue.put(("line", f"Imported project to {project}\n"))

    def _build_file_browser(self):
        project = read_project()
        project_path = os.path.join(PROJECTS_DIR, project)
        if project == "None" or not os.path.isdir(project_path):
            empty = tk.Frame(self.content, bg=C_CARD, padx=18, pady=18)
            empty.pack(fill="x", padx=10, pady=(0, 10))
            tk.Label(
                empty, text="Select a project to browse its files.",
                font=self.f_sec, fg=C_TEXT, bg=C_CARD,
            ).pack(anchor="w", pady=(0, 10))
            tk.Button(
                empty, text="Select project", command=lambda: self._show_section("project"),
                bg=C_HOVER, fg=C_TEXT, activebackground=C_ACCENT,
                relief="flat", font=self.f_btn, padx=12, pady=7, cursor="hand2",
            ).pack(anchor="w")
            return

        toolbar = tk.Frame(self.content, bg=C_BG)
        toolbar.pack(fill="x", padx=10, pady=(0, 10))
        file_row = tk.Frame(toolbar, bg=C_BG)
        file_row.pack(fill="x")
        tk.Button(
            file_row, text="＋  Import files", command=self._import_project_files,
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
            tools_row, text="Remove selected", command=self._remove_selected_project_file,
            bg=C_CARD, fg=C_TEXT, activebackground=C_ERR,
            relief="flat", font=self.f_btn, padx=12, pady=8, cursor="hand2",
        ).pack(side="left")
        tk.Button(
            tools_row, text="Compress", command=self._compress_selected_file,
            bg=C_CARD, fg=C_TEXT, activebackground=C_ACCENT,
            relief="flat", font=self.f_btn, padx=12, pady=8, cursor="hand2",
        ).pack(side="left", padx=(8, 0))
        tk.Button(
            tools_row, text="Read & hash", command=self._verify_selected_file,
            bg=C_CARD, fg=C_TEXT, activebackground=C_ACCENT,
            relief="flat", font=self.f_btn, padx=12, pady=8, cursor="hand2",
        ).pack(side="left", padx=(8, 0))
        tk.Button(
            tools_row, text="Information", command=self._show_selected_file_info,
            bg=C_CARD, fg=C_TEXT, activebackground=C_ACCENT,
            relief="flat", font=self.f_btn, padx=12, pady=8, cursor="hand2",
        ).pack(side="left", padx=(8, 0))

        container = tk.Frame(self.content, bg=C_CARD, padx=8, pady=8)
        container.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.file_tree = ttk.Treeview(
            container, columns=("type", "size"), show="tree headings",
            style="Kitchen.Treeview", selectmode="browse",
        )
        self.file_tree.heading("#0", text="PROJECT PATH")
        self.file_tree.heading("type", text="DETECTED TYPE")
        self.file_tree.heading("size", text="SIZE")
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
            title="Import files into the project",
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
            messagebox.showerror("Could not import files", str(exc), parent=self)
            return
        self.write(f"[files] Imported {len(copied)} file(s) into {self.file_destination.get()}\n", "ok")
        self._populate_file_tree(os.path.join(PROJECTS_DIR, project))

    def _remove_selected_project_file(self):
        if not self._require_idle():
            return
        selection = self.file_tree.selection() if hasattr(self, "file_tree") else ()
        if not selection:
            messagebox.showinfo("Remove file", "Choose a project file first.", parent=self)
            return
        relative_path = selection[0]
        if not messagebox.askyesno(
            "Remove project file",
            f"Remove '{relative_path}' from the project?",
            parent=self,
        ):
            return
        project = read_project()
        try:
            kitchen.remove_project_file(
                os.path.join(PROJECTS_DIR, project), relative_path
            )
        except (OSError, ValueError) as exc:
            messagebox.showerror("Could not remove file", str(exc), parent=self)
            return
        self.write(f"[files] Removed {relative_path}\n", "info")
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
            messagebox.showerror("File information", str(exc), parent=self)
            return
        messagebox.showinfo(
            "File details",
            f"Path: {info['path']}\nDetected type: {info['type']}\n"
            f"Size: {self._format_file_size(info['size'])}",
            parent=self,
        )

    def _selected_file_path(self):
        if not hasattr(self, "file_tree"):
            return None
        selection = self.file_tree.selection()
        if not selection:
            messagebox.showinfo("Project file", "Choose a project file first.", parent=self)
            return None
        project = read_project()
        path = (Path(PROJECTS_DIR) / project / selection[0]).resolve()
        project_root = (Path(PROJECTS_DIR) / project).resolve()
        if project_root not in path.parents or not path.is_file():
            messagebox.showerror("Project file", "The selected file is no longer available.", parent=self)
            return None
        return path

    def _show_selected_file_info(self):
        path = self._selected_file_path()
        if path is None:
            return
        try:
            info = kitchen.image_info(path)
        except OSError as exc:
            messagebox.showerror("File information", str(exc), parent=self)
            return
        messagebox.showinfo(
            "File information",
            f"Path: {info['path']}\nDetected type: {info['type']}\n"
            f"Size: {self._format_file_size(info['size'])}",
            parent=self,
        )

    def _verify_selected_file(self):
        path = self._selected_file_path()
        if path is not None:
            self._start_python_task("Read file and calculate hashes", self._verify_image_worker, path)

    def _verify_image_worker(self, path):
        self.out_queue.put(("line", f"Reading {path} and calculating hashes...\n"))
        hashes = kitchen.verify_image(path)
        self.out_queue.put(("line", "File read completed. Hashes (not checksum validation):\n"))
        for name, value in hashes.items():
            self.out_queue.put(("line", f"{name}: {value}\n"))

    def _compress_selected_file(self):
        path = self._selected_file_path()
        if path is None:
            return
        dialog = tk.Toplevel(self)
        dialog.title("Compress or decompress")
        dialog.configure(bg=C_BG)
        dialog.transient(self)
        dialog.grab_set()
        tk.Label(
            dialog, text="Choose an operation and output file",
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
                parent=dialog, title="Save processed image as",
                initialfile=default_name,
            )
            if destination:
                output_path.set(destination)

        tk.Button(
            output_row, text="Browse", command=choose_output,
            bg=C_CARD, fg=C_TEXT, relief="flat", font=self.f_btn, padx=10,
        ).pack(side="left", padx=(8, 0))

        def start():
            destination = output_path.get().strip()
            if not destination:
                messagebox.showerror("Output file", "Choose an output file.", parent=dialog)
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
            buttons, text="Run", command=start, bg=C_ACCENT, fg=C_TEXT,
            relief="flat", font=self.f_btn, padx=14, pady=7,
        ).pack(side="right")
        tk.Button(
            buttons, text="Cancel", command=dialog.destroy, bg=C_CARD,
            fg=C_TEXT, relief="flat", font=self.f_btn, padx=14, pady=7,
        ).pack(side="right", padx=(0, 8))
        dialog.wait_visibility()
        dialog.focus_set()

    def _compress_image_worker(self, source, destination, action):
        result = kitchen.compress_image(source, destination, action)
        self.out_queue.put(("line", f"Created {result}\n"))
        self.out_queue.put(
            ("line", f"Output size: {self._format_file_size(result.stat().st_size)}\n")
        )

    def _require_idle(self):
        if not self.operation_running:
            return True
        messagebox.showwarning(
            "Operation in progress",
            "Wait for the current operation to finish before changing project files.",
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
        self._page_heading(self.content, "Workspace", "Workspace summary")

        projects = kitchen.project_names(PROJECTS_DIR)
        project = read_project()
        build_dir = os.path.join(ROOT, "Projects", project, "Build")
        build_files = len(os.listdir(build_dir)) if os.path.isdir(build_dir) else 0
        metrics = tk.Frame(self.content, bg=C_BG)
        metrics.pack(fill="x", padx=10, pady=(0, 12))
        values = [
            ("Projects", str(len(projects)), C_TEXT),
            ("Build files", str(build_files), C_TEXT),
            ("Operations", str(sum(len(actions) for _, _, actions in SECTIONS)), C_OK),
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
        tk.Label(title_row, text="▰  Current project", font=self.f_sec,
                 fg=C_TEXT, bg=C_CARD).pack(side="left")
        status_color = C_OK if project != "None" else C_WARN
        tk.Label(title_row, text="ACTIVE" if project != "None" else "NOT SELECTED",
                 font=self.f_sub, fg=status_color, bg=C_CARD).pack(side="right")
        tk.Button(
            title_row, text="Browse files  →",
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
        detail = "  ·  ".join(folders) if folders else "Select or create a project to get started."
        tk.Label(project_card, text=detail, font=self.f_sub,
                 fg=C_SUBTEXT, bg=C_CARD).pack(anchor="w")

        self._page_heading(self.content, "Kitchen actions", "Choose a workflow")
        actions_frame = tk.Frame(self.content, bg=C_BG)
        actions_frame.pack(fill="x", padx=10)
        shortcuts = [
            ("Project management", "Manage your ROM projects", "project", C_ACCENT),
            ("Unpack images", "Extract a ROM or partition image", "unpack", "#4c9bba"),
            ("Repack and package", "Build images and ROM packages", "repack", C_WARN),
            ("Utilities", "Mount, resize, or debloat partitions", "misc", "#9d83c7"),
        ]
        for index, (title, subtitle, section, color) in enumerate(shortcuts):
            card = tk.Frame(actions_frame, bg=C_CARD, padx=12, pady=10)
            row, column = divmod(index, 2)
            card.grid(row=row, column=column, sticky="nsew",
                      padx=(0, 8 if column == 0 else 0), pady=4)
            tk.Label(card, text=title, font=self.f_sec,
                     fg=C_TEXT, bg=C_CARD).pack(anchor="w")
            tk.Label(card, text=subtitle, font=self.f_sub,
                     fg=C_SUBTEXT, bg=C_CARD).pack(anchor="w", pady=(3, 7))
            tk.Button(card, text="Open  →", command=lambda s=section: self._show_section(s),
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
            description = "Requires a selected project" if need_proj else "Project management"
            tk.Label(card, text=description, font=self.f_sub, fg=C_SUBTEXT,
                     bg=C_CARD, anchor="w").pack(fill="x", pady=(3, 9))
            tk.Button(
                card, text="▶  Run", command=lambda s=script, needs=need_proj, name=label:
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
        self._inspector_heading("Project")
        project = read_project()
        project_card = tk.Frame(self.inspector, bg=C_CARD, padx=14, pady=14)
        project_card.pack(fill="x", pady=(0, 12))
        tk.Label(project_card, text="CURRENT PROJECT", font=self.f_sub,
                 fg=C_SUBTEXT, bg=C_CARD).pack(anchor="w")
        tk.Label(project_card, text=project, font=self.f_sec,
                 fg=C_OK if project != "None" else C_WARN,
                 bg=C_CARD, wraplength=220, justify="left").pack(anchor="w", pady=(8, 12))
        tk.Button(project_card, text="↻  Refresh project", command=self.refresh_project,
                  bg=C_HOVER, fg=C_TEXT, activebackground=C_ACCENT,
                  relief="flat", font=self.f_btn, padx=9, pady=7,
                  cursor="hand2").pack(fill="x")

        self._inspector_heading("Quick actions")
        for label, callback, color in (
            ("New Project", self._create_project_dialog, C_ACCENT),
            ("Select Project", self._select_project_dialog, "#4c9bba"),
            ("Browse project files", lambda: self._show_section("files"), "#9d83c7"),
        ):
            tk.Button(
                self.inspector, text=f"▰  {label}",
                command=callback,
                bg=C_CARD, fg=C_TEXT, activebackground=color,
                activeforeground=C_TEXT, relief="flat", font=self.f_btn,
                anchor="w", padx=12, pady=11, cursor="hand2",
            ).pack(fill="x", pady=3)
        self._inspector_heading("Workspace")
        tk.Label(self.inspector, text="Project files are stored in\nProjects/",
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
        tk.Label(bar, text="▣  OUTPUT", font=self.f_sec, fg=C_TEXT,
                 bg=_PALETTE["console"], pady=8).pack(side="left")
        self.output_count_lbl = tk.Label(bar, text="0 entries", font=self.f_sub,
                                         fg=C_SUBTEXT, bg=_PALETTE["console"])
        self.output_count_lbl.pack(side="left", padx=(8, 0))
        self.stop_btn = tk.Button(bar, text="■ STOP", command=self.stop_process,
                                  bg=C_ERR, fg=_PALETTE["stop_fg"], relief="flat",
                                  font=self.f_btn, padx=10, state="disabled",
                                  cursor="hand2")
        self.stop_btn.pack(side="right", padx=8, pady=4)
        tk.Button(bar, text="CLEAR", command=self.clear_console,
                  bg=C_HOVER, fg=C_TEXT, relief="flat",
                  font=self.f_btn, padx=10, cursor="hand2").pack(side="right", pady=4)
        tk.Button(bar, text="COPY", command=self.copy_console,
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
        self.write(f"[projeto] {p}\n", "info")

    def clear_console(self):
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")
        self.output_count = 0
        self.output_count_lbl.configure(text="0 entries")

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
        self.output_count_lbl.configure(text=f"{self.output_count} entries")

    def run_script(self, script, need_proj, label):
        if self.operation_running:
            self.write("[aviso] Ja existe uma tarefa em execucao. Pare-a antes.\n", "err")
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
            self.write("[erro] Nenhum projeto selecionado - use 'Select Project' primeiro.\n", "err")
            return
        path = os.path.join(ROOT, "scripts", script)
        if not os.path.exists(path):
            self.write(f"[erro] Script nao encontrado: {path}\n", "err")
            return
        self.write(f"\n===== {label} ($ bash scripts/{script}) =====\n", "cmd")
        self.operation_running = True
        self.stop_btn.configure(state="normal")
        t = threading.Thread(target=self._worker, args=(path,), daemon=True)
        t.start()

    def _unpack_super_dialog(self):
        project = read_project()
        if project == "None":
            messagebox.showerror("Unpack super image", "Select a project first.", parent=self)
            return
        source = filedialog.askopenfilename(
            parent=self,
            title="Select super.img",
            filetypes=(("Android images", "*.img *.bin"), ("All files", "*")),
        )
        if not source:
            return
        self._start_python_task(
            "Unpack super image",
            self._unpack_super_worker,
            source,
            os.path.join(PROJECTS_DIR, project),
            cancellable=True,
        )

    def _start_python_task(self, label, worker, *args, cancellable=False):
        if self.operation_running:
            self.write("[aviso] Ja existe uma tarefa em execucao. Pare-a antes.\n", "err")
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
                ["bash", "-T", path], cwd=ROOT, env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                bufsize=1, universal_newlines=True)
        except FileNotFoundError:
            self.out_queue.put(("line", "[erro] bash nao encontrado no sistema.\n"))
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
            self.write("[info] Nenhuma tarefa em execucao para receber entrada.\n", "info")
            return
        try:
            self.current_proc.stdin.write(text + "\n")
            self.current_proc.stdin.flush()
            self.write(f"> {text}\n", "info")
        except Exception as e:
            self.write(f"[erro] Falha ao enviar entrada: {e}\n", "err")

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
                    self.write(f"[finalizado, codigo de saida: {data}]\n",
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
                self.write("[info] Processo encerrado pelo usuario.\n", "info")
            except OSError as exc:
                self.write(f"[erro] Could not stop process: {exc}\n", "err")


def main():
    if not os.path.exists(LOGO):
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
