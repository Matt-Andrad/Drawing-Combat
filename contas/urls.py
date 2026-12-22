from django.urls import path

from . import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("cadastro/", views.cadastro, name="cadastro"),
    path("verificar/", views.verificar, name="verificar"),
    path("entrar/", views.entrar, name="entrar"),
    path("sair/", views.sair, name="sair"),
]
