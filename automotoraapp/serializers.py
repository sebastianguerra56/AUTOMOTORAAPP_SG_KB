from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from .models import Vehiculo


class VehiculoEntradaSerializer(serializers.Serializer):
    """Describe los campos que reciben POST y PUT en la API de vehículos."""

    marca = serializers.CharField(max_length=100, min_length=1)
    modelo = serializers.CharField(max_length=100, min_length=1)
    año = serializers.IntegerField(
        min_value=1900,
        max_value=timezone.localdate().year,
    )
    color = serializers.CharField(max_length=50, min_length=1)
    precio = serializers.DecimalField(
        max_digits=12,
        decimal_places=0,
        min_value=Decimal("0"),
        coerce_to_string=False,
    )
    kilometraje = serializers.IntegerField(min_value=0)
    tipo_combustible = serializers.ChoiceField(
        choices=Vehiculo._meta.get_field("tipo_combustible").choices
    )
    transmision = serializers.ChoiceField(
        choices=Vehiculo._meta.get_field("transmision").choices
    )
    numero_puertas = serializers.IntegerField(min_value=2, max_value=5)


class VehiculoRespuestaSerializer(serializers.Serializer):
    """Describe los datos de un vehículo que devuelve la API."""

    id = serializers.IntegerField()
    marca = serializers.CharField()
    modelo = serializers.CharField()
    año = serializers.IntegerField()
    color = serializers.CharField()
    precio = serializers.CharField()
    kilometraje = serializers.IntegerField()
    tipo_combustible = serializers.CharField()
    transmision = serializers.CharField()
    numero_puertas = serializers.IntegerField()
    fecha_registro = serializers.DateField()


class VehiculoCreadoRespuestaSerializer(serializers.Serializer):
    mensaje = serializers.CharField()
    vehiculo = VehiculoRespuestaSerializer()


class VehiculoActualizadoRespuestaSerializer(VehiculoRespuestaSerializer):
    mensaje = serializers.CharField()


class ErrorRespuestaSerializer(serializers.Serializer):
    error = serializers.CharField()
    detalles = serializers.DictField(
        child=serializers.ListField(child=serializers.CharField()),
        required=False,
    )
