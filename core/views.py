import json
from json import JSONDecodeError
from pathlib import Path

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import (
    Estudiante,
    Grupo,
    Libro,
    Prestamo,
    Producto,
    Proveedor,
    Usuario,
)


def respuesta(datos, *, status=200):
    return JsonResponse(datos, status=status, json_dumps_params={"ensure_ascii": False})


def error(mensaje, *, status=400, detalles=None):
    contenido = {"ok": False, "error": mensaje}
    if detalles:
        contenido["detalles"] = detalles
    return respuesta(contenido, status=status)


def leer_json(request):
    if not request.body:
        return {}
    try:
        datos = json.loads(request.body)
    except (JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValidationError("El cuerpo debe contener JSON valido.") from exc
    if not isinstance(datos, dict):
        raise ValidationError("El JSON debe ser un objeto.")
    return datos


def mensajes_validacion(exc):
    if hasattr(exc, "message_dict"):
        return exc.message_dict
    return exc.messages


def serializar_libro(libro):
    return {
        "id": libro.id,
        "isbn": libro.isbn,
        "titulo": libro.titulo,
        "autor": libro.autor,
        "disponible": libro.disponible,
        "categoria": libro.categoria,
        "ejemplares_total": libro.ejemplares_total,
        "prestamos_activos": libro.prestamos_activos,
        "ejemplares_disponibles": libro.ejemplares_disponibles,
        "activo": libro.activo,
    }


def serializar_usuario(usuario):
    return {
        "id": usuario.id,
        "nombre": usuario.nombre,
        "correo": usuario.correo,
        "tipo": usuario.tipo,
        "activo": usuario.activo,
        "prestamos_activos": usuario.prestamos_activos,
        "limite_prestamos": Usuario.LIMITE_PRESTAMOS,
    }


def serializar_prestamo(prestamo):
    return {
        "id": prestamo.id,
        "usuario": {
            "id": prestamo.usuario_id,
            "nombre": prestamo.usuario.nombre,
            "correo": prestamo.usuario.correo,
        },
        "libro": {
            "id": prestamo.libro_id,
            "isbn": prestamo.libro.isbn,
            "titulo": prestamo.libro.titulo,
        },
        "fecha_prestamo": prestamo.fecha_prestamo.isoformat(),
        "fecha_limite": prestamo.fecha_limite.isoformat(),
        "fecha_devolucion": (
            prestamo.fecha_devolucion.isoformat() if prestamo.fecha_devolucion else None
        ),
        "estado": prestamo.estado,
    }


def inicio(request):
    if request.user.is_authenticated:
        return redirect("lista_libros")
    return redirect("login")


def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect("lista_libros")

    mensaje_error = None
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        usuario_auth = authenticate(request, username=username, password=password)
        if usuario_auth is not None:
            login(request, usuario_auth)
            destino = request.GET.get("next") or request.POST.get("next") or "lista_libros"
            return redirect(destino)
        mensaje_error = "Usuario o contraseña incorrectos."
    return render(request, "login.html", {"mensaje_error": mensaje_error, "next": request.GET.get("next", "")})


@require_http_methods(["POST"])
def cerrar_sesion(request):
    logout(request)
    return redirect("login")


@login_required
def lista_libros(request):
    return render(request, "libros.html", {"libros": Libro.objects.all()})


@login_required
def panel(request):
    libros = list(Libro.objects.all())
    usuarios = list(Usuario.objects.all())
    prestamos = Prestamo.objects.select_related("libro", "usuario")
    contexto = {
        "libros": libros,
        "libros_disponibles": [libro for libro in libros if libro.activo and libro.ejemplares_disponibles],
        "usuarios_activos": [usuario for usuario in usuarios if usuario.activo],
        "prestamos_activos": prestamos.filter(fecha_devolucion__isnull=True),
        "historial": prestamos[:10],
        "total_ejemplares": sum(libro.ejemplares_total for libro in libros),
        "disponibles": sum(libro.ejemplares_disponibles for libro in libros if libro.activo),
    }
    return render(request, "index.html", contexto)


@login_required
def evidencia_codigo(request, archivo):
    base = Path(__file__).resolve().parent
    if archivo == "modelos":
        ruta = base / "models.py"
        inicio, fin = "class Libro", "class Prestamo"
        titulo = "models.py - Modelos Libro y Usuario"
    elif archivo == "vistas":
        ruta = base / "views.py"
        inicio, fin = "def inicio", "def panel"
        titulo = "views.py - Login, Logout y @login_required"
    else:
        return error("Evidencia no encontrada.", status=404)

    lineas = ruta.read_text(encoding="utf-8").splitlines()
    indice_inicio = next(i for i, linea in enumerate(lineas) if linea.startswith(inicio))
    indice_fin = next(i for i, linea in enumerate(lineas[indice_inicio + 1 :], indice_inicio + 1) if linea.startswith(fin))
    if archivo == "modelos":
        seleccion = lineas[indice_inicio:indice_fin]
    else:
        seleccion = lineas[indice_inicio:indice_fin]
    codigo = "\n".join(f"{numero:>4}  {linea}" for numero, linea in enumerate(seleccion, indice_inicio + 1))
    return render(request, "evidencia_codigo.html", {"titulo": titulo, "codigo": codigo})


@login_required
def evidencia_sqlite(request):
    tablas_objetivo = ["core_libro", "core_usuario", "core_prestamo"]
    auditoria = []
    with connection.cursor() as cursor:
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'core_%' ORDER BY name")
        tablas = [fila[0] for fila in cursor.fetchall()]
        for tabla in tablas_objetivo:
            cursor.execute(f"PRAGMA table_info({tabla})")
            columnas = [fila[1] for fila in cursor.fetchall()]
            cursor.execute(f"SELECT COUNT(*) FROM {tabla}")
            auditoria.append({"tabla": tabla, "columnas": columnas, "registros": cursor.fetchone()[0]})
    return render(request, "evidencia_sqlite.html", {"tablas": tablas, "auditoria": auditoria})


@login_required
def evidencia_postman(request):
    ruta = Path(settings.BASE_DIR) / "tmp" / "postman-result.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    ejecuciones = []
    for ejecucion in datos["run"]["executions"]:
        url = ejecucion["request"]["url"]
        ruta_url = "/" + "/".join(url.get("path", []))
        ejecuciones.append(
            {
                "nombre": ejecucion["item"]["name"],
                "metodo": ejecucion["request"]["method"],
                "ruta": ruta_url,
                "estado": ejecucion["response"]["code"],
                "fallos": len([a for a in ejecucion.get("assertions", []) if a.get("error")]),
            }
        )
    return render(
        request,
        "evidencia_postman.html",
        {
            "ejecuciones": ejecuciones,
            "estadisticas": datos["run"]["stats"],
            "duracion": datos["run"]["timings"]["completed"] - datos["run"]["timings"]["started"],
        },
    )


@require_http_methods(["GET"])
def api_raiz(request):
    return respuesta(
        {
            "ok": True,
            "sistema": "Biblioteca Digital",
            "version": "1.0",
            "reglas": {
                "limite_prestamos_por_usuario": Usuario.LIMITE_PRESTAMOS,
                "plazo_predeterminado_dias": 14,
                "duplicados": "ISBN y correo son unicos",
            },
            "endpoints": {
                "libros": "/api/libros/",
                "libros_disponibles": "/api/libros/disponibles/",
                "usuarios": "/api/usuarios/",
                "usuarios_activos": "/api/usuarios/activos/",
                "crear_prestamo": "/api/prestamos/",
                "devolver": "/api/prestamos/<id>/devolver/",
                "historial": "/api/transacciones/",
                "reporte": "/api/reportes/resumen/",
            },
        }
    )


@csrf_exempt
@require_http_methods(["GET", "POST"])
def libros_api(request):
    if request.method == "GET":
        libros = Libro.objects.all()
        return respuesta({"ok": True, "total": libros.count(), "resultados": [serializar_libro(libro) for libro in libros]})

    try:
        datos = leer_json(request)
        faltantes = [campo for campo in ("isbn", "titulo", "autor") if not datos.get(campo)]
        if faltantes:
            return error("Faltan campos obligatorios.", detalles=faltantes)

        isbn = str(datos["isbn"]).replace("-", "").replace(" ", "").upper()
        if Libro.objects.filter(isbn=isbn).exists():
            return error("Ya existe un libro con ese ISBN.", status=409)

        libro = Libro(
            isbn=isbn,
            titulo=str(datos["titulo"]).strip(),
            autor=str(datos["autor"]).strip(),
            categoria=str(datos.get("categoria", "")).strip(),
            ejemplares_total=datos.get("ejemplares_total", 1),
            activo=datos.get("activo", True),
        )
        libro.full_clean()
        libro.save()
        return respuesta({"ok": True, "mensaje": "Libro registrado.", "libro": serializar_libro(libro)}, status=201)
    except ValidationError as exc:
        return error("Datos de libro invalidos.", detalles=mensajes_validacion(exc))
    except (IntegrityError, TypeError, ValueError):
        return error("No fue posible registrar el libro; verifica valores y duplicados.", status=409)


@require_http_methods(["GET"])
def libros_disponibles_api(request):
    disponibles = [
        serializar_libro(libro)
        for libro in Libro.objects.filter(activo=True)
        if libro.ejemplares_disponibles > 0
    ]
    return respuesta({"ok": True, "total": len(disponibles), "resultados": disponibles})


@csrf_exempt
@require_http_methods(["GET", "POST"])
def usuarios_api(request):
    if request.method == "GET":
        usuarios = Usuario.objects.all()
        return respuesta({"ok": True, "total": usuarios.count(), "resultados": [serializar_usuario(usuario) for usuario in usuarios]})

    try:
        datos = leer_json(request)
        faltantes = [campo for campo in ("nombre", "correo", "tipo") if not datos.get(campo)]
        if faltantes:
            return error("Faltan campos obligatorios.", detalles=faltantes)

        correo = str(datos["correo"]).strip().lower()
        if Usuario.objects.filter(correo__iexact=correo).exists():
            return error("Ya existe un usuario con ese correo.", status=409)

        usuario = Usuario(
            nombre=str(datos["nombre"]).strip(),
            correo=correo,
            tipo=str(datos["tipo"]).strip().title(),
            activo=datos.get("activo", True),
        )
        usuario.full_clean()
        usuario.save()
        return respuesta({"ok": True, "mensaje": "Usuario registrado.", "usuario": serializar_usuario(usuario)}, status=201)
    except ValidationError as exc:
        return error("Datos de usuario invalidos.", detalles=mensajes_validacion(exc))
    except (IntegrityError, TypeError, ValueError):
        return error("No fue posible registrar el usuario; verifica valores y duplicados.", status=409)


@require_http_methods(["GET"])
def usuarios_activos_api(request):
    usuarios = Usuario.objects.filter(activo=True)
    return respuesta({"ok": True, "total": usuarios.count(), "resultados": [serializar_usuario(usuario) for usuario in usuarios]})


@csrf_exempt
@require_http_methods(["POST"])
def crear_prestamo_api(request):
    try:
        datos = leer_json(request)
        if datos.get("usuario_id"):
            usuario = Usuario.objects.get(pk=datos["usuario_id"])
        else:
            usuario = Usuario.objects.get(
                correo__iexact=str(datos.get("usuario_correo", "")).strip()
            )
        if datos.get("libro_id"):
            libro = Libro.objects.get(pk=datos["libro_id"])
        else:
            isbn = str(datos.get("libro_isbn", "")).replace("-", "").replace(" ", "").upper()
            libro = Libro.objects.get(isbn=isbn)
        dias = datos.get("dias", 14)
        if isinstance(dias, bool):
            raise ValidationError("El plazo debe ser un numero entero entre 1 y 60 dias.")
        dias = int(dias)
        prestamo = Prestamo.registrar(usuario=usuario, libro=libro, dias=dias)
        prestamo = Prestamo.objects.select_related("usuario", "libro").get(pk=prestamo.pk)
        return respuesta({"ok": True, "mensaje": "Prestamo registrado.", "prestamo": serializar_prestamo(prestamo)}, status=201)
    except (Usuario.DoesNotExist, Libro.DoesNotExist):
        return error("El usuario o libro indicado no existe.", status=404)
    except (TypeError, ValueError, KeyError):
        return error("Indica usuario_id o usuario_correo, libro_id o libro_isbn, y un plazo valido.")
    except ValidationError as exc:
        return error("El prestamo no cumple las reglas de negocio.", status=409, detalles=mensajes_validacion(exc))
    except IntegrityError:
        return error("El prestamo entra en conflicto con una transaccion activa.", status=409)


@csrf_exempt
@require_http_methods(["POST"])
def devolver_prestamo_api(request, prestamo_id):
    try:
        prestamo = Prestamo.objects.select_related("usuario", "libro").get(pk=prestamo_id)
        prestamo.registrar_devolucion()
        return respuesta({"ok": True, "mensaje": "Devolucion registrada.", "prestamo": serializar_prestamo(prestamo)})
    except Prestamo.DoesNotExist:
        return error("El prestamo indicado no existe.", status=404)
    except ValidationError as exc:
        return error("No fue posible registrar la devolucion.", status=409, detalles=mensajes_validacion(exc))


@require_http_methods(["GET"])
def transacciones_api(request):
    estado = request.GET.get("estado", "todos").lower()
    prestamos = Prestamo.objects.select_related("usuario", "libro")
    if estado == "activos":
        prestamos = prestamos.filter(fecha_devolucion__isnull=True)
    elif estado == "devueltos":
        prestamos = prestamos.filter(fecha_devolucion__isnull=False)
    elif estado != "todos":
        return error("El filtro estado debe ser todos, activos o devueltos.")
    return respuesta({"ok": True, "filtro": estado, "total": prestamos.count(), "resultados": [serializar_prestamo(prestamo) for prestamo in prestamos]})


@require_http_methods(["GET"])
def reporte_resumen_api(request):
    libros = list(Libro.objects.all())
    usuarios_activos = Usuario.objects.filter(activo=True)
    prestamos = Prestamo.objects.select_related("usuario", "libro")
    activos = prestamos.filter(fecha_devolucion__isnull=True)
    vencidos = activos.filter(fecha_limite__lt=timezone.localdate())
    top_usuarios = sorted(
        (serializar_usuario(usuario) for usuario in usuarios_activos),
        key=lambda usuario: usuario["prestamos_activos"],
        reverse=True,
    )[:5]
    return respuesta(
        {
            "ok": True,
            "generado_en": timezone.localtime().isoformat(timespec="seconds"),
            "resumen": {
                "titulos_registrados": len(libros),
                "ejemplares_totales": sum(libro.ejemplares_total for libro in libros),
                "ejemplares_disponibles": sum(libro.ejemplares_disponibles for libro in libros if libro.activo),
                "usuarios_activos": usuarios_activos.count(),
                "prestamos_activos": activos.count(),
                "prestamos_vencidos": vencidos.count(),
                "devoluciones_registradas": prestamos.filter(fecha_devolucion__isnull=False).count(),
                "transacciones_totales": prestamos.count(),
            },
            "top_usuarios_por_prestamos_activos": top_usuarios,
            "libros_disponibles": [serializar_libro(libro) for libro in libros if libro.activo and libro.ejemplares_disponibles],
        }
    )


# Vistas anteriores conservadas para no eliminar el trabajo previo del proyecto.
def lista_alumnos(request):
    return render(
        request,
        "Alumnos.html",
        {
            "todos": Estudiante.objects.all(),
            "activos": Estudiante.objects.filter(activo=True),
        },
    )


def productos_proveedores(request):
    return render(
        request,
        "productos_proveedores.html",
        {"productos": Producto.objects.all(), "proveedores": Proveedor.objects.all()},
    )
