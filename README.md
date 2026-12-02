# it-ops-toolkit

Health check de servidores Windows — CPU, memória, discos e serviços críticos — com relatório HTML e código de saída para automação.

![CI](https://github.com/Luca-css/it-ops-toolkit/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-00d4ff)

## Visão geral

`healthcheck.py` coleta métricas do servidor local via PowerShell/WMI, classifica cada verificação como **OK**, **WARN** ou **FAIL**, imprime o resultado no console e gera um relatório HTML. O processo termina com código **1** quando há ao menos uma falha, o que permite usá-lo em tarefas agendadas ou ferramentas de monitoramento.

Usa apenas a biblioteca padrão do Python.

## Funcionalidades

- Uso médio de CPU (`Win32_Processor.LoadPercentage`).
- Uso de memória física (`Win32_OperatingSystem`).
- Uso de cada disco local fixo (`Win32_LogicalDisk`, `DriveType=3`).
- Estado dos serviços críticos: `wuauserv`, `EventLog`, `Winmgmt`, `RpcSs`, `Lanmanserver`, `Dnscache`, `W32Time`.
- Relatório HTML `healthcheck_AAAAMMDD_HHMMSS.html` salvo ao lado do script e aberto automaticamente no navegador padrão.
- Código de saída `0` (sem falhas) ou `1` (há falhas).

## Como funciona

Cada verificação executa um comando PowerShell que devolve JSON; o resultado é avaliado por funções puras (`avaliar_cpu`, `avaliar_ram`, `avaliar_discos`, `avaliar_servicos`). Se a coleta falhar, a verificação é marcada como `WARN` com valor `N/A`.

| Verificação | WARN a partir de | FAIL a partir de |
|---|---|---|
| CPU | 75% | 90% |
| RAM | 75% | 85% |
| Disco (cada unidade) | 80% | 90% |
| Serviço crítico | — | qualquer estado diferente de *Running* |

Os limites ficam em constantes no topo do script (`LIMITE_*_PCT` e `AVISO_*_PCT`), assim como a lista `SERVICOS_CRITICOS`.

## Requisitos

- Python 3.10 ou superior
- Windows (Server ou desktop) com PowerShell 5.1+
- Permissão para consultar WMI e o estado dos serviços

## Instalação e uso

```powershell
git clone https://github.com/Luca-css/it-ops-toolkit.git
cd it-ops-toolkit

python healthcheck.py
echo $LASTEXITCODE   # 0 = sem falhas, 1 = há falhas
```

## Exemplo de saída

```text
  HEALTH CHECK — SRV-FILE01
  24/04/2026 10:30:00

  Verificando CPU...
  Verificando RAM...
  Verificando discos...
  Verificando serviços críticos...
  [✓] CPU: 23%  Limite: 90%
  [!] RAM: 78.4% usado  3.4 GB livre de 15.9 GB
  [✗] Disco C:: 92.1% usado  9.4 GB livre de 119.2 GB
  [✓] Disco D:: 41.0% usado  549.6 GB livre de 931.5 GB
  [✓] Serviço Dnscache: 4  Rodando
  [✓] Serviço EventLog: 4  Rodando
  [✓] Serviço Lanmanserver: 4  Rodando
  [✓] Serviço RpcSs: 4  Rodando
  [✓] Serviço W32Time: 4  Rodando
  [✓] Serviço Winmgmt: 4  Rodando
  [✗] Serviço wuauserv: 1  PARADO

  Relatório: C:\tools\it-ops-toolkit\healthcheck_20260424_103000.html
```

O valor numérico do serviço é o enum `ServiceControllerStatus` serializado pelo PowerShell (`4` = *Running*, `1` = *Stopped*).

## Testes

As chamadas ao PowerShell são simuladas, então a suíte roda em Linux ou Windows.

```bash
pip install pytest ruff
pytest
ruff check . && ruff format --check .
```

## Estrutura do projeto

```text
it-ops-toolkit/
├── healthcheck.py           # coleta, avaliação, relatório HTML e CLI
├── tests/
│   └── test_healthcheck.py
├── .github/workflows/ci.yml # lint + testes (Python 3.11 e 3.12)
├── pyproject.toml
├── LICENSE
└── README.md
```

## Aviso legal

Execute apenas em servidores que você administra ou para os quais possui autorização. O script é somente leitura: não altera serviços nem configurações.

## Licença

Distribuído sob a licença MIT. Consulte o arquivo [LICENSE](LICENSE).
