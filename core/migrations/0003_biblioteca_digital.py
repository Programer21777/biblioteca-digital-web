# Generated for the Biblioteca Digital demonstration.

import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0002_producto_proveedor"),
    ]

    operations = [
        migrations.CreateModel(
            name="Libro",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("isbn", models.CharField(max_length=20, unique=True)),
                ("titulo", models.CharField(max_length=200)),
                ("autor", models.CharField(max_length=150)),
                ("disponible", models.BooleanField(default=True)),
                ("categoria", models.CharField(blank=True, max_length=80)),
                ("ejemplares_total", models.PositiveIntegerField(default=1, validators=[django.core.validators.MinValueValidator(1)])),
                ("activo", models.BooleanField(default=True)),
                ("creado_en", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["titulo", "autor"]},
        ),
        migrations.CreateModel(
            name="Usuario",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nombre", models.CharField(max_length=150)),
                ("correo", models.EmailField(max_length=254, unique=True)),
                ("tipo", models.CharField(choices=[("Estudiante", "Estudiante"), ("Docente", "Docente")], default="Estudiante", max_length=12)),
                ("activo", models.BooleanField(default=True)),
                ("creado_en", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["nombre"]},
        ),
        migrations.CreateModel(
            name="Prestamo",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("fecha_prestamo", models.DateField(default=django.utils.timezone.localdate)),
                ("fecha_limite", models.DateField()),
                ("fecha_devolucion", models.DateField(blank=True, null=True)),
                ("creado_en", models.DateTimeField(auto_now_add=True)),
                ("libro", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="prestamos", to="core.libro")),
                ("usuario", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="prestamos", to="core.usuario")),
            ],
            options={"ordering": ["-creado_en"]},
        ),
        migrations.AddConstraint(
            model_name="libro",
            constraint=models.CheckConstraint(condition=models.Q(("ejemplares_total__gte", 1)), name="libro_ejemplares_total_gte_1"),
        ),
        migrations.AddConstraint(
            model_name="prestamo",
            constraint=models.CheckConstraint(condition=models.Q(("fecha_limite__gte", models.F("fecha_prestamo"))), name="prestamo_limite_gte_inicio"),
        ),
        migrations.AddConstraint(
            model_name="prestamo",
            constraint=models.CheckConstraint(condition=models.Q(("fecha_devolucion__isnull", True), ("fecha_devolucion__gte", models.F("fecha_prestamo")), _connector="OR"), name="prestamo_devolucion_gte_inicio"),
        ),
        migrations.AddConstraint(
            model_name="prestamo",
            constraint=models.UniqueConstraint(condition=models.Q(("fecha_devolucion__isnull", True)), fields=("usuario", "libro"), name="prestamo_activo_unico_usuario_libro"),
        ),
    ]
