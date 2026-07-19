from app.db import get_db
from psycopg2.extras import RealDictCursor


class ReportesRepository:

    @staticmethod
    def get_kpis_ejecutivos():
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)

        # 1. Totales generales
        cur.execute("SELECT COUNT(*) as total_libros FROM libros")
        total_libros = cur.fetchone()['total_libros']

        cur.execute("SELECT COUNT(*) as total_usuarios FROM usuarios")
        total_usuarios = cur.fetchone()['total_usuarios']

        cur.execute("SELECT COUNT(*) as prestamos_activos FROM prestamos WHERE estado = 'Activo'")
        prestamos_activos = cur.fetchone()['prestamos_activos']

        cur.execute("SELECT COUNT(*) as vencidos FROM prestamos WHERE estado = 'Activo' AND fecha_devolucion_limite < CURRENT_TIMESTAMP")
        vencidos = cur.fetchone()['vencidos']

        # 2. Valor del inventario
        cur.execute("SELECT COALESCE(SUM(cantidad * precio_unitario), 0) as valor_total FROM libros")
        valor_total = cur.fetchone()['valor_total']

        # 3. Libro más prestado
        cur.execute("""
            SELECT l.titulo, COUNT(pd.codigo_libro) as total 
            FROM prestamo_detalles pd 
            JOIN libros l ON pd.codigo_libro = l.codigo 
            GROUP BY l.titulo 
            ORDER BY total DESC LIMIT 1
        """)
        libro_top = cur.fetchone()

        cur.close()
        return {
            'total_libros': total_libros,
            'total_usuarios': total_usuarios,
            'prestamos_activos': prestamos_activos,
            'vencidos': vencidos,
            'valor_total': float(valor_total),
            'libro_top': libro_top['titulo'] if libro_top else 'Ninguno'
        }

    @staticmethod
    def get_alertas_inteligentes():
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)
        alertas = []

        # 1. Préstamos que vencen esta semana
        cur.execute("SELECT COUNT(*) as cant FROM prestamos WHERE estado = 'Activo' AND fecha_devolucion_limite BETWEEN CURRENT_DATE AND (CURRENT_DATE + INTERVAL '7 days')")
        resultado = cur.fetchone()
        if resultado and resultado['cant'] > 0:
            alertas.append({'tipo': 'warning', 'icono': 'fa-clock', 'msg': f"{resultado['cant']} préstamos vencen esta semana"})

        # 2. Libros con pocas existencias
        cur.execute("SELECT COUNT(*) as cant FROM libros WHERE cantidad <= 2")
        resultado = cur.fetchone()
        if resultado and resultado['cant'] > 0:
            alertas.append({'tipo': 'danger', 'icono': 'fa-exclamation-triangle', 'msg': f"Hay {resultado['cant']} libros con 2 o menos ejemplares disponibles"})

        # 3. Préstamos vencidos
        cur.execute("SELECT COUNT(*) as cant FROM prestamos WHERE estado = 'Activo' AND fecha_devolucion_limite < CURRENT_TIMESTAMP")
        resultado = cur.fetchone()
        if resultado and resultado['cant'] > 0:
            alertas.append({'tipo': 'danger', 'icono': 'fa-circle-exclamation', 'msg': f"{resultado['cant']} préstamos están vencidos"})

        cur.close()
        return alertas

    @staticmethod
    def get_rankings():
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT u.nombre, u.apellido, u.tipo_usuario, COUNT(pd.codigo_libro) as total_libros
            FROM prestamos p
            JOIN usuarios u ON p.beneficiario = u.documento_identidad
            JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            GROUP BY u.nombre, u.apellido, u.tipo_usuario
            ORDER BY total_libros DESC LIMIT 10
        """)
        top_lectores = cur.fetchall()

        cur.execute("""
            SELECT l.titulo, l.autor, c.nombre as categoria, COUNT(pd.codigo_libro) as veces_prestado
            FROM prestamo_detalles pd
            JOIN libros l ON pd.codigo_libro = l.codigo
            LEFT JOIN categorias c ON l.categoria_id = c.id
            GROUP BY l.titulo, l.autor, c.nombre
            ORDER BY veces_prestado DESC LIMIT 10
        """)
        top_libros = cur.fetchall()
        cur.close()

        return top_lectores, top_libros

    @staticmethod
    def get_estadisticas():
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT TO_CHAR(fecha_salida, 'YYYY-MM') as mes, TO_CHAR(fecha_salida, 'Mon') as mes_nombre, COUNT(*) as total
            FROM prestamos WHERE fecha_salida >= CURRENT_DATE - INTERVAL '6 months'
            GROUP BY mes, mes_nombre ORDER BY mes ASC
        """)
        prestamos_mes = cur.fetchall()

        cur.execute("""
            SELECT c.nombre, COUNT(pd.codigo_libro) as total
            FROM prestamo_detalles pd 
            JOIN libros l ON pd.codigo_libro = l.codigo 
            JOIN categorias c ON l.categoria_id = c.id
            GROUP BY c.nombre ORDER BY total DESC
        """)
        categorias = cur.fetchall()
        cur.close()

        return prestamos_mes, categorias

    @staticmethod
    def get_prestamos_vencidos_detallados():
        """Obtiene todos los préstamos vencidos con información detallada"""
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT 
                p.id as prestamo_id,
                p.beneficiario,
                p.fecha_salida,
                p.fecha_devolucion_limite,
                EXTRACT(DAY FROM (CURRENT_TIMESTAMP - p.fecha_devolucion_limite))::INTEGER as dias_mora,
                COALESCE(u.nombre, 'Usuario no registrado') as nombre,
                COALESCE(u.apellido, '') as apellido,
                COALESCE(u.tipo_usuario, 'N/A') as tipo_usuario,
                COALESCE(u.correo, '') as correo,
                COALESCE(u.telefono, '') as telefono,
                COUNT(DISTINCT pd.codigo_libro) as total_libros,
                COALESCE(STRING_AGG(DISTINCT l.titulo, ', '), 'Sin libros asignados') as titulos_libros
            FROM prestamos p
            LEFT JOIN usuarios u ON p.beneficiario = u.documento_identidad
            LEFT JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            LEFT JOIN libros l ON pd.codigo_libro = l.codigo
            WHERE p.estado = 'Activo' 
              AND p.fecha_devolucion_limite < CURRENT_TIMESTAMP
            GROUP BY p.id, p.beneficiario, p.fecha_salida, p.fecha_devolucion_limite,
                     u.nombre, u.apellido, u.tipo_usuario, u.correo, u.telefono
            ORDER BY dias_mora DESC
        """)

        vencidos = cur.fetchall()
        cur.close()
        return vencidos

    @staticmethod
    def get_libros_nunca_prestados():
        """Obtiene libros que nunca han sido prestados"""
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT 
                l.codigo,
                l.titulo,
                l.autor,
                c.nombre as categoria,
                l.ubicacion,
                l.cantidad,
                l.precio_unitario,
                l.estado
            FROM libros l
            LEFT JOIN categorias c ON l.categoria_id = c.id
            WHERE l.codigo NOT IN (
                SELECT DISTINCT codigo_libro 
                FROM prestamo_detalles
            )
            ORDER BY l.titulo ASC
        """)

        libros = cur.fetchall()
        cur.close()
        return libros

    @staticmethod
    def get_resumen_diario(nombre_usuario):
        """Obtiene el resumen personalizado para el inicio del día"""
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)

        # 1. Préstamos realizados hoy
        cur.execute("""
            SELECT COUNT(*) as total 
            FROM prestamos 
            WHERE DATE(fecha_salida) = CURRENT_DATE
        """)
        prestamos_hoy = cur.fetchone()['total']

        # 2. Devoluciones pendientes (vencen exactamente hoy)
        cur.execute("""
            SELECT COUNT(*) as total 
            FROM prestamos 
            WHERE DATE(fecha_devolucion_limite) = CURRENT_DATE AND estado = 'Activo'
        """)
        devoluciones_hoy = cur.fetchone()['total']

        # 3. Préstamos vencidos (atrasados)
        cur.execute("""
            SELECT COUNT(*) as total 
            FROM prestamos 
            WHERE fecha_devolucion_limite < CURRENT_TIMESTAMP AND estado = 'Activo'
        """)
        vencidos = cur.fetchone()['total']

        # 4. Libros con movimiento reciente (últimos 7 días) como proxy de "actividad"
        cur.execute("""
            SELECT COUNT(DISTINCT codigo_libro) as total 
            FROM prestamo_detalles pd
            JOIN prestamos p ON pd.prestamo_id = p.id
            WHERE p.fecha_salida >= CURRENT_DATE - INTERVAL '7 days'
        """)
        libros_movimiento = cur.fetchone()['total']

        cur.close()
        
        # Determinar saludo según la hora
        from datetime import datetime
        hora = datetime.now().hour
        if hora < 12:
            saludo = "Buenos días"
        elif hora < 19:
            saludo = "Buenas tardes"
        else:
            saludo = "Buenas noches"

        return {
            'saludo': saludo,
            'nombre': nombre_usuario or "Bibliotecario",
            'prestamos_hoy': prestamos_hoy,
            'devoluciones_hoy': devoluciones_hoy,
            'vencidos': vencidos,
            'libros_movimiento': libros_movimiento
        }

    @staticmethod
    def get_alertas_avanzadas():
        """Centro de alertas inteligentes ampliado"""
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)
        alertas = []

        # 1. Préstamos próximos a vencer (en los próximos 2 días)
        cur.execute("""
            SELECT COUNT(*) as cant FROM prestamos 
            WHERE estado = 'Activo' 
              AND fecha_devolucion_limite BETWEEN CURRENT_DATE AND (CURRENT_DATE + INTERVAL '2 days')
        """)
        res = cur.fetchone()
        if res['cant'] > 0:
            alertas.append({'nivel': 'info', 'icono': 'fa-clock', 'msg': f"{res['cant']} préstamos vencen en los próximos 2 días"})

        # 2. Préstamos vencidos
        cur.execute("""
            SELECT COUNT(*) as cant FROM prestamos 
            WHERE estado = 'Activo' AND fecha_devolucion_limite < CURRENT_TIMESTAMP
        """)
        res = cur.fetchone()
        if res['cant'] > 0:
            alertas.append({'nivel': 'danger', 'icono': 'fa-triangle-exclamation', 'msg': f"⚠️ {res['cant']} préstamos están oficialmente vencidos"})

        # 3. Usuarios con múltiples retrasos (2 o más préstamos vencidos)
        cur.execute("""
            SELECT COUNT(DISTINCT beneficiario) as cant 
            FROM prestamos 
            WHERE estado = 'Activo' AND fecha_devolucion_limite < CURRENT_DATE
            GROUP BY beneficiario 
            HAVING COUNT(*) >= 2
        """)
        # Nota: fetchall porque puede haber múltiples filas, contamos cuántas filas devolvió
        usuarios_retrasados = len(cur.fetchall())
        if usuarios_retrasados > 0:
            alertas.append({'nivel': 'warning', 'icono': 'fa-user-clock', 'msg': f"{usuarios_retrasados} usuarios tienen 2 o más préstamos vencidos"})

        # 4. Libros sin movimiento en 90 días
        cur.execute("""
            SELECT COUNT(*) as cant FROM libros 
            WHERE codigo NOT IN (
                SELECT codigo_libro FROM prestamo_detalles pd
                JOIN prestamos p ON pd.prestamo_id = p.id
                WHERE p.fecha_salida >= CURRENT_DATE - INTERVAL '90 days'
            )
        """)
        res = cur.fetchone()
        if res['cant'] > 5: # Solo alertar si son más de 5
            alertas.append({'nivel': 'info', 'icono': 'fa-box-open', 'msg': f"{res['cant']} libros no se han prestado en los últimos 90 días"})

        cur.close()
        return alertas

    @staticmethod
    def get_prestamos_activos():
        """Obtiene todos los préstamos activos actualmente para reporte"""
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT 
                p.id,
                p.beneficiario,
                p.fecha_salida,
                p.fecha_devolucion_limite,
               (p.fecha_devolucion_limite::date - CURRENT_DATE) as dias_restantes,
                COALESCE(u.nombre || ' ' || u.apellido, p.beneficiario) as nombre_usuario,
                u.tipo_usuario,
                COUNT(pd.codigo_libro) as total_libros,
                STRING_AGG(DISTINCT l.titulo, ' | ') as titulos_libros
            FROM prestamos p
            LEFT JOIN usuarios u ON p.beneficiario = u.documento_identidad
            LEFT JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            LEFT JOIN libros l ON pd.codigo_libro = l.codigo
            WHERE p.estado = 'Activo'
            GROUP BY p.id, p.beneficiario, p.fecha_salida, p.fecha_devolucion_limite, 
                     u.nombre, u.apellido, u.tipo_usuario
            ORDER BY p.fecha_devolucion_limite ASC
        """)
        
        activos = cur.fetchall()
        cur.close()
        return activos

    @staticmethod
    def get_metas_y_progreso(anio=2026):
        """Obtiene las metas y calcula el progreso real en tiempo real"""
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)

        # 1. Obtener metas guardadas
        cur.execute("SELECT tipo, objetivo FROM metas_biblioteca WHERE anio = %s", (anio,))
        metas_db = {row['tipo']: row['objetivo'] for row in cur.fetchall()}

        # 2. Calcular progreso real (Prestamos del año)
        cur.execute("""
            SELECT COUNT(*) as actual FROM prestamos 
            WHERE EXTRACT(YEAR FROM fecha_salida) = %s
        """, (anio,))
        prestamos_actual = cur.fetchone()['actual']

        # 3. Calcular progreso real (Usuarios registrados este año)
        cur.execute("""
            SELECT COUNT(*) as actual FROM usuarios 
            WHERE EXTRACT(YEAR FROM fecha_registro) = %s
        """, (anio,))
        usuarios_actual = cur.fetchone()['actual']

        # 4. Calcular progreso real (Total de libros en inventario)
        cur.execute("SELECT COUNT(*) as actual FROM libros")
        libros_actual = cur.fetchone()['actual']

        cur.close()

        # 5. Construir la respuesta con porcentajes
        resultados = []
        
        # Meta de Préstamos
        obj_prestamos = metas_db.get('prestamos', 5000)
        resultados.append({
            'clave': 'prestamos',
            'tipo': 'Préstamos Anuales',
            'icono': 'fa-book-open',
            'color': 'indigo',
            'actual': prestamos_actual,
            'objetivo': obj_prestamos,
            'porcentaje': min(100, round((prestamos_actual / obj_prestamos) * 100, 1)) if obj_prestamos > 0 else 0
        })

        # Meta de Usuarios Nuevos
        obj_usuarios = metas_db.get('usuarios_nuevos', 200)
        resultados.append({
            'clave': 'usuarios_nuevos',
            'tipo': 'Usuarios Nuevos',
            'icono': 'fa-user-plus',
            'color': 'emerald',
            'actual': usuarios_actual,
            'objetivo': obj_usuarios,
            'porcentaje': min(100, round((usuarios_actual / obj_usuarios) * 100, 1)) if obj_usuarios > 0 else 0
        })

        # Meta de Libros
        obj_libros = metas_db.get('libros_totales', 3000)
        resultados.append({
            'clave': 'libros_totales',
            'tipo': 'Libros en Inventario',
            'icono': 'fa-layer-group',
            'color': 'amber',
            'actual': libros_actual,
            'objetivo': obj_libros,
            'porcentaje': min(100, round((libros_actual / obj_libros) * 100, 1)) if obj_libros > 0 else 0
        })

        return resultados

    @staticmethod
    def get_eventos_calendario():
        """Obtiene fechas clave para el calendario (préstamos y devoluciones)"""
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)
        
        # Unimos fechas de salida y fechas límite para mostrar en el calendario
        cur.execute("""
            SELECT 
                'Préstamo #' || id as title,
                fecha_salida::date as start,
                '#3b82f6' as color,
                'prestamo' as type
            FROM prestamos
            WHERE fecha_salida >= CURRENT_DATE - INTERVAL '3 months'
            
            UNION ALL
            
            SELECT 
                'Devolución Límite #' || id as title,
                fecha_devolucion_limite::date as start,
                CASE 
                    WHEN fecha_devolucion_limite < CURRENT_DATE THEN '#ef4444' -- Rojo si está vencido
                    ELSE '#f59e0b' -- Amarillo si está por vencer
                END as color,
                'devolucion' as type
            FROM prestamos
            WHERE estado = 'Activo' AND fecha_devolucion_limite >= CURRENT_DATE - INTERVAL '1 month'
            
            ORDER BY start ASC
        """)
        eventos = cur.fetchall()
        cur.close()
        
        # Formatear para FullCalendar (convertir dates a strings)
        return [{
            'title': e['title'],
            'start': e['start'].isoformat(),
            'color': e['color'],
            'type': e['type']
        } for e in eventos]

    @staticmethod
    def actualizar_meta(anio, tipo, objetivo):
        """Actualiza o inserta una meta"""
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute("""
                INSERT INTO metas_biblioteca (anio, tipo, objetivo)
                VALUES (%s, %s, %s)
                ON CONFLICT (anio, tipo) 
                DO UPDATE SET objetivo = EXCLUDED.objetivo
            """, (anio, tipo, objetivo))
            db.commit()
            return True
        except Exception as e:
            print(f"Error al actualizar meta: {e}")
            db.rollback()
            return False
        finally:
            cur.close()
    @staticmethod
    def get_resumen_mensual(anio=None, mes=None):
        """Genera el resumen ejecutivo mensual con comparativas"""
        from datetime import datetime
        
        if anio is None:
            anio = datetime.now().year
        if mes is None:
            mes = datetime.now().month
        
        db = get_db()
        cur = db.cursor(cursor_factory=RealDictCursor)
        
        # Calcular mes anterior
        if mes == 1:
            mes_anterior = 12
            anio_anterior = anio - 1
        else:
            mes_anterior = mes - 1
            anio_anterior = anio
        
        resumen = {}
        
        # 1. Total de préstamos del mes actual
        cur.execute("""
            SELECT COUNT(*) as total FROM prestamos
            WHERE EXTRACT(YEAR FROM fecha_salida) = %s
              AND EXTRACT(MONTH FROM fecha_salida) = %s
        """, (anio, mes))
        resumen['prestamos_actual'] = cur.fetchone()['total']
        
        # 2. Total de préstamos del mes anterior (para comparación)
        cur.execute("""
            SELECT COUNT(*) as total FROM prestamos
            WHERE EXTRACT(YEAR FROM fecha_salida) = %s
              AND EXTRACT(MONTH FROM fecha_salida) = %s
        """, (anio_anterior, mes_anterior))
        resumen['prestamos_anterior'] = cur.fetchone()['total']
        
        # Calcular porcentaje de cambio
        if resumen['prestamos_anterior'] > 0:
            resumen['prestamos_cambio'] = round(
                ((resumen['prestamos_actual'] - resumen['prestamos_anterior']) / resumen['prestamos_anterior']) * 100, 1
            )
        else:
            resumen['prestamos_cambio'] = 100.0 if resumen['prestamos_actual'] > 0 else 0.0
        
        # 3. Usuarios nuevos registrados este mes
        cur.execute("""
            SELECT COUNT(*) as total FROM usuarios
            WHERE EXTRACT(YEAR FROM fecha_registro) = %s
              AND EXTRACT(MONTH FROM fecha_registro) = %s
        """, (anio, mes))
        resumen['usuarios_nuevos'] = cur.fetchone()['total']
        
        # 4. Libros incorporados este mes
        cur.execute("""
            SELECT COUNT(*) as total FROM libros
            WHERE EXTRACT(YEAR FROM fecha_registro) = %s
              AND EXTRACT(MONTH FROM fecha_registro) = %s
        """, (anio, mes))
        resumen['libros_nuevos'] = cur.fetchone()['total']
        
        # 5. Categoría más utilizada este mes
        cur.execute("""
            SELECT c.nombre, COUNT(pd.codigo_libro) as total
            FROM prestamos p
            JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            JOIN libros l ON pd.codigo_libro = l.codigo
            JOIN categorias c ON l.categoria_id = c.id
            WHERE EXTRACT(YEAR FROM p.fecha_salida) = %s
              AND EXTRACT(MONTH FROM p.fecha_salida) = %s
            GROUP BY c.nombre
            ORDER BY total DESC
            LIMIT 1
        """, (anio, mes))
        cat_top = cur.fetchone()
        resumen['categoria_lider'] = cat_top['nombre'] if cat_top else 'N/A'
        resumen['categoria_lider_total'] = cat_top['total'] if cat_top else 0
        
        # 6. Libro más solicitado este mes
        cur.execute("""
            SELECT l.titulo, l.autor, COUNT(pd.codigo_libro) as total
            FROM prestamos p
            JOIN prestamo_detalles pd ON p.id = pd.prestamo_id
            JOIN libros l ON pd.codigo_libro = l.codigo
            WHERE EXTRACT(YEAR FROM p.fecha_salida) = %s
              AND EXTRACT(MONTH FROM p.fecha_salida) = %s
            GROUP BY l.titulo, l.autor
            ORDER BY total DESC
            LIMIT 1
        """, (anio, mes))
        libro_top = cur.fetchone()
        resumen['libro_mas_solicitado'] = libro_top['titulo'] if libro_top else 'N/A'
        resumen['libro_mas_solicitado_autor'] = libro_top['autor'] if libro_top else ''
        resumen['libro_mas_solicitado_total'] = libro_top['total'] if libro_top else 0
        
        # 7. Préstamos vencidos del mes
        cur.execute("""
            SELECT COUNT(*) as total FROM prestamos
            WHERE estado = 'Activo'
              AND fecha_devolucion_limite < CURRENT_TIMESTAMP
              AND EXTRACT(YEAR FROM fecha_salida) = %s
              AND EXTRACT(MONTH FROM fecha_salida) = %s
        """, (anio, mes))
        resumen['prestamos_vencidos'] = cur.fetchone()['total']
        
        # 8. Nombre del mes en español
        meses = {
            1: 'Enero', 2: 'Febrero', 3: 'Marzo', 4: 'Abril',
            5: 'Mayo', 6: 'Junio', 7: 'Julio', 8: 'Agosto',
            9: 'Septiembre', 10: 'Octubre', 11: 'Noviembre', 12: 'Diciembre'
        }
        resumen['mes_nombre'] = meses.get(mes, 'Desconocido')
        resumen['anio'] = anio
        resumen['mes'] = mes
        
        cur.close()
        return resumen

    @staticmethod
    def exportar_resumen_mensual(anio=None, mes=None):
        """Exporta el resumen mensual a formato Excel mejorado"""
        from datetime import datetime
        from flask import make_response
        
        if anio is None:
            anio = datetime.now().year
        if mes is None:
            mes = datetime.now().month
        
        resumen = ReportesRepository.get_resumen_mensual(anio, mes)
        
        meses = {
            1: 'Enero', 2: 'Febrero', 3: 'Marzo', 4: 'Abril',
            5: 'Mayo', 6: 'Junio', 7: 'Julio', 8: 'Agosto',
            9: 'Septiembre', 10: 'Octubre', 11: 'Noviembre', 12: 'Diciembre'
        }
        
        # HTML optimizado para Excel
        html = """
        <html xmlns:o="urn:schemas-microsoft-com:office:office"
              xmlns:x="urn:schemas-microsoft-com:office:excel"
              xmlns="http://www.w3.org/TR/REC-html40">
        <head>
            <meta charset="utf-8">
            <style>
                body { font-family: Arial, sans-serif; font-size: 12pt; }
                h1 { color: #4f46e5; font-size: 24pt; font-weight: bold; text-align: center; margin: 20px 0; }
                h2 { color: #333; font-size: 18pt; font-weight: bold; border-bottom: 3px solid #4f46e5; padding-bottom: 10px; margin-top: 30px; }
                h3 { color: #4f46e5; font-size: 14pt; font-weight: bold; margin-top: 20px; }
                table { border-collapse: collapse; width: 100%; margin: 15px 0; }
                th { background-color: #4f46e5; color: white; padding: 12px; text-align: left; font-weight: bold; border: 1px solid #3730a3; }
                td { padding: 10px; border: 1px solid #ddd; }
                .header { background-color: #eef2ff; font-weight: bold; }
                .metric { font-size: 16pt; font-weight: bold; color: #1e293b; }
                .positive { color: #10b981; font-weight: bold; }
                .negative { color: #ef4444; font-weight: bold; }
                .highlight { background-color: #f8fafc; }
                .footer { text-align: center; color: #64748b; font-size: 10pt; margin-top: 30px; font-style: italic; }
                .section-title { background-color: #4f46e5; color: white; font-weight: bold; font-size: 14pt; padding: 10px; }
            </style>
        </head>
        <body>
            <h1>📊 RESUMEN EJECUTIVO MENSUAL</h1>
            <h2>""" + f"{meses[mes].upper()} {anio}" + """</h2>
            
            <h3>📈 INDICADORES CLAVE</h3>
            <table>
                <thead>
                    <tr>
                        <th style="width: 40%;">MÉTRICA</th>
                        <th style="width: 30%;">VALOR</th>
                        <th style="width: 30%;">COMPARATIVA</th>
                    </tr>
                </thead>
                <tbody>
                    <tr class="highlight">
                        <td><strong>Total de Préstamos</strong></td>
                        <td class="metric">""" + str(resumen['prestamos_actual']) + """</td>
                        <td class=""" + ('positive' if resumen['prestamos_cambio'] >= 0 else 'negative') + """>
                            """ + ('↑ ' if resumen['prestamos_cambio'] >= 0 else '↓ ') + str(abs(resumen['prestamos_cambio'])) + """% vs mes anterior
                        </td>
                    </tr>
                    <tr>
                        <td><strong>Usuarios Nuevos</strong></td>
                        <td class="metric">""" + str(resumen['usuarios_nuevos']) + """</td>
                        <td>-</td>
                    </tr>
                    <tr class="highlight">
                        <td><strong>Libros Incorporados</strong></td>
                        <td class="metric">""" + str(resumen['libros_nuevos']) + """</td>
                        <td>-</td>
                    </tr>
                    <tr>
                        <td><strong>Préstamos Vencidos</strong></td>
                        <td class="metric">""" + str(resumen['prestamos_vencidos']) + """</td>
                        <td>-</td>
                    </tr>
                </tbody>
            </table>
            
            <h3> DESTACADOS DEL MES</h3>
            <table>
                <thead>
                    <tr>
                        <th style="width: 40%;">CATEGORÍA</th>
                        <th style="width: 60%;">DETALLE</th>
                    </tr>
                </thead>
                <tbody>
                    <tr class="highlight">
                        <td><strong>📚 Libro Más Solicitado</strong></td>
                        <td>""" + resumen['libro_mas_solicitado'] + """<br>
                            <em style="color: #64748b;">""" + resumen['libro_mas_solicitado_autor'] + """</em><br>
                            <strong style="color: #4f46e5;">(""" + str(resumen['libro_mas_solicitado_total']) + """ préstamos)</strong>
                        </td>
                    </tr>
                    <tr>
                        <td><strong>📂 Categoría Líder</strong></td>
                        <td><strong>""" + resumen['categoria_lider'] + """</strong><br>
                            <span style="color: #10b981;">(""" + str(resumen['categoria_lider_total']) + """ préstamos)</span>
                        </td>
                    </tr>
                </tbody>
            </table>
            
            <h3>💡 ANÁLISIS DEL SISTEMA</h3>
            <table>
                <tr>
                    <td style="padding: 15px; background-color: #f0fdf4; border-left: 4px solid #10b981;">
        """
        
        # Agregar análisis condicional
        if resumen['prestamos_cambio'] > 20:
            html += """<strong>✅ EXCELENTE CRECIMIENTO:</strong> Los préstamos aumentaron un """ + str(resumen['prestamos_cambio']) + """% respecto al mes anterior. ¡La biblioteca está en auge!"""
        elif resumen['prestamos_cambio'] > 0:
            html += """<strong> CRECIMIENTO POSITIVO:</strong> Los préstamos aumentaron un """ + str(resumen['prestamos_cambio']) + """. Buen ritmo de uso de la biblioteca."""
        elif resumen['prestamos_cambio'] == 0:
            html += """<strong>➡️ ESTABILIDAD:</strong> Los préstamos se mantuvieron iguales al mes anterior. Considere actividades de promoción."""
        else:
            html += """<strong>⚠️ ATENCIÓN:</strong> Los préstamos disminuyeron un """ + str(abs(resumen['prestamos_cambio'])) + """%. Se recomienda revisar estrategias de fomento a la lectura."""
        
        if resumen['prestamos_vencidos'] > 0:
            html += """<br><br><strong>⚠️ PRÉSTAMOS VENCIDOS:</strong> Hay """ + str(resumen['prestamos_vencidos']) + """ préstamo(s) vencido(s) de este mes. Considere enviar recordatorios."""
        
        if resumen['libros_nuevos'] > 5:
            html += """<br><br><strong> INVENTARIO EN CRECIMIENTO:</strong> Se incorporaron """ + str(resumen['libros_nuevos']) + """ nuevos libros este mes."""
        
        html += """
                    </td>
                </tr>
            </table>
            
            <p class="footer">
                Generado automáticamente por el Sistema de Gestión Bibliotecaria Pestalozzi<br>
                Fecha de generación: """ + datetime.now().strftime("%d/%m/%Y %H:%M:%S") + """
            </p>
        </body>
        </html>
        """
        
        response = make_response(html)
        response.headers['Content-Type'] = 'application/vnd.ms-excel'
        response.headers['Content-Disposition'] = f'attachment; filename=Resumen_{meses[mes]}_{anio}.xls'
        return response