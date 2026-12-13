"""
Backend FastAPI Unificado - ERP, Ingesta Validada, Analítica en Vivo y Modelos ML/E4
Autolavado Expréss La Estancia (Sin Streamlit).
"""

import os
import json
import hashlib
import datetime
from typing import Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import analytics_engine as ae

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, "..", ".."))
RAW_DIR = os.path.join(PROJECT_ROOT, "data", "raw")
CLEAN_DIR = os.path.join(PROJECT_ROOT, "data", "clean")
STATIC_HTML = os.path.join(BASE_DIR, "static", "index.html")

os.makedirs(RAW_DIR, exist_ok=True)
os.makedirs(CLEAN_DIR, exist_ok=True)

CATALOGO_SERVICIOS = [
    {"tipo": "Taxi", "precio": 70.0, "icono": "🚕", "categoria": "Taxi / Público", "desc": "Lavado básico exterior e interior"},
    {"tipo": "Carro - Servicio Normal", "precio": 100.0, "icono": "🚗", "categoria": "Carro", "desc": "Exterior + aspirado interior estándar"},
    {"tipo": "Carro - Servicio Detallado", "precio": 120.0, "icono": "✨", "categoria": "Carro", "desc": "Cera líquida + llantas + aromatizante"},
    {"tipo": "Camioneta - Servicio Normal", "precio": 120.0, "icono": "🚙", "categoria": "Camioneta", "desc": "Lavado completo para SUV / Pick-up"},
    {"tipo": "Camioneta - Servicio Detallado", "precio": 140.0, "icono": "🌟", "categoria": "Camioneta", "desc": "Detallado premium + abrillantador"},
    {"tipo": "Cuatrimoto", "precio": 350.0, "icono": "🏍️", "categoria": "Especial / Motos", "desc": "Desengrase profundo todoterreno"},
    {"tipo": "Can-Am", "precio": 400.0, "icono": "🚜", "categoria": "Especial / Off-Road", "desc": "Lavado exhaustivo Off-Road"},
]

DIAS_SEMANA_MAP = {0: "Lunes", 1: "Martes", 2: "Miércoles", 3: "Jueves", 4: "Viernes", 5: "Sábado", 6: "Domingo"}

app = FastAPI(title="Autolavado Expréss La Estancia - ERP & Data Startup API", version="4.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def init_erp_db():
    conn = ae.get_db_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            folio TEXT UNIQUE NOT NULL,
            fecha_hora TEXT NOT NULL,
            fecha_operativa TEXT NOT NULL,
            servicio TEXT NOT NULL,
            categoria_vehiculo TEXT NOT NULL,
            precio_mxn REAL NOT NULL,
            metodo_pago TEXT NOT NULL DEFAULT 'Efectivo',
            estado TEXT NOT NULL DEFAULT 'Pagado',
            notas_placa TEXT DEFAULT '',
            motivo_cancelacion TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clientes_vehiculos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alias_cliente TEXT NOT NULL,
            placa_anonima TEXT UNIQUE NOT NULL,
            tipo_vehiculo TEXT NOT NULL,
            visitas INTEGER NOT NULL DEFAULT 1,
            ultimo_servicio TEXT DEFAULT '',
            ultima_visita TEXT NOT NULL
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS insumos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT UNIQUE NOT NULL,
            unidad TEXT NOT NULL,
            stock_actual REAL NOT NULL,
            stock_minimo REAL NOT NULL,
            costo_unitario REAL NOT NULL
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS movimientos_insumos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            insumo_id INTEGER NOT NULL,
            tipo TEXT NOT NULL,
            cantidad REAL NOT NULL,
            nota TEXT DEFAULT '',
            fecha_hora TEXT NOT NULL
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS gastos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT NOT NULL,
            concepto TEXT NOT NULL,
            categoria TEXT NOT NULL,
            monto_mxn REAL NOT NULL
        );
    """)

    # Seed inicial de insumos si está vacío
    cur.execute("SELECT COUNT(*) FROM insumos;")
    if cur.fetchone()[0] == 0:
        insumos_base = [
            ("Shampoo Concentrado Espumante", "Litros", 48.0, 15.0, 55.0),
            ("Cera Líquida Protectora", "Litros", 18.0, 6.0, 95.0),
            ("Abrillantador de Llantas (Armor-All)", "Litros", 12.0, 5.0, 110.0),
            ("Desengrasante Motor / Chasis", "Litros", 9.0, 8.0, 85.0),
            ("Aromatizante Ambiental", "Litros", 4.5, 5.0, 120.0),
            ("Paños de Microfibra", "Piezas", 35.0, 12.0, 28.0),
        ]
        cur.executemany(
            "INSERT INTO insumos (nombre, unidad, stock_actual, stock_minimo, costo_unitario) VALUES (?, ?, ?, ?, ?);",
            insumos_base,
        )

    # Seed inicial de gastos de insumos si está vacío (sin nómina ni servicios de luz/agua)
    cur.execute("SELECT COUNT(*) FROM gastos;")
    if cur.fetchone()[0] == 0:
        hoy = datetime.date.today().strftime("%Y-%m-%d")
        gastos_base = [
            (hoy, "Compra garrafón shampoo y cera", "Insumos", 650.0),
        ]
        cur.executemany("INSERT INTO gastos (fecha, concepto, categoria, monto_mxn) VALUES (?, ?, ?, ?);", gastos_base)
    else:
        cur.execute("DELETE FROM gastos WHERE concepto IN ('Nómina diaria lavadores', 'Agua y energía eléctrica (prorrateo diario)');")

    conn.commit()
    conn.close()


init_erp_db()


def _next_folio(conn) -> str:
    cur = conn.cursor()
    cur.execute("SELECT folio FROM tickets ORDER BY id DESC LIMIT 1;")
    row = cur.fetchone()
    if row and row[0] and "-" in str(row[0]):
        try:
            return f"TKT-{int(str(row[0]).split('-')[1]) + 1}"
        except Exception:
            pass
    cur.execute("SELECT COUNT(*) FROM ventas;")
    total = cur.fetchone()[0]
    return f"TKT-{10000 + total + 1}"


def _anonimizar_placa(placa: str) -> str:
    """Enmascara y genera hash parcial conforme a LFPDPPP (sin datos personales sensibles)."""
    limpia = placa.strip().upper()
    if not limpia:
        return "SIN-PLACA"
    h = hashlib.sha256(limpia.encode("utf-8")).hexdigest()[:6].upper()
    prefijo = limpia[:3] if len(limpia) >= 3 else limpia
    return f"{prefijo}-***-{h}"


# -----------------
# MODELOS PYDANTIC
# -----------------
class VentaInput(BaseModel):
    tipo_servicio: str
    precio: float
    metodo_pago: str = "Efectivo"
    fecha: Optional[str] = None
    hora: Optional[int] = None
    cantidad: int = 1
    notas_placa: str = ""
    categoria_vehiculo: Optional[str] = None


class CancelacionInput(BaseModel):
    motivo: str = Field(..., min_length=3)


class ClienteInput(BaseModel):
    alias_cliente: str = Field(..., min_length=2, max_length=40)
    placa: str = Field(..., min_length=3, max_length=15)
    tipo_vehiculo: str = "Carro"
    ultimo_servicio: str = "Carro - Servicio Normal"


class MovimientoInsumoInput(BaseModel):
    insumo_id: int
    tipo: str  # Entrada | Consumo
    cantidad: float
    nota: str = ""


class GastoInput(BaseModel):
    concepto: str = Field(..., min_length=3)
    categoria: str = "Operación"
    monto_mxn: float
    fecha: Optional[str] = None


class ClasificarInput(BaseModel):
    dia_semana: int = Field(..., ge=0, le=6)
    hora: int = Field(..., ge=0, le=23)
    es_quincena: int = Field(..., ge=0, le=1)


# -----------------
# RUTAS WEB Y HEALTH
# -----------------
@app.get("/", response_class=HTMLResponse)
def home():
    with open(STATIC_HTML, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.get("/health")
def health():
    return {"status": "ok", "servicio": "Autolavado Expréss La Estancia ERP"}


@app.get("/api/catalogo")
def get_catalogo():
    return {"servicios": CATALOGO_SERVICIOS}


# -----------------
# INGESTA Y CAJA POS
# -----------------
@app.post("/api/ventas")
def registrar_venta(venta: VentaInput):
    servicio = venta.tipo_servicio.strip()
    if not servicio:
        raise HTTPException(status_code=400, detail="El tipo de servicio no puede estar vacío.")
    if venta.precio <= 0 or venta.precio > 5000:
        raise HTTPException(status_code=400, detail="Precio inválido: debe ser mayor a $0 y menor o igual a $5,000 MXN.")
    if venta.cantidad <= 0 or venta.cantidad > 20:
        raise HTTPException(status_code=400, detail="Cantidad inválida: debe estar entre 1 y 20.")
    if venta.metodo_pago not in ("Efectivo", "Transferencia"):
        raise HTTPException(status_code=400, detail="Método de pago inválido. Usa Efectivo o Transferencia.")

    ahora = datetime.datetime.now()
    if venta.fecha:
        try:
            fecha_dt = datetime.datetime.strptime(venta.fecha.strip(), "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de fecha inválido (usa YYYY-MM-DD).")
        if fecha_dt > datetime.date.today():
            raise HTTPException(status_code=400, detail="No se permiten fechas futuras en el registro de ventas.")
        fecha_op = fecha_dt.strftime("%Y-%m-%d")
        dia_nombre = DIAS_SEMANA_MAP.get(fecha_dt.weekday(), "Lunes")
    else:
        fecha_op = ahora.strftime("%Y-%m-%d")
        dia_nombre = DIAS_SEMANA_MAP.get(ahora.weekday(), "Lunes")

    if venta.hora is not None:
        if venta.hora < 0 or venta.hora > 23:
            raise HTTPException(status_code=400, detail="Hora inválida: debe estar entre 0 y 23.")
        hora_corta = f"{venta.hora:02d}:00"
    else:
        hora_corta = ahora.strftime("%H:%M")

    fecha_hora_str = f"{fecha_op} {hora_corta}:00"
    categoria = venta.categoria_vehiculo or ("Camioneta" if "Camioneta" in servicio else ("Taxi" if "Taxi" in servicio else "Carro"))

    # Guardar en zona raw/ (auditoría cruda)
    raw_payload = venta.model_dump()
    raw_payload["recibido_en"] = ahora.isoformat()
    raw_file = os.path.join(RAW_DIR, f"ingesta_{fecha_op}.jsonl")
    with open(raw_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(raw_payload, ensure_ascii=False) + "\n")

    conn = ae.get_db_conn()
    folios_creados = []
    try:
        cur = conn.cursor()
        for _ in range(venta.cantidad):
            folio = _next_folio(conn)
            cur.execute(
                """
                INSERT INTO tickets (folio, fecha_hora, fecha_operativa, servicio, categoria_vehiculo, precio_mxn, metodo_pago, estado, notas_placa)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'Pagado', ?);
                """,
                (folio, fecha_hora_str, fecha_op, servicio, categoria, float(venta.precio), venta.metodo_pago, venta.notas_placa.strip()),
            )
            cur.execute(
                """
                INSERT INTO ventas (id_ticket, fecha, dia_semana, hora, tipo_servicio, precio, folio, fecha_hora, fecha_operativa, servicio, categoria_vehiculo, precio_mxn, metodo_pago, estado, notas_placa)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pagado', ?);
                """,
                (folio, fecha_op, dia_nombre, hora_corta, servicio, float(venta.precio), folio, fecha_hora_str, fecha_op, servicio, categoria, float(venta.precio), venta.metodo_pago, venta.notas_placa.strip()),
            )
            folios_creados.append(folio)

        # Registrar recurrencia si escribió placa
        if venta.notas_placa.strip():
            placa_anon = _anonimizar_placa(venta.notas_placa)
            cur.execute("SELECT id, visitas FROM clientes_vehiculos WHERE placa_anonima = ?;", (placa_anon,))
            row_cli = cur.fetchone()
            if row_cli:
                cur.execute(
                    "UPDATE clientes_vehiculos SET visitas = ?, ultimo_servicio = ?, ultima_visita = ? WHERE id = ?;",
                    (row_cli[1] + venta.cantidad, servicio, fecha_op, row_cli[0]),
                )
            else:
                cur.execute(
                    "INSERT INTO clientes_vehiculos (alias_cliente, placa_anonima, tipo_vehiculo, visitas, ultimo_servicio, ultima_visita) VALUES (?, ?, ?, ?, ?, ?);",
                    (f"Cliente-{placa_anon[-4:]}", placa_anon, categoria, venta.cantidad, servicio, fecha_op),
                )
        conn.commit()
    finally:
        conn.close()

    # Guardar en zona clean/ (registro depurado)
    clean_file = os.path.join(CLEAN_DIR, f"clean_{fecha_op}.jsonl")
    with open(clean_file, "a", encoding="utf-8") as f:
        f.write(json.dumps({"folios": folios_creados, "fecha": fecha_op, "servicio": servicio, "precio": venta.precio, "metodo_pago": venta.metodo_pago}, ensure_ascii=False) + "\n")

    return {"mensaje": "Venta registrada y procesada en tiempo real", "folios": folios_creados, "folio": folios_creados[-1]}


@app.post("/api/ventas/{folio}/cancelar")
def cancelar_venta(folio: str, body: CancelacionInput):
    conn = ae.get_db_conn()
    cur = conn.cursor()
    cur.execute("UPDATE tickets SET estado = 'Cancelado', motivo_cancelacion = ? WHERE folio = ?;", (body.motivo.strip(), folio))
    cur.execute("UPDATE ventas SET estado = 'Cancelado', motivo_cancelacion = ? WHERE folio = ? OR id_ticket = ?;", (body.motivo.strip(), folio, folio))
    conn.commit()
    conn.close()
    return {"mensaje": f"Ticket {folio} anulado correctamente"}


@app.get("/api/pos/hoy")
def get_pos_hoy():
    hoy = datetime.date.today().strftime("%Y-%m-%d")
    conn = ae.get_db_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT folio, fecha_hora, servicio, categoria_vehiculo, precio_mxn, metodo_pago, estado, notas_placa, motivo_cancelacion
        FROM tickets WHERE fecha_operativa = ? ORDER BY id DESC;
        """,
        (hoy,),
    )
    rows = cur.fetchall()
    conn.close()

    tickets = [
        {
            "folio": r[0],
            "fecha_hora": r[1],
            "servicio": r[2],
            "categoria_vehiculo": r[3],
            "precio_mxn": float(r[4]),
            "metodo_pago": r[5],
            "estado": r[6],
            "notas_placa": r[7],
            "motivo_cancelacion": r[8],
        }
        for r in rows
    ]
    pagados = [t for t in tickets if t["estado"] == "Pagado"]
    cancelados = [t for t in tickets if t["estado"] == "Cancelado"]
    efectivo = sum(t["precio_mxn"] for t in pagados if t["metodo_pago"] == "Efectivo")
    transferencia = sum(t["precio_mxn"] for t in pagados if t["metodo_pago"] == "Transferencia")

    return {
        "fecha": hoy,
        "autos_hoy": len(pagados),
        "ingresos_netos": round(sum(t["precio_mxn"] for t in pagados), 2),
        "efectivo_mxn": round(efectivo, 2),
        "efectivo_conteo": sum(1 for t in pagados if t["metodo_pago"] == "Efectivo"),
        "transferencia_mxn": round(transferencia, 2),
        "transferencia_conteo": sum(1 for t in pagados if t["metodo_pago"] == "Transferencia"),
        "cancelados_conteo": len(cancelados),
        "tickets": tickets,
    }


# -----------------
# ERP: CLIENTES, INSUMOS, GASTOS
# -----------------
@app.get("/api/clientes")
def listar_clientes():
    conn = ae.get_db_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, alias_cliente, placa_anonima, tipo_vehiculo, visitas, ultimo_servicio, ultima_visita FROM clientes_vehiculos ORDER BY visitas DESC, id DESC LIMIT 100;")
    rows = cur.fetchall()
    conn.close()
    return {
        "nota_privacidad": "Placas enmascaradas con hash parcial conforme a LFPDPPP (sin nombres completos ni teléfonos).",
        "clientes": [
            {"id": r[0], "alias_cliente": r[1], "placa_anonima": r[2], "tipo_vehiculo": r[3], "visitas": r[4], "ultimo_servicio": r[5], "ultima_visita": r[6]}
            for r in rows
        ],
    }


@app.post("/api/clientes")
def crear_cliente(cli: ClienteInput):
    placa_anon = _anonimizar_placa(cli.placa)
    hoy = datetime.date.today().strftime("%Y-%m-%d")
    conn = ae.get_db_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, visitas FROM clientes_vehiculos WHERE placa_anonima = ?;", (placa_anon,))
    ex = cur.fetchone()
    if ex:
        cur.execute("UPDATE clientes_vehiculos SET visitas = ?, alias_cliente = ?, ultimo_servicio = ?, ultima_visita = ? WHERE id = ?;", (ex[1] + 1, cli.alias_cliente.strip(), cli.ultimo_servicio, hoy, ex[0]))
    else:
        cur.execute("INSERT INTO clientes_vehiculos (alias_cliente, placa_anonima, tipo_vehiculo, visitas, ultimo_servicio, ultima_visita) VALUES (?, ?, ?, 1, ?, ?);", (cli.alias_cliente.strip(), placa_anon, cli.tipo_vehiculo, cli.ultimo_servicio, hoy))
    conn.commit()
    conn.close()
    return {"mensaje": "Cliente/vehículo registrado de forma anonimizada", "placa_anonima": placa_anon}


@app.get("/api/insumos")
def listar_insumos():
    conn = ae.get_db_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, nombre, unidad, stock_actual, stock_minimo, costo_unitario FROM insumos ORDER BY id ASC;")
    rows = cur.fetchall()
    conn.close()
    insumos = [
        {
            "id": r[0],
            "nombre": r[1],
            "unidad": r[2],
            "stock_actual": round(float(r[3]), 2),
            "stock_minimo": round(float(r[4]), 2),
            "costo_unitario": round(float(r[5]), 2),
            "alerta_bajo_stock": float(r[3]) <= float(r[4]),
        }
        for r in rows
    ]
    return {"insumos": insumos, "alertas_activas": sum(1 for i in insumos if i["alerta_bajo_stock"])}


@app.post("/api/insumos/movimiento")
def registrar_movimiento_insumo(mov: MovimientoInsumoInput):
    if mov.cantidad <= 0:
        raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0.")
    if mov.tipo not in ("Entrada", "Consumo"):
        raise HTTPException(status_code=400, detail="Tipo inválido (usa Entrada o Consumo).")

    conn = ae.get_db_conn()
    cur = conn.cursor()
    cur.execute("SELECT stock_actual FROM insumos WHERE id = ?;", (mov.insumo_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Insumo no encontrado.")

    nuevo_stock = float(row[0]) + mov.cantidad if mov.tipo == "Entrada" else float(row[0]) - mov.cantidad
    if nuevo_stock < 0:
        conn.close()
        raise HTTPException(status_code=400, detail="Stock insuficiente para registrar ese consumo.")

    cur.execute("UPDATE insumos SET stock_actual = ? WHERE id = ?;", (nuevo_stock, mov.insumo_id))
    cur.execute(
        "INSERT INTO movimientos_insumos (insumo_id, tipo, cantidad, nota, fecha_hora) VALUES (?, ?, ?, ?, ?);",
        (mov.insumo_id, mov.tipo, mov.cantidad, mov.nota.strip(), datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    conn.commit()
    conn.close()
    return {"mensaje": "Inventario actualizado en vivo", "nuevo_stock": round(nuevo_stock, 2)}


@app.get("/api/gastos")
def listar_gastos():
    conn = ae.get_db_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, fecha, concepto, categoria, monto_mxn FROM gastos ORDER BY id DESC LIMIT 100;")
    gastos_rows = cur.fetchall()
    cur.execute("SELECT COALESCE(SUM(precio), 0) FROM ventas WHERE COALESCE(estado, 'Pagado') != 'Cancelado';")
    ingresos_hist = float(cur.fetchone()[0])
    cur.execute("SELECT COALESCE(SUM(monto_mxn), 0) FROM gastos;")
    gastos_tot = float(cur.fetchone()[0])
    conn.close()

    return {
        "ingresos_totales_mxn": round(ingresos_hist, 2),
        "gastos_totales_mxn": round(gastos_tot, 2),
        "utilidad_neta_estimada_mxn": round(ingresos_hist - gastos_tot, 2),
        "gastos": [{"id": r[0], "fecha": r[1], "concepto": r[2], "categoria": r[3], "monto_mxn": round(float(r[4]), 2)} for r in gastos_rows],
    }


@app.post("/api/gastos")
def registrar_gasto(gasto: GastoInput):
    if gasto.monto_mxn <= 0 or gasto.monto_mxn > 100000:
        raise HTTPException(status_code=400, detail="Monto de gasto inválido.")
    fecha_g = gasto.fecha or datetime.date.today().strftime("%Y-%m-%d")
    conn = ae.get_db_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO gastos (fecha, concepto, categoria, monto_mxn) VALUES (?, ?, ?, ?);", (fecha_g, gasto.concepto.strip(), gasto.categoria, float(gasto.monto_mxn)))
    conn.commit()
    conn.close()
    return {"mensaje": "Gasto operativo registrado en tiempo real"}


# -----------------
# ANALÍTICA Y MODELOS (E1-E4)
# -----------------
@app.get("/api/dashboard")
def api_dashboard():
    return ae.compute_dashboard_analytics()


@app.get("/api/pronostico")
def api_pronostico(dias: int = 14):
    return ae.forecast_arima(dias=dias)


@app.post("/api/clasificar")
def api_clasificar(datos: ClasificarInput):
    return ae.classify_service(datos.dia_semana, datos.hora, datos.es_quincena)


@app.get("/api/e4-analitica")
def api_e4_analitica():
    return ae.compute_e4_advanced_analytics()
