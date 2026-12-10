"""Interfaz Windows/Linux de PDF MASTER. Toda la operación ocurre localmente."""
from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox

from . import __version__, __author__, engine as e

BG = "#101827"
SIDEBAR = "#0c1320"
PANEL = "#182336"
CARD = "#1d2b40"
LINE = "#30415a"
TEXT = "#f0f5fc"
MUTED = "#9fb1c9"
ACCENT = "#58dcba"
DARK_ACCENT = "#103e36"
BLUE = "#75a9ff"
FONT = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"

TOOLS = {
    "merge": ("Unir PDF", "Combina varios documentos respetando el orden que elijas.", "01", "PDF"),
    "split": ("Dividir PDF", "Extrae páginas individuales o grupos de páginas en archivos separados.", "02", "PDF"),
    "compress": ("Comprimir PDF", "Reduce el peso del documento cuando sea posible. Conserva siempre el original.", "03", "PDF"),
    "convert": ("Convertir imágenes", "Convierte imágenes entre formatos y ajusta su tamaño si lo necesitas.", "04", "IMG"),
    "ocr": ("OCR y texto", "Extrae texto nativo de PDFs o reconoce texto de imágenes y escaneos con Tesseract.", "05", "TXT"),
}
FILETYPES = {
    "merge": [("Documentos PDF", "*.pdf")], "split": [("Documentos PDF", "*.pdf")],
    "compress": [("Documentos PDF", "*.pdf")],
    "convert": [("Imágenes", "*.png *.jpg *.jpeg *.webp *.tif *.tiff *.bmp *.gif")],
    "ocr": [("Documentos e imágenes", "*.pdf *.png *.jpg *.jpeg *.webp *.tif *.tiff *.bmp *.gif")],
}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PDF MASTER | Local Doc Kit")
        self.geometry("1100x740")
        self.minsize(960, 680)
        self.configure(bg=BG)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.current = "merge"
        self.files = {name: [] for name in TOOLS}
        self.outputs: list[Path] = []
        self.busy = False
        self.closing = False
        self.cancel_event = threading.Event()
        self.events = queue.Queue()
        self.folder = tk.StringVar(value=str(Path.home() / "PDF-Master-Salida"))
        self.merge_name = tk.StringVar(value="documentos-unidos")
        self.split_mode = tk.StringVar(value="Cada página")
        self.ranges = tk.StringVar(value="1-3, 5")
        self.compress_mode = tk.StringVar(value="Optimización sin pérdida")
        self.compress_dpi = tk.StringVar(value="130")
        self.compress_quality = tk.StringVar(value="75")
        self.image_format = tk.StringVar(value="PNG")
        self.image_quality = tk.StringVar(value="85")
        self.image_edge = tk.StringVar(value="0")
        self.ocr_mode = tk.StringVar(value="Reconocer escaneo (OCR)")
        self.ocr_lang = tk.StringVar(value="")
        self.ocr_dpi = tk.StringVar(value="250")
        self.ocr_psm = tk.StringVar(value="3")
        self.languages = e.tesseract_languages()
        self.select_default_language()
        self.setup_theme()
        self.build()
        self.switch_tool("merge")
        self.after(90, self.poll_events)

    def setup_theme(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", font=(FONT, 10), background=BG, foreground=TEXT)
        s.configure("Treeview", fieldbackground=PANEL, background=PANEL, foreground=TEXT, rowheight=33, borderwidth=0, relief="flat")
        s.configure("Treeview.Heading", background=CARD, foreground=MUTED, font=(FONT, 9, "bold"), padding=8, borderwidth=0)
        s.map("Treeview", background=[("selected", "#294b60")], foreground=[("selected", TEXT)])
        s.configure("Vertical.TScrollbar", background=CARD, troughcolor=PANEL, borderwidth=0, arrowsize=13)
        s.configure("TCombobox", fieldbackground=CARD, background=CARD, foreground=TEXT, arrowcolor=ACCENT, padding=7, selectbackground=DARK_ACCENT)
        s.map("TCombobox", fieldbackground=[("readonly", CARD)], foreground=[("readonly", TEXT)], background=[("readonly", CARD)])
        self.option_add("*TCombobox*Listbox.background", CARD)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", DARK_ACCENT)
        s.configure("Kit.Horizontal.TProgressbar", troughcolor=CARD, background=ACCENT, borderwidth=0, thickness=7)

    def label(self, parent, text, size=10, bold=False, fg=TEXT, bg=None, **kwargs):
        return tk.Label(parent, text=text, font=(FONT, size, "bold" if bold else "normal"), fg=fg,
                        bg=bg or parent.cget("bg"), anchor="w", **kwargs)

    def button(self, parent, text, command, primary=False, width=None):
        return tk.Button(parent, text=text, command=command, bd=0, highlightthickness=0, relief="flat",
                         bg=ACCENT if primary else CARD, fg="#08291f" if primary else TEXT,
                         activebackground="#91f0d6" if primary else "#30445f",
                         activeforeground="#08291f" if primary else TEXT, disabledforeground="#77899f",
                         font=(FONT, 10, "bold"), cursor="hand2", padx=13, pady=8, width=width or 0)

    def field(self, parent, var, width=18):
        return tk.Entry(parent, textvariable=var, width=width, font=(FONT, 10), bd=0, bg=CARD, fg=TEXT,
                        insertbackground=TEXT, highlightbackground=LINE, highlightcolor=ACCENT, highlightthickness=1, relief="flat")

    def combo(self, parent, var, values, width=17):
        return ttk.Combobox(parent, textvariable=var, values=values, state="readonly", width=width)

    def build(self):
        sidebar = tk.Frame(self, bg=SIDEBAR, width=245)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        brand = tk.Frame(sidebar, bg=SIDEBAR)
        brand.pack(fill="x", padx=23, pady=(26, 29))
        self.label(brand, "P / M", 16, True, ACCENT).pack(anchor="w")
        self.label(brand, "PDF MASTER", 19, True).pack(anchor="w", pady=(1, 0))
        self.label(brand, "LOCAL DOC KIT", 9, True, MUTED).pack(anchor="w")
        self.label(sidebar, "HERRAMIENTAS", 9, True, MUTED).pack(anchor="w", padx=23, pady=(0, 10))
        self.nav = {}
        for key, (name, _, number, _) in TOOLS.items():
            b = tk.Button(sidebar, text=f"  {number}    {name}", command=lambda k=key: self.switch_tool(k),
                          font=(FONT, 11, "bold"), anchor="w", bg=SIDEBAR, fg=MUTED, bd=0,
                          activebackground=CARD, activeforeground=TEXT, padx=12, pady=15,
                          cursor="hand2", relief="flat")
            b.pack(fill="x", padx=10, pady=2)
            self.nav[key] = b
        tk.Frame(sidebar, bg=SIDEBAR).pack(expand=True, fill="both")
        privacy = tk.Frame(sidebar, bg=DARK_ACCENT, padx=13, pady=13)
        privacy.pack(fill="x", padx=16, pady=15)
        self.label(privacy, "●   MODO LOCAL", 10, True, ACCENT).pack(anchor="w")
        self.label(privacy, "Sin cuentas · Sin nube\nLos archivos se quedan en tu PC.", 9, fg="#c3e9df",
                   justify="left", wraplength=190).pack(anchor="w", pady=(5, 0))
        signature = tk.Frame(sidebar, bg=SIDEBAR)
        signature.pack(fill="x", padx=20, pady=(0, 20))
        self.label(signature, "DESARROLLADO POR", 8, True, MUTED).pack(anchor="w")
        self.label(signature, __author__, 17, True, ACCENT).pack(anchor="w", pady=(2, 1))
        self.label(signature, f"Versión {__version__}", 9, fg=MUTED).pack(anchor="w")

        main = tk.Frame(self, bg=BG, padx=27, pady=20)
        main.pack(side="left", fill="both", expand=True)
        head = tk.Frame(main, bg=BG)
        head.pack(fill="x", pady=(0, 13))
        self.kicker = self.label(head, "", 9, True, ACCENT)
        self.kicker.pack(anchor="w")
        self.heading = self.label(head, "", 25, True)
        self.heading.pack(anchor="w", pady=(3, 0))
        self.description = self.label(head, "", 10, fg=MUTED, justify="left", wraplength=690)
        self.description.pack(anchor="w", pady=(4, 0))
        files_panel = tk.Frame(main, bg=PANEL, highlightthickness=1, highlightbackground=LINE, padx=15, pady=13)
        files_panel.pack(fill="both", expand=True)
        row = tk.Frame(files_panel, bg=PANEL)
        row.pack(fill="x", pady=(0, 10))
        self.label(row, "ARCHIVOS DE ENTRADA", 10, True).pack(side="left")
        self.file_count = self.label(row, "0 archivos", 9, fg=MUTED)
        self.file_count.pack(side="right")
        row = tk.Frame(files_panel, bg=PANEL)
        row.pack(fill="x", pady=(0, 9))
        self.add_btn = self.button(row, "+ Añadir archivos", self.add_files, True)
        self.add_btn.pack(side="left", padx=(0, 6))
        self.remove_btn = self.button(row, "Quitar", self.remove_files)
        self.remove_btn.pack(side="left", padx=(0, 6))
        self.up_btn = self.button(row, "↑", lambda: self.reorder(-1))
        self.up_btn.pack(side="left", padx=(0, 5))
        self.down_btn = self.button(row, "↓", lambda: self.reorder(1))
        self.down_btn.pack(side="left", padx=(0, 5))
        self.clear_btn = self.button(row, "Limpiar", self.clear_files)
        self.clear_btn.pack(side="right")
        table = tk.Frame(files_panel, bg=PANEL)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=("file", "kind", "size"), show="headings", height=5, selectmode="extended")
        for col, title, width, stretch in [("file", "Nombre", 390, True), ("kind", "Formato", 87, False), ("size", "Tamaño", 93, False)]:
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, minwidth=65, stretch=stretch, anchor="w")
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.label(files_panel, "Los archivos originales nunca se reemplazan.", 9, fg=MUTED).pack(anchor="w", pady=(8, 0))

        settings = tk.Frame(main, bg=PANEL, highlightthickness=1, highlightbackground=LINE, padx=15, pady=13)
        settings.pack(fill="x", pady=(13, 0))
        self.label(settings, "CONFIGURACIÓN", 10, True).pack(anchor="w")
        self.options = tk.Frame(settings, bg=PANEL)
        self.options.pack(fill="x", pady=(8, 4))
        out = tk.Frame(settings, bg=PANEL)
        out.pack(fill="x", pady=(10, 0))
        self.label(out, "Carpeta de salida", 10, fg=MUTED).pack(side="left", padx=(0, 12))
        self.folder_entry = self.field(out, self.folder, 22)
        self.folder_entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self.browse_btn = self.button(out, "Elegir…", self.browse_folder)
        self.browse_btn.pack(side="left")

        actions = tk.Frame(main, bg=BG)
        actions.pack(fill="x", pady=(14, 0))
        self.run_btn = self.button(actions, "▶  Procesar archivos", self.start, True)
        self.run_btn.pack(side="left")
        self.cancel_btn = self.button(actions, "Cancelar", self.cancel)
        self.cancel_btn.pack(side="left", padx=8)
        self.cancel_btn.config(state="disabled")
        self.open_btn = self.button(actions, "Abrir carpeta de salida", self.open_output)
        self.open_btn.pack(side="right")
        self.status = self.label(main, "Listo para procesar.", 10, fg=MUTED, wraplength=715)
        self.status.pack(fill="x", pady=(11, 4))
        self.progress = ttk.Progressbar(main, style="Kit.Horizontal.TProgressbar", mode="determinate", maximum=100)
        self.progress.pack(fill="x")
        self.log = tk.Text(main, height=4, bg=SIDEBAR, fg=MUTED, font=(FONT, 9), wrap="word", bd=0, padx=10, pady=6, state="disabled")
        self.log.pack(fill="x", pady=(9, 0))
        self.control_widgets = [self.add_btn, self.remove_btn, self.up_btn, self.down_btn, self.clear_btn,
                                self.folder_entry, self.browse_btn, self.run_btn]

    def option_row(self, text, widget_factory):
        row = tk.Frame(self.options, bg=PANEL)
        row.pack(fill="x", pady=3)
        self.label(row, text, 10, fg=MUTED, width=24).pack(side="left")
        widget = widget_factory(row)
        widget.pack(side="left", fill="x", expand=True, ipady=5 if isinstance(widget, tk.Entry) else 0)
        return widget

    def select_default_language(self):
        if "spa" in self.languages and "eng" in self.languages:
            self.ocr_lang.set("spa+eng")
        elif "spa" in self.languages:
            self.ocr_lang.set("spa")
        elif "eng" in self.languages:
            self.ocr_lang.set("eng")
        else:
            self.ocr_lang.set(self.languages[0] if self.languages else "")

    def options_for_tool(self):
        for widget in self.options.winfo_children():
            widget.destroy()
        if self.current == "merge":
            self.option_row("Nombre del PDF", lambda p: self.field(p, self.merge_name))
            self.label(self.options, "El orden de la tabla determina el orden final.", 9, fg=MUTED).pack(anchor="w", pady=(4, 0))
        elif self.current == "split":
            mode = self.option_row("División", lambda p: self.combo(p, self.split_mode, ["Cada página", "Por rangos"]))
            mode.bind("<<ComboboxSelected>>", lambda _: self.options_for_tool())
            self.label(self.options, "Cada página genera un PDF; por rangos crea un PDF por cada grupo.", 9, fg=MUTED).pack(anchor="w")
            if self.split_mode.get() == "Por rangos":
                self.option_row("Rangos (ej. 1-3, 5)", lambda p: self.field(p, self.ranges))
        elif self.current == "compress":
            mode = self.option_row("Método", lambda p: self.combo(p, self.compress_mode, ["Optimización sin pérdida", "Compresión por imagen"]))
            mode.bind("<<ComboboxSelected>>", lambda _: self.options_for_tool())
            if self.compress_mode.get() == "Compresión por imagen":
                row = tk.Frame(self.options, bg=PANEL)
                row.pack(fill="x", pady=4)
                self.label(row, "DPI", 10, fg=MUTED).pack(side="left", padx=(0, 8))
                self.combo(row, self.compress_dpi, ["72", "100", "130", "150", "200", "250", "300"], 9).pack(side="left", padx=(0, 15))
                self.label(row, "Calidad JPEG", 10, fg=MUTED).pack(side="left", padx=(0, 8))
                self.combo(row, self.compress_quality, ["30", "50", "60", "75", "85", "95"], 8).pack(side="left")
                self.label(self.options, "Por imagen: pierde texto seleccionable, enlaces y formularios.", 9, fg="#f4bc8c").pack(anchor="w")
            else:
                self.label(self.options, "Optimiza contenido y duplicados; si no reduce, deja una copia idéntica.", 9, fg=MUTED, wraplength=650, justify="left").pack(anchor="w")
        elif self.current == "convert":
            self.option_row("Formato de salida", lambda p: self.combo(p, self.image_format, list(e.FORMATS)))
            row = tk.Frame(self.options, bg=PANEL)
            row.pack(fill="x", pady=5)
            self.label(row, "Calidad JPEG/WebP", 10, fg=MUTED).pack(side="left", padx=(0, 8))
            self.combo(row, self.image_quality, ["30", "50", "70", "85", "95", "100"], 7).pack(side="left", padx=(0, 15))
            self.label(row, "Lado máx. (0 = original)", 10, fg=MUTED).pack(side="left", padx=(0, 8))
            self.field(row, self.image_edge, 9).pack(side="left", ipady=5)
            self.label(self.options, "Cada fotograma GIF/TIFF se exporta por separado. JPEG usa fondo blanco.", 9, fg=MUTED, wraplength=650, justify="left").pack(anchor="w")
        else:
            mode = self.option_row("Método", lambda p: self.combo(p, self.ocr_mode, ["Reconocer escaneo (OCR)", "Extraer texto PDF"]))
            mode.bind("<<ComboboxSelected>>", lambda _: self.options_for_tool())
            if self.ocr_mode.get() == "Reconocer escaneo (OCR)":
                choices = list(self.languages)
                if "spa" in choices and "eng" in choices:
                    choices.insert(0, "spa+eng")
                row = tk.Frame(self.options, bg=PANEL)
                row.pack(fill="x", pady=4)
                self.label(row, "Idioma", 10, fg=MUTED).pack(side="left", padx=(0, 7))
                self.combo(row, self.ocr_lang, choices or [""], 10).pack(side="left", padx=(0, 12))
                self.label(row, "DPI", 10, fg=MUTED).pack(side="left", padx=(0, 7))
                self.combo(row, self.ocr_dpi, ["150", "200", "250", "300", "400"], 7).pack(side="left", padx=(0, 12))
                self.label(row, "PSM", 10, fg=MUTED).pack(side="left", padx=(0, 7))
                self.combo(row, self.ocr_psm, ["3", "6", "11"], 5).pack(side="left", padx=(0, 8))
                self.button(row, "Detectar", self.refresh_ocr).pack(side="right")
                self.label(self.options, "Tesseract: " + ("idiomas " + ", ".join(self.languages) if self.languages else "no detectado. Instálalo para usar OCR."), 9,
                           fg=ACCENT if self.languages else "#f4bc8c", wraplength=650, justify="left").pack(anchor="w")
            else:
                self.label(self.options, "Texto seleccionable de PDFs; no necesita Tesseract. No reconoce imágenes.", 9, fg=MUTED, wraplength=650, justify="left").pack(anchor="w")

    def switch_tool(self, key):
        if self.busy:
            return
        self.current = key
        name, description, number, category = TOOLS[key]
        self.kicker.config(text=f"HERRAMIENTA {number}   /   {category}")
        self.heading.config(text=name)
        self.description.config(text=description)
        for nav_key, nav in self.nav.items():
            nav.configure(bg=DARK_ACCENT if nav_key == key else SIDEBAR, fg=ACCENT if nav_key == key else MUTED)
        self.options_for_tool()
        self.refresh_table()
        self.progress["value"] = 0
        self.status.config(text="Listo para procesar.")
        self.log_text("")

    def refresh_ocr(self):
        self.languages = e.tesseract_languages()
        self.select_default_language()
        self.options_for_tool()

    def refresh_table(self, selected=()):
        self.tree.delete(*self.tree.get_children())
        total = 0
        for index, file in enumerate(self.files[self.current]):
            try:
                length = file.stat().st_size
                size = e.size_text(length)
                total += length
            except OSError:
                size = "No disponible"
            self.tree.insert("", "end", iid=str(index), values=(file.name, file.suffix[1:].upper(), size))
        for item in selected:
            if self.tree.exists(str(item)):
                self.tree.selection_add(str(item))
        self.file_count.config(text=f"{len(self.files[self.current])} archivo(s) · {e.size_text(total)}")

    def add_files(self):
        types = FILETYPES[self.current]
        if self.current == "split":
            chosen = filedialog.askopenfilename(title="Selecciona el PDF para dividir", filetypes=types)
            if chosen:
                self.files[self.current] = [Path(chosen)]
        else:
            choices = filedialog.askopenfilenames(title="Añadir archivos locales", filetypes=types)
            existing = {str(path.resolve()).casefold() for path in self.files[self.current]}
            for choice in choices:
                path = Path(choice).resolve()
                if str(path).casefold() not in existing:
                    self.files[self.current].append(path)
                    existing.add(str(path).casefold())
        self.refresh_table()

    def remove_files(self):
        indices = sorted((int(x) for x in self.tree.selection()), reverse=True)
        for index in indices:
            self.files[self.current].pop(index)
        self.refresh_table()

    def clear_files(self):
        self.files[self.current].clear()
        self.refresh_table()

    def reorder(self, direction):
        selected = [int(x) for x in self.tree.selection()]
        if len(selected) != 1:
            self.status.config(text="Selecciona un solo archivo para cambiar su posición.")
            return
        index = selected[0]
        target = index + direction
        files = self.files[self.current]
        if 0 <= target < len(files):
            files[index], files[target] = files[target], files[index]
            self.refresh_table([target])
            self.tree.see(str(target))

    def browse_folder(self):
        folder = filedialog.askdirectory(title="Seleccionar carpeta local de salida")
        if folder:
            self.folder.set(folder)

    def open_output(self):
        try:
            folder = Path(self.folder.get()).expanduser()
            if not folder.is_dir():
                messagebox.showinfo("Carpeta", "La carpeta aún no existe. Procesa un archivo o elige una carpeta existente.")
                return
            if sys.platform == "win32":
                os.startfile(str(folder))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(folder)])
            else:
                subprocess.Popen(["xdg-open", str(folder)])
        except OSError as error:
            messagebox.showerror("No se puede abrir", str(error))

    def log_text(self, message, append=False):
        self.log.config(state="normal")
        if not append:
            self.log.delete("1.0", "end")
        if message:
            self.log.insert("end", message + "\n")
            self.log.see("end")
        self.log.config(state="disabled")

    def set_busy(self, busy):
        self.busy = busy
        for widget in self.control_widgets + list(self.nav.values()):
            widget.config(state="disabled" if busy else "normal")
        self.cancel_btn.config(state="normal" if busy else "disabled")
        def toggle(parent):
            for widget in parent.winfo_children():
                if isinstance(widget, ttk.Combobox):
                    widget.config(state="disabled" if busy else "readonly")
                elif isinstance(widget, (tk.Entry, tk.Button)):
                    widget.config(state="disabled" if busy else "normal")
                toggle(widget)
        toggle(self.options)

    def parameters(self):
        if self.current == "merge":
            return {"name": self.merge_name.get()}
        if self.current == "split":
            return {"mode": "ranges" if self.split_mode.get() == "Por rangos" else "pages", "ranges": self.ranges.get()}
        if self.current == "compress":
            return {"mode": "raster" if self.compress_mode.get() == "Compresión por imagen" else "lossless", "dpi": int(self.compress_dpi.get()), "quality": int(self.compress_quality.get())}
        if self.current == "convert":
            return {"target_format": self.image_format.get(), "quality": int(self.image_quality.get()), "max_edge": int(self.image_edge.get())}
        return {"mode": "ocr" if self.ocr_mode.get() == "Reconocer escaneo (OCR)" else "native", "language": self.ocr_lang.get(), "dpi": int(self.ocr_dpi.get()), "psm": int(self.ocr_psm.get())}

    def start(self):
        if self.busy:
            return
        files = list(self.files[self.current])
        minimum = 2 if self.current == "merge" else 1
        if len(files) < minimum:
            messagebox.showwarning("Faltan archivos", f"Selecciona al menos {minimum} archivo(s).")
            return
        if not self.folder.get().strip():
            messagebox.showwarning("Carpeta de salida", "Selecciona una carpeta para los resultados.")
            return
        try:
            params = self.parameters()
        except ValueError:
            messagebox.showwarning("Configuración", "Comprueba que las cantidades y dimensiones sean números enteros.")
            return
        if self.current == "compress" and params["mode"] == "raster":
            if not messagebox.askyesno("Compresión por imagen", "Este formato crea un PDF basado en imágenes; se pierde texto seleccionable, enlaces, formularios y firmas. La calidad puede reducirse. El original se conserva. ¿Continuar?"):
                return
        directory = Path(self.folder.get().strip())
        self.outputs = []
        self.cancel_event.clear()
        self.set_busy(True)
        self.progress["value"] = 0
        self.status.config(text="Procesando localmente…")
        self.log_text("Iniciando operación. No se transmite ningún documento.")
        tool = self.current

        def progress(done, total, note):
            self.events.put(("progress", (done, total, note)))

        def worker():
            try:
                kwargs = {**params, "progress": progress, "cancel": self.cancel_event}
                function = {"merge": e.merge_pdfs, "split": e.split_pdf, "compress": e.compress_pdfs,
                            "convert": e.convert_images, "ocr": e.extract_text}[tool]
                result = function(files[0] if tool == "split" else files, directory, **kwargs)
                self.events.put(("done", result))
            except e.Cancelled as error:
                self.events.put(("cancelled", str(error)))
            except Exception as error:
                self.events.put(("error", str(error) or type(error).__name__))
        threading.Thread(target=worker, daemon=True).start()

    def cancel(self):
        self.cancel_event.set()
        self.cancel_btn.config(state="disabled")
        self.status.config(text="Cancelando; esperando el paso actual…")

    def poll_events(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == "progress":
                    done, total, note = data
                    self.progress["value"] = 100 * done / max(total, 1)
                    self.status.config(text=note)
                    self.log_text(note, True)
                else:
                    self.set_busy(False)
                    if kind == "done":
                        self.outputs = data
                        self.progress["value"] = 100
                        self.status.config(text=f"✓ Listo: {len(data)} archivo(s) generado(s).")
                        self.log_text("\n".join(f"Guardado: {p.name}" for p in data), True)
                        if not self.closing:
                            messagebox.showinfo("Proceso completado", f"Se generaron {len(data)} archivo(s) en:\n{self.folder.get()}")
                    elif kind == "cancelled":
                        self.status.config(text=data)
                        self.log_text(data + " Los resultados ya completados se conservan.", True)
                    else:
                        self.status.config(text="No se pudo finalizar la operación.")
                        self.log_text(str(data), True)
                        if not self.closing:
                            messagebox.showerror("Error de procesamiento", str(data) + "\n\nLos originales se conservan. Los resultados ya completados también.")
                    if self.closing:
                        self.destroy()
                        return
        except queue.Empty:
            pass
        self.after(90, self.poll_events)

    def close(self):
        if self.busy:
            if not messagebox.askyesno("Cerrar", "Hay una operación en curso. ¿Cancelar y cerrar cuando sea seguro?"):
                return
            self.closing = True
            self.cancel()
        else:
            self.destroy()


def launch():
    App().mainloop()
