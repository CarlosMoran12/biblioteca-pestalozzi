from app.db import get_db


def buscar_cuenta_por_usuario(usuario):
    db = get_db()
    if db is None:
        return None

    cursor = db.cursor()
    try:
        cursor.execute(
            """
            SELECT id, nombre, usuario, password_hash, rol, activo, fecha_creacion
            FROM cuentas
            WHERE LOWER(usuario) = LOWER(%s)
            LIMIT 1
            """,
            (usuario.strip(),),
        )
        fila = cursor.fetchone()

        if fila is None:
            return None

        return {
            "id": fila[0],
            "nombre": fila[1],
            "usuario": fila[2],
            "password_hash": fila[3],
            "rol": fila[4],
            "activo": fila[5],
            "fecha_creacion": fila[6],
        }
    except Exception as error:
        print(f"Error al buscar la cuenta por usuario: {error}")
        return None
    finally:
        cursor.close()


def crear_cuenta(nombre, usuario, password_hash, rol="Consulta", activo=True):
    roles_permitidos = {"Administrador", "Consulta"}
    if rol not in roles_permitidos:
        rol = "Consulta"

    db = get_db()
    if db is None:
        raise ConnectionError("No se pudo obtener una conexión con la base de datos.")

    cursor = db.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO cuentas (nombre, usuario, password_hash, rol, activo)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                nombre.strip(),
                usuario.strip().lower(),
                password_hash,
                rol,
                activo,
            ),
        )
        cuenta_id = cursor.fetchone()[0]
        db.commit()
        return cuenta_id
    except Exception:
        db.rollback()
        raise
    finally:
        cursor.close()


def existe_usuario(usuario):
    db = get_db()
    if db is None:
        return False

    cursor = db.cursor()
    try:
        cursor.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM cuentas
                WHERE LOWER(usuario) = LOWER(%s)
            )
            """,
            (usuario.strip(),),
        )
        resultado = cursor.fetchone()
        return bool(resultado[0])
    except Exception as error:
        print(f"Error al comprobar la existencia del usuario: {error}")
        return False
    finally:
        cursor.close()


def listar_cuentas_pendientes():
    db = get_db()
    if db is None:
        return []

    cursor = db.cursor()
    try:
        cursor.execute(
            """
            SELECT id, nombre, usuario, rol, activo, fecha_creacion
            FROM cuentas
            WHERE activo = FALSE
            ORDER BY fecha_creacion ASC, id ASC
            """
        )
        filas = cursor.fetchall()
        return [
            {
                "id": fila[0],
                "nombre": fila[1],
                "usuario": fila[2],
                "rol": fila[3],
                "activo": fila[4],
                "fecha_creacion": fila[5],
            }
            for fila in filas
        ]
    except Exception as error:
        print(f"Error al listar las cuentas pendientes: {error}")
        return []
    finally:
        cursor.close()


def buscar_cuenta_por_id(cuenta_id):
    db = get_db()
    if db is None:
        return None

    cursor = db.cursor()
    try:
        cursor.execute(
            """
            SELECT id, nombre, usuario, rol, activo, fecha_creacion
            FROM cuentas
            WHERE id = %s
            LIMIT 1
            """,
            (cuenta_id,),
        )
        fila = cursor.fetchone()

        if fila is None:
            return None

        return {
            "id": fila[0],
            "nombre": fila[1],
            "usuario": fila[2],
            "rol": fila[3],
            "activo": fila[4],
            "fecha_creacion": fila[5],
        }
    except Exception as error:
        print(f"Error al buscar la cuenta por ID: {error}")
        return None
    finally:
        cursor.close()


def aprobar_cuenta(cuenta_id, rol="Consulta"):
    roles_permitidos = {"Administrador", "Consulta"}
    if rol not in roles_permitidos:
        rol = "Consulta"

    db = get_db()
    if db is None:
        return False

    cursor = db.cursor()
    try:
        cursor.execute(
            """
            UPDATE cuentas
            SET activo = TRUE, rol = %s
            WHERE id = %s AND activo = FALSE
            """,
            (rol, cuenta_id),
        )
        actualizado = cursor.rowcount == 1
        db.commit()
        return actualizado
    except Exception as error:
        db.rollback()
        print(f"Error al aprobar la cuenta: {error}")
        return False
    finally:
        cursor.close()


def rechazar_cuenta(cuenta_id):
    db = get_db()
    if db is None:
        return False

    cursor = db.cursor()
    try:
        cursor.execute(
            """
            DELETE FROM cuentas
            WHERE id = %s AND activo = FALSE
            """,
            (cuenta_id,),
        )
        eliminado = cursor.rowcount == 1
        db.commit()
        return eliminado
    except Exception as error:
        db.rollback()
        print(f"Error al rechazar la cuenta: {error}")
        return False
    finally:
        cursor.close()