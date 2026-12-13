# E5 · Demo Day: Modelo de Negocio, Costos y Documento Final

**Startup:** Autolavado Expréss La Estancia  
**Equipo:** Cloud Lead & Data Lead (3 integrantes universitarios)  
**Repositorio:** `https://github.com/25460717/data-startup-autolavado-la-estancia`

---

## 1. Modelo de Cobro y Escalabilidad Financiera

- **Modelo elegido:** Suscripción semanal / mensual (SaaS) para autolavados locales.
- **Precio acordado con el cliente aliado (La Estancia):** **$600 MXN semanales** ($\approx$ **$2,400 MXN mensuales**).
- **Costo base de nube (capa gratuita / serverless CPU):**
  - **1 negocio:** $0 MXN/mes (capa gratuita Cloud Run / Render / Cloudflare Tunnel).
  - **10 negocios:** ~$280 MXN/mes ($15 USD aprox. por instancia compartida + DB administrada básica).
  - **100 negocios:** ~$1,800 MXN/mes ($95 USD aprox. por clúster serverless autoescalado + PostgreSQL).

$$\text{Margen por cliente} = \text{Precio mensual} - \frac{\text{Costo de nube mensual}}{\text{Número de clientes}}$$

| Escenario | Clientes Activos | Precio Mensual / Cliente | Costo de Nube Mensual | Costo por Cliente | Margen por Cliente |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Piloto (Actual)** | 1 | $2,400 MXN | $0 MXN | $0.00 MXN | **$2,400.00 MXN** |
| **Crecimiento** | 10 | $2,400 MXN | $280 MXN | $28.00 MXN | **$2,372.00 MXN** |
| **Escala Regional** | 100 | $2,400 MXN | $1,800 MXN | $18.00 MXN | **$2,382.00 MXN** |

---

## 2. Guion de Pitch (7 Minutos) + Preguntas (5 Minutos)

1. **Minuto 0:00 – 1:00 | Problema y Cliente:** Autolavado Expréss La Estancia llevaba sus ventas sin analítica predictiva ni corte digital en vivo; compraban insumos "a ojo" y no sabían cuántos lavadores programar.
2. **Minuto 1:00 – 3:00 | Demo en Vivo (ERP sin Streamlit):** Mostrar la app web en celular/navegador: cobrar 1 servicio en Caja POS, probar el rechazo de un dato inválido ($-50 / fecha futura), y ver cómo se actualizan al instante las gráficas del Dashboard, Inventario y Finanzas.
3. **Minuto 3:00 – 4:15 | Arquitectura Cloud:** Explicar el flujo Ingesta $\rightarrow$ Cola/Worker $\rightarrow$ `raw/` y `clean/` $\rightarrow$ Base de datos $\rightarrow$ API `/pronostico` y `/clasificar`, Docker, Kubernetes, Terraform y por qué CPU basta (< 80 ms) sin pagar GPU.
4. **Minuto 4:15 – 5:30 | Modelos y Blindaje (E3 & E4):** Explicar FFT (ciclos de 7 y 15 días), OLS NumPy vs sklearn, SARIMA con banda del 95%, Backtesting Walk-Forward vs Ingenuo, RNN en NumPy, Cadena de Markov y anonimización LFPDPPP.
5. **Minuto 5:30 – 7:00 | Costos, Precio y Cierre:** Mostrar la tabla de $2,400 MXN/mes ($600/semana), margen > 98% al escalar a 100 clientes y siguientes pasos.

---

## 3. Plan de Video (2 Minutos - Plan B)
- **0:00 – 0:30:** Problema del autolavado y propuesta de valor.
- **0:30 – 1:20:** Grabación de pantalla cobrando en Caja POS, viendo actualizarse el Dashboard, Inventario y Pronóstico ARIMA/E4.
- **1:20 – 2:00:** Resumen de arquitectura en la nube, seguridad y modelo de negocio ($600 MXN/semana).

---

## 4. Checklist de Bonos y Declaración de IA Generativa
- **[+5 puntos] Negocio aliado real:** Datos históricos reales de más de 6 años (103,309 registros) de Autolavado Expréss La Estancia.
- **[+5 puntos] Validación del cliente:** Carta o video breve del dueño confirmando el uso del sistema y disposición de pago ($600 MXN semanales).
- **Declaración de uso de IA Generativa:** Se utilizaron asistentes de IA generativa como apoyo para acelerar la estructuración de código FastAPI, maquetación HTML/Tailwind, pruebas unitarias y redacción técnica; todo el código, métricas y modelos fueron ejecutados, validados y comprendidos por el equipo.
