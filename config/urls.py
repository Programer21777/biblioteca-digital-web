from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from core import views
from core.api_views import LibroViewSet

router = DefaultRouter()
router.register('libros', LibroViewSet, basename='libro')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.inicio, name='inicio'),
    path('login/', views.iniciar_sesion, name='login'),
    path('logout/', views.cerrar_sesion, name='logout'),
    path('libros/', views.lista_libros, name='lista_libros'),
    path('panel/', views.panel, name='panel'),
    path('evidencias/codigo/<str:archivo>/', views.evidencia_codigo, name='evidencia_codigo'),
    path('evidencias/sqlite/', views.evidencia_sqlite, name='evidencia_sqlite'),
    path('evidencias/postman/', views.evidencia_postman, name='evidencia_postman'),
    path('api/', views.api_raiz, name='api_raiz'),
    path('api/libros/disponibles/', views.libros_disponibles_api, name='libros_disponibles_api'),
    path('api/usuarios/', views.usuarios_api, name='usuarios_api'),
    path('api/usuarios/activos/', views.usuarios_activos_api, name='usuarios_activos_api'),
    path('api/prestamos/', views.crear_prestamo_api, name='crear_prestamo_api'),
    path('api/prestamos/<int:prestamo_id>/devolver/', views.devolver_prestamo_api, name='devolver_prestamo_api'),
    path('api/transacciones/', views.transacciones_api, name='transacciones_api'),
    path('api/reportes/resumen/', views.reporte_resumen_api, name='reporte_resumen_api'),
    path('api/', include(router.urls)),
    path('alumnos/', views.lista_alumnos, name='lista_alumnos'),
    path('productos-proveedores/', views.productos_proveedores, name='productos_proveedores'),
]
