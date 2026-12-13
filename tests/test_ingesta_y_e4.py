import os
import sys
import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from services.web_erp.main import app
from services.web_erp import analytics_engine as ae

client = TestClient(app)


def test_health_and_web_ui():
    res_h = client.get("/health")
    assert res_h.status_code == 200
    assert res_h.json()["status"] == "ok"

    res_ui = client.get("/")
    assert res_ui.status_code == 200
    assert "Autolavado Expréss La Estancia" in res_ui.text


def test_ingesta_rechaza_datos_imposibles():
    # Precio negativo
    r1 = client.post("/api/ventas", json={"tipo_servicio": "Carro - Servicio Normal", "precio": -50, "hora": 12})
    assert r1.status_code == 400

    # Fecha futura
    r2 = client.post("/api/ventas", json={"tipo_servicio": "Taxi", "precio": 70, "fecha": "2099-12-31", "hora": 12})
    assert r2.status_code == 400

    # Hora inválida
    r3 = client.post("/api/ventas", json={"tipo_servicio": "Taxi", "precio": 70, "hora": 28})
    assert r3.status_code == 400


def test_dashboard_pronostico_clasificador_y_e4():
    d = client.get("/api/dashboard").json()
    assert d["empty"] is False
    assert d["kpis"]["total_autos"] > 500
    assert len(d["fft_ciclos"]) >= 1
    assert d["ols_num_vs_sklearn"]["max_diff_numpy_vs_sklearn"] < 1e-6

    p = client.get("/api/pronostico?dias=7").json()
    assert len(p["pronostico"]) == 7

    c = client.post("/api/clasificar", json={"dia_semana": 5, "hora": 13, "es_quincena": 1}).json()
    assert "prediccion" in c
    assert len(c["comparativa_modelos"]) >= 2

    e4 = ae.compute_e4_advanced_analytics()
    assert len(e4["backtesting"]["reales"]) == 14
    assert len(e4["markov"]["matriz_transicion"]) == 3
