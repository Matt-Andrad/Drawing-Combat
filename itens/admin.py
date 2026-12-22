from django.contrib import admin

from .models import (
    Arte,
    CategoriaEquipamento,
    Consumivel,
    Equipamento,
    EquipamentoTitulo,
    Giro,
    Habilidade,
    ItemBonus,
    ItemModelo,
    Raridade,
    Titulo,
    TituloHabilidade,
)


@admin.register(Habilidade)
class HabilidadeAdmin(admin.ModelAdmin):
    list_display = ("nome", "tipo", "poder", "custo_mana", "efeito")
    list_filter = ("tipo",)
    search_fields = ("nome", "chave")


class BonusInline(admin.TabularInline):
    model = ItemBonus
    extra = 0


@admin.register(ItemModelo)
class ItemModeloAdmin(admin.ModelAdmin):
    list_display = ("nome", "categoria", "maos")
    inlines = [BonusInline]


class TituloHabilidadeInline(admin.TabularInline):
    model = TituloHabilidade
    extra = 0


@admin.register(Titulo)
class TituloAdmin(admin.ModelAdmin):
    list_display = ("nome", "raridade_minima")
    inlines = [TituloHabilidadeInline]


class TituloEquipInline(admin.TabularInline):
    model = EquipamentoTitulo
    extra = 0


@admin.register(Equipamento)
class EquipamentoAdmin(admin.ModelAdmin):
    list_display = ("__str__", "raridade", "personagem_dono")
    list_filter = ("raridade",)
    inlines = [TituloEquipInline]


@admin.register(Arte)
class ArteAdmin(admin.ModelAdmin):
    list_display = ("autor", "status", "criado_em")
    list_filter = ("status",)


@admin.register(Raridade)
class RaridadeAdmin(admin.ModelAdmin):
    list_display = ("nome", "quantidade_titulos", "chance")


admin.site.register([CategoriaEquipamento, Consumivel, Giro])
