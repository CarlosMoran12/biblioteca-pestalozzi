from flask import Flask, abort, redirect, render_template, request, session, url_for
from config import Config
from psycopg2 import pool
from werkzeug.security import generate_password_hash
import click

from app.db import close_db, get_db
from app.repositories.auth_repository import (
    crear_cuenta,
    existe_usuario,
)


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    app.config["TEMPLATES_AUTO_RELOAD"] = True
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    # =========================================================
    # SEGURIDAD GLOBAL Y CONTROL DE ROLES
    # =========================================================
    @app.before_request
    def proteger_rutas_y_validar_roles():
        """
        Protege toda la aplicación y aplica permisos por rol.

        Administrador:
            Acceso completo.

        Bibliotecario:
            Inventario, préstamos, lectores y reportes.
            No puede administrar cuentas pendientes.

        Consulta:
            Dashboard, consulta de inventario y reportes.
            No puede modificar inventario, gestionar préstamos
            ni administrar lectores.
        """

        endpoint = request.endpoint

        rutas_publicas = {
            "auth.login",
            "auth.register",
            "static",
        }

        if endpoint is None or endpoint in rutas_publicas:
            return None

        sesion_completa = all(
            (
                session.get("usuario_id"),
                session.get("nombre"),
                session.get("usuario"),
                session.get("rol"),
            )
        )

        roles_validos = {
            "Administrador",
            "Bibliotecario",
            "Consulta",
        }

        rol_actual = session.get("rol")

        if not sesion_completa or rol_actual not in roles_validos:
            session.clear()
            return redirect(url_for("auth.login"))

        # Cuentas pendientes: únicamente Administrador.
        rutas_solo_administrador = {
            "auth.cuentas_pendientes",
            "auth.aprobar_cuenta_pendiente",
            "auth.rechazar_cuenta_pendiente",
        }

        if endpoint in rutas_solo_administrador:
            if rol_actual != "Administrador":
                abort(403)
            return None

        # Módulos completos para Administrador y Bibliotecario.
        modulos_operativos = (
            "prestamos.",
            "usuarios.",
        )

        if endpoint.startswith(modulos_operativos):
            if rol_actual not in {"Administrador", "Bibliotecario"}:
                abort(403)
            return None

        # Inventario visible para Consulta, pero sin acciones de escritura.
        acciones_inventario_restringidas = {
            "inventario.save_book",
            "inventario.delete_book",
            "inventario.add_categoria",
            "inventario.delete_categoria",
        }

        if endpoint in acciones_inventario_restringidas:
            if rol_actual not in {"Administrador", "Bibliotecario"}:
                abort(403)
            return None

        return None

    @app.errorhandler(403)
    def acceso_denegado(error):
        """
        Página personalizada para accesos sin autorización.
        """
        return render_template("403.html"), 403

    @app.after_request
    def desactivar_cache_paginas_privadas(response):
        """
        Evita que el navegador conserve páginas privadas
        después de cerrar sesión.
        """

        response.headers["Cache-Control"] = (
            "no-store, no-cache, must-revalidate, max-age=0, private"
        )
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"

        return response

    # =========================================================
    # 1. INICIALIZAR EL POOL DE CONEXIONES
    # =========================================================
    try:
        app.db_pool = pool.ThreadedConnectionPool(
            minconn=5,
            maxconn=20,
            host=app.config["DB_HOST"],
            port=app.config["DB_PORT"],
            dbname=app.config["DB_NAME"],
            user=app.config["DB_USER"],
            password=app.config["DB_PASSWORD"],
            client_encoding="utf8",
        )

        app.extensions["db_pool"] = app.db_pool

        print("Pool de PostgreSQL inicializado correctamente.")

    except Exception as error:
        app.db_pool = None

        print(
            "Error crítico: no se pudo inicializar "
            f"el pool de PostgreSQL: {error}"
        )

    # =========================================================
    # 2. DEVOLVER CONEXIONES AL POOL
    # =========================================================
    app.teardown_appcontext(close_db)

    # =========================================================
    # 3. COMANDO: INICIALIZAR BASE DE DATOS
    # =========================================================
    @app.cli.command("init-db")
    def init_db_command():
        """
        Inicializa las tablas, índices y restricciones.
        """

        db = get_db()

        if db is None:
            click.echo(
                "Error: no se pudo conectar a la base de datos."
            )
            return

        cur = db.cursor()

        try:
            # =================================================
            # TABLA: CATEGORÍAS
            # =================================================
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS categorias (
                    id SERIAL PRIMARY KEY,
                    nombre VARCHAR(100) UNIQUE NOT NULL
                )
                """
            )

            cur.execute(
                """
                SELECT COUNT(*)
                FROM categorias
                """
            )

            if cur.fetchone()[0] == 0:
                categorias_iniciales = [
                    "Ficción",
                    "No Ficción",
                    "Ciencia",
                    "Historia",
                    "Infantil",
                    "Arte",
                    "Tecnología",
                    "Otros",
                ]

                for categoria in categorias_iniciales:
                    cur.execute(
                        """
                        INSERT INTO categorias (nombre)
                        VALUES (%s)
                        ON CONFLICT DO NOTHING
                        """,
                        (categoria,),
                    )

            # =================================================
            # TABLA: LIBROS
            # =================================================
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS libros (
                    id SERIAL PRIMARY KEY,
                    codigo VARCHAR(100) UNIQUE NOT NULL,
                    titulo VARCHAR(255) NOT NULL,
                    autor VARCHAR(255) NOT NULL,
                    categoria_id INTEGER
                        REFERENCES categorias(id)
                        ON DELETE RESTRICT,
                    estado_prestamo VARCHAR(20)
                        DEFAULT 'Disponible',
                    ubicacion VARCHAR(100) NOT NULL,
                    cantidad INTEGER NOT NULL DEFAULT 1,
                    precio_unitario NUMERIC(10, 2)
                        NOT NULL DEFAULT 0.00
                )
                """
            )

            # =================================================
            # TABLA: LECTORES
            # =================================================
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS lectores (
                    id SERIAL PRIMARY KEY,
                    nombre VARCHAR(100) NOT NULL,
                    apellido VARCHAR(100) NOT NULL,
                    tipo VARCHAR(20) NOT NULL
                        CHECK (
                            tipo IN (
                                'Estudiante',
                                'Profesor'
                            )
                        ),
                    nie VARCHAR(20) UNIQUE,
                    dui VARCHAR(20) UNIQUE,
                    telefono VARCHAR(20),
                    grado VARCHAR(50),
                    seccion VARCHAR(20),
                    correo VARCHAR(100),
                    activo BOOLEAN NOT NULL DEFAULT TRUE,
                    fecha_registro TIMESTAMP
                        NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    observaciones TEXT
                )
                """
            )

            # =================================================
            # TABLA: PRÉSTAMOS
            # =================================================
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS prestamos (
                    id SERIAL PRIMARY KEY,
                    tipo_prestamo VARCHAR(20) NOT NULL,
                    beneficiario VARCHAR(100) NOT NULL,
                    fecha_salida TIMESTAMP
                        NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    fecha_devolucion_limite DATE NOT NULL,
                    estado VARCHAR(20)
                        NOT NULL DEFAULT 'Activo'
                        CHECK (
                            estado IN (
                                'Activo',
                                'Devuelto',
                                'En Mora'
                            )
                        ),
                    observaciones TEXT
                )
                """
            )

            # =================================================
            # TABLA: DETALLES DE PRÉSTAMOS
            # =================================================
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS prestamo_detalles (
                    id SERIAL PRIMARY KEY,
                    prestamo_id INTEGER NOT NULL
                        REFERENCES prestamos(id)
                        ON DELETE CASCADE,
                    codigo_libro VARCHAR(100) NOT NULL
                        REFERENCES libros(codigo)
                        ON DELETE RESTRICT
                )
                """
            )

            # =================================================
            # TABLA: CUENTAS
            # =================================================
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS cuentas (
                    id SERIAL PRIMARY KEY,
                    nombre VARCHAR(150) NOT NULL,
                    usuario VARCHAR(80) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    rol VARCHAR(30) NOT NULL
                        DEFAULT 'Consulta'
                        CHECK (
                            rol IN (
                                'Administrador',
                                'Bibliotecario',
                                'Consulta'
                            )
                        ),
                    activo BOOLEAN NOT NULL DEFAULT TRUE,
                    fecha_creacion TIMESTAMP
                        NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    ultima_actualizacion TIMESTAMP
                        NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            # =================================================
            # RESTRICCIÓN ÚNICA DE DETALLES
            # =================================================
            cur.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS
                    uq_prestamo_libro
                ON prestamo_detalles (
                    prestamo_id,
                    codigo_libro
                )
                """
            )

            # =================================================
            # ÍNDICES
            # =================================================
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS
                    idx_prestamo_codigo
                ON prestamo_detalles(codigo_libro)
                """
            )

            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS
                    idx_prestamo_id
                ON prestamo_detalles(prestamo_id)
                """
            )

            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS
                    idx_cuentas_usuario
                ON cuentas(usuario)
                """
            )

            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS
                    idx_cuentas_activo
                ON cuentas(activo)
                """
            )

            db.commit()

            click.echo(
                "¡Base de datos inicializada correctamente!"
            )
            click.echo(
                "La tabla cuentas ya está disponible."
            )

        except Exception as error:
            db.rollback()

            click.echo(
                "Error crítico durante la inicialización: "
                f"{error}"
            )

        finally:
            cur.close()

    # =========================================================
    # 4. COMANDO: CREAR CUENTA
    # =========================================================
    @app.cli.command("crear-cuenta")
    @click.option(
        "--nombre",
        prompt="Nombre completo",
    )
    @click.option(
        "--usuario",
        prompt="Nombre de usuario",
    )
    @click.option(
        "--password",
        prompt="Contraseña",
        hide_input=True,
        confirmation_prompt="Repite la contraseña",
    )
    @click.option(
        "--rol",
        type=click.Choice(
            [
                "Administrador",
                "Bibliotecario",
                "Consulta",
            ],
            case_sensitive=False,
        ),
        default="Administrador",
        show_default=True,
    )
    def crear_cuenta_command(
        nombre,
        usuario,
        password,
        rol,
    ):
        """
        Crea una cuenta con contraseña cifrada.
        """

        nombre = nombre.strip()
        usuario = usuario.strip().lower()

        roles_validos = {
            "administrador": "Administrador",
            "bibliotecario": "Bibliotecario",
            "consulta": "Consulta",
        }

        rol = roles_validos.get(
            rol.lower(),
            "Consulta",
        )

        if not nombre:
            click.echo(
                "Error: el nombre no puede estar vacío."
            )
            return

        if len(usuario) < 4:
            click.echo(
                "Error: el usuario debe tener "
                "al menos 4 caracteres."
            )
            return

        if len(password) < 8:
            click.echo(
                "Error: la contraseña debe tener "
                "al menos 8 caracteres."
            )
            return

        if existe_usuario(usuario):
            click.echo(
                f"Error: el usuario '{usuario}' ya existe."
            )
            return

        password_hash = generate_password_hash(password)

        try:
            cuenta_id = crear_cuenta(
                nombre=nombre,
                usuario=usuario,
                password_hash=password_hash,
                rol=rol,
                activo=True,
            )

            click.echo("")
            click.echo(
                "Cuenta creada correctamente."
            )
            click.echo(
                f"ID: {cuenta_id}"
            )
            click.echo(
                f"Usuario: {usuario}"
            )
            click.echo(
                f"Rol: {rol}"
            )

        except Exception as error:
            click.echo(
                "No se pudo crear la cuenta: "
                f"{error}"
            )

    # =========================================================
    # 5. REGISTRAR BLUEPRINTS
    # =========================================================
    from app.controllers.auth_controller import auth_bp
    from app.controllers.home_controller import home_bp
    from app.controllers.inventario_controller import inventario_bp
    from app.controllers.prestamos_controller import prestamos_bp
    from app.controllers.usuarios_controller import usuarios_bp
    from app.controllers.reportes_controller import reportes_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(home_bp)

    app.register_blueprint(
        inventario_bp,
        url_prefix="/inventario",
    )

    app.register_blueprint(
        prestamos_bp,
        url_prefix="/prestamos",
    )

    app.register_blueprint(
        usuarios_bp,
        url_prefix="/usuarios",
    )

    app.register_blueprint(
        reportes_bp,
        url_prefix="/reportes",
    )

    return app