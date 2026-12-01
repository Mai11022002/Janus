import os
import mysql.connector

def get_db_connection():
    config = {
        "host": os.getenv("DB_HOST"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "database": os.getenv("DB_NAME"),
    }

    # TiDB Cloud only accepts encrypted connections; local MySQL doesn't need this
    if os.getenv("DB_SSL", "false").lower() == "true":
        import certifi
        config.update(
            ssl_ca=certifi.where(),
            ssl_verify_cert=True,
            ssl_verify_identity=True,
        )

    return mysql.connector.connect(**config)
