from functools import wraps
import json
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth import authenticate
from django.views.decorators.http import require_POST
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authentication import BaseAuthentication, SessionAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import IsAuthenticated

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken
from drf_spectacular.utils import extend_schema, OpenApiExample, OpenApiResponse

from .models import Vehiculo
from .serializers import (
    ErrorRespuestaSerializer,
    VehiculoActualizadoRespuestaSerializer,
    VehiculoCreadoRespuestaSerializer,
    VehiculoEntradaSerializer,
    VehiculoRespuestaSerializer,
)

def sesion_web_requerida(vista):
    """
    Comprueba que exista una sesión web válida.
    Renueva el Access Token cuando expira.
    """

    @wraps(vista)
    def funcion(request, *args, **kwargs):

        access = request.session.get("access")
        refresh = request.session.get("refresh")

        if not access or not refresh:
            request.session.flush()
            return redirect("/")

        try:
            AccessToken(access)

        except TokenError:
            try:
                serializer = TokenRefreshSerializer(data={"refresh": refresh})
                serializer.is_valid(raise_exception=True)

                nuevos_tokens = serializer.validated_data

                request.session["access"] = nuevos_tokens["access"]

                if "refresh" in nuevos_tokens:
                    request.session["refresh"] = nuevos_tokens["refresh"]

            except Exception:
                request.session.flush()
                return redirect("/")

        return vista(request, *args, **kwargs)

    return funcion

class SessionJWTAuthentication(BaseAuthentication):
    """
    Permite que las API REST utilicen el JWT almacenado
    en la sesión Django cuando no reciben un Bearer Token.

    También renueva automáticamente el Access Token.
    """

    def authenticate(self, request):

        access = request.session.get("access")
        refresh = request.session.get("refresh")

        # Si no hay sesión JWT, permite continuar con
        # el siguiente método de autenticación.
        if not access and not refresh:
            return None

        if not access or not refresh:
            request.session.flush()
            raise AuthenticationFailed("Sesión expirada. Inicia sesión nuevamente.")

        # Exigir CSRF cuando se utiliza autenticación por sesión.
        SessionAuthentication().enforce_csrf(request)

        jwt_auth = JWTAuthentication()

        try:
            validated_token = jwt_auth.get_validated_token(access)

        except (TokenError, InvalidToken):
            # Access vencido: intentar renovar con Refresh.
            try:
                serializer = TokenRefreshSerializer(data={"refresh": refresh})
                serializer.is_valid(raise_exception=True)

                nuevos_tokens = serializer.validated_data

                request.session["access"] = nuevos_tokens["access"]

                if "refresh" in nuevos_tokens:
                    request.session["refresh"] = nuevos_tokens["refresh"]

                validated_token = jwt_auth.get_validated_token(
                    request.session["access"]
                )

            except Exception:
                request.session.flush()
                raise AuthenticationFailed(
                    "Tu sesión ha expirado. Inicia sesión nuevamente."
                )

        try:
            usuario = jwt_auth.get_user(validated_token)

            if not usuario.is_active:
                request.session.flush()
                raise AuthenticationFailed("Usuario desactivado.")

        except AuthenticationFailed:
            request.session.flush()
            raise

        return (usuario, validated_token)

def login_pagina(request):

    if request.session.get("access") and request.session.get("refresh"):
        return redirect("/inicio/")

    return render(request, "automotoraapp/login.html")

@require_POST
def login_web(request):

    try:
        datos = json.loads(request.body)

        username = datos.get("username")
        password = datos.get("password")

        if not username or not password:
            return JsonResponse(
                {"error": "Debes ingresar usuario y contraseña"}, status=400
            )
        if len(username) > 150 or len(password) > 128:
            return JsonResponse(
                {"error": "El usuario admite hasta 150 caracteres y la contraseña hasta 128."},
                status=400)


        usuario = authenticate(request, username=username, password=password)

        if usuario is None:
            return JsonResponse(
                {"error": "Usuario o contraseña incorrectos"}, status=401
            )

        if not usuario.is_active:
            return JsonResponse({"error": "La cuenta está desactivada"}, status=403)

        # Generar JWT.
        refresh = RefreshToken.for_user(usuario)

        access_token = str(refresh.access_token)
        refresh_token = str(refresh)

        # Crear una nueva sesión Django.
        request.session.flush()

        request.session["access"] = access_token
        request.session["refresh"] = refresh_token
        request.session["usuario"] = usuario.username

        # Expiración de sesión: 30 minutos.
        request.session.set_expiry(1800)

        return JsonResponse(
            {"mensaje": "Inicio de sesión correcto", "usuario": usuario.username}
        )

    except json.JSONDecodeError:
        return JsonResponse({"error": "Solicitud JSON inválida"}, status=400)

@require_POST
def cerrar_sesion(request):

    refresh = request.session.get("refresh")

    if refresh:
        try:
            token = RefreshToken(refresh)
            token.blacklist()

        except TokenError:
            pass

    # Destruir la sesión Django.
    request.session.flush()

    return JsonResponse({"mensaje": "Sesión cerrada correctamente"})

@sesion_web_requerida
def inicio(request):
    return render(request, 'automotoraapp/inicio.html')

@sesion_web_requerida
def crear_auto(request):
    hoy = timezone.localdate()

    return render(
        request,
        'automotoraapp/crear.html',
        {
            'año_actual': hoy.year,
            'fecha_actual': hoy.isoformat(),
        }
    )

@sesion_web_requerida
def catalogo(request):
    return render(request, 'automotoraapp/catalogo.html')

@sesion_web_requerida
def ver_auto(request, auto_id):
    return render(request, 'automotoraapp/ver.html', {'auto_id': auto_id})

@sesion_web_requerida
def editar_auto(request, auto_id):
    return render(request, 'automotoraapp/editar.html', {'auto_id': auto_id})

@sesion_web_requerida
def eliminar_auto(request, auto_id):
    return render(request, 'automotoraapp/eliminar.html', {'auto_id': auto_id})

@sesion_web_requerida
def confirmacion_auto(request, auto_id):
    return render(request, 'automotoraapp/confirmacion.html', {'auto_id': auto_id})


class AutomotoraAPIView(APIView):
    authentication_classes = [JWTAuthentication, SessionJWTAuthentication]
    permission_classes = [IsAuthenticated]

    #Get listar todos los vehículos
    @extend_schema(
        tags=["Vehículos"],
        summary="Listar vehículos",
        description="Devuelve todos los vehículos registrados.",
        responses={200: VehiculoRespuestaSerializer(many=True)},
    )
    def get(self, request):
        vehiculos = Vehiculo.objects.all()
        datos = []

        for vehiculo in vehiculos:
            datos.append({
                'id': vehiculo.id,
                'marca': vehiculo.marca,
                'modelo': vehiculo.modelo,
                'año': vehiculo.año,
                'color': vehiculo.color,
                'precio': vehiculo.precio,
                'kilometraje': vehiculo.kilometraje,
                'tipo_combustible': vehiculo.tipo_combustible,
                'transmision': vehiculo.transmision,
                'numero_puertas': vehiculo.numero_puertas,
                'fecha_registro': vehiculo.fecha_registro
            })   
        return Response(datos, status=status.HTTP_200_OK)
    
    #Post Registrar un nuevo vehículo
    @extend_schema(
        tags=["Vehículos"],
        summary="Registrar un vehículo",
        description="Registra un vehículo nuevo. La fecha de registro se asigna automáticamente.",
        request=VehiculoEntradaSerializer,
        responses={
            201: VehiculoCreadoRespuestaSerializer,
            400: ErrorRespuestaSerializer,
        },
        examples=[
            OpenApiExample(
                "Vehículo de ejemplo",
                value={
                    "marca": "toyota",
                    "modelo": "corolla",
                    "año": 2022,
                    "color": "blanco",
                    "precio": 12500000,
                    "kilometraje": 25000,
                    "tipo_combustible": "gasolina",
                    "transmision": "automatica",
                    "numero_puertas": 4,
                },
                request_only=True,
            ),
            OpenApiExample(
                "Error de validación",
                value={"error": "El precio debe ser un valor numérico válido."},
                response_only=True,
                status_codes=["400"],
            ),
        ],
    )
    def post(self, request):

        datos = {
            'marca': request.data.get('marca'),
            'modelo': request.data.get('modelo'),
            'año': request.data.get('año'),
            'color': request.data.get('color'),
            'precio': request.data.get('precio'),
            'kilometraje': request.data.get('kilometraje'),
            'tipo_combustible': request.data.get('tipo_combustible'),
            'transmision': request.data.get('transmision'),
            'numero_puertas': request.data.get('numero_puertas'),
        }

        if any(valor is None for valor in datos.values()):
            return Response({
                'error': 'Debe proporcionar todos los datos para el vehículo.'
            }, status=status.HTTP_400_BAD_REQUEST)

        campos_texto = [
            'marca', 'modelo', 'color',
            'tipo_combustible', 'transmision'
        ]

        for campo in campos_texto:
            valor = datos[campo]
            if not isinstance(valor, str) or not valor.strip():
                return Response({
                    'error': f'El campo {campo} debe contener texto válido.'
                }, status=status.HTTP_400_BAD_REQUEST)
            datos[campo] = valor.strip().lower()

        campos_enteros = ['año', 'kilometraje', 'numero_puertas']

        for campo in campos_enteros:
            valor = datos[campo]
            if isinstance(valor, bool):
                return Response({
                    'error': f'El campo {campo} debe ser un número entero.'
                }, status=status.HTTP_400_BAD_REQUEST)

            try:
                datos[campo] = int(valor)
            except (TypeError, ValueError):
                return Response({
                    'error': f'El campo {campo} debe ser un número entero válido.'
                }, status=status.HTTP_400_BAD_REQUEST)

        try:
            datos['precio'] = Decimal(str(datos['precio']))
        except (InvalidOperation, TypeError, ValueError):
            return Response({
                'error': 'El precio debe ser un valor numérico válido.'
            }, status=status.HTTP_400_BAD_REQUEST)

        vehiculo = Vehiculo(**datos)

        try:
            vehiculo.full_clean()
        except ValidationError as error:
            return Response({
                'error': ' '.join(error.messages),
                'detalles': error.message_dict
            }, status=status.HTTP_400_BAD_REQUEST)

        vehiculo.save()
        return Response({
            'mensaje': 'Vehículo creado correctamente',
            'vehiculo': {
                'id': vehiculo.id,
                'marca': vehiculo.marca,
                'modelo': vehiculo.modelo,
                'año': vehiculo.año,
                'color': vehiculo.color,
                'precio': str(vehiculo.precio),
                'kilometraje': vehiculo.kilometraje,
                'tipo_combustible': vehiculo.tipo_combustible,
                'transmision': vehiculo.transmision,
                'numero_puertas': vehiculo.numero_puertas,
                'fecha_registro': vehiculo.fecha_registro
            }
        }, status=status.HTTP_201_CREATED)

class VehiculoDetalleAPIView(APIView):
    authentication_classes = [JWTAuthentication, SessionJWTAuthentication]
    permission_classes = [IsAuthenticated]

    #Get obtener un vehículo por su ID
    @extend_schema(
        tags=["Vehículos"],
        summary="Consultar un vehículo",
        description="Busca y devuelve un vehículo mediante su identificador.",
        responses={
            200: VehiculoRespuestaSerializer,
            404: OpenApiResponse(description="No existe un vehículo con ese ID."),
        },
    )
    def get(self, request, auto_id):
        vehiculo = get_object_or_404(Vehiculo, id=auto_id)
        datos = {
            'id': vehiculo.id,
            'marca': vehiculo.marca,
            'modelo': vehiculo.modelo,
            'año': vehiculo.año,
            'color': vehiculo.color,
            'precio': str(vehiculo.precio),
            'kilometraje': vehiculo.kilometraje,
            'tipo_combustible': vehiculo.tipo_combustible,
            'transmision': vehiculo.transmision,
            'numero_puertas': vehiculo.numero_puertas,
            'fecha_registro': vehiculo.fecha_registro
        }
        return Response(datos, status=status.HTTP_200_OK)
    #DELETE: eliminar un vehículo por su ID
    @extend_schema(
        tags=["Vehículos"],
        summary="Eliminar un vehículo",
        description="Elimina el vehículo indicado. La respuesta no contiene cuerpo.",
        responses={
            204: OpenApiResponse(description="Vehículo eliminado correctamente."),
            404: OpenApiResponse(description="No existe un vehículo con ese ID."),
        },
    )
    def delete(self, request, auto_id):
        vehiculo = get_object_or_404(Vehiculo, id=auto_id)

        vehiculo.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)
    
    #PUT: actualizar todos los campos editables de un vehículo
    @extend_schema(
        tags=["Vehículos"],
        summary="Actualizar un vehículo",
        description="Reemplaza todos los campos editables del vehículo indicado.",
        request=VehiculoEntradaSerializer,
        responses={
            200: VehiculoActualizadoRespuestaSerializer,
            400: ErrorRespuestaSerializer,
            404: OpenApiResponse(description="No existe un vehículo con ese ID."),
        },
        examples=[
            OpenApiExample(
                "Vehículo actualizado",
                value={
                    "marca": "toyota",
                    "modelo": "corolla",
                    "año": 2022,
                    "color": "blanco",
                    "precio": 12500000,
                    "kilometraje": 25000,
                    "tipo_combustible": "gasolina",
                    "transmision": "automatica",
                    "numero_puertas": 4,
                },
                request_only=True,
            ),
        ],
    )
    def put(self, request, auto_id):
        vehiculo = get_object_or_404(Vehiculo, id=auto_id)

        if not isinstance(request.data, dict):
            return Response({
                'error': 'Debes enviar un objeto JSON con los datos del vehículo.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Recibir los datos enviados por el cliente
        marca = request.data.get('marca')
        modelo = request.data.get('modelo')
        año = request.data.get('año')
        color = request.data.get('color')
        precio = request.data.get('precio')
        kilometraje = request.data.get('kilometraje')
        tipo_combustible = request.data.get('tipo_combustible')
        transmision = request.data.get('transmision')
        numero_puertas = request.data.get('numero_puertas')

        # Comprobar que se hayan enviado todos los campos
        if (
            marca is None or
            modelo is None or
            año is None or
            color is None or
            precio is None or
            kilometraje is None or
            tipo_combustible is None or
            transmision is None or
            numero_puertas is None
        ):
            return Response({
                'error': 'Debes enviar todos los datos del vehículo.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        campos_texto = {
            'marca': marca,
            'modelo': modelo,
            'color': color,
            'tipo_combustible': tipo_combustible,
            'transmision': transmision
        }

        for campo, valor in campos_texto.items():
            if not isinstance(valor, str) or not valor.strip():
                return Response({

                    'error': f'El campo {campo} debe contener un texto válido.'
                }, status=status.HTTP_400_BAD_REQUEST)

        campos_enteros = {
            'año': año,
            'kilometraje': kilometraje,
            'numero_puertas': numero_puertas
        }

        for campo, valor in campos_enteros.items():
            if isinstance(valor, bool) or not isinstance(valor, (int, str)):
                return Response({
                    'error': f'El campo {campo} debe ser un número entero.'
                }, status=status.HTTP_400_BAD_REQUEST)

            try:
                campos_enteros[campo] = int(valor)
            except ValueError:
                return Response({
                    'error': f'El campo {campo} debe ser un número entero válido.'
                }, status=status.HTTP_400_BAD_REQUEST)
            
        if isinstance(precio, bool) or not isinstance(precio, (int, float, str)):
            return Response({
                'error': 'El precio debe ser un valor numérico.'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            precio = Decimal(str(precio))
        except InvalidOperation:
            return Response({
                'error': 'El precio debe ser un valor numérico válido.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
            
        # Asignar los nuevos datos al vehículo

        vehiculo.marca = marca.strip().lower()
        vehiculo.modelo = modelo.strip().lower()
        vehiculo.año = campos_enteros['año']
        vehiculo.color = color.strip().lower()
        vehiculo.precio = precio
        vehiculo.kilometraje = campos_enteros['kilometraje']
        vehiculo.tipo_combustible = tipo_combustible.strip().lower()
        vehiculo.transmision = transmision.strip().lower()
        vehiculo.numero_puertas = campos_enteros['numero_puertas']

        
        # Validar las reglas del modelo antes de guardar
        try:
            vehiculo.full_clean()
        except ValidationError as error:
            return Response({
                'error': ' '.join(error.messages),
                'detalles': error.message_dict
            }, status=status.HTTP_400_BAD_REQUEST)

        # Guardar los cambios en la base de datos
        vehiculo.save()

        return Response({
            'mensaje': 'Vehículo actualizado correctamente',
            'id': vehiculo.id,
            'marca': vehiculo.marca,
            'modelo': vehiculo.modelo,
            'año': vehiculo.año,
            'color': vehiculo.color,
            'precio': str(vehiculo.precio),
            'kilometraje': vehiculo.kilometraje,
            'tipo_combustible': vehiculo.tipo_combustible,
            'transmision': vehiculo.transmision,
            'numero_puertas': vehiculo.numero_puertas,
            'fecha_registro': vehiculo.fecha_registro
        }, status=status.HTTP_200_OK)
