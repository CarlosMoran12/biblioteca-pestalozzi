import os

from dotenv import load_dotenv


# Carga las variables de entorno desde el archivo .env.
load_dotenv()


class Config:
    """Configuración general de la aplicación."""

    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        "super_secret_key_for_flash_messages",
    )

    # Configuración de PostgreSQL.
    DB_HOST = os.environ.get(
        "DB_HOST",
        "localhost",
    )

    DB_PORT = os.environ.get(
        "DB_PORT",
        "5432",
    )

    DB_NAME = os.environ.get(
        "DB_NAME",
        "biblioteca_pestalozzi",
    )

    DB_USER = os.environ.get(
        "DB_USER",
        "postgres",
    )

    DB_PASSWORD = os.environ.get(
        "DB_PASSWORD",
        "",
    )

    # Aiven requiere conexiones SSL.
    DB_SSLMODE = os.environ.get(
        "DB_SSLMODE",
        "require",
    )