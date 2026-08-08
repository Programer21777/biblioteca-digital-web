from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import Libro, Prestamo, Usuario


class Command(BaseCommand):
    help = "Carga datos idempotentes para demostrar la Biblioteca Digital."

    def handle(self, *args, **options):
        libros_datos = [
            ("9786070001001", "Python para todos", "Raquel Soto", "Programacion", 2),
            ("9786070001002", "Django desde cero", "Martin Vega", "Desarrollo web", 2),
            ("9786070001003", "Bases de datos practicas", "Elena Cruz", "Bases de datos", 1),
            ("9786070001004", "API REST con Python", "Daniel Ruiz", "Programacion", 2),
            ("9786070001005", "Ingenieria de software", "Sofia Mora", "Ingenieria", 1),
            ("9786070001006", "Patrones de diseno", "Carlos Luna", "Arquitectura", 1),
        ]
        libros = {}
        for isbn, titulo, autor, categoria, total in libros_datos:
            libro, _ = Libro.objects.update_or_create(
                isbn=isbn,
                defaults={
                    "titulo": titulo,
                    "autor": autor,
                    "categoria": categoria,
                    "ejemplares_total": total,
                    "disponible": True,
                    "activo": True,
                },
            )
            libros[isbn] = libro

        usuarios_datos = [
            ("Ana Torres", "ana.torres@biblioteca.test", Usuario.ESTUDIANTE, True),
            ("Luis Mendoza", "luis.mendoza@biblioteca.test", Usuario.DOCENTE, True),
            ("Mariana Lopez", "mariana.lopez@biblioteca.test", Usuario.ESTUDIANTE, True),
            ("Pedro Ramos", "pedro.ramos@biblioteca.test", Usuario.ESTUDIANTE, False),
            ("Gabriela Nunez", "gabriela.nunez@biblioteca.test", Usuario.DOCENTE, True),
        ]
        usuarios = {}
        for nombre, correo, tipo, activo in usuarios_datos:
            usuario, _ = Usuario.objects.update_or_create(
                correo=correo,
                defaults={"nombre": nombre, "tipo": tipo, "activo": activo},
            )
            usuarios[correo] = usuario

        hoy = timezone.localdate()
        demostraciones = [
            ("ana.torres@biblioteca.test", "9786070001001", hoy - timedelta(days=20), hoy - timedelta(days=6), hoy - timedelta(days=8)),
            ("luis.mendoza@biblioteca.test", "9786070001003", hoy - timedelta(days=20), hoy - timedelta(days=6), None),
            ("mariana.lopez@biblioteca.test", "9786070001001", hoy - timedelta(days=3), hoy + timedelta(days=11), None),
            ("mariana.lopez@biblioteca.test", "9786070001002", hoy - timedelta(days=3), hoy + timedelta(days=11), None),
            ("mariana.lopez@biblioteca.test", "9786070001004", hoy - timedelta(days=3), hoy + timedelta(days=11), None),
        ]
        for correo, isbn, fecha_inicio, fecha_limite, fecha_devolucion in demostraciones:
            filtro = {
                "usuario": usuarios[correo],
                "libro": libros[isbn],
                "fecha_prestamo": fecha_inicio,
                "fecha_limite": fecha_limite,
                "fecha_devolucion": fecha_devolucion,
            }
            if not Prestamo.objects.filter(**filtro).exists():
                Prestamo.objects.create(**filtro)

        for libro in libros.values():
            debe_estar_disponible = libro.prestamos_activos < libro.ejemplares_total
            if libro.disponible != debe_estar_disponible:
                libro.disponible = debe_estar_disponible
                libro.save(update_fields=["disponible"])

        AuthUser = get_user_model()
        demo, _ = AuthUser.objects.get_or_create(username="demo")
        demo.set_password("Biblioteca2026!")
        demo.save()
        admin, _ = AuthUser.objects.get_or_create(
            username="admin_biblioteca",
            defaults={"email": "admin@biblioteca.test", "is_staff": True, "is_superuser": True},
        )
        admin.is_staff = True
        admin.is_superuser = True
        admin.set_password("AdminBiblioteca2026!")
        admin.save()

        self.stdout.write(
            self.style.SUCCESS(
                f"Datos listos: {Libro.objects.count()} libros, "
                f"{Usuario.objects.count()} usuarios y "
                f"{Prestamo.objects.count()} transacciones."
            )
        )
