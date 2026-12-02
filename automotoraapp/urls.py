from django.urls import path
from . import views
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView


urlpatterns = [
    #Login y Sesion Web
    path("", views.login_pagina, name="login_pagina"),
    path("web/login/", views.login_web, name="login_web"),
    path("web/logout/", views.cerrar_sesion, name="cerrar_sesion"),
    #Pagina de la aplicacion
    path('inicio/', views.inicio, name='inicio'),
    path('crear/', views.crear_auto, name='crear_auto'),
    path('catalogo/', views.catalogo, name='catalogo'),
    path('ver/<int:auto_id>/', views.ver_auto, name='ver_auto'),
    path('editar/<int:auto_id>/', views.editar_auto, name='editar_auto'),
    path('eliminar/<int:auto_id>/', views.eliminar_auto, name='eliminar_auto'),
    path('confirmacion/<int:auto_id>/', views.confirmacion_auto, name='confirmacion_auto'),
    #API REST - Automotora
    path('api/vehiculos/', views.AutomotoraAPIView.as_view(), name='api_vehiculos'),
    path('api/vehiculos/<int:auto_id>/', views.VehiculoDetalleAPIView.as_view(), name='api_vehiculo_detalle'),
    #JWT - Generar y renovar tokens
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
]