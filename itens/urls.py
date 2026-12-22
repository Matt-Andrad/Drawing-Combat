from django.urls import path

from . import views

urlpatterns = [
    path("p/<uuid:pk>/mochila/", views.mochila, name="mochila"),
    path("p/<uuid:pk>/equipar/<uuid:eid>/", views.equipar, name="equipar"),
    path("p/<uuid:pk>/desequipar/<uuid:eid>/", views.desequipar, name="desequipar"),
    path("p/<uuid:pk>/habilidades/", views.habilidades, name="habilidades"),
    path("p/<uuid:pk>/roleta/", views.roleta, name="roleta"),
    path("p/<uuid:pk>/desenhar/<uuid:eid>/", views.desenhar, name="desenhar"),
    path("p/<uuid:pk>/desenhar/<uuid:eid>/salvar/", views.desenho_salvar, name="desenho_salvar"),
    path("p/<uuid:pk>/desenhar/<uuid:eid>/tracos/", views.desenho_json, name="desenho_json"),
]
