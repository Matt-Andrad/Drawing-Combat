from django.urls import path

from . import views

urlpatterns = [
    path("personagens/", views.lista, name="personagens"),
    path("personagens/novo/", views.novo, name="personagem_novo"),
    path("p/<uuid:pk>/", views.ficha, name="ficha"),
    path("p/<uuid:pk>/ponto/", views.ponto, name="ponto"),
    path("p/<uuid:pk>/excluir/", views.excluir, name="personagem_excluir"),
]
