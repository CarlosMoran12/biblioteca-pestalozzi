from flask import Flask
from config import Config
from psycopg2 import pool
import psycopg2
import click
from app.db import close_db, get_db

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    app.config['TEMPLATES_AUTO_RELOAD'] = True
    app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0
    
    # 1. Inicializar el pool de conexiones
    try:
        app.db_pool = pool.ThreadedConnectionPool(
            5, 20,
            host=app.config['DB_HOST'],
            port=app.config['DB_PORT'],
            dbname=app.config['DB_NAME'],
            user=app.config['DB_USER'],
            password=app.config['DB_PASSWORD'],
            client_encoding='utf8'
        )
    except Exception as e:
        print(f"Error crítico: No se pudo inicializar el pool de PostgreSQL: {e}")

    # 2. Teardown para limpiar conexiones
    app.teardown_appcontext(close_db)
    
    # 3. Comando CLI para inicializar BD
    @app.cli.command("init-db")
    def init_db_command():
        """Inicializa las tablas de la BD con el esquema y restricciones reales."""
        db = get_db()
        if db is None:
            click.echo("Error: No se pudo conectar a la base de datos.")
            return
            
        cur = db.cursor()
        
        try:
            # TABLA: CATEGORIAS
            cur.execute('''
                CREATE TABLE IF NOT EXISTS categorias (
                    id SERIAL PRIMARY KEY,
                    nombre VARCHAR(100) UNIQUE NOT NULL
                )
            ''')
            cur.execute('SELECT COUNT(*) FROM categorias')
            if cur.fetchone()[0] == 0:
                categorias_iniciales = ['Ficción', 'No Ficción', 'Ciencia', 'Historia', 'Infantil', 'Arte', 'Tecnología', 'Otros']
                for cat in categorias_iniciales:
                    cur.execute('INSERT INTO categorias (nombre) VALUES (%s) ON CONFLICT DO NOTHING', (cat,))

            # TABLA: LIBROS
            cur.execute('''
                CREATE TABLE IF NOT EXISTS libros (
                    id SERIAL PRIMARY KEY,
                    codigo VARCHAR(100) UNIQUE NOT NULL,
                    titulo VARCHAR(255) NOT NULL,
                    autor VARCHAR(255) NOT NULL,
                    categoria_id INTEGER REFERENCES categorias(id) ON DELETE RESTRICT,
                    estado_prestamo VARCHAR(20) DEFAULT 'Disponible',
                    ubicacion VARCHAR(100) NOT NULL,
                    cantidad INTEGER NOT NULL DEFAULT 1,
                    precio_unitario NUMERIC(10,2) NOT NULL DEFAULT 0.00
                )
            ''')

            # TABLA: LECTORES
            cur.execute('''
                CREATE TABLE IF NOT EXISTS lectores (
                    id SERIAL PRIMARY KEY,
                    nombre VARCHAR(100) NOT NULL,
                    apellido VARCHAR(100) NOT NULL,
                    tipo VARCHAR(20) NOT NULL CHECK (tipo IN ('Estudiante','Profesor')),
                    nie VARCHAR(20) UNIQUE,
                    dui VARCHAR(20) UNIQUE,
                    telefono VARCHAR(20),
                    grado VARCHAR(50),
                    seccion VARCHAR(20),
                    correo VARCHAR(100),
                    activo BOOLEAN DEFAULT TRUE,
                    fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    observaciones TEXT
                )
            ''')

            # TABLA: PRESTAMOS
            cur.execute('''
                CREATE TABLE IF NOT EXISTS prestamos (
                    id SERIAL PRIMARY KEY,
                    tipo_prestamo VARCHAR(20) NOT NULL,
                    beneficiario VARCHAR(100) NOT NULL,
                    fecha_salida TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    fecha_devolucion_limite DATE NOT NULL,
                    estado VARCHAR(20) DEFAULT 'Activo' CHECK (estado IN ('Activo','Devuelto','En Mora')),
                    observaciones TEXT
                )
            ''')

            # TABLA: PRESTAMO_DETALLES
            cur.execute('''
                CREATE TABLE IF NOT EXISTS prestamo_detalles (
                    id SERIAL PRIMARY KEY,
                    prestamo_id INTEGER NOT NULL REFERENCES prestamos(id) ON DELETE CASCADE,
                    codigo_libro VARCHAR(100) NOT NULL REFERENCES libros(codigo) ON DELETE RESTRICT
                )
            ''')

            # RESTRICCIONES E ÍNDICES
            try:
                cur.execute('''
                    ALTER TABLE prestamo_detalles 
                    ADD CONSTRAINT uq_prestamo_libro UNIQUE (prestamo_id, codigo_libro)
                ''')
            except psycopg2.errors.DuplicateObject:
                db.rollback()
            except Exception:
                db.rollback()

            cur.execute('CREATE INDEX IF NOT EXISTS idx_prestamo_codigo ON prestamo_detalles(codigo_libro)')
            cur.execute('CREATE INDEX IF NOT EXISTS idx_prestamo_id ON prestamo_detalles(prestamo_id)')

            db.commit()
            click.echo("¡Base de datos mapeada al 100%!")
            
        except Exception as e:
            db.rollback()
            click.echo(f"Error crítico durante la inicialización: {e}")
        finally:
            cur.close()
            
    # 4. Registrar Blueprints (Indentación corregida al nivel de create_app)
    from app.controllers.home_controller import home_bp
    from app.controllers.inventario_controller import inventario_bp
    from app.controllers.prestamos_controller import prestamos_bp
    from app.controllers.usuarios_controller import usuarios_bp
    from app.controllers.reportes_controller import reportes_bp
    
    app.register_blueprint(home_bp)
    app.register_blueprint(inventario_bp, url_prefix='/inventario')
    app.register_blueprint(prestamos_bp, url_prefix='/prestamos')
    app.register_blueprint(usuarios_bp, url_prefix='/usuarios')
    app.register_blueprint(reportes_bp, url_prefix='/reportes')

    return app