import os
import sys
import sqlite3
import datetime
from pathlib import Path

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if _CURRENT_DIR not in sys.path:
    sys.path.insert(0, _CURRENT_DIR)

import db_manager
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sklearn.model_selection import train_test_split, KFold, cross_val_score
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.tree import DecisionTreeRegressor, DecisionTreeClassifier
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor, RandomForestClassifier
from sklearn.neighbors import KNeighborsRegressor, KNeighborsClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.metrics import (
    mean_absolute_error,
    root_mean_squared_error,
    r2_score,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)

# ==========================================
# CONFIGURACIÓN GENERAL Y ESTILOS DE LA PÁGINA
# ==========================================
st.set_page_config(
    page_title="Autolavado Exprés La Estancia",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .stApp, [data-testid="stAppViewContainer"] {
        background: linear-gradient(180deg, #F4F7FC 0%, #EEF3FA 100%) !important;
        color: #0F172A !important;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }

    [data-testid="stMain"] h1,
    [data-testid="stMain"] h2,
    [data-testid="stMain"] h3,
    [data-testid="stMain"] h4,
    [data-testid="stMain"] p,
    [data-testid="stMain"] label {
        color: #0F172A;
    }

    [data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #FFFFFF !important;
        border: 1px solid #E2E8F0 !important;
        border-radius: 16px !important;
        box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05) !important;
        transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
    }
    [data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"]:hover {
        transform: translateY(-2px);
        border-color: #38BDF8 !important;
        box-shadow: 0 10px 24px rgba(2, 132, 199, 0.12) !important;
    }

    .hero-header {
        background: linear-gradient(135deg, #081E4A 0%, #0D3B7A 58%, #0284C7 100%);
        border: 1px solid rgba(56, 189, 248, 0.35);
        padding: 26px 32px;
        border-radius: 18px;
        color: #FFFFFF !important;
        margin-bottom: 22px;
        box-shadow: 0 14px 32px -10px rgba(8, 30, 74, 0.38);
    }
    .hero-badge {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 999px;
        background: rgba(56, 189, 248, 0.18);
        border: 1px solid rgba(125, 211, 252, 0.45);
        color: #BAE6FD !important;
        font-size: 0.74rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        margin-bottom: 8px;
    }
    .hero-title {
        font-size: 2.05rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        margin: 0;
        color: #FFFFFF !important;
    }
    .hero-subtitle {
        font-size: 0.98rem;
        color: #E0F2FE !important;
        margin-top: 6px;
        font-weight: 400;
    }
    .hero-chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 14px;
    }
    .hero-chip {
        background: rgba(255, 255, 255, 0.12);
        border: 1px solid rgba(255, 255, 255, 0.22);
        color: #F8FAFC !important;
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
    }

    .metric-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 14px;
        padding: 18px 20px;
        box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05);
        transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
        position: relative;
        overflow: hidden;
    }
    .metric-card::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 4px;
        background: linear-gradient(90deg, #0284C7, #10B981);
    }
    .metric-card:hover {
        transform: translateY(-2px);
        border-color: #38BDF8;
        box-shadow: 0 10px 24px rgba(2, 132, 199, 0.12);
    }
    .metric-label {
        font-size: 0.78rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #64748B !important;
        margin-bottom: 6px;
    }
    .metric-value {
        font-size: 1.9rem;
        font-weight: 800;
        color: #0F172A !important;
        line-height: 1.15;
    }
    .metric-sub {
        font-size: 0.8rem;
        color: #0284C7 !important;
        margin-top: 6px;
        font-weight: 600;
    }

    .service-title {
        font-size: 1.1rem !important;
        font-weight: 800 !important;
        color: #0F172A !important;
        word-break: normal !important;
        overflow-wrap: normal !important;
        white-space: normal !important;
        hyphens: none !important;
        line-height: 1.3 !important;
        min-height: 2.7rem;
        display: flex;
        align-items: center;
    }
    .service-price {
        font-size: 1.7rem;
        font-weight: 800;
        color: #0284C7;
        margin: 4px 0 6px 0;
    }
    .service-price span {
        font-size: 0.85rem;
        color: #64748B;
        font-weight: 600;
    }
    .service-desc {
        font-size: 0.84rem !important;
        color: #475569 !important;
        line-height: 1.35 !important;
        min-height: 2.5rem;
        word-break: normal !important;
        hyphens: none !important;
        margin-bottom: 6px;
    }

    .badge-category {
        display: inline-block;
        padding: 4px 10px;
        font-size: 0.7rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        border-radius: 999px;
        background: #E0F2FE;
        color: #0369A1 !important;
        border: 1px solid #BAE6FD;
        margin-bottom: 8px;
    }
    .badge-category-vip {
        display: inline-block;
        padding: 4px 10px;
        font-size: 0.7rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        border-radius: 999px;
        background: #DCFCE7;
        color: #15803D !important;
        border: 1px solid #86EFAC;
        margin-bottom: 8px;
    }

    div.stButton > button {
        border-radius: 10px !important;
        font-weight: 700 !important;
        font-size: 0.94rem !important;
        white-space: nowrap !important;
        word-break: keep-all !important;
        hyphens: none !important;
        padding: 0.62rem 1.1rem !important;
        transition: all 0.2s ease !important;
        border: none !important;
        color: #FFFFFF !important;
    }
    div.stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #10B981 0%, #059669 100%) !important;
        box-shadow: 0 4px 12px rgba(16, 185, 129, 0.28) !important;
    }
    div.stButton > button[kind="primary"]:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 8px 18px rgba(16, 185, 129, 0.38) !important;
    }
    div.stButton > button[kind="secondary"] {
        background: linear-gradient(135deg, #0284C7 0%, #0369A1 100%) !important;
        box-shadow: 0 4px 12px rgba(2, 132, 199, 0.22) !important;
    }
    div.stButton > button[kind="secondary"]:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 8px 18px rgba(2, 132, 199, 0.34) !important;
    }

    div.stDownloadButton > button {
        border-radius: 10px !important;
        font-weight: 700 !important;
        background: #0F172A !important;
        color: #FFFFFF !important;
        border: none !important;
    }
    div.stDownloadButton > button:hover {
        background: #1E293B !important;
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #081B3E 0%, #0D2552 100%) !important;
        border-right: 1px solid rgba(56, 189, 248, 0.2) !important;
    }
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3,
    [data-testid="stSidebar"] div {
        color: #F1F5F9 !important;
    }

    .ticket-confirm-banner {
        background: linear-gradient(135deg, #ECFDF5 0%, #D1FAE5 100%);
        border: 1px solid #34D399;
        border-left: 5px solid #059669;
        border-radius: 12px;
        padding: 14px 20px;
        margin-bottom: 16px;
        color: #064E3B !important;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 8px;
        box-shadow: 0 4px 12px rgba(16, 185, 129, 0.12);
    }

    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    .app-footer {
        text-align: center;
        padding: 22px 0 10px 0;
        margin-top: 36px;
        border-top: 1px solid #CBD5E1;
        color: #64748B !important;
        font-size: 0.82rem;
    }
</style>
""", unsafe_allow_html=True)

# ==========================================
# GESTIÓN DE RUTAS Y BASE DE DATOS LOCAL
# ==========================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "autolavado.db")

PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, "..", ".."))
EXCEL_CANDIDATES = [
    os.path.join(PROJECT_ROOT, "notebooks", "Registro_Ventas_Autolavado_v3 (1).xlsx"),
    os.path.join(PROJECT_ROOT, "notebooks", "Registro_Ventas_Autolavado_v3.xlsx"),
    os.path.join("notebooks", "Registro_Ventas_Autolavado_v3 (1).xlsx"),
    os.path.join("notebooks", "Registro_Ventas_Autolavado_v3.xlsx")
]

CATALOGO_SERVICIOS = [
    {"tipo": "Taxi", "precio": 70, "icono": "🚕", "categoria": "Taxi / Servicio Público", "desc": "Lavado básico exterior e interior servicio público"},
    {"tipo": "Carro - Servicio Normal", "precio": 100, "icono": "🚗", "categoria": "Carro", "desc": "Exterior + aspirado interior estándar"},
    {"tipo": "Carro - Servicio Detallado", "precio": 120, "icono": "✨", "categoria": "Carro", "desc": "Cera líquida + abrillantador llantas + aromatizante"},
    {"tipo": "Camioneta - Servicio Normal", "precio": 120, "icono": "🚙", "categoria": "Camioneta", "desc": "Lavado completo para SUV / Pick-up"},
    {"tipo": "Camioneta - Servicio Detallado", "precio": 140, "icono": "🌟", "categoria": "Camioneta", "desc": "Detallado premium + abrillantador para SUV/Pick-up"},
    {"tipo": "Cuatrimoto", "precio": 350, "icono": "🏍️", "categoria": "Especial / Motos", "desc": "Desengrase profundo a presión todoterreno"},
    {"tipo": "Can-Am", "precio": 400, "icono": "🚜", "categoria": "Especial / Off-Road", "desc": "Lavado exhaustivo alta demanda Off-Road"}
]

DIAS_SEMANA_MAP = {
    0: "Lunes",
    1: "Martes",
    2: "Miércoles",
    3: "Jueves",
    4: "Viernes",
    5: "Sábado",
    6: "Domingo"
}


def get_connection():
    """Retorna una conexión a SQLite optimizada con timeout amplio para evitar bloqueos."""
    conn = sqlite3.connect(DB_PATH, timeout=30.0, check_same_thread=False)
    try:
        conn.execute("PRAGMA busy_timeout = 30000;")
        conn.execute("PRAGMA journal_mode = WAL;")
    except sqlite3.OperationalError:
        pass
    return conn


@st.cache_resource(show_spinner=False)
def initialize_database():
    """Inicializa la tabla ventas e importa el Excel histórico solo si está vacía."""
    conn = get_connection
