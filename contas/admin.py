from django.contrib import admin

from .models import Carteira, Transacao, Usuario


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ("email", "papel", "status", "email_verificado_em")
    search_fields = ("email",)
    exclude = ("password",)


admin.site.register([Carteira, Transacao])
