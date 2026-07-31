import re

from app.db import get_db
from psycopg2.extras import RealDictCursor


class UsuariosRepository:

    @staticmethod
    def normalizar_documento(documento):
        """Quita espacios y guiones para comparar NIE/DUI sin depender del formato."""
        return re.sub(r"[\s-]+", "", str(documento or "")).upper()

    @staticmethod
    def normalizar_dui(documento):
        limpio = UsuariosRepository.normalizar_documento(documento)
        if re.fullmatch(r"\d{9}", limpio):
            return f"{limpio[:8]}-{limpio[8]}"
        return str(documento or "").strip()

    @staticmethod
    def validar_documento_para_tipo(documento, tipo_usuario):
        documento_texto = str(documento or "").strip()

        if tipo_usuario == "Profesor":
            limpio = UsuariosRepository.normalizar_documento(documento_texto)
            if not limpio:
                return False, "", "El DUI del profesor es obligatorio."
            if not re.fullmatch(r"\d{9}", limpio):
                return False, "", "El DUI del profesor debe tener 9 digitos con o sin guion."
            return True, f"{limpio[:8]}-{limpio[8]}", None

        if tipo_usuario == "Alumno":
            limpio = UsuariosRepository.normalizar_documento(documento_texto)
            if not limpio:
                return False, "", "El NIE del alumno es obligatorio."
            if not re.fullmatch(r"[A-Z0-9]{4,20}", limpio):
                return False, "", "El formato del NIE no es valido."
            return True, limpio, None

        return True, documento_texto, None

    @staticmethod
    def buscar_por_documento(documento):
        """Busca un usuario activo por NIE o DUI."""
        db = get_db()
        if not db:
            return None

        documento_normalizado = UsuariosRepository.normalizar_documento(documento)
        if not documento_normalizado:
            return None

        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute("""
            SELECT
                id,
                documento_identidad,
                nombre,
                apellido,
                tipo_usuario,
                grado,
                seccion
            FROM usuarios
            WHERE REPLACE(REPLACE(UPPER(documento_identidad), '-', ''), ' ', '') = %s
            LIMIT 1
        """, (documento_normalizado,))

        usuario = cur.fetchone()
        cur.close()
        return usuario

    @staticmethod
    def insert_usuario(
        documento_identidad,
        nombre,
        apellido,
        tipo_usuario,
        grado=None,
        seccion=None,
        correo=None,
        telefono=None
    ):
        """Registra un nuevo usuario."""
        db = get_db()
        if not db:
            return None, "Error de conexión"

        cur = db.cursor(cursor_factory=RealDictCursor)

        try:
            cur.execute("""
                INSERT INTO usuarios
                (
                    documento_identidad,
                    nombre,
                    apellido,
                    tipo_usuario,
                    grado,
                    seccion,
                    correo,
                    telefono
                )
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id, nombre, apellido
            """, (
                documento_identidad,
                nombre,
                apellido,
                tipo_usuario,
                grado,
                seccion,
                correo,
                telefono
            ))

            usuario = cur.fetchone()
            db.commit()
            return usuario, None

        except Exception as e:
            db.rollback()

            error = str(e).lower()

            if "duplicate key" in error or "unique" in error:
                return None, "Ya existe un usuario con ese documento de identidad"

            return None, f"Error al registrar: {str(e)}"

        finally:
            cur.close()

    @staticmethod
    def get_todos_usuarios(tipo_usuario=None):
        """Obtiene todos los usuarios o los filtra por tipo."""
        db = get_db()
        if not db:
            return []

        cur = db.cursor(cursor_factory=RealDictCursor)

        query = """
            SELECT
                id,
                documento_identidad,
                nombre,
                apellido,
                tipo_usuario,
                grado,
                seccion,
                estado,
                fecha_registro,
                correo,
                telefono
            FROM usuarios
        """

        params = []

        if tipo_usuario:
            query += " WHERE tipo_usuario = %s"
            params.append(tipo_usuario)

        query += " ORDER BY tipo_usuario, apellido, nombre"

        cur.execute(query, tuple(params))
        usuarios = cur.fetchall()

        cur.close()
        return usuarios

    @staticmethod
    def buscar_por_id(usuario_id):
        """Busca un usuario por ID."""
        db = get_db()
        if not db:
            return None

        cur = db.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT
                id,
                documento_identidad,
                nombre,
                apellido,
                tipo_usuario,
                grado,
                seccion,
                correo,
                telefono,
                estado,
                fecha_registro
            FROM usuarios
            WHERE id = %s
        """, (usuario_id,))

        usuario = cur.fetchone()
        cur.close()
        return usuario

    @staticmethod
    def update_usuario(
        usuario_id,
        nombre,
        apellido,
        tipo_usuario,
        grado,
        seccion,
        correo,
        telefono
    ):
        """Actualiza la información de un usuario."""
        db = get_db()
        if not db:
            return False

        cur = db.cursor()

        try:
            cur.execute("""
                UPDATE usuarios
                SET
                    nombre = %s,
                    apellido = %s,
                    tipo_usuario = %s,
                    grado = %s,
                    seccion = %s,
                    correo = %s,
                    telefono = %s
                WHERE id = %s
            """, (
                nombre,
                apellido,
                tipo_usuario,
                grado,
                seccion,
                correo,
                telefono,
                usuario_id
            ))

            db.commit()
            return True

        except Exception:
            db.rollback()
            return False

        finally:
            cur.close()

    @staticmethod
    def delete_usuario(id):
        """Elimina un usuario SOLO si no tiene préstamos activos"""
        db = get_db()
        cur = db.cursor()
        try:
            # 1. Verificar si tiene préstamos activos
            cur.execute("""
                SELECT COUNT(*) as total 
                FROM prestamos 
                WHERE beneficiario = (
                    SELECT documento_identidad FROM usuarios WHERE id = %s
                ) 
                AND estado = 'Activo'
            """, (id,))
            resultado = cur.fetchone()
            
            if resultado[0] > 0:
                # Tiene préstamos activos - NO permitir eliminación
                cur.close()
                return False, f"No se puede eliminar: El usuario tiene {resultado[0]} préstamo(s) activo(s). Debe devolverlos primero."
            
            # 2. Verificar si tiene préstamos (incluso devueltos) - Opcional
            # Si quieres ser más estricto y no permitir eliminar si TIENE ALGÚN HISTORIAL:
            cur.execute("""
                SELECT COUNT(*) as total 
                FROM prestamos 
                WHERE beneficiario = (
                    SELECT documento_identidad FROM usuarios WHERE id = %s
                )
            """, (id,))
            resultado = cur.fetchone()
            
            if resultado[0] > 0:
                # Tiene historial de préstamos - Advertir pero permitir (o no, según prefieras)
                pass  # Comentado para permitir eliminación si no hay activos
            
            # 3. Eliminar el usuario si no hay problemas
            cur.execute("DELETE FROM usuarios WHERE id = %s", (id,))
            db.commit()
            cur.close()
            return True, "Usuario eliminado correctamente"
            
        except Exception as e:
            db.rollback()
            cur.close()
            return False, f"Error al eliminar: {str(e)}"
        finally:
            cur.close()

    @staticmethod
    def get_historial_usuario(usuario_id):
        """Obtiene el historial de préstamos de un usuario."""
        db = get_db()
        if not db:
            return []

        cur = db.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT
                p.id AS prestamo_id,
                p.tipo_prestamo,
                p.fecha_salida,
                p.fecha_devolucion_limite,
                p.estado,
                COUNT(pd.codigo_libro) AS total_libros,
                STRING_AGG(l.titulo, ', ') AS titulos
            FROM prestamos p
            LEFT JOIN prestamo_detalles pd
                ON p.id = pd.prestamo_id
            LEFT JOIN libros l
                ON pd.codigo_libro = l.codigo
            WHERE p.beneficiario = (
                SELECT documento_identidad
                FROM usuarios
                WHERE id = %s
            )
            GROUP BY
                p.id,
                p.tipo_prestamo,
                p.fecha_salida,
                p.fecha_devolucion_limite,
                p.estado
            ORDER BY p.fecha_salida DESC
        """, (usuario_id,))

        historial = cur.fetchall()
        cur.close()

        return historial

    @staticmethod
    def get_categoria_mas_prestada(usuario_id):
        """Obtiene la categoría más prestada por un usuario."""
        db = get_db()
        if not db:
            return None

        cur = db.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT
                c.nombre,
                COUNT(*) AS total
            FROM prestamos p
            INNER JOIN prestamo_detalles pd
                ON p.id = pd.prestamo_id
            INNER JOIN libros l
                ON pd.codigo_libro = l.codigo
            INNER JOIN categorias c
                ON l.categoria_id = c.id
            WHERE p.beneficiario = (
                SELECT documento_identidad
                FROM usuarios
                WHERE id = %s
            )
            GROUP BY c.nombre
            ORDER BY total DESC
            LIMIT 1
        """, (usuario_id,))

        categoria = cur.fetchone()
        cur.close()

        return categoria
