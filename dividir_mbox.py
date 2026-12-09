from __future__ import annotations

import argparse
import contextlib
import email.utils
import sys
from collections import defaultdict
from collections.abc import Callable, Iterator
from email import policy
from email.message import Message
from email.parser import BytesParser
from pathlib import Path
from typing import IO, Literal

ModoDivisao = Literal["ano", "ano_mes"]
EventoCallback = Callable[[str, str], None]


def iterar_mensagens_mbox(caminho_entrada: Path) -> Iterator[bytes]:
    """Itera mensagens brutas de um arquivo mbox por separadores ``From ``."""
    buffer: bytearray | None = None
    encontrou_primeira_mensagem = False

    with open(caminho_entrada, "rb") as arquivo:
        for linha in arquivo:
            if linha.startswith(b"From "):
                if encontrou_primeira_mensagem and buffer:
                    yield bytes(buffer)

                encontrou_primeira_mensagem = True
                buffer = bytearray()
                buffer.extend(linha)
                continue

            if encontrou_primeira_mensagem and buffer is not None:
                buffer.extend(linha)

    if encontrou_primeira_mensagem and buffer:
        yield bytes(buffer)


def obter_mensagem(raw_msg: bytes) -> Message:
    """Converte bytes brutos de uma mensagem mbox em ``email.message.Message``."""
    linhas = raw_msg.splitlines(keepends=True)
    if linhas and linhas[0].startswith(b"From "):
        raw_email = b"".join(linhas[1:])
    else:
        raw_email = raw_msg

    return BytesParser(policy=policy.compat32).parsebytes(raw_email)


def obter_periodo(msg: Message, modo_divisao: ModoDivisao) -> str:
    """Extrai a chave de período (``AAAA``, ``AAAA-MM``, ``sem_data`` ou ``erro_data``)."""
    try:
        data = msg.get("Date")
        if not data:
            return "sem_data"

        dt = email.utils.parsedate_to_datetime(data)
        if dt is None:
            return "erro_data"

        if modo_divisao == "ano_mes":
            return f"{dt.year:04d}-{dt.month:02d}"

        return f"{dt.year:04d}"
    except (TypeError, ValueError, IndexError, OverflowError):
        return "erro_data"


def obter_caminho_saida(caminho_entrada: Path, periodo: str) -> Path:
    """Calcula o caminho do arquivo de saída preservando extensão original quando houver."""
    sufixo = caminho_entrada.suffix
    nome_base = caminho_entrada.stem if sufixo else caminho_entrada.name
    return caminho_entrada.with_name(f"{nome_base}_{periodo}{sufixo}")


def dividir_mbox(
    caminho_entrada: Path,
    modo_divisao: ModoDivisao,
    enviar_evento: EventoCallback | None = None,
) -> dict[str, int]:
    """Divide um arquivo mbox por ano ou ano-mês, retornando a contagem por período."""
    def emitir(tipo: str, mensagem: str) -> None:
        if enviar_evento is not None:
            enviar_evento(tipo, mensagem)

    arquivos: dict[str, IO[bytes]] = {}
    contadores: defaultdict[str, int] = defaultdict(int)

    emitir("log", f"Abrindo mbox: {caminho_entrada}")

    with contextlib.ExitStack() as stack:
        for i, raw_msg in enumerate(iterar_mensagens_mbox(caminho_entrada), start=1):
            msg = obter_mensagem(raw_msg)
            periodo = obter_periodo(msg, modo_divisao)

            if periodo not in arquivos:
                caminho_saida = obter_caminho_saida(caminho_entrada, periodo)
                arquivos[periodo] = stack.enter_context(open(caminho_saida, "ab"))
                emitir("log", f"Criando saida: {caminho_saida}")

            arquivos[periodo].write(raw_msg)
            if not raw_msg.endswith(b"\n"):
                arquivos[periodo].write(b"\n")

            contadores[periodo] += 1

            if i % 100 == 0:
                emitir("progresso", f"{i} mensagens processadas...")

        for arq in arquivos.values():
            arq.flush()

    emitir("log", "")
    emitir("log", "Resumo:")
    for periodo in sorted(contadores):
        emitir("log", f"{periodo}: {contadores[periodo]} mensagens")

    emitir("concluido", "Concluido.")
    return dict(contadores)


def criar_parser() -> argparse.ArgumentParser:
    """Cria o parser de linha de comando para execução CLI ou interativa."""
    parser = argparse.ArgumentParser(
        description="Divide um arquivo mbox por ano ou ano-mes mantendo formato mbox."
    )
    parser.add_argument(
        "arquivo",
        nargs="?",
        type=Path,
        help="Caminho do arquivo mbox de entrada (opcional; sem valor usa modo interativo).",
    )
    parser.add_argument(
        "-m",
        "--modo",
        choices=("ano", "ano_mes"),
        default=None,
        help="Modo de divisao (padrao 'ano' quando arquivo for informado via CLI).",
    )
    return parser


def solicitar_arquivo_mbox() -> Path | None:
    """Solicita o caminho do arquivo mbox via entrada padrão no modo interativo."""
    entrada = input("Informe o caminho do arquivo mbox a dividir: ").strip().strip('"')
    if not entrada:
        print("Nenhum arquivo informado.", file=sys.stderr)
        return None

    caminho = Path(entrada).expanduser()
    if not caminho.is_file():
        print(f"Arquivo nao encontrado: {caminho}", file=sys.stderr)
        return None

    return caminho


def solicitar_modo_divisao() -> ModoDivisao:
    """Solicita o modo de divisão via entrada padrão no modo interativo."""
    while True:
        print("\nComo deseja dividir?")
        print("1 - Por ano")
        print("2 - Por ano-mes")

        opcao = input("Escolha 1 ou 2: ").strip()
        if opcao == "1":
            return "ano"
        if opcao == "2":
            return "ano_mes"

        print("Opcao invalida.", file=sys.stderr)


def _imprimir_evento_cli(tipo: str, mensagem: str) -> None:
    if tipo in {"log", "progresso", "concluido"}:
        prefixo = "\n" if tipo == "concluido" else ""
        print(f"{prefixo}{mensagem}")


def main(argv: list[str] | None = None) -> int:
    """Ponto de entrada CLI com suporte a argumentos ou fallback interativo."""
    parser = criar_parser()
    args = parser.parse_args(argv)

    try:
        if args.arquivo is not None:
            caminho_entrada = args.arquivo.expanduser()
            if not caminho_entrada.is_file():
                print(f"Arquivo nao encontrado: {caminho_entrada}", file=sys.stderr)
                return 1
            modo_divisao: ModoDivisao = args.modo or "ano"
        else:
            caminho_entrada_opt = solicitar_arquivo_mbox()
            if caminho_entrada_opt is None:
                return 1
            caminho_entrada = caminho_entrada_opt
            modo_divisao = args.modo or solicitar_modo_divisao()

        dividir_mbox(caminho_entrada, modo_divisao, enviar_evento=_imprimir_evento_cli)
    except (KeyboardInterrupt, EOFError):
        print("\nOperacao cancelada pelo usuario.", file=sys.stderr)
        return 130
    except OSError as exc:
        print(f"Erro de E/S ao processar mbox: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
