from app.db import get_db
from psycopg2.extras import RealDictCursor


class ExpedienteRepository:

    @staticmethod
    def get_expediente_usuario(documento):
        """Obtiene el expediente completo de un usuario"""
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)

        # 1. Datos del usuario
        cur.execute("""
            SELECT 
                u.id,
                u.nombre,
                u.apellido,
                u.documento_identidad,
                u.tipo_usuario,
                u.correo,
                u.telefono,
                u.grado,
                u.seccion,
                u.fecha_registro,
                u.estado
            FROM usuarios u
            WHERE u.documento_identidad = %s
        """, (documento,))
        usuario = cur.fetchone()
        
        if not usuario:
            cur.close()
            return None

        # 2. Préstamos activos
        cur.execute("""
            SELECT 
                p.id,
                p.fecha_salida,
                p.fecha_devolucion_limite,
                COUNT(pd.codigo_libro) as total_libros,
                STRING_AGG(l.titulo, ', ') as titulos
            FROM prestamos p
            LEFT JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            LEFT JOIN libros l ON pd.codigo_libro = l.codigo
            WHERE p.beneficiario = %s AND p.estado = 'Activo'
            GROUP BY p.id, p.fecha_salida, p.fecha_devolucion_limite
            ORDER BY p.fecha_salida DESC
        """, (documento,))
        prestamos_activos = cur.fetchall()

        # 3. Historial completo (últimos 20)
        cur.execute("""
            SELECT 
                p.id,
                p.fecha_salida,
                p.fecha_devolucion_limite,
                p.estado,
                COUNT(pd.codigo_libro) as total_libros,
                STRING_AGG(l.titulo, ', ') as titulos,
                CASE 
                    WHEN p.estado = 'Activo' AND p.fecha_devolucion_limite < CURRENT_TIMESTAMP 
                    THEN 'Vencido'
                    ELSE p.estado
                END as estado_real
            FROM prestamos p
            LEFT JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            LEFT JOIN libros l ON pd.codigo_libro = l.codigo
            WHERE p.beneficiario = %s
            GROUP BY p.id, p.fecha_salida, p.fecha_devolucion_limite, p.estado
            ORDER BY p.fecha_salida DESC
            LIMIT 20
        """, (documento,))
        historial = cur.fetchall()

        # 4. Estadísticas
        cur.execute("""
            SELECT 
                COUNT(*) as total_prestamos,
                COUNT(CASE WHEN estado = 'Activo' AND fecha_devolucion_limite < CURRENT_TIMESTAMP THEN 1 END) as retrasos,
                COUNT(CASE WHEN estado = 'Devuelto' THEN 1 END) as devueltos
            FROM prestamos
            WHERE beneficiario = %s
        """, (documento,))
        estadisticas = cur.fetchone()

        # 5. Categorías favoritas
        cur.execute("""
            SELECT 
                c.nombre as categoria,
                COUNT(pd.codigo_libro) as total
            FROM prestamos p
            JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            JOIN libros l ON pd.codigo_libro = l.codigo
            JOIN categorias c ON l.categoria_id = c.id
            WHERE p.beneficiario = %s
            GROUP BY c.nombre
            ORDER BY total DESC
            LIMIT 5
        """, (documento,))
        categorias_favoritas = cur.fetchall()

        # 6. Notas privadas (con manejo de errores por si la tabla no existe)
        try:
            cur.execute("""
                SELECT id, nota, fecha_creacion
                FROM notas_usuario
                WHERE usuario_documento = %s
                ORDER BY fecha_creacion DESC
            """, (documento,))
            notas = cur.fetchall()
        except Exception:
            notas = []  # Si la tabla no existe, retornamos lista vacía

        cur.close()

        return {
            'usuario': usuario,
            'prestamos_activos': prestamos_activos,
            'historial': historial,
            'estadisticas': estadisticas,
            'categorias_favoritas': categorias_favoritas,
            'notas': notas
        }

    @staticmethod
    def get_expediente_libro(codigo):
        """Obtiene el expediente completo de un libro"""
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)

        # 1. Datos del libro
        cur.execute("""
            SELECT 
                l.codigo,
                l.titulo,
                l.autor,
                c.nombre as categoria,
                l.ubicacion,
                l.cantidad,
                l.precio_unitario,
                l.estado,
                CASE 
                    WHEN EXISTS (
                        SELECT 1 FROM prestamo_detalles pd
                        JOIN prestamos p ON pd.prestamo_id = p.id
                        WHERE pd.codigo_libro = l.codigo AND p.estado = 'Activo'
                    ) THEN 'Prestado'
                    ELSE 'Disponible'
                END as estado_prestamo
            FROM libros l
            LEFT JOIN categorias c ON l.categoria_id = c.id
            WHERE l.codigo = %s
        """, (codigo,))
        libro = cur.fetchone()
        
        if not libro:
            cur.close()
            return None

        # 2. Historial de préstamos
        cur.execute("""
            SELECT 
                p.id,
                p.beneficiario,
                p.fecha_salida,
                p.fecha_devolucion_limite,
                p.estado,
                COALESCE(u.nombre || ' ' || u.apellido, p.beneficiario) as nombre_usuario,
                CASE 
                    WHEN p.estado = 'Activo' AND p.fecha_devolucion_limite < CURRENT_TIMESTAMP 
                    THEN 'Vencido'
                    ELSE p.estado
                END as estado_real
            FROM prestamos p
            JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            LEFT JOIN usuarios u ON p.beneficiario = u.documento_identidad
            WHERE pd.codigo_libro = %s
            ORDER BY p.fecha_salida DESC
            LIMIT 20
        """, (codigo,))
        historial = cur.fetchall()

        # 3. Estadísticas
        cur.execute("""
            SELECT 
                COUNT(*) as total_prestamos,
                MAX(p.fecha_salida) as ultimo_prestamo,
                COUNT(CASE WHEN p.estado = 'Activo' THEN 1 END) as veces_prestado_activos
            FROM prestamos p
            JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            WHERE pd.codigo_libro = %s
        """, (codigo,))
        estadisticas = cur.fetchone()

        cur.close()

        return {
            'libro': libro,
            'historial': historial,
            'estadisticas': estadisticas
        }

    @staticmethod
    def agregar_nota_usuario(usuario_documento, nota):
        """Agrega una nota privada al usuario"""
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute("""
                INSERT INTO notas_usuario (usuario_documento, nota)
                VALUES (%s, %s)
            """, (usuario_documento, nota))
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            return False
        finally:
            cur.close()