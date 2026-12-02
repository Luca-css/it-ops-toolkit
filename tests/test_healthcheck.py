import json
import subprocess

import pytest

import healthcheck as hc

GB = 1024**3


@pytest.mark.parametrize(
    ("pct", "esperado"),
    [(0, "OK"), (74.9, "OK"), (75, "WARN"), (89.9, "WARN"), (90, "FAIL"), (100, "FAIL")],
)
def test_classificar_limites_inclusivos(pct, esperado):
    assert hc.classificar(pct, 90, 75) == esperado


def test_avaliar_cpu():
    assert hc.avaliar_cpu(42).status == "OK"
    assert hc.avaliar_cpu(80).status == "WARN"
    r = hc.avaliar_cpu(95.4)
    assert (r.nome, r.status, r.valor, r.detalhe) == ("CPU", "FAIL", "95%", "Limite: 90%")


def test_avaliar_cpu_sem_dados():
    r = hc.avaliar_cpu(None)
    assert (r.status, r.valor, r.detalhe) == ("WARN", "N/A", "Não foi possível coletar")


def test_avaliar_ram_calcula_percentual_e_gb():
    # valores em KB, como retornados por Win32_OperatingSystem
    r = hc.avaliar_ram({"Total": 16 * 1024 * 1024, "Free": 2 * 1024 * 1024})
    assert r.status == "FAIL"  # 87.5% >= 85%
    assert r.valor == "87.5% usado"
    assert r.detalhe == "2.0 GB livre de 16.0 GB"


def test_avaliar_ram_ok_e_sem_dados():
    assert hc.avaliar_ram({"Total": 8 * 1024 * 1024, "Free": 6 * 1024 * 1024}).status == "OK"
    assert hc.avaliar_ram(None).valor == "N/A"
    assert hc.avaliar_ram({}).valor == "N/A"


def test_avaliar_discos_lista_e_ignora_sem_tamanho():
    dados = [
        {"DeviceID": "C:", "Size": 100 * GB, "FreeSpace": 5 * GB},
        {"DeviceID": "D:", "Size": 100 * GB, "FreeSpace": 15 * GB},
        {"DeviceID": "E:", "Size": 100 * GB, "FreeSpace": 50 * GB},
        {"DeviceID": "F:", "Size": None, "FreeSpace": None},
    ]
    resultados = hc.avaliar_discos(dados)
    assert [(r.nome, r.status) for r in resultados] == [
        ("Disco C:", "FAIL"),
        ("Disco D:", "WARN"),
        ("Disco E:", "OK"),
    ]
    assert resultados[0].detalhe == "5.0 GB livre de 100.0 GB"


def test_avaliar_discos_objeto_unico_e_vazio():
    unico = hc.avaliar_discos({"DeviceID": "C:", "Size": 10 * GB, "FreeSpace": 9 * GB})
    assert len(unico) == 1 and unico[0].valor == "10.0% usado"
    assert hc.avaliar_discos(None)[0].nome == "Disco"


@pytest.mark.parametrize(("status", "rodando"), [(4, True), ("Running", True), (1, False)])
def test_servico_rodando(status, rodando):
    assert hc.servico_rodando(status) is rodando


def test_avaliar_servicos():
    dados = [{"Name": "EventLog", "Status": 4}, {"Name": "W32Time", "Status": 1}]
    r = hc.avaliar_servicos(dados)
    assert [(c.nome, c.status, c.detalhe) for c in r] == [
        ("Serviço EventLog", "OK", "Rodando"),
        ("Serviço W32Time", "FAIL", "PARADO"),
    ]
    assert hc.avaliar_servicos({"Name": "RpcSs", "Status": "Running"})[0].status == "OK"
    assert hc.avaliar_servicos([])[0].nome == "Serviços"


def test_report_falhas_avisos_e_codigo_de_saida():
    report = hc.HealthReport("SRV01", "24/04/2026 10:00:00")
    report.checks = [
        hc.CheckResult("CPU", "OK", "10%"),
        hc.CheckResult("RAM", "WARN", "80% usado"),
    ]
    assert len(report.avisos) == 1 and report.falhas == []
    assert hc.codigo_saida(report) == 0
    report.checks.append(hc.CheckResult("Disco C:", "FAIL", "95% usado"))
    assert hc.codigo_saida(report) == 1


def test_gerar_html_resumo_e_escape():
    report = hc.HealthReport("SRV<01>", "24/04/2026 10:00:00")
    report.checks = [
        hc.CheckResult("CPU", "FAIL", "95%", "Limite: 90%"),
        hc.CheckResult("Serviço <x>", "OK", "4", "Rodando"),
    ]
    html = hc.gerar_html(report)
    assert "1 falha(s), 0 aviso(s)" in html
    assert "Health Check — SRV&lt;01&gt;" in html
    assert "Serviço &lt;x&gt;" in html
    assert "<x>" not in html


def test_run_ps_parseia_json(monkeypatch):
    def fake_run(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({"a": 1}), stderr="")

    monkeypatch.setattr(hc.subprocess, "run", fake_run)
    assert hc._run_ps("qualquer") == {"a": 1}


def test_run_ps_falha_retorna_none(monkeypatch):
    def fake_run(cmd, **kwargs):
        raise FileNotFoundError("powershell")

    monkeypatch.setattr(hc.subprocess, "run", fake_run)
    assert hc._run_ps("qualquer") is None
    assert hc.check_cpu().valor == "N/A"


def test_checks_usam_saida_do_powershell(monkeypatch):
    respostas = {
        "Win32_Processor": 12,
        "Win32_OperatingSystem": {"Total": 8 * 1024 * 1024, "Free": 4 * 1024 * 1024},
        "Win32_LogicalDisk": [{"DeviceID": "C:", "Size": 100 * GB, "FreeSpace": 60 * GB}],
        "Get-Service": [{"Name": n, "Status": 4} for n in hc.SERVICOS_CRITICOS],
    }

    def fake_run_ps(script, timeout=30):
        return next(v for k, v in respostas.items() if k in script)

    monkeypatch.setattr(hc, "_run_ps", fake_run_ps)
    assert hc.check_cpu().status == "OK"
    assert hc.check_ram().valor == "50.0% usado"
    assert hc.check_discos()[0].nome == "Disco C:"
    servicos = hc.check_servicos()
    assert len(servicos) == len(hc.SERVICOS_CRITICOS)
    assert all(s.status == "OK" for s in servicos)


def test_main_gera_relatorio(monkeypatch, tmp_path):
    monkeypatch.setattr(hc, "__file__", str(tmp_path / "healthcheck.py"))
    monkeypatch.setattr(hc, "check_cpu", lambda: hc.CheckResult("CPU", "OK", "5%"))
    monkeypatch.setattr(hc, "check_ram", lambda: hc.CheckResult("RAM", "OK", "40% usado"))
    monkeypatch.setattr(hc, "check_discos", lambda: [hc.CheckResult("Disco C:", "FAIL", "95%")])
    monkeypatch.setattr(hc, "check_servicos", lambda: [])
    assert hc.main() == 1
    relatorios = list(tmp_path.glob("healthcheck_*.html"))
    assert len(relatorios) == 1
