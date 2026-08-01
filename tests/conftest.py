import pytest

from storage.db import ensure_schema, get_connection


@pytest.fixture()
def pg_conn():
    try:
        conn = get_connection(retries=1, delay_seconds=0.5)
    except ConnectionError:
        pytest.skip("Postgres no está accesible — omitiendo tests que lo requieren")
    ensure_schema(conn)

    def _truncate():
        with conn.cursor() as cur:
            cur.execute(
                """
                TRUNCATE staging_works, curated_works, quarantine_works,
                         staging_recordings, curated_recordings, quarantine_recordings
                RESTART IDENTITY
                """
            )
        conn.commit()

    # Se trunca antes Y después: este Postgres se comparte con la corrida real
    # del pipeline (misma base/volumen), así que un test no debe dejar residuo
    # que contamine la evidencia de una corrida posterior.
    _truncate()
    yield conn
    _truncate()
    conn.close()
