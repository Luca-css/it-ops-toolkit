"""
Health check de servidores Windows — CPU, RAM, disco, serviços críticos.
Gera relatório HTML e retorna código de saída != 0 se houver falhas.
"""

import subprocess
import json
import sys
import os
from datetime import datetime
from dataclasses import dataclass, field
from typing import List


LIMITE_CPU_PCT    = 90
LIMITE_RAM_PCT    = 85
LIMITE_DISCO_PCT  = 90

SERVICOS_CRITICOS = [
    "wuauserv", "EventLog", "Winmgmt", "RpcSs",
    "Lanmanserver", "Dnscache", "W32Time",
]


@dataclass
class CheckResult:
    nome:    str
    status:  str   # OK | WARN | FAIL
    valor:   str
    detalhe: str = ""


@dataclass
class HealthReport:
    hostname:  str
    gerado_em: str
    checks:    List[CheckResult] = field(default_factory=list)

    @property
    def falhas(self) -> List[CheckResult]:
        return [c for c in self.checks if c.status == "FAIL"]

    @property
    def avisos(self) -> List[CheckResult]:
        return [c for c in self.checks if c.status == "WARN"]


def _run_ps(script: str, timeout: int = 30) -> dict | list | None:
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True, text=True, timeout=timeout
        )
        return json.loads(r.stdout.strip())
    except Exception:
        return None


def check_cpu() -> CheckResult:
    dados = _run_ps("Get-WmiObject Win32_Processor | Measure-Object -Property LoadPercentage -Average | Select-Object -ExpandProperty Average | ConvertTo-Json")
    if dados is None:
        return CheckResult("CPU", "WARN", "N/A", "Não foi possível coletar")
    pct = float(dados)
    status = "FAIL" if pct >= LIMITE_CPU_PCT else "WARN" if pct >= 75 else "OK"
    return CheckResult("CPU", status, f"{pct:.0f}%", f"Limite: {LIMITE_CPU_PCT}%")


def check_ram() -> CheckResult:
    script = """
$os = Get-WmiObject Win32_OperatingSystem
@{ Total = $os.TotalVisibleMemorySize; Free = $os.FreePhysicalMemory } | ConvertTo-Json
"""
    dados = _run_ps(script)
    if not dados:
        return CheckResult("RAM", "WARN", "N/A", "Não foi possível coletar")
    total = int(dados["Total"])
    livre = int(dados["Free"])
    usado_pct = round((1 - livre / total) * 100, 1)
    total_gb  = round(total / 1024 / 1024, 1)
    livre_gb  = round(livre / 1024 / 1024, 1)
    status = "FAIL" if usado_pct >= LIMITE_RAM_PCT else "WARN" if usado_pct >= 75 else "OK"
    return CheckResult("RAM", status, f"{usado_pct}% usado", f"{livre_gb} GB livre de {total_gb} GB")


def check_discos() -> List[CheckResult]:
    script = "Get-WmiObject Win32_LogicalDisk -Filter \"DriveType=3\" | Select-Object DeviceID,Size,FreeSpace | ConvertTo-Json"
    dados = _run_ps(script)
    if not dados:
        return [CheckResult("Disco", "WARN", "N/A", "Não foi possível coletar")]
    if isinstance(dados, dict):
        dados = [dados]
    resultados = []
    for d in dados:
        if not d.get("Size"):
            continue
        total = int(d["Size"])
        livre = int(d["FreeSpace"])
        usado_pct = round((1 - livre / total) * 100, 1)
        total_gb  = round(total / 1024**3, 1)
        livre_gb  = round(livre / 1024**3, 1)
        status = "FAIL" if usado_pct >= LIMITE_DISCO_PCT else "WARN" if usado_pct >= 80 else "OK"
        resultados.append(CheckResult(
            f"Disco {d['DeviceID']}", status,
            f"{usado_pct}% usado",
            f"{livre_gb} GB livre de {total_gb} GB"
        ))
    return resultados


def check_servicos() -> List[CheckResult]:
    nomes = "','".join(SERVICOS_CRITICOS)
    script = f"Get-Service -Name '{nomes}' -ErrorAction SilentlyContinue | Select-Object Name,Status | ConvertTo-Json"
    dados = _run_ps(script)
    if not dados:
        return [CheckResult("Serviços", "WARN", "N/A", "Não foi possível coletar")]
    if isinstance(dados, dict):
        dados = [dados]
    return [
        CheckResult(
            f"Serviço {s['Name']}",
            "OK" if str(s["Status"]) in ("4", "Running") else "FAIL",
            str(s["Status"]),
            "Rodando" if str(s["Status"]) in ("4", "Running") else "PARADO"
        )
        for s in dados
    ]


def gerar_html(report: HealthReport) -> str:
    cor = {"OK": "#2e7d32", "WARN": "#e65100", "FAIL": "#c62828"}
    bg  = {"OK": "#c8e6c9", "WARN": "#ffe0b2", "FAIL": "#ffcdd2"}

    linhas = ""
    for c in report.checks:
        linhas += f"""
        <tr>
          <td>{c.nome}</td>
          <td><span style='background:{bg[c.status]};color:{cor[c.status]};
              padding:2px 10px;border-radius:20px;font-weight:600;font-size:.8rem'>{c.status}</span></td>
          <td>{c.valor}</td>
          <td style='color:#666'>{c.detalhe}</td>
        </tr>"""

    resumo_cor = "#c62828" if report.falhas else "#e65100" if report.avisos else "#2e7d32"
    resumo_txt = f"{len(report.falhas)} falha(s), {len(report.avisos)} aviso(s)"

    return f"""<!DOCTYPE html><html lang="pt-BR">
<head><meta charset="UTF-8"><title>Health Check — {report.hostname}</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:'Segoe UI',sans-serif;background:#f0f2f5;color:#333}}
header{{background:linear-gradient(135deg,#1a237e,#283593);color:#fff;padding:24px 32px}}
header h1{{font-size:1.5rem}}header p{{opacity:.75;margin-top:4px;font-size:.85rem}}
.container{{max-width:900px;margin:28px auto;padding:0 16px}}
.card{{background:#fff;border-radius:10px;padding:20px 24px;box-shadow:0 2px 8px rgba(0,0,0,.08)}}
.resumo{{font-size:1.1rem;font-weight:600;color:{resumo_cor};margin-bottom:20px}}
table{{width:100%;border-collapse:collapse;font-size:.85rem}}
th{{background:#e8eaf6;text-align:left;padding:9px 12px;color:#3949ab}}
td{{padding:8px 12px;border-bottom:1px solid #f0f0f0}}
tr:hover td{{background:#fafafa}}
footer{{text-align:center;padding:20px;color:#999;font-size:.8rem}}
</style></head>
<body>
<header>
  <h1>Health Check — {report.hostname}</h1>
  <p>Gerado em: <strong>{report.gerado_em}</strong></p>
</header>
<div class="container">
  <div class="card">
    <p class="resumo">{resumo_txt}</p>
    <table>
      <thead><tr><th>Verificação</th><th>Status</th><th>Valor</th><th>Detalhe</th></tr></thead>
      <tbody>{linhas}</tbody>
    </table>
  </div>
</div>
<footer>IT Ops Toolkit · github.com/Luca-css/it-ops-toolkit · {report.gerado_em}</footer>
</body></html>"""


def main() -> int:
    hostname  = os.environ.get("COMPUTERNAME", "servidor")
    gerado_em = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    print(f"\n  HEALTH CHECK — {hostname}")
    print(f"  {gerado_em}\n")

    report = HealthReport(hostname=hostname, gerado_em=gerado_em)

    print("  Verificando CPU...")
    report.checks.append(check_cpu())

    print("  Verificando RAM...")
    report.checks.append(check_ram())

    print("  Verificando discos...")
    report.checks.extend(check_discos())

    print("  Verificando serviços críticos...")
    report.checks.extend(check_servicos())

    for c in report.checks:
        simbolo = "✓" if c.status == "OK" else "!" if c.status == "WARN" else "✗"
        print(f"  [{simbolo}] {c.nome}: {c.valor}  {c.detalhe}")

    saida = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         f"healthcheck_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    with open(saida, "w", encoding="utf-8") as f:
        f.write(gerar_html(report))

    print(f"\n  Relatório: {saida}")

    try:
        os.startfile(saida)
    except Exception:
        pass

    return 1 if report.falhas else 0


if __name__ == "__main__":
    if sys.platform != "win32":
        print("[AVISO] Este script foi feito para Windows.")
    sys.exit(main())
