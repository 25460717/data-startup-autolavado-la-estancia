# E4 · Blindaje: Seguridad en la Nube y Validación Avanzada de Modelos

**Proyecto:** Autolavado Expréss La Estancia  
**Materias:** Cómputo en la Nube (IAD-2408, Unidad 4) & Analítica de Datos (IAD-2403, Unidad 3)

---

## 1. Modelo de Responsabilidad Compartida

| Capa / Componente | Responsabilidad del Proveedor Cloud | Responsabilidad del Equipo (La Estancia) |
| :--- | :--- | :--- |
| **Infraestructura física y red base** | Seguridad física de centros de datos, hardware, hipervisor y disponibilidad de red. | Configuración de subredes privadas, reglas de firewall (solo puerto 443/HTTPS expuesto) y cierre de SSH. |
| **Almacenamiento (Data Lake / DB)** | Durabilidad del servicio S3/Cloud Storage, cifrado en reposo con KMS administrado. | Separación de zonas `raw/` y `clean/`, políticas de acceso de mínimo privilegio y respaldos periódicos. |
| **Contenedores y Serverless** | Aislamiento de runtime (Cloud Run / ECS / Lambda) y parches del SO base administrado. | Construcción de imágenes ligeras sin secretos embebidos y escaneo de vulnerabilidades con Trivy. |
| **API y Aplicación Web (ERP)** | Terminación TLS/HTTPS en el balanceador de carga. | Validación estricta de entrada en ingesta, anonimización LFPDPPP, autenticación y control de tasa. |
| **Identidad y Secretos** | Disponibilidad de IAM y gestor de secretos (Secrets Manager / Key Vault). | Uso de roles de servicio específicos, MFA en cuenta raíz y cero credenciales en Git. |

---

## 2. Matriz de Riesgos (Probabilidad × Impacto)

| # | Riesgo | Tipo | Prob. | Impacto | Mitigación Concreta |
| :-: | :--- | :---: | :---: | :---: | :--- |
| 1 | **Envenenamiento de datos por ingesta** (precios $\le 0$, fechas futuras, outliers) | IA / Datos | Alta | Alto | Validación estricta Pydantic/FastAPI antes de escribir en `clean/` o BD; rechazo HTTP 400. |
| 2 | **Fuga de datos personales de clientes** (placas, nombres, teléfonos) | Legal / Privacidad | Media | Alto | Anonimización automática con hash parcial SHA-256 (`_anonimizar_placa`) conforme a LFPDPPP. |
| 3 | **Deriva del modelo (Model Drift)** por cambios de temporada o tarifas | IA | Media | Medio | Monitoreo semanal con *Backtesting Walk-Forward* y reentrenamiento automático en vivo sobre BD. |
| 4 | **Abuso del endpoint `/pronostico` o `/clasificar`** (DoS / scraping) | API / IA | Media | Medio | Rate limiting por IP/cliente, validación de rangos (`dias` entre 7 y 30) y timeouts estrictos. |
| 5 | **Exposición de secretos en repositorio Git** (`SUPABASE_KEY`, tokens) | Seguridad | Media | Crítico | `.gitignore` estricto para `.env` y `secrets.toml`, escaneo con `gitleaks` y variables de entorno. |
| 6 | **Acceso excesivo en roles IAM del worker** | Nube | Baja | Alto | Política de mínimo privilegio: el worker solo lee `raw/` y escribe `clean/`. |
| 7 | **Vulnerabilidades en imágenes Docker** | Contenedores | Media | Medio | Uso de imágenes `python:3.11-slim` y escaneo periódico con `trivy image`. |
| 8 | **Pérdida de datos ante caída de contenedor efímero** | Disponibilidad | Alta | Alto | Persistencia en SQLite WAL / PostgreSQL administrado y respaldos en `data/clean/`. |

---

## 3. Reporte de Auditoría de Seguridad (5 Hallazgos: Antes y Después)

| # | Herramienta / Revisión | Hallazgo (Antes) | Corrección Aplicada (Después) | Evidencia |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Validación de Ingesta** | Posibilidad de registrar ventas con precio $\le 0$ o fechas futuras contaminando series de tiempo. | Validación estricta en `POST /api/ventas` rechazando precios $\le 0$, $> 5000$, fechas futuras y horas inválidas. | Probado en `tests/test_ingesta_y_e4.py` (HTTP 400). |
| 2 | **Privacidad (LFPDPPP)** | Placas completas almacenadas en texto plano en notas de ticket. | Implementación de `_anonimizar_placa()` con enmascaramiento y hash SHA-256 parcial en `clientes_vehiculos`. | Tabla `clientes_vehiculos` sin PII. |
| 3 | **Gitleaks / Secretos en Git** | Posible riesgo de subir `.env` o `secrets.toml` con llaves de nube. | Exclusión explícita en `.gitignore` y uso exclusivo de plantillas `.example` y variables de entorno. | `git ls-files` limpio de secretos. |
| 4 | **IAM / Mínimo Privilegio** | Permisos amplios en políticas iniciales de prueba. | Roles separados en `infra/terraform/main.tf` limitando al worker únicamente a lectura en `raw/` y escritura en `clean/`. | `infra/terraform/main.tf`. |
| 5 | **Trivy / Contenedores & Bitácora** | Imágenes base pesadas y falta de trazabilidad de ingesta cruda. | Migración a `python:3.11-slim`, bitácora de auditoría en `data/raw/ingesta_*.jsonl` y puerto único HTTPS expuesto vía túnel/LB. | `services/web_erp/Dockerfile` y `data/raw/`. |
