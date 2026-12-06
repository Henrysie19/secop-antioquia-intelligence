import json
import logging
import os
from typing import Any, Dict, List
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

load_dotenv(override=True)
logger = logging.getLogger(__name__)


class PostgresLoader:
    """Gestiona la carga idempotente hacia las tablas RAW de PostgreSQL."""

    def __init__(self) -> None:
        user = os.getenv("POSTGRES_USER")
        password = os.getenv("POSTGRES_PASSWORD")
        host = os.getenv("POSTGRES_HOST", "localhost")
        port = os.getenv("POSTGRES_PORT", "5432")
        db = os.getenv("POSTGRES_DB")

        db_url = f"postgresql+pg8000://{user}:{password}@{host}:{port}/{db}"
        self.engine: Engine = create_engine(db_url, pool_pre_ping=True)

    def upsert_procesos(self, records: List[Dict[str, Any]]) -> int:
        if not records:
            return 0

        query = text("""
            INSERT INTO raw.secop_procesos (id_del_proceso, fecha_publicacion, payload)
            VALUES (:id_del_proceso, :fecha_publicacion, CAST(:payload AS JSONB))
            ON CONFLICT (id_del_proceso) 
            DO UPDATE SET 
                payload = EXCLUDED.payload,
                ingested_at = CURRENT_TIMESTAMP;
        """)

        rows_to_insert = []
        for r in records:
            proc_id = r.get("id_del_proceso")
            if not proc_id:
                continue
            rows_to_insert.append({
                "id_del_proceso": str(proc_id),
                "fecha_publicacion": r.get("fecha_de_publicacion_del"),
                "payload": json.dumps(r, ensure_ascii=False),
            })

        with self.engine.begin() as conn:
            conn.execute(query, rows_to_insert)

        return len(rows_to_insert)

    def upsert_contratos(self, records: List[Dict[str, Any]]) -> int:
        if not records:
            return 0

        query = text("""
            INSERT INTO raw.secop_contratos (id_contrato, proceso_de_compra, fecha_firma, payload)
            VALUES (:id_contrato, :proceso_de_compra, :fecha_firma, CAST(:payload AS JSONB))
            ON CONFLICT (id_contrato) 
            DO UPDATE SET 
                payload = EXCLUDED.payload,
                ingested_at = CURRENT_TIMESTAMP;
        """)

        rows_to_insert = []
        for r in records:
            contrato_id = r.get("id_contrato")
            if not contrato_id:
                continue
            rows_to_insert.append({
                "id_contrato": str(contrato_id),
                "proceso_de_compra": r.get("proceso_de_compra"),
                "fecha_firma": r.get("fecha_de_firma"),
                "payload": json.dumps(r, ensure_ascii=False),
            })

        with self.engine.begin() as conn:
            conn.execute(query, rows_to_insert)

        return len(rows_to_insert)
