from django.urls import path

from . import gobernanza, views

app_name = "organizaciones"

urlpatterns = [
	path("", views.listado, name="listado"),
	path("nueva/", views.crear, name="crear"),
	path("<int:pk>/", views.detalle, name="detalle"),
	path("<int:pk>/gobernanza/", gobernanza.historial, name="gobernanza"),
	path("<int:pk>/gobernanza/<slug:tipo>/nuevo/", gobernanza.ficha, name="gobernanza_nueva"),
	path("<int:pk>/gobernanza/<slug:tipo>/<int:registro>/", gobernanza.ficha, name="gobernanza_editar"),
	path("<int:pk>/editar/", views.editar, name="editar"),
	path("<int:pk>/eliminar/", views.eliminar, name="eliminar"),
	path("<int:pk>/verificar/", views.verificar, name="verificar"),
]
