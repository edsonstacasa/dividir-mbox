from __future__ import annotations

import queue
import sys
import threading
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from dividir_mbox import ModoDivisao, dividir_mbox


def _obter_caminho_icone() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "assets" / "dividir_mbox.ico"


class DividirMboxApp(tk.Tk):
    """Interface gráfica Tkinter para seleção e divisão de arquivos mbox."""

    def __init__(self) -> None:
        super().__init__()

        self.title("Dividir mbox 1.1")
        caminho_icone = _obter_caminho_icone()
        if caminho_icone.is_file():
            try:
                self.iconbitmap(default=str(caminho_icone))
            except tk.TclError:
                pass
        self.geometry("760x520")
        self.minsize(680, 460)

        self.caminho_var = tk.StringVar()
        self.modo_var = tk.StringVar(value="ano")
        self.status_var = tk.StringVar(value="Selecione um arquivo mbox.")
        self.eventos: queue.Queue[tuple[str, str]] = queue.Queue()
        self.thread_processamento: threading.Thread | None = None

        self._criar_interface()
        self.after(100, self._processar_eventos)

    def _criar_interface(self) -> None:
        raiz = ttk.Frame(self, padding=16)
        raiz.pack(fill=tk.BOTH, expand=True)

        arquivo_frame = ttk.LabelFrame(raiz, text="Arquivo")
        arquivo_frame.pack(fill=tk.X)

        entrada = ttk.Entry(arquivo_frame, textvariable=self.caminho_var)
        entrada.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(12, 8), pady=12)

        self.botao_selecionar = ttk.Button(
            arquivo_frame,
            text="Selecionar",
            command=self._selecionar_arquivo,
        )
        self.botao_selecionar.pack(side=tk.RIGHT, padx=(0, 12), pady=12)

        modo_frame = ttk.LabelFrame(raiz, text="Divisao")
        modo_frame.pack(fill=tk.X, pady=(12, 0))

        ttk.Radiobutton(
            modo_frame,
            text="Por ano",
            variable=self.modo_var,
            value="ano",
        ).pack(side=tk.LEFT, padx=(12, 24), pady=12)

        ttk.Radiobutton(
            modo_frame,
            text="Por ano-mes",
            variable=self.modo_var,
            value="ano_mes",
        ).pack(side=tk.LEFT, padx=(0, 12), pady=12)

        acoes_frame = ttk.Frame(raiz)
        acoes_frame.pack(fill=tk.X, pady=(12, 0))

        self.botao_iniciar = ttk.Button(
            acoes_frame,
            text="Dividir mbox",
            command=self._iniciar_processamento,
        )
        self.botao_iniciar.pack(side=tk.LEFT)

        ttk.Label(acoes_frame, textvariable=self.status_var).pack(
            side=tk.LEFT,
            padx=(12, 0),
        )

        log_frame = ttk.LabelFrame(raiz, text="Log")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(12, 0))

        self.log_texto = tk.Text(log_frame, height=16, wrap=tk.WORD, state=tk.DISABLED)
        self.log_texto.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(12, 0), pady=12)

        rolagem = ttk.Scrollbar(log_frame, command=self.log_texto.yview)
        rolagem.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 12), pady=12)
        self.log_texto.configure(yscrollcommand=rolagem.set)

    def _selecionar_arquivo(self) -> None:
        caminho = filedialog.askopenfilename(
            title="Selecione o arquivo mbox",
            filetypes=[
                ("Arquivos mbox e Thunderbird", ("*.mbox", "*")),
                ("Todos os arquivos", "*.*"),
            ],
        )
        if caminho:
            self.caminho_var.set(caminho)
            self.status_var.set("Arquivo selecionado.")

    def _iniciar_processamento(self) -> None:
        texto = self.caminho_var.get().strip().strip('"')
        if not texto:
            messagebox.showerror("Arquivo invalido", "Selecione um arquivo mbox existente.")
            return

        caminho = Path(texto).expanduser().resolve()
        if not caminho.is_file():
            messagebox.showerror("Arquivo invalido", "Selecione um arquivo mbox existente.")
            return

        try:
            with open(caminho, "rb"):
                pass
        except OSError as exc:
            messagebox.showerror(
                "Erro ao abrir arquivo",
                f"Nao foi possivel ler o arquivo:\n{caminho}\n\n{exc}",
            )
            return

        modo_divisao: ModoDivisao = "ano_mes" if self.modo_var.get() == "ano_mes" else "ano"

        self._limpar_log()
        self._definir_processando(True)
        self.status_var.set("Processando...")

        self.thread_processamento = threading.Thread(
            target=self._executar_processamento,
            args=(caminho, modo_divisao),
            daemon=True,
        )
        self.thread_processamento.start()

    def _executar_processamento(self, caminho: Path, modo_divisao: ModoDivisao) -> None:
        try:
            dividir_mbox(caminho, modo_divisao, self._enviar_evento)
        except Exception as exc:
            detalhe = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
            self._enviar_evento("erro", detalhe)

    def _enviar_evento(self, tipo: str, mensagem: str) -> None:
        self.eventos.put((tipo, mensagem))

    def _processar_eventos(self) -> None:
        while True:
            try:
                tipo, mensagem = self.eventos.get_nowait()
            except queue.Empty:
                break

            if tipo == "log":
                self._adicionar_log(mensagem)
            elif tipo == "progresso":
                self.status_var.set(mensagem)
                self._adicionar_log(mensagem)
            elif tipo == "concluido":
                self.status_var.set(mensagem)
                self._adicionar_log(mensagem)
                self._definir_processando(False)
                messagebox.showinfo("Concluido", mensagem)
            elif tipo == "erro":
                self.status_var.set("Erro.")
                self._adicionar_log(f"Erro: {mensagem}")
                self._definir_processando(False)
                messagebox.showerror("Erro", mensagem)

        self.after(100, self._processar_eventos)

    def _adicionar_log(self, mensagem: str) -> None:
        self.log_texto.configure(state=tk.NORMAL)
        self.log_texto.insert(tk.END, f"{mensagem}\n")
        self.log_texto.see(tk.END)
        self.log_texto.configure(state=tk.DISABLED)

    def _limpar_log(self) -> None:
        self.log_texto.configure(state=tk.NORMAL)
        self.log_texto.delete("1.0", tk.END)
        self.log_texto.configure(state=tk.DISABLED)

    def _definir_processando(self, processando: bool) -> None:
        estado = tk.DISABLED if processando else tk.NORMAL
        self.botao_selecionar.configure(state=estado)
        self.botao_iniciar.configure(state=estado)


def main() -> None:
    """Inicia a aplicação gráfica Tkinter."""
    app = DividirMboxApp()
    app.mainloop()


if __name__ == "__main__":
    main()
