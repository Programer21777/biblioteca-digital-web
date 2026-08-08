from django.db.models.deletion import ProtectedError
from rest_framework import status, viewsets
from rest_framework.response import Response

from .models import Libro
from .serializers import LibroSerializer


class LibroViewSet(viewsets.ModelViewSet):
    """CRUD completo solicitado para las pruebas de Postman."""

    queryset = Libro.objects.all()
    serializer_class = LibroSerializer

    def destroy(self, request, *args, **kwargs):
        libro = self.get_object()
        try:
            libro.delete()
        except ProtectedError:
            return Response(
                {"error": "No se puede borrar un libro que tiene historial de prestamos."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
