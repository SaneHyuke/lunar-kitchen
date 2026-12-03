#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lunar Kitchen - Interface Grafica (GUI)
Versao grafica do start.sh com logo, tema escuro e console integrado.
Uso:  ./gui.sh   ou   python3 gui.py
Requisitos: python3-tk (sudo apt install python3-tk), PIL opcional p/ icone.
"""
import os
import sys
import shutil
import subprocess
import threading
import queue
import tkinter as tk
from tkinter import ttk, font as tkfont

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, "tools", "assets")
LOGO = os.path.join(ASSETS, "lunar_logo.png")
PROJECT_FILE = os.path.join(ROOT, "tools", "project")

# ----------------------------- Tema -----------------------------
C_BG       = "#12141f"   # fundo geral
C_PANEL    = "#1a1d2e"   # paineis
C_CARD     = "#232741"   # cartoes
C_HOVER    = "#2e3355"   # hover
C_ACCENT   = "#7c6cf0"   # roxo lunar
C_ACCENT2  = "#ec4899"   # rosa
C_TEXT     = "#e8eaf6"
C_SUBTEXT  = "#9aa0c3"
C_OK       = "#4ade80"
C_WARN     = "#fbbf24"
C_ERR      = "#f87171"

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
        self.title("Lunar Kitchen — By DaemonMCR")
        self.geometry("980x680")
        self.minsize(860, 580)
        self.configure(bg=C_BG)

        self._icon()
        self._fonts()
        self._style()
        self._build_header()
        self._build_body()
        self._build_console()

        self.out_queue = queue.Queue()
        self.inp_queue = queue.Queue()   # entradas digitadas -> stdin do script
        self.current_proc = None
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
        self.f_title = tkfont.Font(family=base, size=17, weight="bold")
        self.f_sub   = tkfont.Font(family=base, size=10)
        self.f_sec   = tkfont.Font(family=base, size=10, weight="bold")
        self.f_btn   = tkfont.Font(family=base, size=10, weight="bold")
        self.f_mono  = tkfont.Font(family=mono, size=9)

    def _style(self):
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure("TNotebook", background=C_BG, borderwidth=0)
        s.configure("TNotebook.Tab", background=C_PANEL, foreground=C_SUBTEXT,
                    padding=[14, 7], font=self.f_sec)
        s.map("TNotebook.Tab",
              background=[("selected", C_ACCENT)],
              foreground=[("selected", "#ffffff")])

    def _build_header(self):
        head = tk.Frame(self, bg=C_BG)
        head.pack(fill="x", padx=18, pady=(14, 6))

        logof = tk.Frame(head, bg=C_BG)
        logof.pack(side="left")
        if hasattr(self, "_logo_img"):
            try:
                self._logo_small = self._logo_img.subsample(4, 4)  # 256 -> 64 px
            except Exception:
                self._logo_small = self._logo_img
            tk.Label(logof, image=self._logo_small, bg=C_BG).pack(side="left")
        else:
            tk.Label(logof, text="\u263D", font=("DejaVu Sans", 30),
                     fg=C_WARN, bg=C_BG).pack(side="left")

        titles = tk.Frame(logof, bg=C_BG)
        titles.pack(side="left", padx=12)
        tk.Label(titles, text="LUNAR KITCHEN", font=self.f_title,
                 fg=C_TEXT, bg=C_BG).pack(anchor="w")
        tk.Label(titles, text="Interface Grafica • Android ROM Kitchen • By DaemonMCR",
                 font=self.f_sub, fg=C_SUBTEXT, bg=C_BG).pack(anchor="w")

        right = tk.Frame(head, bg=C_BG)
        right.pack(side="right")
        self.proj_lbl = tk.Label(right, text="", font=self.f_sec, fg=C_WARN,
                                 bg=C_CARD, padx=14, pady=8)
        self.proj_lbl.pack(side="left", padx=(0, 8))
        tk.Button(right, text="Atualizar Projeto", command=self.refresh_project,
                  bg=C_HOVER, fg=C_TEXT, activebackground=C_ACCENT,
                  relief="flat", font=self.f_btn, padx=10, pady=6,
                  cursor="hand2").pack(side="left")

    def _build_body(self):
        body = tk.Frame(self, bg=C_BG)
        body.pack(fill="both", expand=True, padx=18)

        nb = ttk.Notebook(body)
        nb.pack(fill="both", expand=True)

        for title, color, actions in SECTIONS:
            frame = tk.Frame(nb, bg=C_BG)
            nb.add(frame, text=f"  {title}  ")
            wrap = tk.Frame(frame, bg=C_BG)
            wrap.pack(fill="both", expand=True, pady=14)
            cols = 3
            for i, (label, script, need_proj) in enumerate(actions):
                r, c = divmod(i, cols)
                self._make_card(wrap, label, script, need_proj, color, r, c)
            for c in range(cols):
                wrap.grid_columnconfigure(c, weight=1, uniform="card")

    def _make_card(self, parent, label, script, need_proj, color, r, c):
        card = tk.Frame(parent, bg=C_CARD, highlightbackground=color,
                        highlightthickness=0)
        card.grid(row=r, column=c, sticky="nsew", padx=6, pady=6)
        inner = tk.Frame(card, bg=C_CARD)
        inner.pack(fill="both", expand=True, padx=14, pady=12)

        bar = tk.Frame(inner, bg=color, height=3)
        bar.pack(fill="x", pady=(0, 8))

        lbl = tk.Label(inner, text=label, font=self.f_btn, fg=C_TEXT,
                       bg=C_CARD, anchor="w", justify="left")
        lbl.pack(anchor="w")
        sub = tk.Label(inner,
                       text=("requer projeto selecionado" if need_proj
                             else "gerenciamento de projetos"),
                       font=self.f_sub, fg=C_SUBTEXT, bg=C_CARD, anchor="w")
        sub.pack(anchor="w", pady=(2, 10))

        btn = tk.Button(inner, text="▶ Executar", command=lambda: self.run_script(script, need_proj, label),
                        bg=C_HOVER, fg=C_TEXT, activebackground=C_ACCENT,
                        activeforeground="#fff", relief="flat", font=self.f_btn,
                        padx=12, pady=6, cursor="hand2")
        btn.pack(anchor="w")

        def on_enter(_):
            card.configure(bg=C_HOVER); inner.configure(bg=C_HOVER)
            lbl.configure(bg=C_HOVER); sub.configure(bg=C_HOVER); btn.configure(bg=color)
        def on_leave(_):
            card.configure(bg=C_CARD); inner.configure(bg=C_CARD)
            lbl.configure(bg=C_CARD); sub.configure(bg=C_CARD); btn.configure(bg=C_HOVER)
        card.bind("<Enter>", on_enter); card.bind("<Leave>", on_leave)
        for w in (inner, lbl, sub):
            w.bind("<Enter>", on_enter); w.bind("<Leave>", on_leave)

    def _build_console(self):
        bottom = tk.Frame(self, bg=C_BG)
        bottom.pack(fill="x", side="bottom", padx=18, pady=(4, 14))

        bar = tk.Frame(bottom, bg=C_PANEL)
        bar.pack(fill="x")
        tk.Label(bar, text="  Console", font=self.f_sec, fg=C_SUBTEXT,
                 bg=C_PANEL, pady=5).pack(side="left")
        self.stop_btn = tk.Button(bar, text="■ Parar", command=self.stop_process,
                                  bg=C_ERR, fg="#1a1d2e", relief="flat",
                                  font=self.f_btn, padx=10, state="disabled",
                                  cursor="hand2")
        self.stop_btn.pack(side="right", padx=8, pady=4)
        tk.Button(bar, text="Limpar", command=self.clear_console,
                  bg=C_HOVER, fg=C_TEXT, relief="flat",
                  font=self.f_btn, padx=10, cursor="hand2").pack(side="right", pady=4)

        self.console = tk.Text(bottom, height=12, bg="#0d0f18", fg="#c9f0d0",
                               insertbackground=C_TEXT, relief="flat",
                               font=self.f_mono, wrap="word", state="disabled")
        self.console.pack(fill="x")
        sb = tk.Scrollbar(self.console, command=self.console.yview)
        self.console.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.console.tag_config("ok", foreground=C_OK)
        self.console.tag_config("err", foreground=C_ERR)
        self.console.tag_config("info", foreground="#7dd3fc")
        self.console.tag_config("cmd", foreground=C_WARN)

        # linha de entrada para respostas dos prompts dos scripts (read ...)
        inp = tk.Frame(bottom, bg="#0d0f18")
        inp.pack(fill="x")
        tk.Label(inp, text=">", fg=C_WARN, bg="#0d0f18",
                 font=self.f_mono).pack(side="left", padx=(6, 2))
        self.entry = tk.Entry(inp, bg="#0d0f18", fg=C_TEXT, relief="flat",
                              insertbackground=C_TEXT, font=self.f_mono)
        self.entry.pack(side="left", fill="x", expand=True, padx=(2, 6), ipady=4)
        self.entry.bind("<Return>", self.send_input)
        self.entry.bind("<KeyRelease>", self._maybe_echo)
        self._last_entry_len = 0

    # ------------------------- logica -------------------------
    def refresh_project(self):
        p = read_project()
        self.proj_lbl.configure(text=f"Projeto atual: {p}",
                                fg=C_OK if p != "None" else C_WARN)
        self.write(f"[projeto] {p}\n", "info")

    def clear_console(self):
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")

    def write(self, text, tag=None):
        self.console.configure(state="normal")
        self.console.insert("end", text, tag or ())
        self.console.see("end")
        self.console.configure(state="disabled")

    def run_script(self, script, need_proj, label):
        if self.current_proc is not None:
            self.write("[aviso] Ja existe uma tarefa em execucao. Pare-a antes.\n", "err")
            return
        if need_proj and read_project() == "None":
            self.write("[erro] Nenhum projeto selecionado - use 'Select Project' primeiro.\n", "err")
            return
        path = os.path.join(ROOT, "scripts", script)
        if not os.path.exists(path):
            self.write(f"[erro] Script nao encontrado: {path}\n", "err")
            return
        self.write(f"\n===== {label} ($ bash scripts/{script}) =====\n", "cmd")
        self.stop_btn.configure(state="normal")
        t = threading.Thread(target=self._worker, args=(path,), daemon=True)
        t.start()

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
            except Exception:
                pass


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
