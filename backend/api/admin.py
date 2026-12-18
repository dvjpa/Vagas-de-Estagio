from django.contrib import admin
from .models import Empresa, Vaga, Curriculo, Candidatura


@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    list_display = ("nome", "cnpj", "area", "cidade")
    search_fields = ("nome", "cnpj", "area")


@admin.register(Vaga)
class VagaAdmin(admin.ModelAdmin):
    list_display = ("titulo", "empresa", "modalidade", "bolsa", "quantidade", "prazo")
    list_filter = ("modalidade", "empresa")
    search_fields = ("titulo", "empresa__nome")


@admin.register(Curriculo)
class CurriculoAdmin(admin.ModelAdmin):
    list_display = ("estudante", "curso", "periodo", "telefone")
    list_filter = ("curso", "periodo")


@admin.register(Candidatura)
class CandidaturaAdmin(admin.ModelAdmin):
    list_display = ("estudante", "vaga", "status", "criada_em")
    list_filter = ("status", "vaga")