import logging
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from src.transform.clean_procesos import SecopTransformer
from src.transform.build_marts import AnalyticsMartBuilder

logger = logging.getLogger(__name__)


def run_transformation_pipeline() -> None:
    logger.info("=== INICIANDO PIPELINE DE TRANSFORMACIÓN (RAW -> CLEAN -> ANALYTICS) ===")
    
    transformer = SecopTransformer()
    clean_proc = transformer.process_procesos()
    clean_cont = transformer.process_contratos()

    if clean_proc > 0 or clean_cont > 0:
        mart_builder = AnalyticsMartBuilder()
        mart_builder.build_all_marts()
        logger.info("=== PIPELINE DE TRANSFORMACIÓN COMPLETADO ===")
    else:
        logger.warning("No se encontraron registros suficientes para construir los Data Marts.")


if __name__ == "__main__":
    run_transformation_pipeline()
