import psycopg2
from psycopg2.extras import RealDictCursor
from app.db import get_db

class InventarioRepository:
    
    @staticmethod
    def get_todas_categorias():
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute('SELECT * FROM categorias ORDER BY nombre ASC')
        categorias = cur.fetchall()
        cur.close()
        return categorias

    @staticmethod
    def get_todos_libros_con_categoria():
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute('''
            SELECT l.*, c.nombre as categoria_nombre, l.estado as estado 
            FROM libros l 
            LEFT JOIN categorias c ON l.categoria_id = c.id 
            ORDER BY l.codigo DESC
        ''')
        libros = cur.fetchall()
        cur.close()
        return libros

    @staticmethod
    def get_libros_paginados(busqueda="", limit=50, offset=0):
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)
        
        query = """
            SELECT l.*, c.nombre as categoria_nombre, l.estado as estado 
            FROM libros l 
            LEFT JOIN categorias c ON l.categoria_id = c.id 
            WHERE l.titulo ILIKE %s OR l.autor ILIKE %s OR l.codigo ILIKE %s OR c.nombre ILIKE %s
            ORDER BY l.codigo DESC
            LIMIT %s OFFSET %s
        """
        like_busqueda = f"%{busqueda}%"
        cur.execute(query, (like_busqueda, like_busqueda, like_busqueda, like_busqueda, limit, offset))
        
        libros = cur.fetchall()
        cur.close()
        return libros

    @staticmethod
    def get_total_libros(busqueda=""):
        db = get_db()
        cur = db.cursor()
        
        query = """
            SELECT COUNT(*) 
            FROM libros l 
            LEFT JOIN categorias c ON l.categoria_id = c.id 
            WHERE l.titulo ILIKE %s OR l.autor ILIKE %s OR l.codigo ILIKE %s OR c.nombre ILIKE %s
        """
        like_busqueda = f"%{busqueda}%"
        cur.execute(query, (like_busqueda, like_busqueda, like_busqueda, like_busqueda))
        
        total = cur.fetchone()[0]
        cur.close()
        return total

    @staticmethod
    def get_next_codes_by_category():
        db = get_db()
        if not db:
            return {}
        
        cur = db.cursor()
        cur.execute("SELECT id, nombre FROM categorias")
        categorias = cur.fetchall()
        
        cur.execute("SELECT codigo, categoria_id FROM libros")
        libros = cur.fetchall()
        cur.close()
        
        next_codes = {}
        for cat in categorias:
            cat_id = cat[0]
            cat_name_clean = cat[1].replace(" ", "")
            prefix = f"10683{cat_name_clean}"
            
            max_num = 0
            for libro in libros:
                if libro[1] == cat_id:
                    codigo = libro[0]
                    if codigo.startswith(prefix):
                        num_str = codigo[len(prefix):]
                        if num_str.isdigit():
                            num = int(num_str)
                            if num > max_num:
                                max_num = num
            next_codes[cat_id] = max_num + 1
            
        return next_codes

    @staticmethod
    def get_next_num_for_category(cat_id, cat_name_clean):
        """Busca eficientemente el código máximo sólo para la categoría requerida."""
        db = get_db()
        cur = db.cursor()
        
        cur.execute("SELECT codigo FROM libros WHERE categoria_id = %s", (cat_id,))
        codes = [row[0] for row in cur.fetchall()]
        cur.close()
        
        prefix = f"10683{cat_name_clean}"
        max_num = 0
        for codigo in codes:
            if codigo.startswith(prefix):
                num_str = codigo[len(prefix):]
                if num_str.isdigit():
                    max_num = max(max_num, int(num_str))
        
        return max_num + 1

    @staticmethod
    def get_categoria_by_id(cat_id):
        db = get_db()
        cur = db.cursor()
        cur.execute("SELECT nombre FROM categorias WHERE id = %s", (cat_id,))
        row = cur.fetchone()
        cur.close()
        return row

    @staticmethod
    def insert_libro(codigo, titulo, autor, categoria_id, estado, ubicacion, cantidad, precio_unitario):
        db = get_db()
        cur = db.cursor()
        try:
            # ✅ CORREGIDO: 9 columnas, 9 placeholders (%s) y 9 valores (incluye 'disponible')
            cur.execute('''
                INSERT INTO libros (codigo, titulo, autor, categoria_id, estado, estado_prestamo, ubicacion, cantidad, precio_unitario)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ''', (codigo, titulo, autor, categoria_id, estado, 'disponible', ubicacion, cantidad, precio_unitario))
            db.commit()
            return True
        except psycopg2.IntegrityError:
            db.rollback()
            return False
        finally:
            cur.close()

    @staticmethod
    def insert_libros_lote(libros_data):
        """
        Inserta de manera eficiente (bulk insert) una lista de tuplas de libros.
        libros_data = [(codigo, titulo, autor, categoria_id, estado, ubicacion, cantidad, precio_unitario), ...]
        """
        from psycopg2.extras import execute_values
        db = get_db()
        cur = db.cursor()
        try:
            query = '''
                INSERT INTO libros (codigo, titulo, autor, categoria_id, estado, estado_prestamo, ubicacion, cantidad, precio_unitario)
                VALUES %s
            '''
            # ✅ CORREGIDO: Se inyecta 'disponible' en la posición correcta de cada tupla
            libros_con_prestamo = [
                (codigo, titulo, autor, cat_id, estado, 'disponible', ubicacion, cantidad, precio_unitario)
                for (codigo, titulo, autor, cat_id, estado, ubicacion, cantidad, precio_unitario) in libros_data
            ]
            execute_values(cur, query, libros_con_prestamo)
            db.commit()
            return True, len(libros_data)
        except psycopg2.IntegrityError as e:
            db.rollback()
            return False, f"Error de integridad: {str(e.pgerror or e)}"
        except Exception as e:
            db.rollback()
            return False, str(e)
        finally:
            cur.close()

    @staticmethod
    def update_libro(original_codigo, titulo, autor, categoria_id, estado, ubicacion, cantidad, precio_unitario):
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute('''
                UPDATE libros 
                SET titulo = %s, autor = %s, categoria_id = %s, estado = %s, 
                    ubicacion = %s, cantidad = %s, precio_unitario = %s
                WHERE codigo = %s
            ''', (titulo, autor, categoria_id, estado, ubicacion, cantidad, precio_unitario, original_codigo))
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            raise e
        finally:
            cur.close()

    @staticmethod
    def delete_libro(codigo):
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute("DELETE FROM libros WHERE codigo = %s", (codigo,))
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            raise e
        finally:
            cur.close()

    @staticmethod
    def insert_categoria(nombre):
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute("INSERT INTO categorias (nombre) VALUES (%s)", (nombre.strip(),))
            db.commit()
            return True
        except psycopg2.IntegrityError:
            db.rollback()
            return False
        finally:
            cur.close()

    @staticmethod
    def delete_categoria(id):
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute("DELETE FROM categorias WHERE id = %s", (id,))
            db.commit()
            return True
        except psycopg2.errors.ForeignKeyViolation:
            db.rollback()
            raise ValueError("No se puede eliminar una categoría que está siendo usada por uno o más libros.")
        except Exception as e:
            db.rollback()
            raise e
        finally:
            cur.close()

    @staticmethod
    def get_libros_para_exportar():
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute('''
            SELECT l.codigo, l.titulo, l.autor, c.nombre as categoria, 
                   l.estado as estado, l.ubicacion, l.cantidad, l.precio_unitario,
                   (l.cantidad * l.precio_unitario) as total_inversion
            FROM libros l 
            LEFT JOIN categorias c ON l.categoria_id = c.id 
            ORDER BY l.codigo ASC
        ''')
        libros = cur.fetchall()
        cur.close()
        return libros

    @staticmethod
    def get_todos_para_exportar():
        """Obtiene todos los libros sin paginación para el reporte general."""
        db = get_db()
        if not db:
            return []

        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute("""
            SELECT *
            FROM libros
            ORDER BY titulo ASC
        """)

        libros = cur.fetchall()
        cur.close()
        return libros

    @staticmethod
    def get_libros_por_categoria(categoria_id):
        """Obtiene libros filtrados por categoría."""
        db = get_db()
        if not db:
            return []

        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute("""
            SELECT *
            FROM libros
            WHERE categoria_id = %s
            ORDER BY titulo ASC
        """, (categoria_id,))

        libros = cur.fetchall()
        cur.close()
        return libros

    @staticmethod
    def get_libros_paginados_con_prestamo(busqueda="", limit=50, offset=0):
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)
        
        query = """
            SELECT l.*, c.nombre as categoria_nombre, l.estado as estado,
                   CASE 
                       WHEN EXISTS (
                           SELECT 1 FROM prestamo_detalles pd
                           JOIN prestamos p ON pd.prestamo_id = p.id
                           WHERE pd.codigo_libro = l.codigo AND p.estado = 'Activo'
                       ) THEN true
                       ELSE false
                   END as prestado,
                   (
                       SELECT p.beneficiario 
                       FROM prestamo_detalles pd
                       JOIN prestamos p ON pd.prestamo_id = p.id
                       WHERE pd.codigo_libro = l.codigo AND p.estado = 'Activo'
                       LIMIT 1
                   ) as prestado_a
            FROM libros l 
            LEFT JOIN categorias c ON l.categoria_id = c.id 
            WHERE l.titulo ILIKE %s OR l.autor ILIKE %s OR l.codigo ILIKE %s OR c.nombre ILIKE %s
            ORDER BY l.codigo DESC
            LIMIT %s OFFSET %s
        """
        like_busqueda = f"%{busqueda}%"
        cur.execute(query, (like_busqueda, like_busqueda, like_busqueda, like_busqueda, limit, offset))
        
        libros = cur.fetchall()
        cur.close()
        return libros