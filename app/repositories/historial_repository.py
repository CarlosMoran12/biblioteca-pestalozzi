from app.db import get_db
from psycopg2.extras import RealDictCursor


class HistorialRepository:

    @staticmethod
    def get_kpis_historial():
        """KPIs del resumen superior"""
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)

        cur.execute("SELECT COUNT(*) as total FROM prestamos")
        total = cur.fetchone()['total']

        cur.execute("SELECT COUNT(*) as activos FROM prestamos WHERE estado = 'Activo'")
        activos = cur.fetchone()['activos']

        cur.execute("SELECT COUNT(*) as devueltos FROM prestamos WHERE estado = 'Devuelto'")
        devueltos = cur.fetchone()['devueltos']

        cur.execute("""
            SELECT COUNT(*) as retrasos 
            FROM prestamos 
            WHERE estado = 'Activo' AND fecha_devolucion_limite < CURRENT_TIMESTAMP
        """)
        retrasos = cur.fetchone()['retrasos']

        cur.execute("""
            SELECT COUNT(*) as este_mes
            FROM prestamos
            WHERE EXTRACT(YEAR FROM fecha_salida) = EXTRACT(YEAR FROM CURRENT_DATE)
              AND EXTRACT(MONTH FROM fecha_salida) = EXTRACT(MONTH FROM CURRENT_DATE)
        """)
        este_mes = cur.fetchone()['este_mes']

        cur.close()
        return {
            'total': total,
            'activos': activos,
            'devueltos': devueltos,
            'retrasos': retrasos,
            'este_mes': este_mes
        }

    @staticmethod
    def get_historial(filtros=None):
        """
        Obtiene el historial con filtros dinámicos.
        filtros = dict con claves: fecha_desde, fecha_hasta, usuario, libro, 
                  categoria, estado, tipo_usuario
        """
        if filtros is None:
            filtros = {}

        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)

        query = """
            SELECT 
                p.id as prestamo_id,
                p.tipo_prestamo,
                p.beneficiario,
                p.fecha_salida,
                p.fecha_devolucion_limite,
                p.estado,
                COALESCE(u.nombre, 'No registrado') as nombre_usuario,
                COALESCE(u.apellido, '') as apellido_usuario,
                COALESCE(u.tipo_usuario, p.tipo_prestamo) as tipo_usuario,
                COUNT(DISTINCT pd.codigo_libro) as total_libros,
                STRING_AGG(DISTINCT l.titulo, ', ') as titulos_libros,
                CASE 
                    WHEN p.estado = 'Activo' AND p.fecha_devolucion_limite < CURRENT_TIMESTAMP 
                    THEN 'Vencido'
                    ELSE p.estado
                END as estado_real
            FROM prestamos p
            LEFT JOIN usuarios u ON p.beneficiario = u.documento_identidad
            LEFT JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            LEFT JOIN libros l ON pd.codigo_libro = l.codigo
            LEFT JOIN categorias c ON l.categoria_id = c.id
            WHERE 1=1
        """
        params = []

        # Filtro: Fecha desde
        if filtros.get('fecha_desde'):
            query += " AND p.fecha_salida >= %s"
            params.append(filtros['fecha_desde'])

        # Filtro: Fecha hasta
        if filtros.get('fecha_hasta'):
            query += " AND p.fecha_salida <= %s"
            params.append(filtros['fecha_hasta'])

        # Filtro: Usuario (busca por nombre, apellido o documento)
        if filtros.get('usuario'):
            query += " AND (p.beneficiario ILIKE %s OR u.nombre ILIKE %s OR u.apellido ILIKE %s)"
            like = f"%{filtros['usuario']}%"
            params.extend([like, like, like])

        # Filtro: Libro (por título o código)
        if filtros.get('libro'):
            query += " AND (l.titulo ILIKE %s OR l.codigo ILIKE %s)"
            like = f"%{filtros['libro']}%"
            params.extend([like, like])

        # Filtro: Categoría
        if filtros.get('categoria'):
            query += " AND c.nombre = %s"
            params.append(filtros['categoria'])

        # Filtro: Estado
        if filtros.get('estado') and filtros['estado'] != 'Todos':
            if filtros['estado'] == 'Vencido':
                query += " AND p.estado = 'Activo' AND p.fecha_devolucion_limite < CURRENT_TIMESTAMP"
            else:
                query += " AND p.estado = %s"
                params.append(filtros['estado'])

        # Filtro: Tipo de usuario
        if filtros.get('tipo_usuario') and filtros['tipo_usuario'] != 'Todos':
            query += " AND p.tipo_prestamo = %s"
            params.append(filtros['tipo_usuario'])

        query += """
            GROUP BY p.id, p.tipo_prestamo, p.beneficiario, p.fecha_salida, 
                     p.fecha_devolucion_limite, p.estado,
                     u.nombre, u.apellido, u.tipo_usuario
            ORDER BY p.fecha_salida DESC
            LIMIT 200
        """

        cur.execute(query, params)
        resultados = cur.fetchall()
        cur.close()
        return resultados

    @staticmethod
    def get_categorias():
        """Lista de categorías para el filtro"""
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute("SELECT nombre FROM categorias ORDER BY nombre")
        categorias = cur.fetchall()
        cur.close()
        return [c['nombre'] for c in categorias]