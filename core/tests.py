import json

from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Libro, Prestamo, Usuario


class BibliotecaApiTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create(
            nombre="Ana Torres",
            correo="ana@example.com",
            tipo=Usuario.ESTUDIANTE,
        )
        self.libro = Libro.objects.create(
            isbn="978-607-00-0001-1",
            titulo="Introduccion a Python",
            autor="Equipo Academico",
            ejemplares_total=1,
        )

    def post_json(self, ruta, datos):
        return self.client.post(
            ruta,
            data=json.dumps(datos),
            content_type="application/json",
        )

    def test_registra_libro_y_normaliza_isbn(self):
        respuesta = self.post_json(
            "/api/libros/",
            {
                "isbn": "978-607-00-0002-8",
                "titulo": "Django practico",
                "autor": "Laura Perez",
                "ejemplares_total": 2,
            },
        )
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.json()["isbn"], "9786070000028")

    def test_evitar_libro_duplicado(self):
        respuesta = self.post_json(
            "/api/libros/",
            {"isbn": self.libro.isbn, "titulo": "Copia", "autor": "Otro"},
        )
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("isbn", respuesta.json())

    def test_evitar_usuario_duplicado_por_correo(self):
        respuesta = self.post_json(
            "/api/usuarios/",
            {"nombre": "Ana duplicada", "correo": "ANA@EXAMPLE.COM", "tipo": "Estudiante"},
        )
        self.assertEqual(respuesta.status_code, 409)
        self.assertIn("correo", respuesta.json()["error"])

    def test_prestamo_reduce_disponibilidad(self):
        respuesta = self.post_json(
            "/api/prestamos/",
            {"usuario_id": self.usuario.id, "libro_id": self.libro.id, "dias": 14},
        )
        self.assertEqual(respuesta.status_code, 201)
        disponibilidad = self.client.get("/api/libros/disponibles/").json()
        ids = [libro["id"] for libro in disponibilidad["resultados"]]
        self.assertNotIn(self.libro.id, ids)

    def test_no_presta_sin_ejemplares_disponibles(self):
        Prestamo.registrar(usuario=self.usuario, libro=self.libro)
        otro_usuario = Usuario.objects.create(
            nombre="Luis Mendoza",
            correo="luis@example.com",
            tipo=Usuario.DOCENTE,
        )
        respuesta = self.post_json(
            "/api/prestamos/",
            {"usuario_id": otro_usuario.id, "libro_id": self.libro.id},
        )
        self.assertEqual(respuesta.status_code, 409)
        self.assertIn("disponibles", str(respuesta.json()["detalles"]))

    def test_impide_prestamo_a_usuario_inactivo(self):
        self.usuario.activo = False
        self.usuario.save()
        respuesta = self.post_json(
            "/api/prestamos/",
            {"usuario_id": self.usuario.id, "libro_id": self.libro.id},
        )
        self.assertEqual(respuesta.status_code, 409)
        self.assertIn("inactivo", str(respuesta.json()["detalles"]))

    def test_controla_limite_de_tres_prestamos(self):
        libros = [self.libro]
        for indice in range(2, 5):
            libros.append(
                Libro.objects.create(
                    isbn=f"97860700000{indice:02d}",
                    titulo=f"Libro {indice}",
                    autor="Autor de prueba",
                )
            )
        for libro in libros[:3]:
            Prestamo.registrar(usuario=self.usuario, libro=libro)

        respuesta = self.post_json(
            "/api/prestamos/",
            {"usuario_id": self.usuario.id, "libro_id": libros[3].id},
        )
        self.assertEqual(respuesta.status_code, 409)
        self.assertIn("limite", str(respuesta.json()["detalles"]))

    def test_devolucion_libera_el_ejemplar(self):
        prestamo = Prestamo.registrar(usuario=self.usuario, libro=self.libro)
        respuesta = self.post_json(f"/api/prestamos/{prestamo.id}/devolver/", {})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["prestamo"]["estado"], "devuelto")
        self.libro.refresh_from_db()
        self.assertEqual(self.libro.ejemplares_disponibles, 1)

    def test_no_permite_devolver_dos_veces(self):
        prestamo = Prestamo.registrar(usuario=self.usuario, libro=self.libro)
        prestamo.registrar_devolucion()
        respuesta = self.post_json(f"/api/prestamos/{prestamo.id}/devolver/", {})
        self.assertEqual(respuesta.status_code, 409)

    def test_historial_y_reporte_incluyen_transacciones(self):
        prestamo = Prestamo.registrar(usuario=self.usuario, libro=self.libro)
        prestamo.registrar_devolucion()
        historial = self.client.get("/api/transacciones/").json()
        reporte = self.client.get("/api/reportes/resumen/").json()
        self.assertEqual(historial["total"], 1)
        self.assertEqual(historial["resultados"][0]["estado"], "devuelto")
        self.assertEqual(reporte["resumen"]["transacciones_totales"], 1)
        self.assertEqual(reporte["resumen"]["devoluciones_registradas"], 1)

    def test_catalogo_bloquea_anonimos_y_login_logout_funcionan(self):
        AuthUser = get_user_model()
        AuthUser.objects.create_user(username="demo", password="Biblioteca2026!")
        bloqueo = self.client.get("/libros/")
        self.assertRedirects(bloqueo, "/login/?next=/libros/")
        acceso = self.client.post(
            "/login/",
            {"username": "demo", "password": "Biblioteca2026!"},
        )
        self.assertRedirects(acceso, "/libros/")
        self.assertEqual(self.client.get("/libros/").status_code, 200)
        self.client.post("/logout/")
        self.assertRedirects(self.client.get("/libros/"), "/login/?next=/libros/")

    def test_crud_drf_get_post_patch_delete(self):
        lista = self.client.get("/api/libros/")
        self.assertEqual(lista.status_code, 200)
        creado = self.post_json(
            "/api/libros/",
            {
                "isbn": "9786070099999",
                "titulo": "Libro CRUD",
                "autor": "Autor API",
                "disponible": True,
                "ejemplares_total": 1,
            },
        )
        self.assertEqual(creado.status_code, 201)
        libro_id = creado.json()["id"]
        actualizado = self.client.patch(
            f"/api/libros/{libro_id}/",
            data=json.dumps({"disponible": False}),
            content_type="application/json",
        )
        self.assertEqual(actualizado.status_code, 200)
        self.assertFalse(actualizado.json()["disponible"])
        eliminado = self.client.delete(f"/api/libros/{libro_id}/")
        self.assertEqual(eliminado.status_code, 204)

    def test_dashboard_y_listados_principales_responden(self):
        self.assertEqual(self.client.get("/api/libros/").status_code, 200)
        self.assertEqual(self.client.get("/api/usuarios/activos/").status_code, 200)
