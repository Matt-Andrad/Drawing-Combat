from django.urls import path

from . import views

urlpatterns = [
    path("p/<uuid:pk>/dungeon/", views.dungeon, name="dungeon"),
    path("p/<uuid:pk>/dungeon/entrar/", views.iniciar, name="dungeon_iniciar"),
    path("p/<uuid:pk>/dungeon/avancar/", views.avancar, name="dungeon_avancar"),
    path("p/<uuid:pk>/dungeon/voltar/", views.voltar, name="dungeon_voltar"),
    path("p/<uuid:pk>/luta/", views.luta, name="luta"),
    path("p/<uuid:pk>/luta/agir/", views.agir, name="luta_agir"),
    path("p/<uuid:pk>/curandeira/", views.curandeira, name="curandeira"),
]
