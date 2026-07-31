from app.db import get_db
from psycopg2.extras import RealDictCursor
from datetime import datetime, timedelta


class PrestamosRepository:
    
    LIMITES = {
        'Alumno': {
            'max_libros': 3,
            'dias': 25
        },
        'Profesor': {
            'max_libros': 10,
            'dias': 35
        },
        'Aula': {
            'max_libros': 40,
            'dias': 0
        }
    }
    
    @staticmethod
    def buscar_libro_por_codigo(codigo):
        """Busca un libro por código único (para AJAX)"""
        db = get_db()
        if not db:
            return None
        
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute("""
            SELECT l.codigo, l.titulo, l.autor, l.cantidad,
                   c.nombre as categoria_nombre,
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
        cur.close()
        return libro
    
    @staticmethod
    def validar_limite_libros(tipo_prestamo, cantidad_libros):
        limite = PrestamosRepository.LIMITES.get(tipo_prestamo, {}).get('max_libros', 3)
        return cantidad_libros <= limite
    
    @staticmethod
    def calcular_fecha_limite(tipo_prestamo):
        dias = PrestamosRepository.LIMITES.get(tipo_prestamo, {}).get('dias', 3)
        if dias == 0:
            return datetime.now().replace(hour=18, minute=0, second=0, microsecond=0)
        else:
            return datetime.now() + timedelta(days=dias)
    
    @staticmethod
    def insert_prestamo_masivo(tipo_prestamo, beneficiario, fecha_limite, codigos_libros):
        """Crea un préstamo masivo."""
        db = get_db()
        if not db:
            return False, "Error de conexión"
        
        if tipo_prestamo not in PrestamosRepository.LIMITES:
            return False, "Tipo de prestamo invalido"

        codigos_limpios = []
        codigos_vistos = set()
        for codigo in codigos_libros:
            codigo_limpio = str(codigo or "").strip()
            if not codigo_limpio:
                return False, "La lista contiene un codigo de libro vacio"
            if codigo_limpio in codigos_vistos:
                return False, f"El libro {codigo_limpio} ya fue agregado a este prestamo"

            codigos_vistos.add(codigo_limpio)
            codigos_limpios.append(codigo_limpio)

        if not PrestamosRepository.validar_limite_libros(tipo_prestamo, len(codigos_limpios)):
            max_libros = PrestamosRepository.LIMITES[tipo_prestamo]['max_libros']
            return False, f"Límite excedido: máximo {max_libros} libros"
        
        cur = db.cursor(cursor_factory=RealDictCursor)
        try:
            cur.execute("""
                SELECT l.codigo, l.titulo,
                       CASE
                           WHEN EXISTS (
                               SELECT 1
                               FROM prestamo_detalles pd
                               JOIN prestamos p ON pd.prestamo_id = p.id
                               WHERE pd.codigo_libro = l.codigo
                                 AND p.estado = 'Activo'
                           ) THEN TRUE
                           ELSE FALSE
                       END as prestado
                FROM libros l
                WHERE l.codigo = ANY(%s)
                FOR UPDATE OF l
            """, (codigos_limpios,))

            libros = cur.fetchall()
            libros_por_codigo = {libro['codigo']: libro for libro in libros}

            for codigo in codigos_limpios:
                if codigo not in libros_por_codigo:
                    db.rollback()
                    return False, f"Libro no encontrado: {codigo}"

            for libro in libros:
                if libro['prestado']:
                    db.rollback()
                    return False, f"El libro \"{libro['titulo']}\" ya esta prestado"

            cur.execute("""
                INSERT INTO prestamos (tipo_prestamo, beneficiario, fecha_devolucion_limite, estado)
                VALUES (%s, %s, %s, 'Activo')
                RETURNING id
            """, (tipo_prestamo, beneficiario, fecha_limite))
            
            prestamo_id = cur.fetchone()['id']
            
            for codigo in codigos_limpios:
                cur.execute("""
                    INSERT INTO prestamo_detalles (prestamo_id, codigo_libro)
                    VALUES (%s, %s)
                    ON CONFLICT (prestamo_id, codigo_libro) DO NOTHING
                """, (prestamo_id, codigo))
            
            db.commit()
            return True, f"Préstamo #{prestamo_id} registrado con {len(codigos_limpios)} libro(s)"
            
        except Exception as e:
            db.rollback()
            print(f"Error al insertar prestamo: {e}")
            return False, "Error interno al registrar el prestamo"
        finally:
            cur.close()
    
    @staticmethod
    def get_prestamos_activos():
        db = get_db()
        if not db:
            return []
        
        cur = db.cursor(cursor_factory=RealDictCursor)
        cur.execute("""
            SELECT 
                p.id as prestamo_id,
                p.tipo_prestamo,
                p.beneficiario,
                p.fecha_salida,
                p.fecha_devolucion_limite,
                p.estado,
                COUNT(pd.codigo_libro) as total_libros,
                STRING_AGG(l.titulo, ', ') as titulos_libros,
                CASE 
                    WHEN p.fecha_devolucion_limite < CURRENT_TIMESTAMP AND p.estado = 'Activo' 
                    THEN 'Atrasado' 
                    ELSE p.estado 
                END as estado_real
            FROM prestamos p
            LEFT JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            LEFT JOIN libros l ON pd.codigo_libro = l.codigo
            WHERE p.estado = 'Activo'
            GROUP BY p.id
            ORDER BY p.fecha_devolucion_limite ASC
        """)
        prestamos = cur.fetchall()
        cur.close()
        return prestamos
    
    @staticmethod
    def devolver_prestamo(prestamo_id):
        db = get_db()
        if not db:
            return False
        
        cur = db.cursor()
        try:
            cur.execute("""
                UPDATE prestamos 
                SET estado = 'Devuelto'
                WHERE id = %s
            """, (prestamo_id,))
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            return False
        finally:
            cur.close()

    @staticmethod
    def get_prestamos_activos_por_usuario(documento):
        """Versión simplificada y estable - sin json_agg complejo"""
        db = get_db()
        if not db:
            return []
        
        cur = db.cursor(cursor_factory=RealDictCursor)
        
        # 1. Obtener préstamos activos
        cur.execute("""
            SELECT 
                p.id as prestamo_id,
                p.tipo_prestamo,
                p.fecha_salida,
                p.fecha_devolucion_limite,
                p.estado
            FROM prestamos p
            WHERE p.beneficiario = %s AND p.estado = 'Activo'
            ORDER BY p.fecha_devolucion_limite ASC
        """, (documento,))
        
        prestamos = cur.fetchall()
        
        # 2. Para cada préstamo, obtener sus libros individualmente
        from datetime import datetime as dt
        resultado_final = []
        
        for prestamo in prestamos:
            cur.execute("""
                SELECT l.codigo, l.titulo, l.autor
                FROM prestamo_detalles pd
                JOIN libros l ON pd.codigo_libro = l.codigo
                WHERE pd.prestamo_id = %s
            """, (prestamo['prestamo_id'],))
            
            libros = cur.fetchall()
            
            # Calcular días de mora (detecta si ya pasó la hora, aunque sea el mismo día)
            dias_mora = 0
            if prestamo['fecha_devolucion_limite']:
                fecha_limite = prestamo['fecha_devolucion_limite']
                
                # Asegurarnos de que sea un objeto datetime para poder restar horas
                if not hasattr(fecha_limite, 'hour'):
                    # Si es solo 'date', lo convertimos a datetime a medianoche (00:00:00)
                    fecha_limite_dt = dt.combine(fecha_limite, dt.min.time())
                else:
                    fecha_limite_dt = fecha_limite
                
                ahora = dt.now()
                diferencia_horas = (ahora - fecha_limite_dt).total_seconds() / 3600
                
                # Si la diferencia es positiva, ya venció
                if diferencia_horas > 0:
                    dias_mora = int(diferencia_horas // 24)
                    # Si es el mismo día pero ya pasó la hora (días = 0), lo contamos como 1 día 
                    # para que el sistema lo marque visualmente como "Atrasado" en rojo
                    if dias_mora == 0:
                        dias_mora = 1
            
            resultado_final.append({
                'prestamo_id': prestamo['prestamo_id'],
                'tipo_prestamo': prestamo['tipo_prestamo'],
                'fecha_salida': prestamo['fecha_salida'],
                'fecha_devolucion_limite': prestamo['fecha_devolucion_limite'],
                'estado': prestamo['estado'],
                'dias_mora': dias_mora,
                'libros': libros
            })
        
        cur.close()
        return resultado_final

    @staticmethod
    def devolver_prestamo_seguro(prestamo_id, beneficiario_esperado):
        """Devuelve un préstamo completo con validación de seguridad."""
        db = get_db()
        if not db:
            return False, "Error de conexión"
        
        cur = db.cursor(cursor_factory=RealDictCursor)
        try:
            cur.execute("""
                SELECT id, fecha_devolucion_limite, estado 
                FROM prestamos 
                WHERE id = %s AND beneficiario = %s AND estado = 'Activo'
            """, (prestamo_id, beneficiario_esperado))
            
            prestamo = cur.fetchone()
            if not prestamo:
                return False, "Préstamo no encontrado, ya fue devuelto o no pertenece a este usuario."
            
            # Calcular días de mora (Lógica unificada y segura)
            from datetime import datetime as dt
            fecha_limite = prestamo['fecha_devolucion_limite']
            if not hasattr(fecha_limite, 'hour'):
                fecha_limite_dt = dt.combine(fecha_limite, dt.min.time())
            else:
                fecha_limite_dt = fecha_limite
            
            diferencia_horas = (dt.now() - fecha_limite_dt).total_seconds() / 3600
            dias_mora = int(diferencia_horas // 24)
            if diferencia_horas > 0 and dias_mora == 0:
                dias_mora = 1
            
            multa_info = f" (Mora: {dias_mora} días)" if dias_mora > 0 else " (A tiempo)"
            
            cur.execute("""
                UPDATE prestamos 
                SET estado = 'Devuelto'
                WHERE id = %s
            """, (prestamo_id,))
            
            db.commit()
            return True, f"Devolución registrada exitosamente{multa_info}"
            
        except Exception as e:
            db.rollback()
            return False, f"Error al procesar la devolución: {str(e)}"
        finally:
            cur.close()

    @staticmethod
    def devolver_libro_individual(prestamo_id, codigo_libro, beneficiario):
        """Devuelve un solo libro de un préstamo (devolución parcial)"""
        db = get_db()
        if not db:
            return False, "Error de conexión"
        
        cur = db.cursor(cursor_factory=RealDictCursor)
        try:
            cur.execute("""
                SELECT pd.id as detalle_id, p.fecha_devolucion_limite
                FROM prestamo_detalles pd
                JOIN prestamos p ON pd.prestamo_id = p.id
                WHERE pd.prestamo_id = %s 
                  AND pd.codigo_libro = %s
                  AND p.beneficiario = %s
                  AND p.estado = 'Activo'
            """, (prestamo_id, codigo_libro, beneficiario))
            
            detalle = cur.fetchone()
            if not detalle:
                return False, "El libro no está registrado en este préstamo activo"
            
            # Calcular si hay mora (Lógica unificada y segura)
            from datetime import datetime as dt
            dias_mora = 0
            if detalle['fecha_devolucion_limite']:
                fecha_limite = detalle['fecha_devolucion_limite']
                if not hasattr(fecha_limite, 'hour'):
                    fecha_limite_dt = dt.combine(fecha_limite, dt.min.time())
                else:
                    fecha_limite_dt = fecha_limite
                
                diferencia_horas = (dt.now() - fecha_limite_dt).total_seconds() / 3600
                if diferencia_horas > 0:
                    dias_mora = int(diferencia_horas // 24)
                    if dias_mora == 0:
                        dias_mora = 1
            
            # Eliminar el libro del préstamo
            cur.execute("""
                DELETE FROM prestamo_detalles
                WHERE id = %s
            """, (detalle['detalle_id'],))
            
            # Verificar si quedan libros en el préstamo
            cur.execute("""
                SELECT COUNT(*) as restantes
                FROM prestamo_detalles
                WHERE prestamo_id = %s
            """, (prestamo_id,))
            
            restantes = cur.fetchone()['restantes']
            
            # Si no quedan libros, marcar el préstamo como devuelto
            if restantes == 0:
                cur.execute("""
                    UPDATE prestamos
                    SET estado = 'Devuelto'
                    WHERE id = %s
                """, (prestamo_id,))
                mensaje = "Préstamo completado y cerrado"
            else:
                mensaje = f"Libro devuelto. Quedan {restantes} libro(s) pendientes"
            
            db.commit()
            
            multa_txt = f" (Mora: {dias_mora} días)" if dias_mora > 0 else " (A tiempo)"
            return True, f"{mensaje}{multa_txt}"
            
        except Exception as e:
            db.rollback()
            return False, f"Error al procesar: {str(e)}"
        finally:
            cur.close()
