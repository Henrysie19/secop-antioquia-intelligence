import logging
import os
from typing import Any, Dict, Generator, List, Optional
from dotenv import load_dotenv
from sodapy import Socrata

load_dotenv(override=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class SecopClient:
    """Cliente paginado para extraer datos de SECOP II desde Datos Abiertos Colombia."""

    def __init__(self) -> None:
        self.domain: str = os.getenv("SOCRATA_DOMAIN", "www.datos.gov.co")
        app_token: Optional[str] = os.getenv("SOCRATA_APP_TOKEN") or None
        self.client = Socrata(self.domain, app_token, timeout=60)

    def fetch_in_batches(
        self,
        dataset_id: str,
        where_clause: str,
        order_by: str,
        batch_size: int = 10000,
        max_records: Optional[int] = None,
    ) -> Generator[List[Dict[str, Any]], None, None]:
        """Genera lotes de registros paginados para evitar desbordamiento de RAM."""
        offset = 0
        total_fetched = 0

        while True:
            current_limit = batch_size
            if max_records is not None:
                remaining = max_records - total_fetched
                if remaining <= 0:
                    break
                current_limit = min(batch_size, remaining)

            logger.info(
                f"Consultando dataset {dataset_id} | offset={offset} | limit={current_limit}"
            )
            try:
                results: List[Dict[str, Any]] = self.client.get(
                    dataset_id,
                    where=where_clause,
                    order=order_by,
                    limit=current_limit,
                    offset=offset,
                )
            except Exception as e:
                logger.error(f"Error consultando API Socrata en offset {offset}: {e}")
                raise

            if not results:
                logger.info("No hay más registros disponibles para extraer.")
                break

            yield results

            fetched_count = len(results)
            total_fetched += fetched_count
            offset += fetched_count

            if fetched_count < current_limit:
                break

    def close(self) -> None:
        self.client.close()
