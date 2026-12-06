import logging
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

load_dotenv(override=True)
logger = logging.getLogger(__name__)


class AnalyticsMartBuilder:
    """Construye las tablas agregadas de negocio en el esquema ANALYTICS."""

    def __init__(self) -> None:
        user = os.getenv("POSTGRES_USER")
        password = os.getenv("POSTGRES_PASSWORD")
        host = os.getenv("POSTGRES_HOST", "127.0.0.1")
        port = os.getenv("POSTGRES_PORT", "5433")
        db = os.getenv("POSTGRES_DB")

        db_url = f"postgresql+pg8000://{user}:{password}@{host}:{port}/{db}"
        self.engine: Engine = create_engine(db_url, pool_pre_ping=True)

    def build_all_marts(self) -> None:
        with self.engine.begin() as conn:
            # 1. Mart: Inteligencia de Descuentos por Entidad y Categoría
            logger.info("Construyendo analytics.inteligencia_entidades...")
            conn.execute(text("DROP TABLE IF EXISTS analytics.inteligencia_entidades;"))
            conn.execute(text("""
                CREATE TABLE analytics.inteligencia_entidades AS
                WITH adjudicados AS (
                    SELECT 
                        entidad,
                        ciudad,
                        codigo_unspsc,
                        modalidad,
                        precio_base,
                        valor_adjudicado,
                        num_oferentes,
                        ROUND(((1 - (valor_adjudicado / NULLIF(precio_base, 0))) * 100)::numeric, 2) AS pct_descuento
                    FROM clean.procesos
                    WHERE es_competitivo = TRUE
                      AND valor_adjudicado > 0
                      AND precio_base > 0
                      AND valor_adjudicado <= precio_base
                )
                SELECT 
                    entidad,
                    MAX(ciudad) AS ciudad,
                    codigo_unspsc,
                    COUNT(*) AS total_procesos_adjudicados,
                    ROUND(AVG(precio_base)::numeric, 0) AS presupuesto_promedio,
                    ROUND(AVG(pct_descuento)::numeric, 2) AS descuento_promedio_pct,
                    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pct_descuento)::numeric, 2) AS descuento_mediana_pct,
                    ROUND(AVG(num_oferentes)::numeric, 1) AS promedio_oferentes
                FROM adjudicados
                GROUP BY entidad, codigo_unspsc
                HAVING COUNT(*) >= 1;
            """))

            # 2. Mart: Ranking de Competidores Históricos por Entidad
            logger.info("Construyendo analytics.top_competidores...")
            conn.execute(text("DROP TABLE IF EXISTS analytics.top_competidores;"))
            conn.execute(text("""
                CREATE TABLE analytics.top_competidores AS
                SELECT 
                    entidad,
                    nit_proveedor,
                    proveedor_ganador,
                    COUNT(*) AS contratos_ganados,
                    ROUND(SUM(valor_contrato)::numeric, 0) AS monto_total_ganado,
                    ROUND(AVG(valor_contrato)::numeric, 0) AS ticket_promedio,
                    MAX(fecha_firma) AS ultimo_contrato_fecha
                FROM clean.contratos
                WHERE nit_proveedor IS NOT NULL
                GROUP BY entidad, nit_proveedor, proveedor_ganador
                ORDER BY entidad, contratos_ganados DESC;
            """))

            # 3. Mart: Radar de Oportunidades Abiertas en Antioquia
            logger.info("Construyendo analytics.oportunidades_abiertas...")
            conn.execute(text("DROP TABLE IF EXISTS analytics.oportunidades_abiertas;"))
            conn.execute(text("""
                CREATE TABLE analytics.oportunidades_abiertas AS
                SELECT 
                    id_del_proceso,
                    fecha_publicacion,
                    fecha_cierre,
                    entidad,
                    ciudad,
                    modalidad,
                    estado_proceso,
                    codigo_unspsc,
                    objeto_contrato,
                    precio_base,
                    url_secop
                FROM clean.procesos
                WHERE es_competitivo = TRUE
                  AND (
                      estado_proceso ILIKE '%Abierto%' 
                      OR estado_proceso ILIKE '%Publicado%'
                      OR estado_proceso ILIKE '%Evaluación%'
                  )
                ORDER BY fecha_publicacion DESC;
            """))

        logger.info("Tablas de negocio en esquema ANALYTICS construidas exitosamente.")
