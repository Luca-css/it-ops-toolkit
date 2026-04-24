# IT Ops Toolkit

Coleção de scripts para operações de TI N2/N3: inventário de hardware/software, health check de servidores, limpeza de disco e relatórios de infraestrutura.

## Scripts

| Script | Descrição |
|--------|-----------|
| `inventory.py` | Coleta inventário completo via WMI (CPU, RAM, disco, software) |
| `healthcheck.py` | Health check de serviços críticos e uso de recursos |
| `disk_cleanup.ps1` | Limpeza automatizada de temporários e logs antigos |
| `patch_report.ps1` | Relatório de patches/atualizações pendentes |
| `service_monitor.py` | Monitora serviços Windows e reinicia automaticamente |

## Uso

```bash
# Inventário completo
python inventory.py --output inventario.html

# Health check com alertas
python healthcheck.py --email ops@empresa.com.br

# Limpeza de disco
powershell .\disk_cleanup.ps1 -DaysOld 30 -DryRun
```

## Requisitos

- Python 3.8+
- `wmi` (Windows) ou `psutil` (multiplataforma)
- PowerShell 5.1+ para scripts .ps1

## Instalação

```bash
pip install -r requirements.txt
```
