import django_filters
from django.db import models
from django.db.models import Count, Q
from django.utils import timezone
from .models import Vaga, Empresa, Candidatura


class VagaFilter(django_filters.FilterSet):
    bolsa_min = django_filters.NumberFilter(field_name="bolsa", lookup_expr="gte")
    carga_max = django_filters.NumberFilter(field_name="carga_horaria", lookup_expr="lte")
    abertas = django_filters.BooleanFilter(method="filter_abertas")

    class Meta:
        model = Vaga
        fields = ["empresa", "modalidade", "bolsa_min", "carga_max", "abertas"]

    def filter_abertas(self, queryset, name, value):
        if value is False:
            return queryset
        hoje = timezone.localdate()
        return queryset.annotate(
            aprovados_num=Count("candidaturas", filter=Q(candidaturas__status=Candidatura.Status.APROVADA))
        ).filter(prazo__gte=hoje, aprovados_num__lt=models.F("quantidade"))


class EmpresaFilter(django_filters.FilterSet):
    class Meta:
        model = Empresa
        fields = ["cidade"]


class CandidaturaFilter(django_filters.FilterSet):
    class Meta:
        model = Candidatura
        fields = ["status", "vaga"]