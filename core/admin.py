from django.contrib import admin
from .models import (
    Estudiante,
    Grupo,
    Libro,
    Prestamo,
    Producto,
    Proveedor,
    Usuario,
)

admin.site.register(Grupo)
admin.site.register(Estudiante)
admin.site.register(Producto)
admin.site.register(Proveedor)


@admin.register(Libro)
class LibroAdmin(admin.ModelAdmin):
    list_display = ("titulo", "autor", "isbn", "disponible", "ejemplares_total", "activo")
    list_filter = ("disponible", "activo", "categoria")
    search_fields = ("titulo", "autor", "isbn")


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ("nombre", "correo", "tipo", "activo")
    list_filter = ("tipo", "activo")
    search_fields = ("nombre", "correo")


@admin.register(Prestamo)
class PrestamoAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "usuario",
        "libro",
        "fecha_prestamo",
        "fecha_limite",
        "fecha_devolucion",
    )
    list_filter = ("fecha_prestamo", "fecha_devolucion")
    search_fields = ("usuario__nombre", "usuario__correo", "libro__titulo", "libro__isbn")
