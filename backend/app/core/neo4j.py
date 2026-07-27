import logging
from typing import Optional
from neo4j import GraphDatabase, Driver
from app.core.config import settings

logger = logging.getLogger(__name__)

_driver: Optional[Driver] = None

def get_neo4j_driver() -> Driver:
    """
    Returns singleton instance of Neo4j driver using configuration settings.
    """
    global _driver
    if _driver is None:
        _driver = GraphDatabase.driver(
            settings.NEO4J_URI,
            auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
        )
    return _driver

def close_neo4j_driver():
    """
    Closes the global Neo4j driver connection pool on application shutdown.
    """
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None
        logger.info("Neo4j driver closed.")

def check_neo4j_health() -> bool:
    """
    Executes a simple 'RETURN 1' query to verify Neo4j database health.
    """
    try:
        driver = get_neo4j_driver()
        with driver.session() as session:
            result = session.run("RETURN 1 AS result")
            record = result.single()
            if record and record["result"] == 1:
                return True
    except Exception as e:
        logger.warning(f"Neo4j health check failed: {e}")
    return False
