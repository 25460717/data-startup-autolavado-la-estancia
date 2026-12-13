"""
Motor Analítico y Predictivo en Tiempo Real - Autolavado Expréss La Estancia
Cubre E1 (KPIs, FFT), E2 (OLS NumPy vs sklearn, Descomposición, ADF, ACF/PACF),
E3 (SARIMA/ARIMA, Clasificadores) y E4 (Backtesting Walk-Forward, RNN NumPy, Cadena de Markov).
"""

import os
import sqlite3
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from scipy.fft import fft, fftfreq
from statsmodels.tsa.stattools import adfuller, acf, pacf
from statsmodels.tsa.seasonal import seasonal_decompose
from statsmodels.tsa.arima.model import ARIMA
from sklearn.linear_model import LinearRegression
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    mean_squared_error,
    mean_absolute_error,
    r2_score,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, "..", ".."))
DB_PATH = os.path.join(PROJECT_ROOT, "services", "tablero", "autolavado.db")


def get_db_conn():
    conn = sqlite3.connect(DB_PATH, timeout=30.0, check_same_thread=False)
    try:
        conn.execute("PRAGMA busy_timeout = 30000;")
        conn.execute("PRAGMA journal_mode = WAL;")
    except sqlite3.OperationalError:
        pass
    return conn


def load_clean_sales_df() -> pd.DataFrame:
    """Carga ventas válidas (no canceladas) directamente desde SQLite en tiempo real."""
    conn = get_db_conn()
    try:
        df = pd.read_sql_query(
            """
            SELECT id_ticket, fecha, dia_semana, hora, tipo_servicio, precio,
                   COALESCE(NULLIF(metodo_pago, ''), 'Efectivo') AS metodo_pago,
                   COALESCE(NULLIF(estado, ''), 'Pagado') AS estado,
                   COALESCE(notas_placa, '') AS notas_placa
            FROM ventas
            WHERE COALESCE(estado, 'Pagado') != 'Cancelado'
              AND precio > 0;
            """,
            conn,
        )
    except Exception:
        df = pd.read_sql_query(
            "SELECT id_ticket, fecha, dia_semana, hora, tipo_servicio, precio FROM ventas WHERE precio > 0;",
            conn,
        )
        df["metodo_pago"] = "Efectivo"
        df["estado"] = "Pagado"
        df["notas_placa"] = ""
    finally:
        conn.close()

    df["fecha_dt"] = pd.to_datetime(df["fecha"], format="mixed", errors="coerce")
    df = df.dropna(subset=["fecha_dt"]).reset_index(drop=True)
    df["hora_num"] = (
        df["hora"]
        .astype(str)
        .str.split(":")
        .str[0]
        .apply(lambda x: int(x) if str(x).isdigit() else 12)
        .clip(0, 23)
    )
    return df


def build_daily_series(df: pd.DataFrame) -> pd.DataFrame:
    """Agrupa ventas por día en serie continua sin huecos."""
    daily = (
        df.groupby("fecha_dt")
        .agg(autos=("precio", "count"), ingresos=("precio", "sum"))
        .sort_index()
    )
    full_idx = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
    daily = daily.reindex(full_idx, fill_value=0)
    daily.index.name = "fecha"
    return daily.reset_index()


def compute_dashboard_analytics() -> dict:
    """Calcula KPIs, 6+ gráficas, análisis espectral FFT y regresión OLS en vivo."""
    df = load_clean_sales_df()
    if df.empty:
        return {"empty": True}

    daily = build_daily_series(df)
    total_autos = int(len(df))
    ingresos_totales = float(df["precio"].sum())
    ticket_promedio = float(df["precio"].mean())
    servicio_estrella = str(df["tipo_servicio"].mode().iloc[0])

    # Variación última semana vs semana anterior
    ult_7 = float(daily["ingresos"].tail(7).sum())
    prev_7 = float(daily["ingresos"].iloc[-14:-7].sum()) if len(daily) >= 14 else ult_7
    var_sem_pct = round(((ult_7 - prev_7) / prev_7) * 100.0, 1) if prev_7 > 0 else 0.0

    # 1. Tendencia mensual (últimos 24 meses)
    df["ym"] = df["fecha_dt"].dt.to_period("M").astype(str)
    mensual = df.groupby("ym")["precio"].sum().tail(24).reset_index()

    # 2. Afluencia por día de la semana
    dias_orden = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    por_dia = df["dia_semana"].value_counts().reindex(dias_orden, fill_value=0)

    # 3. Horas pico
    por_hora = df["hora_num"].value_counts().sort_index()

    # 4. Ingresos por servicio (circular / barras)
    por_servicio = df.groupby("tipo_servicio")["precio"].sum().sort_values(ascending=False)

    # 5. Histograma de precios (distribución de ticket)
    hist_precios = df["precio"].value_counts().sort_index()

    # 6. Análisis espectral FFT sobre autos diarios
    y_fft = daily["autos"].values.astype(float) - np.mean(daily["autos"].values)
    n_fft = len(y_fft)
    yf = np.abs(fft(y_fft))[: n_fft // 2]
    xf = fftfreq(n_fft, 1)[: n_fft // 2]
    top_idx = np.argsort(yf)[::-1][:8]
    ciclos_fft = []
    for idx in top_idx:
        if xf[idx] > 0:
            periodo = round(float(1.0 / xf[idx]), 1)
            if 2.0 <= periodo <= 60.0:
                ciclos_fft.append({"periodo_dias": periodo, "amplitud": round(float(yf[idx]), 1)})
    ciclos_fft = ciclos_fft[:4]

    # 7. E2: Regresión OLS a mano con NumPy vs scikit-learn
    daily["t"] = np.arange(len(daily))
    daily["dia_sem"] = daily["fecha"].dt.dayofweek
    daily["es_quincena"] = daily["fecha"].dt.day.isin([14, 15, 16, 29, 30, 31, 1]).astype(int)
    X_raw = daily[["t", "dia_sem", "es_quincena"]].values
    y_reg = daily["autos"].values.astype(float)
    X_b = np.c_[np.ones((len(X_raw), 1)), X_raw]
    beta_manual = np.linalg.pinv(X_b.T @ X_b) @ X_b.T @ y_reg
    y_pred_manual = X_b @ beta_manual
    lr_sk = LinearRegression().fit(X_raw, y_reg)
    y_pred_sk = lr_sk.predict(X_raw)
    residuos = y_reg - y_pred_manual

    ols_metrics = {
        "mse": round(float(mean_squared_error(y_reg, y_pred_manual)), 2),
        "rmse": round(float(np.sqrt(mean_squared_error(y_reg, y_pred_manual))), 2),
        "mae": round(float(mean_absolute_error(y_reg, y_pred_manual)), 2),
        "r2": round(float(r2_score(y_reg, y_pred_manual)), 4),
        "max_diff_numpy_vs_sklearn": float(np.max(np.abs(y_pred_manual - y_pred_sk))),
        "residuo_medio": round(float(np.mean(residuos)), 4),
        "residuo_std": round(float(np.std(residuos)), 2),
    }

    # 8. Descomposición + ADF
    serie_tail = daily["autos"].tail(365).astype(float)
    adf_res = adfuller(serie_tail)
    decomp = seasonal_decompose(serie_tail, model="additive", period=7)

    return {
        "empty": False,
        "kpis": {
            "total_autos": total_autos,
            "ingresos_totales": round(ingresos_totales, 2),
            "ticket_promedio": round(ticket_promedio, 2),
            "servicio_estrella": servicio_estrella,
            "variacion_semanal_pct": var_sem_pct,
        },
        "mensual": {"labels": mensual["ym"].tolist(), "values": [round(float(v), 2) for v in mensual["precio"]]},
        "por_dia": {"labels": por_dia.index.tolist(), "values": [int(v) for v in por_dia.values]},
        "por_hora": {"labels": [f"{int(h):02d}:00" for h in por_hora.index], "values": [int(v) for v in por_hora.values]},
        "por_servicio": {"labels": por_servicio.index.tolist(), "values": [round(float(v), 2) for v in por_servicio.values]},
        "hist_precios": {"labels": [f"${int(p)}" for p in hist_precios.index], "values": [int(v) for v in hist_precios.values]},
        "fft_ciclos": ciclos_fft,
        "fft_espectro": {
            "frecuencias": [round(float(x), 4) for x in xf[1:60]],
            "amplitudes": [round(float(y), 1) for y in yf[1:60]],
        },
        "ols_num_vs_sklearn": ols_metrics,
        "serie_tiempo": {
            "adf_stat": round(float(adf_res[0]), 4),
            "adf_pvalue": float(adf_res[1]),
            "es_estacionaria": bool(adf_res[1] < 0.05),
            "ultimos_30_fechas": daily["fecha"].tail(30).dt.strftime("%Y-%m-%d").tolist(),
            "ultimos_30_autos": [int(v) for v in daily["autos"].tail(30)],
            "tendencia_30": [round(float(v), 1) if not np.isnan(v) else None for v in decomp.trend.tail(30)],
        },
    }


def forecast_arima(dias: int = 14) -> dict:
    """Pronóstico ARIMA(2,1,2) en vivo sobre los datos actuales de SQLite."""
    dias = max(7, min(30, dias))
    df = load_clean_sales_df()
    daily = build_daily_series(df)
    serie = daily["autos"].tail(365).astype(float)
    modelo = ARIMA(serie, order=(2, 1, 2)).fit()
    pred = modelo.get_forecast(steps=dias)
    media = pred.predicted_mean
    conf = pred.conf_int(alpha=0.05)

    ultima_fecha = daily["fecha"].max()
    resultados = []
    for i in range(dias):
        f_fut = (ultima_fecha + timedelta(days=i + 1)).strftime("%Y-%m-%d")
        resultados.append({
            "fecha": f_fut,
            "autos_estimados": max(0.0, round(float(media.iloc[i]), 1)),
            "limite_inferior": max(0.0, round(float(conf.iloc[i, 0]), 1)),
            "limite_superior": max(0.0, round(float(conf.iloc[i, 1]), 1)),
        })
    return {
        "modelo": "ARIMA(2,1,2)",
        "aic": round(float(modelo.aic), 2),
        "historico_fechas": daily["fecha"].tail(21).dt.strftime("%Y-%m-%d").tolist(),
        "historico_autos": [int(v) for v in daily["autos"].tail(21)],
        "pronostico": resultados,
    }


def classify_service(dia_semana: int, hora: int, es_quincena: int) -> dict:
    """Clasifica Servicio Detallado/Especial vs Básico usando datos reales."""
    df = load_clean_sales_df().tail(15000)
    df["dia_num"] = df["fecha_dt"].dt.dayofweek
    df["es_q"] = df["fecha_dt"].dt.day.isin([14, 15, 16, 29, 30, 31, 1]).astype(int)
    df["target"] = df["tipo_servicio"].str.contains("Detallado|Cuatrimoto|Can-Am", case=False, na=False).astype(int)

    X = df[["dia_num", "hora_num", "es_q"]].values
    y = df["target"].values
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

    modelos = {
        "NaiveBayes": GaussianNB().fit(X_tr, y_tr),
        "KNN": KNeighborsClassifier(n_neighbors=7).fit(X_tr, y_tr),
        "DecisionTree": DecisionTreeClassifier(max_depth=6, random_state=42).fit(X_tr, y_tr),
        "RandomForest": RandomForestClassifier(n_estimators=60, max_depth=6, random_state=42).fit(X_tr, y_tr),
    }

    comparativa = []
    for nombre, clf in modelos.items():
        preds = clf.predict(X_te)
        comparativa.append({
            "modelo": nombre,
            "accuracy": round(float(accuracy_score(y_te, preds)), 4),
            "precision": round(float(precision_score(y_te, preds, zero_division=0)), 4),
            "recall": round(float(recall_score(y_te, preds, zero_division=0)), 4),
            "f1_score": round(float(f1_score(y_te, preds, zero_division=0)), 4),
            "matriz_confusion": confusion_matrix(y_te, preds).tolist(),
        })

    x_in = np.array([[dia_semana, hora, es_quincena]])
    rf = modelos["RandomForest"]
    pred_rf = int(rf.predict(x_in)[0])
    prob_rf = float(rf.predict_proba(x_in)[0][pred_rf])

    return {
        "prediccion": "Servicio Detallado / Especial" if pred_rf == 1 else "Servicio Básico / Normal",
        "probabilidad": round(prob_rf, 3),
        "comparativa_modelos": comparativa,
    }


def _train_elman_rnn_numpy(series: np.ndarray, window: int = 7, hidden_size: int = 8, epochs: int = 120, lr: float = 0.01):
    """
    Red Neuronal Recurrente (Elman RNN) sencilla implementada en NumPy puro:
    h_t = tanh(W_xh * x_t + W_hh * h_{t-1} + b_h)
    y_hat = W_hy * h_T + b_y
    """
    rng = np.random.default_rng(42)
    mu, std = float(np.mean(series)), float(np.std(series) + 1e-6)
    norm = (series - mu) / std

    W_xh = rng.normal(0, 0.2, (hidden_size, 1))
    W_hh = rng.normal(0, 0.2, (hidden_size, hidden_size))
    b_h = np.zeros((hidden_size, 1))
    W_hy = rng.normal(0, 0.2, (1, hidden_size))
    b_y = np.zeros((1, 1))

    n_samples = len(norm) - window
    for _ in range(epochs):
        for i in range(n_samples):
            seq = norm[i : i + window]
            target = norm[i + window]
            h = np.zeros((hidden_size, 1))
            hs = [h]
            for x_val in seq:
                x = np.array([[x_val]])
                h = np.tanh(W_xh @ x + W_hh @ h + b_h)
                hs.append(h)
            y_hat = (W_hy @ h + b_y)[0, 0]
            err = y_hat - target

            # Gradiente salida
            dW_hy = err * h.T
            db_y = err
            dh = W_hy.T * err

            # BPTT truncado en la ventana
            dW_xh = np.zeros_like(W_xh)
            dW_hh = np.zeros_like(W_hh)
            db_h = np.zeros_like(b_h)
            for t in reversed(range(window)):
                dtanh = (1.0 - hs[t + 1] ** 2) * dh
                x_t = np.array([[seq[t]]])
                dW_xh += dtanh @ x_t.T
                dW_hh += dtanh @ hs[t].T
                db_h += dtanh
                dh = W_hh.T @ dtanh

            W_hy -= lr * np.clip(dW_hy, -1, 1)
            b_y -= lr * np.clip(db_y, -1, 1)
            W_xh -= lr * np.clip(dW_xh, -1, 1)
            W_hh -= lr * np.clip(dW_hh, -1, 1)
            b_h -= lr * np.clip(db_h, -1, 1)

    def predict_next(recent_seq: np.ndarray) -> float:
        seq_norm = (recent_seq - mu) / std
        h = np.zeros((hidden_size, 1))
        for x_val in seq_norm:
            h = np.tanh(W_xh @ np.array([[x_val]]) + W_hh @ h + b_h)
        y_norm = (W_hy @ h + b_y)[0, 0]
        return max(0.0, float(y_norm * std + mu))

    return predict_next


def compute_e4_advanced_analytics() -> dict:
    """
    Calcula en vivo los 3 modelos avanzados de E4:
    1. Backtesting Walk-Forward vs Modelo Ingenuo Estacional (t - 7).
    2. Red Neuronal Recurrente (RNN) vs ARIMA(2,1,2) con mismas métricas.
    3. Cadena de Markov sobre niveles de demanda diaria (Baja, Media, Alta).
    """
    df = load_clean_sales_df()
    daily = build_daily_series(df)
    y = daily["autos"].tail(180).values.astype(float)
    fechas = daily["fecha"].tail(180).dt.strftime("%Y-%m-%d").tolist()

    # 1. Backtesting Walk-Forward (últimos 14 días)
    horizon = 14
    train_end = len(y) - horizon
    preds_naive = []
    preds_arima_wf = []
    reales_wf = y[train_end:].tolist()

    for step in range(horizon):
        idx = train_end + step
        # Modelo ingenuo estacional: mismo día de la semana pasada
        preds_naive.append(float(y[idx - 7]))
        # Walk-forward ARIMA sobre ventana móvil hasta idx
        try:
            m_wf = ARIMA(y[:idx], order=(2, 1, 2)).fit()
            preds_arima_wf.append(max(0.0, float(m_wf.forecast(steps=1)[0])))
        except Exception:
            preds_arima_wf.append(float(np.mean(y[idx - 7 : idx])))

    mae_naive = float(mean_absolute_error(reales_wf, preds_naive))
    rmse_naive = float(np.sqrt(mean_squared_error(reales_wf, preds_naive)))
    mae_arima = float(mean_absolute_error(reales_wf, preds_arima_wf))
    rmse_arima = float(np.sqrt(mean_squared_error(reales_wf, preds_arima_wf)))

    # 2. Red Neuronal Recurrente (Elman RNN) en el mismo horizonte de prueba
    rnn_predict = _train_elman_rnn_numpy(y[:train_end], window=7, hidden_size=8, epochs=90, lr=0.01)
    preds_rnn = [rnn_predict(y[train_end + step - 7 : train_end + step]) for step in range(horizon)]
    mae_rnn = float(mean_absolute_error(reales_wf, preds_rnn))
    rmse_rnn = float(np.sqrt(mean_squared_error(reales_wf, preds_rnn)))

    # 3. Cadena de Markov (Estados de demanda: Baja, Media, Alta)
    q1, q2 = np.percentile(y, [33, 66])
    estados = np.where(y <= q1, 0, np.where(y <= q2, 1, 2))
    nombres_estados = ["Demanda Baja", "Demanda Media", "Demanda Alta"]
    matriz_conteo = np.zeros((3, 3), dtype=float)
    for a, b in zip(estados[:-1], estados[1:]):
        matriz_conteo[a, b] += 1.0
    row_sums = matriz_conteo.sum(axis=1, keepdims=True)
    matriz_transicion = np.divide(matriz_conteo, np.where(row_sums == 0, 1, row_sums))

    estado_actual = int(estados[-1])
    v0 = np.zeros(3)
    v0[estado_actual] = 1.0
    dist_3_dias = (v0 @ np.linalg.matrix_power(matriz_transicion, 3)).round(3).tolist()
    dist_7_dias = (v0 @ np.linalg.matrix_power(matriz_transicion, 7)).round(3).tolist()

    return {
        "backtesting": {
            "fechas": fechas[train_end:],
            "reales": [round(v, 1) for v in reales_wf],
            "ingenuo_estacional": [round(v, 1) for v in preds_naive],
            "arima_walk_forward": [round(v, 1) for v in preds_arima_wf],
            "rnn_elman": [round(v, 1) for v in preds_rnn],
            "metricas": {
                "Ingenuo Estacional (t-7)": {"mae": round(mae_naive, 2), "rmse": round(rmse_naive, 2)},
                "ARIMA(2,1,2) Walk-Forward": {"mae": round(mae_arima, 2), "rmse": round(rmse_arima, 2)},
                "Red Recurrente (RNN NumPy)": {"mae": round(mae_rnn, 2), "rmse": round(rmse_rnn, 2)},
            },
            "supera_ingenuo": mae_arima < mae_naive or mae_rnn < mae_naive,
        },
        "markov": {
            "estados": nombres_estados,
            "umbrales": {"baja_hasta": round(float(q1), 1), "media_hasta": round(float(q2), 1)},
            "estado_actual": nombres_estados[estado_actual],
            "matriz_transicion": np.round(matriz_transicion, 3).tolist(),
            "prediccion_3_dias": dist_3_dias,
            "prediccion_7_dias": dist_7_dias,
        },
    }
