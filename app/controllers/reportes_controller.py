from datetime import datetime

from flask import Blueprint, jsonify, make_response, render_template, request, session

from app.repositories.reportes_repository import ReportesRepository


reportes_bp = Blueprint("reportes", __name__)


@reportes_bp.route("/")
def dashboard():
    """Panel Ejecutivo con KPIs principales."""
    kpis = ReportesRepository.get_kpis_ejecutivos()
    alertas = ReportesRepository.get_alertas_inteligentes()
    prestamos_mes = ReportesRepository.get_estadisticas()[0]
    nombre_usuario = session.get("nombre", "Administrador")
    resumen = ReportesRepository.get_resumen_diario(nombre_usuario)

    return render_template(
        "reportes_dashboard.html",
        kpis=kpis,
        alertas=alertas,
        prestamos_mes=prestamos_mes,
        resumen=resumen,
    )


@reportes_bp.route("/rankings")
def rankings():
    """Rankings de estudiantes y libros."""
    top_lectores, top_libros = ReportesRepository.get_rankings()
    return render_template(
        "reportes_rankings.html",
        top_lectores=top_lectores,
        top_libros=top_libros,
    )


@reportes_bp.route("/estadisticas")
def estadisticas():
    """Estadísticas con gráficas."""
    prestamos_mes, categorias = ReportesRepository.get_estadisticas()
    return render_template(
        "reportes_estadisticas.html",
        prestamos_mes=prestamos_mes,
        categorias=categorias,
    )


@reportes_bp.route("/vencidos")
def prestamos_vencidos():
    """Reporte detallado de préstamos vencidos."""
    vencidos = ReportesRepository.get_prestamos_vencidos_detallados()
    return render_template("reportes_vencidos.html", vencidos=vencidos)


@reportes_bp.route("/libros-sin-prestar")
def libros_sin_prestar():
    """Reporte de libros nunca prestados."""
    libros = ReportesRepository.get_libros_nunca_prestados()
    return render_template("reportes_libros_sin_prestar.html", libros=libros)


@reportes_bp.route("/api/dashboard-data")
def api_dashboard_data():
    """API para actualizar el dashboard en tiempo real sin recargar."""
    nombre_usuario = session.get("nombre", "Administrador")

    resumen = ReportesRepository.get_resumen_diario(nombre_usuario)
    alertas = ReportesRepository.get_alertas_avanzadas()
    kpis = ReportesRepository.get_kpis_ejecutivos()

    return jsonify(
        {
            "resumen": resumen,
            "alertas": alertas,
            "kpis": {
                "prestamos_activos": kpis["prestamos_activos"],
                "vencidos": kpis["vencidos"],
            },
        }
    )


@reportes_bp.route("/activos")
def prestamos_activos():
    """Vista de préstamos activos."""
    activos = ReportesRepository.get_prestamos_activos()
    return render_template("reportes_activos.html", activos=activos)


@reportes_bp.route("/activos/exportar")
def exportar_prestamos_activos():
    """Exporta la lista de préstamos activos a Excel."""
    activos = ReportesRepository.get_prestamos_activos()

    html = """
    <html xmlns:o="urn:schemas-microsoft-com:office:office"
          xmlns:x="urn:schemas-microsoft-com:office:excel"
          xmlns="http://www.w3.org/TR/REC-html40">
    <head><meta charset="utf-8">
    <style>
        table { border-collapse: collapse; width: 100%; font-family: Arial, sans-serif; }
        th { background-color: #4f46e5; color: white; font-weight: bold; padding: 10px; border: 1px solid #ddd; text-align: left; }
        td { padding: 8px; border: 1px solid #ddd; }
        .vencido { background-color: #fee2e2; color: #991b1b; font-weight: bold; }
        .proximo { background-color: #fef3c7; color: #92400e; font-weight: bold; }
        .ok { background-color: #d1fae5; color: #065f46; }
    </style>
    </head>
    <body>
    <h2 style="text-align:center; color: #333;">Reporte de Préstamos Activos - Biblioteca Pestalozzi</h2>
    <p style="text-align:center; color: #666;">Generado el: """ + datetime.now().strftime("%d/%m/%Y %H:%M") + """</p>
    <table>
        <tr>
            <th>ID Préstamo</th>
            <th>Usuario</th>
            <th>Tipo</th>
            <th>Libros Prestados</th>
            <th>Fecha Salida</th>
            <th>Fecha Límite</th>
            <th>Estado / Días</th>
        </tr>
    """

    for activo in activos:
        dias_restantes = activo["dias_restantes"]

        if dias_restantes is None:
            dias = 0
        elif hasattr(dias_restantes, "days"):
            dias = dias_restantes.days
        else:
            dias = int(dias_restantes)

        if dias < 0:
            estado_class = "vencido"
            estado_texto = f"VENCIDO ({abs(dias)} días)"
        elif dias <= 2:
            estado_class = "proximo"
            estado_texto = f"Por vencer ({dias} días)"
        else:
            estado_class = "ok"
            estado_texto = f"En tiempo ({dias} días)"

        fecha_salida = (
            activo["fecha_salida"].strftime("%d/%m/%Y")
            if activo["fecha_salida"]
            else ""
        )
        fecha_limite = (
            activo["fecha_devolucion_limite"].strftime("%d/%m/%Y")
            if activo["fecha_devolucion_limite"]
            else ""
        )

        html += f"""
        <tr>
            <td>{activo['id']}</td>
            <td>{activo['nombre_usuario']}</td>
            <td>{activo['tipo_usuario'] or 'N/A'}</td>
            <td>{activo['titulos_libros']}</td>
            <td>{fecha_salida}</td>
            <td>{fecha_limite}</td>
            <td class="{estado_class}">{estado_texto}</td>
        </tr>
        """

    html += "</table></body></html>"

    response = make_response(html)
    fecha_archivo = datetime.now().strftime("%Y-%m-%d")
    response.headers["Content-Type"] = "application/vnd.ms-excel"
    response.headers["Content-Disposition"] = (
        f"attachment; filename=Prestamos_Activos_{fecha_archivo}.xls"
    )
    return response


@reportes_bp.route("/planeacion")
def planeacion():
    """Vista de calendario y metas de la biblioteca."""
    anio_actual = datetime.now().year
    metas = ReportesRepository.get_metas_y_progreso(anio_actual)
    return render_template(
        "reportes_planeacion.html",
        metas=metas,
        anio=anio_actual,
    )


@reportes_bp.route("/api/eventos-calendario")
def api_eventos_calendario():
    """Endpoint JSON para FullCalendar."""
    eventos = ReportesRepository.get_eventos_calendario()
    return jsonify(eventos)


@reportes_bp.route("/api/actualizar-meta", methods=["POST"])
def api_actualizar_meta():
    """Actualiza una meta desde el frontend."""
    data = request.get_json(silent=True) or {}
    anio = data.get("anio", datetime.now().year)
    tipo = data.get("tipo")
    objetivo = data.get("objetivo")

    if ReportesRepository.actualizar_meta(anio, tipo, objetivo):
        return jsonify({"success": True})

    return jsonify({"success": False}), 500


@reportes_bp.route("/resumen-mensual")
def resumen_mensual():
    """Vista del resumen ejecutivo mensual."""
    anio = request.args.get("anio", datetime.now().year, type=int)
    mes = request.args.get("mes", datetime.now().month, type=int)

    resumen = ReportesRepository.get_resumen_mensual(anio, mes)

    meses_lista = [
        (1, "Enero"),
        (2, "Febrero"),
        (3, "Marzo"),
        (4, "Abril"),
        (5, "Mayo"),
        (6, "Junio"),
        (7, "Julio"),
        (8, "Agosto"),
        (9, "Septiembre"),
        (10, "Octubre"),
        (11, "Noviembre"),
        (12, "Diciembre"),
    ]

    return render_template(
        "reportes_resumen_mensual.html",
        resumen=resumen,
        anio=anio,
        mes=mes,
        meses_lista=meses_lista,
    )


@reportes_bp.route("/resumen-mensual/exportar")
def exportar_resumen_mensual():
    """Exporta el resumen mensual a Excel."""
    anio = request.args.get("anio", datetime.now().year, type=int)
    mes = request.args.get("mes", datetime.now().month, type=int)

    return ReportesRepository.exportar_resumen_mensual(anio, mes)