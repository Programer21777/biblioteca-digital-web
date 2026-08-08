from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import F, Q
from django.utils import timezone

class Grupo(models.Model):
    nombre = models.CharField(max_length=50)
    salon = models.CharField(max_length=10)

    def __str__(self):
        return self.nombre


class Estudiante(models.Model):
    nombre = models.CharField(max_length=100)
    matricula = models.CharField(max_length=20, unique=True)
    grupo = models.ForeignKey(Grupo, on_delete=models.CASCADE, related_name='estudiantes')
    activo = models.BooleanField(default=True)

    def __str__(self):
        return self.nombre


# Tabla 1: Producto
class Producto(models.Model):
    nombre = models.CharField(max_length=100)
    categoria = models.CharField(max_length=50)
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.IntegerField()

    def __str__(self):
        return self.nombre


# Tabla 2: Proveedor
class Proveedor(models.Model):
    nombre_empresa = models.CharField(max_length=100)
    contacto = models.CharField(max_length=100)
    telefono = models.CharField(max_length=20)
    ciudad = models.CharField(max_length=50)

    def __str__(self):
        return self.nombre_empresa


class Libro(models.Model):
    """Libro del catalogo y numero de ejemplares que posee la biblioteca."""

    isbn = models.CharField(max_length=20, unique=True)
    titulo = models.CharField(max_length=200)
    autor = models.CharField(max_length=150)
    disponible = models.BooleanField(default=True)
    categoria = models.CharField(max_length=80, blank=True)
    ejemplares_total = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["titulo", "autor"]
        constraints = [
            models.CheckConstraint(
                condition=Q(ejemplares_total__gte=1),
                name="libro_ejemplares_total_gte_1",
            )
        ]

    def save(self, *args, **kwargs):
        self.isbn = self.isbn.replace("-", "").replace(" ", "").upper()
        super().save(*args, **kwargs)

    @property
    def prestamos_activos(self):
        return self.prestamos.filter(fecha_devolucion__isnull=True).count()

    @property
    def ejemplares_disponibles(self):
        if not self.activo or not self.disponible:
            return 0
        return max(self.ejemplares_total - self.prestamos_activos, 0)

    def __str__(self):
        return f"{self.titulo} ({self.isbn})"


class Usuario(models.Model):
    """Persona autorizada para solicitar libros prestados."""

    ESTUDIANTE = "Estudiante"
    DOCENTE = "Docente"
    TIPOS = [(ESTUDIANTE, "Estudiante"), (DOCENTE, "Docente")]
    LIMITE_PRESTAMOS = 3

    nombre = models.CharField(max_length=150)
    correo = models.EmailField(unique=True)
    tipo = models.CharField(max_length=12, choices=TIPOS, default=ESTUDIANTE)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nombre"]

    def save(self, *args, **kwargs):
        self.correo = self.correo.strip().lower()
        super().save(*args, **kwargs)

    @property
    def prestamos_activos(self):
        return self.prestamos.filter(fecha_devolucion__isnull=True).count()

    def __str__(self):
        return f"{self.nombre} ({self.tipo})"


class Prestamo(models.Model):
    """Transaccion que conserva tanto prestamos vigentes como devueltos."""

    libro = models.ForeignKey(
        Libro,
        on_delete=models.PROTECT,
        related_name="prestamos",
    )
    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.PROTECT,
        related_name="prestamos",
    )
    fecha_prestamo = models.DateField(default=timezone.localdate)
    fecha_limite = models.DateField()
    fecha_devolucion = models.DateField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]
        constraints = [
            models.CheckConstraint(
                condition=Q(fecha_limite__gte=F("fecha_prestamo")),
                name="prestamo_limite_gte_inicio",
            ),
            models.CheckConstraint(
                condition=(
                    Q(fecha_devolucion__isnull=True)
                    | Q(fecha_devolucion__gte=F("fecha_prestamo"))
                ),
                name="prestamo_devolucion_gte_inicio",
            ),
            models.UniqueConstraint(
                fields=["usuario", "libro"],
                condition=Q(fecha_devolucion__isnull=True),
                name="prestamo_activo_unico_usuario_libro",
            ),
        ]

    @property
    def estado(self):
        if self.fecha_devolucion:
            return "devuelto"
        if self.fecha_limite < timezone.localdate():
            return "vencido"
        return "activo"

    @classmethod
    def registrar(cls, *, usuario, libro, dias=14):
        """Crea un prestamo solo si todas las reglas de negocio se cumplen."""

        if not isinstance(dias, int) or not 1 <= dias <= 60:
            raise ValidationError("El plazo debe ser un numero entero entre 1 y 60 dias.")

        with transaction.atomic():
            usuario = Usuario.objects.select_for_update().get(pk=usuario.pk)
            libro = Libro.objects.select_for_update().get(pk=libro.pk)

            if not usuario.activo:
                raise ValidationError("El usuario esta inactivo y no puede solicitar prestamos.")
            if not libro.activo:
                raise ValidationError("El libro esta inactivo y no puede prestarse.")
            if usuario.prestamos_activos >= Usuario.LIMITE_PRESTAMOS:
                raise ValidationError(
                    f"El usuario alcanzo el limite de {Usuario.LIMITE_PRESTAMOS} prestamos activos."
                )
            if cls.objects.filter(
                usuario=usuario,
                libro=libro,
                fecha_devolucion__isnull=True,
            ).exists():
                raise ValidationError("El usuario ya tiene un prestamo activo de este libro.")
            if libro.ejemplares_disponibles < 1:
                raise ValidationError("No hay ejemplares disponibles para este libro.")

            hoy = timezone.localdate()
            prestamo = cls(
                usuario=usuario,
                libro=libro,
                fecha_prestamo=hoy,
                fecha_limite=hoy + timedelta(days=dias),
            )
            prestamo.full_clean()
            prestamo.save()
            if libro.ejemplares_total - libro.prestamos_activos <= 0:
                libro.disponible = False
                libro.save(update_fields=["disponible"])
            return prestamo

    def registrar_devolucion(self):
        if self.fecha_devolucion:
            raise ValidationError("El prestamo ya fue devuelto.")
        self.fecha_devolucion = timezone.localdate()
        self.full_clean()
        self.save(update_fields=["fecha_devolucion"])
        if self.libro.activo and not self.libro.disponible:
            self.libro.disponible = True
            self.libro.save(update_fields=["disponible"])
        return self

    def __str__(self):
        return f"{self.usuario.correo} - {self.libro.titulo} - {self.estado}"
