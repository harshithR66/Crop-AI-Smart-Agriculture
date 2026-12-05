import os
from pathlib import Path
import mysql.connector
from mysql.connector import Error

BASE_DIR = Path(__file__).resolve().parent
CA_FILE = BASE_DIR / "ca.pem"


def get_db_connection():
    try:
        host = os.getenv("DB_HOST", "localhost")

        config = {
            "host": host,
            "port": int(os.getenv("DB_PORT", "3306")),
            "user": os.getenv("DB_USER", "root"),
            "password": os.getenv("DB_PASSWORD", "admin"),
            "database": os.getenv("DB_NAME", "crop_ai_db"),
            "connection_timeout": 15
        }

        # Enable SSL for Aiven cloud MySQL
        if host not in ("localhost", "127.0.0.1"):
            if not CA_FILE.is_file():
                raise FileNotFoundError("Aiven CA certificate ca.pem is missing.")

            config.update({
                "ssl_ca": str(CA_FILE),
                "ssl_verify_cert": True,
                "ssl_verify_identity": True
            })

        return mysql.connector.connect(**config)

    except (Error, FileNotFoundError, ValueError) as e:
        print("MySQL connection error:", e)
        return None
