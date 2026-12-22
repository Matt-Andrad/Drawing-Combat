from django.contrib import admin

from .models import (
    Atributo,
    Classe,
    ClasseHabilidade,
    Personagem,
    PersonagemAtributo,
    Raca,
    RacaModificador,
    Sprite,
)


class ModificadorInline(admin.TabularInline):
    model = RacaModificador
    extra = 0


@admin.register(Raca)
class RacaAdmin(admin.ModelAdmin):
    inlines = [ModificadorInline]


class ClasseHabilidadeInline(admin.TabularInline):
    model = ClasseHabilidade
    extra = 0


@admin.register(Classe)
class ClasseAdmin(admin.ModelAdmin):
    list_display = ("nome", "categoria_vantagem", "bonus_percentual")
    inlines = [ClasseHabilidadeInline]


class DistribuidoInline(admin.TabularInline):
    model = PersonagemAtributo
    extra = 0


@admin.register(Personagem)
class PersonagemAdmin(admin.ModelAdmin):
    list_display = ("nome", "usuario", "raca", "classe", "nivel", "slot")
    list_filter = ("raca", "classe")
    search_fields = ("nome", "usuario__email")
    inlines = [DistribuidoInline]


@admin.register(Atributo)
class AtributoAdmin(admin.ModelAdmin):
    list_display = ("nome", "valor_base", "ganho_por_ponto", "ordem")


admin.site.register(Sprite)
