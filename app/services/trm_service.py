import json
import logging
import urllib.parse
import urllib.request
from datetime import date, datetime
from urllib.error import HTTPError, URLError

logger = logging.getLogger(__name__)


class TrmNoDisponible(Exception):
    """No se pudo obtener la TRM (sin red, sin dato o dato inválido)."""


class TrmService:
    URL = "https://www.datos.gov.co/resource/32sa-8pi3.json"
    TIMEOUT = 5                      # segundos
    _cache: dict[str, float] = {}    # solo guarda valores válidos (> 0)

    @staticmethod
    def _a_fecha(fecha: date | datetime | str | None) -> date:
        if fecha is None:
            return date.today()
        if isinstance(fecha, datetime):
            return fecha.date()
        if isinstance(fecha, date):
            return fecha
        try:
            return date.fromisoformat(str(fecha)[:10])
        except ValueError:
            raise TrmNoDisponible(f"Fecha no válida: {fecha}")

    @classmethod
    def obtener(cls, fecha: date | datetime | str | None = None) -> float:
        """TRM vigente en la fecha dada. Lanza TrmNoDisponible si falla."""
        clave = cls._a_fecha(fecha).isoformat()

        if clave in cls._cache:
            return cls._cache[clave]

        valor = cls._consultar(clave)
        cls._cache[clave] = valor      # nunca se cachea un fallo
        return valor

    @classmethod
    def _consultar(cls, dia: str) -> float:
        marca = f"{dia}T00:00:00.000"
        query = urllib.parse.urlencode({
            "$where": f"vigenciadesde <= '{marca}' AND vigenciahasta >= '{marca}'",
            "$order": "vigenciadesde DESC",
            "$limit": 1,
        })
        try:
            with urllib.request.urlopen(f"{cls.URL}?{query}", timeout=cls.TIMEOUT) as r:
                datos = json.loads(r.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as e:
            logger.warning("Fallo consultando TRM de %s: %s", dia, e)
            raise TrmNoDisponible("No se pudo consultar la TRM.") from e

        try:
            valor = float(datos[0]["valor"])
        except (IndexError, KeyError, TypeError, ValueError):
            logger.warning("Sin TRM para %s. Respuesta: %s", dia, datos)
            raise TrmNoDisponible(f"No hay TRM publicada para {dia}.")

        if valor <= 0:
            raise TrmNoDisponible(f"TRM inválida para {dia}.")
        return valor