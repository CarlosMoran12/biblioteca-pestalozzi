from app.db import get_db
from psycopg2.extras import RealDictCursor


class BusquedaRepository:

    @staticmethod
    def buscar_global(termino):
        """
        Busca en TODAS las tablas del sistema.
        Retorna resultados organizados por categoría.
        """
        if not termino or len(termino) < 2:
            return {'usuarios': [], 'libros': [], 'prestamos': [], 'categorias': []}

        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)
        resultados = {}

        # 1. Buscar en Usuarios (por nombre, apellido o documento)
        cur.execute("""
            SELECT 
                id,
                nombre,
                apellido,
                documento_identidad as documento,
                tipo_usuario,
                correo,
                telefono
            FROM usuarios
            WHERE nombre ILIKE %s 
               OR apellido ILIKE %s 
               OR documento_identidad ILIKE %s
            ORDER BY nombre, apellido
            LIMIT 10
        """, (f'%{termino}%', f'%{termino}%', f'%{termino}%'))
        resultados['usuarios'] = cur.fetchall()

        # 2. Buscar en Libros (por título, autor o código)
        cur.execute("""
            SELECT 
                l.codigo,
                l.titulo,
                l.autor,
                c.nombre as categoria,
                l.ubicacion,
                l.cantidad,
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
            WHERE l.titulo ILIKE %s 
               OR l.autor ILIKE %s 
               OR l.codigo ILIKE %s
            ORDER BY l.titulo
            LIMIT 10
        """, (f'%{termino}%', f'%{termino}%', f'%{termino}%'))
        resultados['libros'] = cur.fetchall()

        # 3. Buscar en Préstamos (por ID, beneficiario o documento)
        cur.execute("""
            SELECT 
                p.id,
                p.tipo_prestamo,
                p.beneficiario,
                p.fecha_salida,
                p.fecha_devolucion_limite,
                p.estado,
                COALESCE(u.nombre || ' ' || u.apellido, p.beneficiario) as nombre_usuario,
                COUNT(pd.codigo_libro) as total_libros,
                STRING_AGG(DISTINCT l.titulo, ', ') as titulos_libros
            FROM prestamos p
            LEFT JOIN usuarios u ON p.beneficiario = u.documento_identidad
            LEFT JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            LEFT JOIN libros l ON pd.codigo_libro = l.codigo
            WHERE p.id::text ILIKE %s
               OR p.beneficiario ILIKE %s
               OR u.nombre ILIKE %s
               OR u.apellido ILIKE %s
            GROUP BY p.id, p.tipo_prestamo, p.beneficiario, p.fecha_salida, 
                     p.fecha_devolucion_limite, p.estado, u.nombre, u.apellido
            ORDER BY p.fecha_salida DESC
            LIMIT 10
        """, (f'%{termino}%', f'%{termino}%', f'%{termino}%', f'%{termino}%'))
        resultados['prestamos'] = cur.fetchall()

        # 4. Buscar en Categorías
        cur.execute("""
            SELECT 
                c.id,
                c.nombre,
                COUNT(l.codigo) as total_libros
            FROM categorias c
            LEFT JOIN libros l ON c.id = l.categoria_id
            WHERE c.nombre ILIKE %s
            GROUP BY c.id, c.nombre
            ORDER BY c.nombre
            LIMIT 10
        """, (f'%{termino}%',))
        resultados['categorias'] = cur.fetchall()

        cur.close()
        return resultados