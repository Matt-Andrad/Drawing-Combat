from django.contrib import admin

from .models import Combate, DungeonAndar, Expedicao, Inimigo


@admin.register(DungeonAndar)
class AndarAdmin(admin.ModelAdmin):
    list_display = ("numero", "nome", "prata", "ouro", "qtd_consumiveis")


@admin.register(Inimigo)
class InimigoAdmin(admin.ModelAdmin):
    list_display = ("nome", "andar", "chefe", "vida", "ataque_fisico", "ataque_magico", "xp_recompensa")
    list_filter = ("andar", "chefe")


@admin.register(Expedicao)
class ExpedicaoAdmin(admin.ModelAdmin):
    list_display = ("personagem", "andar_atual", "status", "criado_em")
    list_filter = ("status",)


admin.site.register(Combate)
