import json
import sys
import tkinter as tk
from tkinter import ttk, messagebox

from compiler import JSON_INPUT, compile_rom, policy, save_atomic, validate


def is_risky(english_text):
    text = english_text.strip()
    if not text:
        return False
    alpha_count = sum(1 for c in text if c.isalpha())
    ratio = alpha_count / len(text)
    if ratio < 0.5:
        # Majoritariamente dígitos/símbolos -> provável dado binário/gráfico
        return True
    if " " not in text and text.isupper() and len(text) <= 16 and alpha_count == len(text):
        # Palavra única, toda maiúscula, sem espaço -> provável nome próprio
        return True
    return False


def load_items():
    blocks = json.loads(JSON_INPUT.read_text(encoding="utf-8"))
    return blocks, [item for block in blocks for item in block["items"]]


def save_json(blocks):
    data = json.dumps(blocks, ensure_ascii=False, indent=2).encode("utf-8")
    save_atomic(JSON_INPUT, data)


class TranslatorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Starflight - Editor de Tradução")
        self.geometry("1150x760")
        self.minsize(980, 640)

        self.blocks = []
        self.items = []
        self.filtered_indices = []
        self.dirty = False

        self._build_ui()
        self._load_data()
        self.protocol("WM_DELETE_WINDOW", self._close)

    # -- construção da interface -----------------------------------------
    def _build_ui(self):
        toolbar = ttk.Frame(self)
        toolbar.pack(side="top", fill="x", padx=8, pady=6)

        ttk.Label(toolbar, text="Buscar:").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self._apply_filter())
        search_entry = ttk.Entry(toolbar, textvariable=self.search_var, width=30)
        search_entry.pack(side="left", padx=(4, 12))

        ttk.Label(toolbar, text="Filtro:").pack(side="left")
        self.filter_var = tk.StringVar(value="Todos")
        filter_box = ttk.Combobox(
            toolbar, textvariable=self.filter_var, state="readonly", width=22,
            values=["Todos", "Iguais ao original", "Revisar (risco)", "Protegidos"]
        )
        filter_box.pack(side="left", padx=(4, 12))
        filter_box.bind("<<ComboboxSelected>>", lambda e: self._apply_filter())

        ttk.Button(toolbar, text="Salvar tudo (JSON)", command=self._save_all).pack(side="right", padx=4)
        ttk.Button(toolbar, text="Compilar ROM", command=self._compile).pack(side="right", padx=4)

        self.status_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.status_var, foreground="#555").pack(side="top", anchor="w", padx=10)

        # --- painel principal: lista + detalhe ---
        paned = ttk.PanedWindow(self, orient="vertical")
        paned.pack(side="top", fill="both", expand=True, padx=8, pady=4)

        list_frame = ttk.Frame(paned)
        paned.add(list_frame, weight=3)

        columns = ("offset", "english", "portuguese", "flag")
        self.tree = ttk.Treeview(list_frame, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("offset", text="Offset")
        self.tree.heading("english", text="Inglês")
        self.tree.heading("portuguese", text="Português")
        self.tree.heading("flag", text="Aviso")
        self.tree.column("offset", width=90, anchor="w")
        self.tree.column("english", width=380, anchor="w")
        self.tree.column("portuguese", width=380, anchor="w")
        self.tree.column("flag", width=140, anchor="w")

        vsb = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.tag_configure("risky", background="#fff2cc")
        self.tree.tag_configure("untranslated", foreground="#888888")
        self.tree.tag_configure("locked", background="#f5c6c6")

        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        # --- painel de edição ---
        detail_frame = ttk.Frame(paned)
        paned.add(detail_frame, weight=2)

        self.detail_flag_var = tk.StringVar(value="")
        ttk.Label(detail_frame, textvariable=self.detail_flag_var, foreground="#a05a00",
                  font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=4, pady=(4, 0))

        ttk.Label(detail_frame, text="Inglês (original, referência):").pack(anchor="w", padx=4, pady=(6, 0))
        self.english_text = tk.Text(detail_frame, height=5, wrap="word", state="disabled", bg="#f4f4f4")
        self.english_text.pack(fill="x", padx=4)

        ttk.Label(detail_frame, text="Português (editável):").pack(anchor="w", padx=4, pady=(8, 0))
        self.portuguese_text = tk.Text(detail_frame, height=6, wrap="word")


        btn_row = ttk.Frame(detail_frame)
        btn_row.pack(fill="x", padx=4, pady=6)
        ttk.Button(btn_row, text="Aplicar alteração a este item", command=self._apply_item_edit).pack(side="left")

        self.portuguese_text.pack(fill="both", expand=True, padx=4)
        self.current_index = None  # índice em self.items do item selecionado

    # -- dados ---------------------------------------------------------
    def _load_data(self):
        try:
            self.blocks, self.items = load_items()
            self.locked_offsets = {item["offset"] for b in self.blocks for item in b["items"]
                                   if policy(b, item) == "preserve"}
            self.modes = [policy(b, i) for b in self.blocks for i in b["items"]]
        except Exception as exc:
            messagebox.showerror("Erro ao carregar", str(exc))
            self.items = []
            self.blocks = []
            self.locked_offsets = set()
        self._apply_filter()
        self._update_status()

    def _update_status(self):
        total = len(self.items)
        untranslated = sum(1 for it in self.items if it["portuguese"] == it["english"])
        risky = sum(1 for it in self.items if is_risky(it["english"]))
        locked = sum(1 for it in self.items if it["offset"] in self.locked_offsets)
        self.status_var.set(
            f"{total} textos no total  |  {untranslated} iguais ao original  |  "
            f"{risky} sinalizados para revisão (nomes próprios / dados binários)  |  "
            f"{locked} protegidos"
        )

    # -- filtro / listagem ----------------------------------------------
    def _apply_filter(self):
        query = self.search_var.get().strip().lower()
        mode = self.filter_var.get()

        self.tree.delete(*self.tree.get_children())
        self.filtered_indices = []

        for idx, item in enumerate(self.items):
            en = item["english"]
            pt = item["portuguese"]

            locked = item["offset"] in self.locked_offsets

            if mode == "Iguais ao original" and pt != en:
                continue
            if mode == "Revisar (risco)" and not is_risky(en):
                continue
            if mode == "Protegidos" and not locked:
                continue

            if query and query not in en.lower() and query not in pt.lower():
                continue

            risky = is_risky(en)
            tags = []
            if locked:
                tags.append("locked")
            elif risky:
                tags.append("risky")
            if pt == en:
                tags.append("untranslated")

            preview_en = en if len(en) <= 80 else en[:77] + "..."
            preview_pt = pt if len(pt) <= 80 else pt[:77] + "..."
            if locked:
                flag_text = "protegido"
            elif risky:
                flag_text = "revisar (nome/dado)"
            else:
                flag_text = ""

            self.tree.insert(
                "", "end", iid=str(idx),
                values=(item["offset_hex"], preview_en, preview_pt, flag_text),
                tags=tags,
            )
            self.filtered_indices.append(idx)

    # -- seleção / edição -------------------------------------------------
    def _on_select(self, event):
        selection = self.tree.selection()
        if not selection:
            return
        idx = int(selection[0])
        self.current_index = idx
        item = self.items[idx]

        self.english_text.configure(state="normal")
        self.english_text.delete("1.0", "end")
        self.english_text.insert("1.0", item["english"])
        self.english_text.configure(state="disabled")

        self.portuguese_text.configure(state="normal")
        self.portuguese_text.delete("1.0", "end")
        self.portuguese_text.insert("1.0", item["portuguese"])

        mode = self.modes[idx]
        if mode == "preserve":
            self.portuguese_text.configure(state="disabled")
            self.detail_flag_var.set("Item protegido. Os dados originais serão mantidos.")
        elif mode in ("fixed", "compact") or item.get("table_entry"):
            limit = item.get("max_length", len(item["english"]))
            self.detail_flag_var.set(f"Limite de {limit} caracteres. Preserve controles e use maiúsculas sem acentos.")
        else:
            self.detail_flag_var.set("Texto realocável. Preserve controles e use maiúsculas sem acentos.")

    def _apply_item_edit(self):
        idx = self.current_index
        if idx is None or self.modes[idx] == "preserve":
            return True
        text = self.portuguese_text.get("1.0", "end-1c")
        item = self.items[idx]
        if text == item["portuguese"]:
            return True
        try:
            validate(item, self.modes[idx], text)
        except ValueError as exc:
            messagebox.showerror("Confira o texto", str(exc))
            return False
        item["portuguese"] = text
        self.dirty = True
        self._apply_filter()
        self._update_status()
        self.status_var.set(self.status_var.get() + "   (alteração não salva)")
        return True

    def _save_all(self):
        if not self.blocks or not self._apply_item_edit():
            return False
        try:
            save_json(self.blocks)
        except OSError as exc:
            messagebox.showerror("Erro ao salvar", str(exc))
            return False
        self.dirty = False
        self._update_status()
        return True

    def _close(self):
        if self.dirty or (self.current_index is not None and
                          self.portuguese_text.get("1.0", "end-1c") != self.items[self.current_index]["portuguese"]):
            answer = messagebox.askyesnocancel("Sair", "Salvar as mudanças antes de sair?")
            if answer is None or (answer and not self._save_all()):
                return
        self.destroy()

    def _compile(self):
        if not self._apply_item_edit():
            return
        if self.dirty and (not messagebox.askyesno("Compilar", "Salvar alterações e compilar agora?")
                           or not self._save_all()):
            return
        lines = []
        try:
            compile_rom(lines.append)
        except Exception as exc:
            messagebox.showerror("Erro ao compilar", str(exc))
            return
        messagebox.showinfo("ROM compilada", "\n".join(lines))


def main():
    if sys.argv[1:] == ["--compilar"]:
        try:
            compile_rom(lambda _: None)
        except (OSError, ValueError, KeyError):
            raise SystemExit(1)
        return
    app = TranslatorApp()
    app.mainloop()


if __name__ == "__main__":
    main()
