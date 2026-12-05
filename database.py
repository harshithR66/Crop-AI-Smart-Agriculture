import mysql.connector
from mysql.connector import Error


def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="admin",
            database="crop_ai_db",
            port=3306
        )

        return connection

    except Error as e:
        print("MySQL connection error:", e)
        return None
