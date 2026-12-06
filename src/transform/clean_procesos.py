import logging
import os
import re
from typing import Optional
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

load_dotenv(override=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class SecopTransformer:
    """Transforma y sanea los datos crudos (JSONB) de SECOP II hacia la capa CLEAN."""

    def __init__(self) -> None:
        user = os.getenv("POSTGRES_USER")
        password = os.getenv("POSTGRES_PASSWORD")
        host = os.getenv("POSTGRES_HOST", "127.0.0.1")
        port = os.getenv("POSTGRES_PORT", "5433")
        db = os.getenv("POSTGRES_DB")

        db_url = f"postgresql+pg8000://{user}:{password}@{host}:{port}/{db}"
        self.engine: Engine = create_engine(db_url, pool_pre_ping=True)

    @staticmethod
    def clean_nit(nit_value: Optional[str]) -> Optional[str]:
        """Estandariza NITs colombianos eliminando puntos, guiones y dígito de verificación."""
        if pd.isna(nit_value) or not str(nit_value).strip():
            return None
        nit_str = str(nit_value).strip()
        # Si tiene guion (ej. 890900286-1), nos quedamos con la raíz antes del guion
        if "-" in nit_str:
            nit_str = nit_str.split("-")[0]
        # Dejar solo dígitos
        digits = re.sub(r"\D", "", nit_str)
        # Si tiene 10 dígitos y empieza por 8 o 9 (persona jurídica con DV pegado), quitar último dígito
        if len(digits) == 10 and digits.startswith(("8", "9")):
            digits = digits[:9]
        return digits if len(digits) >= 6 else None

    def process_procesos(self) -> int:
        logger.info("Extrayendo datos crudos de raw.secop_procesos...")
        query = text("""
            SELECT 
                id_del_proceso,
                fecha_publicacion,
                payload->>'entidad' AS entidad,
                payload->>'nit_entidad' AS nit_entidad_raw,
                payload->>'ciudad_entidad' AS ciudad,
                payload->>'modalidad_de_contratacion' AS modalidad,
                payload->>'estado_del_procedimiento' AS estado_proceso,
                payload->>'estado_resumen' AS estado_resumen,
                payload->>'descripci_n_del_procedimiento' AS objeto_contrato,
                payload->>'codigo_principal_de_categoria' AS codigo_unspsc,
                payload->>'precio_base' AS precio_base_raw,
                payload->>'valor_total_adjudicacion' AS valor_adjudicado_raw,
                payload->>'proveedores_unicos_con' AS num_oferentes_raw,
                payload->>'fecha_de_recepcion_de' AS fecha_cierre_raw,
                payload->'urlproceso'->>'url' AS url_secop
            FROM raw.secop_procesos
        """)

        df = pd.read_sql(query, self.engine)
        if df.empty:
            logger.warning("No hay registros en raw.secop_procesos para transformar.")
            return 0

        logger.info(f"Procesando {len(df)} registros de procesos...")

        # 1. Limpieza de identificadores y textos
        df["nit_entidad"] = df["nit_entidad_raw"].apply(self.clean_nit)
        df["entidad"] = df["entidad"].fillna("NO ESPECIFICADA").str.strip().str.upper()
        df["ciudad"] = df["ciudad"].fillna("ANTIOQUIA").str.strip().str.title()
        df["modalidad"] = df["modalidad"].fillna("NO DEFINIDA").str.strip()
        df["objeto_contrato"] = df["objeto_contrato"].fillna("").str.strip()

        # 2. Conversión numérica segura
        df["precio_base"] = pd.to_numeric(df["precio_base_raw"], errors="coerce")
        df["valor_adjudicado"] = pd.to_numeric(df["valor_adjudicado_raw"], errors="coerce")
        df["num_oferentes"] = pd.to_numeric(df["num_oferentes_raw"], errors="coerce").fillna(0).astype(int)
        df["fecha_cierre"] = pd.to_datetime(df["fecha_cierre_raw"], errors="coerce")

        # 3. Reglas de calidad: Filtrar valores basura ($0, $1 o precios irreales)
        df = df[df["precio_base"] >= 100000].copy()  # Mínimo $100.000 COP

        # Filtrar outliers extremos (Percentil 99) para evitar errores de digitación en ceros
        p99 = df["precio_base"].quantile(0.99)
        df = df[df["precio_base"] <= p99].copy()

        # 4. Bandera de procesos competitivos vs contratación directa ("a dedo")
        df["es_competitivo"] = ~df["modalidad"].str.contains(
            "Contratación directa|Régimen Especial", case=False, na=False
        )

        # Seleccionar columnas limpias finales
        cols_clean = [
            "id_del_proceso", "fecha_publicacion", "fecha_cierre",
            "nit_entidad", "entidad", "ciudad", "modalidad", "es_competitivo",
            "estado_proceso", "estado_resumen", "codigo_unspsc", "objeto_contrato",
            "precio_base", "valor_adjudicado", "num_oferentes", "url_secop"
        ]
        df_clean = df[cols_clean].drop_duplicates(subset=["id_del_proceso"])

        # Guardar en esquema CLEAN
        df_clean.to_sql(
            name="procesos",
            con=self.engine,
            schema="clean",
            if_exists="replace",
            index=False,
            chunksize=2000,
        )
        logger.info(f"Tabla clean.procesos creada con {len(df_clean)} registros limpios.")
        return len(df_clean)

    def process_contratos(self) -> int:
        logger.info("Extrayendo datos crudos de raw.secop_contratos...")
        query = text("""
            SELECT 
                id_contrato,
                proceso_de_compra,
                fecha_firma,
                payload->>'nombre_entidad' AS entidad,
                payload->>'nit_entidad' AS nit_entidad_raw,
                payload->>'proveedor_adjudicado' AS proveedor_ganador,
                payload->>'documento_proveedor' AS nit_proveedor_raw,
                payload->>'tipodocproveedor' AS tipo_doc_proveedor,
                payload->>'modalidad_de_contratacion' AS modalidad,
                payload->>'codigo_de_categoria_principal' AS codigo_unspsc,
                payload->>'valor_del_contrato' AS valor_contrato_raw
            FROM raw.secop_contratos
        """)

        df = pd.read_sql(query, self.engine)
        if df.empty:
            logger.warning("No hay registros en raw.secop_contratos para transformar.")
            return 0

        logger.info(f"Procesando {len(df)} registros de contratos...")

        df["nit_entidad"] = df["nit_entidad_raw"].apply(self.clean_nit)
        df["nit_proveedor"] = df["nit_proveedor_raw"].apply(self.clean_nit)
        df["entidad"] = df["entidad"].fillna("NO ESPECIFICADA").str.strip().str.upper()
        df["proveedor_ganador"] = df["proveedor_ganador"].fillna("NO ESPECIFICADO").str.strip().str.upper()
        df["valor_contrato"] = pd.to_numeric(df["valor_contrato_raw"], errors="coerce")

        # Filtrar contratos válidos (>= $100.000 COP y <= P99)
        df = df[df["valor_contrato"] >= 100000].copy()
        p99 = df["valor_contrato"].quantile(0.99)
        df = df[df["valor_contrato"] <= p99].copy()

        cols_clean = [
            "id_contrato", "proceso_de_compra", "fecha_firma",
            "nit_entidad", "entidad", "nit_proveedor", "proveedor_ganador",
            "tipo_doc_proveedor", "modalidad", "codigo_unspsc", "valor_contrato"
        ]
        df_clean = df[cols_clean].drop_duplicates(subset=["id_contrato"])

        df_clean.to_sql(
            name="contratos",
            con=self.engine,
            schema="clean",
            if_exists="replace",
            index=False,
            chunksize=2000,
        )
        logger.info(f"Tabla clean.contratos creada con {len(df_clean)} registros limpios.")
        return len(df_clean)
