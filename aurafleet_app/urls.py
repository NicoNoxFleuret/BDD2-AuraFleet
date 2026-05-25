from django.urls import path
from . import views

urlpatterns = [
    path('', views.envios_list, name='envios_list'),
    path('envios/', views.envios_list, name='envios_list'),
    path('envios/crear/', views.envio_crear, name='envio_crear'),
    path('envios/editar/<int:envio_id>/', views.envio_editar, name='envio_editar'),
    path('envios/eliminar/<int:envio_id>/', views.envio_eliminar, name='envio_eliminar'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('envios/exportar/json/', views.envio_exportar_json, name='envio_exportar_json'),
]
