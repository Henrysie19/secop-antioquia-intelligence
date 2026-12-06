# 📊 SECOP Antioquia Intelligence — Pipeline ETL End-to-End & Analítica B2B

![Python](https://shields.io)
![PostgreSQL](https://shields.io)
![Docker](https://shields.io)
![Pandas](https://shields.io)
![Streamlit](https://shields.io)

## 📌 Descripción del Proyecto

**SECOP Antioquia Intelligence** es una solución de ingeniería de datos y analítica aplicada de extremo a extremo (*end-to-end*) que extrae, depura y modela datos oficiales de contratación pública en Colombia (**SECOP II - Datos Abiertos Colombia**), acotados al departamento de **Antioquia**.

El sistema resuelve tres problemas críticos que enfrentan las pequeñas y medianas empresas (pymes) al licitar con el Estado:
1. **Detección tardía de oportunidades:** Centraliza procesos competitivos abiertos filtrables por palabras clave, municipio y cuantía.
2. **Cotización a ciegas:** Calcula el porcentaje de descuento histórico ganador por entidad compradora y categoría (UNSPSC) para optimizar la oferta económica sin sacrificar margen.
3. **Desconocimiento de la competencia:** Perfila a los contratistas habituales de cada entidad, su frecuencia de adjudicación y ticket promedio.

---

## 🏗️ Arquitectura y Flujo de Datos (Medallón)

El proyecto implementa una **Arquitectura Medallón** (`raw` → `clean` → `analytics`) sobre **PostgreSQL 16** contenedorizado en **Docker**, garantizando idempotencia, trazabilidad y bajo consumo de memoria mediante procesamiento por lotes (*chunking*).

```mermaid
flowchart TD
    subgraph Fuente ["1. Fuente Externa (Datos Abiertos Colombia)"]
        API[("API Socrata SECOP II<br/>(Procesos & Contratos - Antioquia)")]
    end

    subgraph Ingesta ["2. Extracción Paginada (Python)"]
        EXT["secop_client.py<br/>Generadores por lotes (5k filas)"]
    end

    subgraph Storage ["3. Data Warehouse (Docker + PostgreSQL 16)"]
        RAW[("Esquema: raw<br/>Almacenamiento híbrido JSONB")]
        CLEAN[("Esquema: clean<br/>Datos tipados, sin duplicados ni outliers")]
        MART[("Esquema: analytics<br/>Data Marts de negocio")]
    end

    subgraph Procesamiento ["4. Saneamiento y Reglas de Calidad (Pandas + SQL)"]
        TRF["clean_procesos.py<br/>Normalización NITs + Filtro P99"]
        MRT["build_marts.py<br/>Métricas de descuento y competencia"]
    end

    subgraph Consumo ["5. Capa de Presentación B2B"]
        UI["Streamlit + Plotly<br/>Radar de Oportunidades & Inteligencia"]
    end

    API -->|HTTPS / JSON| EXT
    EXT -->|UPSERT Idempotente| RAW
    RAW --> TRF
    TRF --> CLEAN
    CLEAN --> MRT
    MRT --> MART
    MART -->|SQLAlchemy + pg8000| UI
```

---

## 🗂️ Estructura del Repositorio

```text
secop-antioquia-intelligence/
├── docker/
│   └── init.sql                 # Inicialización de esquemas (raw, clean, analytics) y tablas de auditoría
├── src/
│   ├── extract/
│   │   └── secop_client.py      # Cliente paginado para API Socrata (Datos Abiertos)
│   ├── transform/
│   │   ├── clean_procesos.py    # Limpieza de textos, NITs, fechas y filtrado de outliers (P99)
│   │   └── build_marts.py       # Construcción de Data Marts analíticos en SQL
│   └── load/
│       └── db_loader.py         # Carga incremental e idempotente (ON CONFLICT DO UPDATE)
├── pipeline/
│   ├── run_extract.py           # Orquestador de ingesta hacia capa RAW
│   └── run_transform.py         # Orquestador de transformación (RAW -> CLEAN -> ANALYTICS)
├── app/
│   └── main.py                  # Dashboard interactivo en Streamlit y Plotly
├── .env.example                 # Plantilla de variables de entorno
├── .gitignore                   # Exclusión de entornos virtuales, secretos y volúmenes locales
├── docker-compose.yml           # Orquestación de infraestructura PostgreSQL 16
├── requirements.txt             # Dependencias fijadas del proyecto
└── README.md                    # Documentación técnica
```

---

## ⚙️ Decisiones Técnicas y Reglas de Calidad de Datos

* **Almacenamiento Híbrido (`JSONB`) en Capa `raw`:** Evita fallos en los pipelines ante cambios inesperados de esquema en la API gubernamental y permite reprocesamientos históricos sin volver a consultar la fuente externa.
* **Idempotencia (`UPSERT`):** Las cargas hacia PostgreSQL utilizan `ON CONFLICT DO UPDATE`, permitiendo reejecutar el pipeline diariamente sin generar registros duplicados.
* **Normalización de NITs Colombianos:** Expresiones regulares que estandarizan documentos tributarios eliminando puntos, guiones y dígitos de verificación para consolidar correctamente a cada contratista.
* **Saneamiento de Anomalías (Outliers):** Exclusión de registros con cuantías inválidas (`$0` o `$1` COP) y filtrado de errores de digitación extremos mediante el **Percentil 99 (P99)**.
* **Segmentación de Modalidades:** Diferenciación explícita entre contratación directa y procesos competitivos (*Mínima Cuantía, Selección Abreviada, Licitación Pública*).

---

## 🚀 Guía de Instalación y Ejecución Local

### 1. Prerrequisitos
* [Docker Desktop](https://docker.com) activo.
* Python 3.11 o 3.12.

### 2. Clonar el repositorio y configurar variables de entorno
```bash
git clone https://github.com
cd secop-antioquia-intelligence

# Crear archivo .env a partir de la plantilla
cp .env.example .env
```

### 3. Levantar el Data Warehouse en Docker
```bash
docker compose up -d
```

### 4. Crear entorno virtual e instalar dependencias
```bash
python -m venv .venv
# En Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# En Linux/Mac:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 5. Ejecutar los pipelines ETL y lanzar la aplicación
```bash
# Paso 1: Extraer datos de SECOP II (Antioquia) hacia la capa RAW
python -m pipeline.run_extract

# Paso 2: Limpiar datos y construir capas CLEAN y ANALYTICS
python -m pipeline.run_transform

# Paso 3: Iniciar la aplicación web en Streamlit
streamlit run app/main.py
```

---

## 📸 Vista Previa del Producto


## 📸 Vista Previa del Producto

### 🎯 Radar de Oportunidades Abiertas
![Radar de Oportunidades](docs/Radar_Licitaciones.png)

### 💰 Análisis de Descuentos Ganadores por Entidad
![Predictor de Descuentos](docs/predictor_descuento_por_entidad.png)

### 🏆 Inteligencia de Competidores
![Inteligencia de Competidores](docs/inteligencia_competidores.png)


---

## 🔮 Roadmap (Próximas Mejoras)

* [ ] **Modelo Predictivo de Descuento Óptimo:** Entrenamiento de modelo de regresión con **LightGBM** y registro de experimentos en **MLflow**.
* [ ] **Clasificación Semántica (NLP):** Implementación de *embeddings* en español para detectar licitaciones afines al perfil de cada empresa más allá de coincidencias exactas de palabras clave.
* [ ] **Escalabilidad Big Data:** Migración del motor de transformación a **PySpark + Delta Lake en Databricks** para procesar el histórico completo a nivel nacional (+10M de registros).

---

## 👨‍💻 Autor

**Henry Sierra** — *Data Analyst & Aspiring Data Engineer*  
📍 Medellín, Antioquia, Colombia  
🔗 [LinkedIn](https://www.linkedin.com/in/henry-sierra/) | [GitHub](https://github.com/Henrysie19)
