# Especificações Técnicas - Divisor de Arquivos Mbox
# Última modificação: 09/12/2026

## 1. Visão Geral e Arquitetura
- **Escopo:** Escopo Único (raiz do projeto), composto por um utilitário desktop com interface de linha de comando (`dividir_mbox.py`) e interface gráfica (`dividir_mbox_gui.py`) que compartilham o mesmo núcleo de processamento, além do ícone da aplicação em `assets/dividir_mbox.ico`.
- **Stack e Dependências:**
  - Python 3 (testado em Python 3.14) utilizando apenas a biblioteca padrão (`argparse`, `contextlib`, `email`, `pathlib`, `queue`, `threading`, `tkinter`, `traceback`).
  - Empacotamento opcional para Windows standalone via `PyInstaller` (`--onefile --windowed --icon=assets/dividir_mbox.ico --add-data "assets/dividir_mbox.ico;assets"`).

## 3. Regras de Negócio e Contratos de Dados
- **Tabelas do Banco Utilizadas:** Não aplicável (o sistema opera exclusivamente sobre arquivos locais em formato mbox, sem SGBD).
- **Invariantes de Leitura e Parsing Mbox:**
  - A leitura do arquivo de entrada ocorre em streaming binário (`open(..., "rb")`), delimitando mensagens por linhas iniciadas com `b"From "` (compatível com formato mboxo/mboxrd usado por clientes como Thunderbird, inclusive arquivos sem extensão como `Inbox`, `Sent` e `Archives`).
  - Cabeçalhos são extraídos sem reescrever o payload original usando `BytesParser(policy=policy.compat32)`.
  - Cada mensagem é gravada exatamente como lida (`open(..., "ab")`), garantindo terminação por `\n` ao final do bloco.
- **Classificação por Período:**
  - O cabeçalho `Date` é interpretado via `email.utils.parsedate_to_datetime`.
  - Modos válidos (`ModoDivisao`): `"ano"` (`AAAA`) e `"ano_mes"` (`AAAA-MM`).
  - Mensagens sem cabeçalho `Date` são direcionadas ao grupo `"sem_data"`.
  - Mensagens com `Date` ausente de data válida ou malformado (`None` ou `(TypeError, ValueError, IndexError, OverflowError)`) são direcionadas ao grupo `"erro_data"`.
- **Nomenclatura de Saída:**
  - Os arquivos gerados ficam no mesmo diretório do arquivo de entrada.
  - Quando há extensão (ex.: `arquivo.mbox`), gera `arquivo_<periodo>.mbox`; quando não há extensão (ex.: `Inbox`), gera `Inbox_<periodo>`.
  - Reexecuções no mesmo diretório anexam (`"ab"`) mensagens aos arquivos de saída existentes.
- **Contrato CLI (`dividir_mbox.py`):**
  - `arquivo` (posicional opcional) e `-m`/`--modo` (`ano` | `ano_mes`).
  - Com `arquivo` informado: execução não interativa, padrão `ano` se `--modo` for omitido.
  - Sem `arquivo`: fallback interativo via `input()` para seleção de arquivo e modo.
  - Exit codes: `0` sucesso, `1` erro de validação ou E/S (`stderr`), `130` cancelamento pelo usuário (`KeyboardInterrupt`/`EOFError`).

## 4. Requisitos Não Funcionais (NFRs)
- **Portabilidade:** Compatível com Windows e Linux na versão CLI; GUI Tkinter voltada para desktop Windows (incluindo `.exe` standalone sem Python instalado). Sem caminhos absolutos hardcoded no código-fonte.
- **Dependências Enxutas:** Zero dependências externas em runtime.
- **Responsividade da GUI:** O processamento ocorre em `threading.Thread(..., daemon=True)` comunicando logs, progresso (a cada 100 mensagens), conclusão e erros via `queue.Queue` para a thread principal Tkinter.
- **Gerenciamento de Recursos:** Descritores de arquivo de saída são gerenciados por `contextlib.ExitStack` com `flush()` explícito antes do fechamento. Observação operacional no Windows: manter um handle aberto por período pode atingir o limite de 512 descritores simultâneos do CRT caso um único arquivo possua centenas de períodos distintos (ex.: >42 anos em modo `ano_mes`).

## 5. Governança LGPD e Segurança
- **Categorias de Dados Tratados (em runtime):** Arquivos mbox manipulados localmente pelo usuário podem conter dados pessoais (PII) como endereços de e-mail, nomes, cabeçalhos de roteamento, corpo de mensagens e anexos. O aplicativo não envia telemetria nem armazena dados fora dos arquivos de saída escolhidos pelo usuário.
- **Anonimização Documental:** Documentação, histórico e exemplos não devem conter nomes reais de clientes, endereços de e-mail, anexos ou caminhos com nomes reais de usuários do sistema operacional.
- **Regras `.gitignore`:** Bloqueia arquivos mbox com e sem extensão (`*.mbox`, `Inbox*`, `Sent*`, `Archives*`, `Drafts*`, `Trash*`), arquivos de ambiente/chaves (`.env*`, `*.pem`, `*.key`, `*.pfx`, `secrets.*`, `credentials.*`), bancos/dumps (`*.sqlite`, `*.db`, `*.bak`, `*.dump`, `dumps/*.sql`), extrações em pastas de dados/saída e `*.log` (preservando `!logs/HISTORICO_SESSAO.md` e `!logs/archive/*.md`).
- **Cuidados Operacionais:** Fechar o Thunderbird antes de processar arquivos do perfil e trabalhar sempre sobre cópia com backup; erros `Errno 22` em Windows podem indicar bloqueio por antivírus ao detectar malware em anexo armazenado no mbox.

## 6. Configurações de Ambiente
- Nenhuma variável de ambiente ou arquivo `.env` é exigido para execução ou build.
- Comando opcional de empacotamento GUI Windows: `py -m PyInstaller --onefile --windowed --clean --icon=assets/dividir_mbox.ico --add-data "assets/dividir_mbox.ico;assets" dividir_mbox_gui.py`.
