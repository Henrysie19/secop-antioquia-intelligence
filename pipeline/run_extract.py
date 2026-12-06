import logging
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Añadir raíz del proyecto al PYTHONPATH
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from src.extract.secop_client import SecopClient
from src.load.db_loader import PostgresLoader

load_dotenv()
logger = logging.getLogger(__name__)


def run_extraction(max_records_test: int = 20000) -> None:
    client = SecopClient()
    loader = PostgresLoader()

    procesos_id = os.getenv("PROCESOS_DATASET_ID", "p6dx-8zbt")
    contratos_id = os.getenv("CONTRATOS_DATASET_ID", "jbjy-vk9h")

    try:
        # 1. Extraer Procesos de Contratación en Antioquia
        logger.info("=== Iniciando extracción de SECOP II - Procesos (Antioquia) ===")
        where_procesos = (
            "departamento_entidad = 'Antioquia' "
            "AND fecha_de_publicacion_del >= '2025-01-01T00:00:00'"
        )
        total_proc = 0
        for batch in client.fetch_in_batches(
            dataset_id=procesos_id,
            where_clause=where_procesos,
            order_by="fecha_de_publicacion_del DESC",
            batch_size=5000,
            max_records=max_records_test,
        ):
            inserted = loader.upsert_procesos(batch)
            total_proc += inserted
            logger.info(f"Procesos insertados/actualizados acumulados: {total_proc}")

        # 2. Extraer Contratos Electrónicos en Antioquia
        logger.info("=== Iniciando extracción de SECOP II - Contratos (Antioquia) ===")
        where_contratos = (
            "departamento = 'Antioquia' "
            "AND fecha_de_firma >= '2025-01-01T00:00:00'"
        )
        total_cont = 0
        for batch in client.fetch_in_batches(
            dataset_id=contratos_id,
            where_clause=where_contratos,
            order_by="fecha_de_firma DESC",
            batch_size=5000,
            max_records=max_records_test,
        ):
            inserted = loader.upsert_contratos(batch)
            total_cont += inserted
            logger.info(f"Contratos insertados/actualizados acumulados: {total_cont}")

        logger.info(f"Extracción finalizada con éxito. Procesos: {total_proc} | Contratos: {total_cont}")

    finally:
        client.close()


if __name__ == "__main__":
    run_extraction(max_records_test=20000)
