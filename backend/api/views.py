from django.db import transaction
from django.db.models import Count, Q, F
from django.utils import timezone
from rest_framework import viewsets, status, views, permissions
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response

from .models import Empresa, Vaga, Curriculo, Candidatura
from .serializers import (
    CadastroSerializer,
    PerfilSerializer,
    AlterarSenhaSerializer,
    EmpresaSerializer,
    VagaSerializer,
    CurriculoSerializer,
    CandidaturaSerializer,
)
from .filters import VagaFilter, EmpresaFilter, CandidaturaFilter
from .permissions import SomenteAdminEscreve, IsEstudante, IsDonoOuAdmin


class CadastroView(views.APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = CadastroSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(PerfilSerializer(user).data, status=status.HTTP_201_CREATED)


class EuView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(PerfilSerializer(request.user).data)

    def patch(self, request):
        serializer = PerfilSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class AlterarSenhaView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = AlterarSenhaSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["nova_senha"])
        request.user.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class EmpresaViewSet(viewsets.ModelViewSet):
    queryset = Empresa.objects.prefetch_related("vagas__candidaturas").all()
    serializer_class = EmpresaSerializer
    permission_classes = [SomenteAdminEscreve]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_class = EmpresaFilter
    search_fields = ["nome", "area"]
    ordering_fields = ["nome"]
    ordering = ["nome"]

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["detalhe"] = self.action == "retrieve"
        return ctx

    def perform_destroy(self, instance):
        if instance.vagas.exists():
            raise ValidationError({"detail": "Não é possível excluir empresa com vagas vinculadas."})
        instance.delete()


class VagaViewSet(viewsets.ModelViewSet):
    serializer_class = VagaSerializer
    permission_classes = [SomenteAdminEscreve]
    filterset_class = VagaFilter
    search_fields = ["titulo", "requisitos", "empresa__nome"]
    ordering_fields = ["prazo", "bolsa", "id"]
    ordering = ["prazo"]

    def get_queryset(self):
        qs = Vaga.objects.select_related("empresa").prefetch_related("candidaturas")
        abertas_param = self.request.query_params.get("abertas", "true").lower()
        if self.action == "list" and abertas_param != "false":
            hoje = timezone.localdate()
            qs = qs.annotate(
                aprovados_num=Count("candidaturas", filter=Q(candidaturas__status=Candidatura.Status.APROVADA))
            ).filter(prazo__gte=hoje, aprovados_num__lt=F("quantidade"))
        return qs

    def perform_destroy(self, instance):
        if instance.candidaturas.exists():
            raise ValidationError({"detail": "Não é possível excluir vaga que já possui candidaturas."})
        instance.delete()


class CurriculoView(views.APIView):
    permission_classes = [IsEstudante]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        try:
            curriculo = request.user.curriculo
        except Curriculo.DoesNotExist:
            return Response({"detail": "Currículo não encontrado."}, status=status.HTTP_404_NOT_FOUND)
        return Response(CurriculoSerializer(curriculo, context={"request": request}).data)

    def put(self, request):
        curriculo = getattr(request.user, "curriculo", None)
        serializer = CurriculoSerializer(
            curriculo,
            data=request.data,
            partial=bool(curriculo),
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save(estudante=request.user)
        return Response(serializer.data, status=status.HTTP_200_OK if curriculo else status.HTTP_201_CREATED)


class CandidaturaViewSet(viewsets.ModelViewSet):
    serializer_class = CandidaturaSerializer
    http_method_names = ["get", "post", "head", "options"]
    filterset_class = CandidaturaFilter
    search_fields = ["estudante__first_name", "estudante__username"]
    ordering_fields = ["criada_em"]
    ordering = ["-criada_em"]

    def get_permissions(self):
        if self.action == "create":
            return [IsEstudante()]
        if self.action in ["analisar", "entrevista", "aprovar", "reprovar"]:
            return [permissions.IsAdminUser()]
        if self.action == "desistir":
            return [IsEstudante(), IsDonoOuAdmin()]
        return [permissions.IsAuthenticated(), IsDonoOuAdmin()]

    def get_queryset(self):
        user = self.request.user
        qs = Candidatura.objects.select_related("estudante", "estudante__curriculo", "vaga__empresa")
        if user.is_staff:
            return qs
        return qs.filter(estudante=user)

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["detalhe"] = self.action == "retrieve"
        return ctx

    def perform_create(self, serializer):
        serializer.save(estudante=self.request.user, status=Candidatura.Status.ENVIADA)

    @action(detail=True, methods=["post"])
    def analisar(self, request, pk=None):
        candidatura = self.get_object()
        if candidatura.status != Candidatura.Status.ENVIADA:
            raise ValidationError({"detail": "Apenas candidaturas 'enviada' podem ir para análise."})
        candidatura.status = Candidatura.Status.EM_ANALISE
        candidatura.save(update_fields=["status"])
        return Response(self.get_serializer(candidatura).data)

    @action(detail=True, methods=["post"])
    def entrevista(self, request, pk=None):
        candidatura = self.get_object()
        if candidatura.status != Candidatura.Status.EM_ANALISE:
            raise ValidationError({"detail": "Apenas candidaturas 'em_analise' podem ter entrevista marcada."})
        data_entrevista = request.data.get("data_entrevista")
        if not data_entrevista:
            raise ValidationError({"data_entrevista": ["A data e hora da entrevista são obrigatórias."]})
        candidatura.status = Candidatura.Status.ENTREVISTA
        candidatura.data_entrevista = data_entrevista
        candidatura.feedback = request.data.get("feedback", candidatura.feedback)
        candidatura.save(update_fields=["status", "data_entrevista", "feedback"])
        return Response(self.get_serializer(candidatura).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def aprovar(self, request, pk=None):
        candidatura = self.get_object()
        if candidatura.status not in [Candidatura.Status.EM_ANALISE, Candidatura.Status.ENTREVISTA]:
            raise ValidationError({"detail": "Aprovação permitida apenas para 'em_analise' ou 'entrevista'."})

        vaga = candidatura.vaga
        if vaga.aprovados_count >= vaga.quantidade:
            raise ValidationError({"detail": "Todas as vagas já foram preenchidas."})

        candidatura.status = Candidatura.Status.APROVADA
        candidatura.feedback = request.data.get("feedback", candidatura.feedback)
        candidatura.save(update_fields=["status", "feedback"])

        if vaga.aprovados_count >= vaga.quantidade:
            vaga.candidaturas.filter(status__in=Candidatura.STATUS_ATIVOS).update(
                status=Candidatura.Status.REPROVADA,
                feedback="As vagas foram preenchidas",
            )

        return Response(self.get_serializer(candidatura).data)

    @action(detail=True, methods=["post"])
    def reprovar(self, request, pk=None):
        candidatura = self.get_object()
        if candidatura.status not in Candidatura.STATUS_ATIVOS:
            raise ValidationError({"detail": "Não é possível reprovar uma candidatura já finalizada."})
        feedback = request.data.get("feedback", "").strip()
        if not feedback:
            raise ValidationError({"feedback": ["O feedback é obrigatório para reprovar."]})

        candidatura.status = Candidatura.Status.REPROVADA
        candidatura.feedback = feedback
        candidatura.save(update_fields=["status", "feedback"])
        return Response(self.get_serializer(candidatura).data)

    @action(detail=True, methods=["post"])
    def desistir(self, request, pk=None):
        candidatura = self.get_object()
        if candidatura.status not in Candidatura.STATUS_ATIVOS:
            raise ValidationError({"detail": "Não é possível desistir de uma candidatura já finalizada."})
        candidatura.status = Candidatura.Status.DESISTIU
        candidatura.save(update_fields=["status"])
        return Response(self.get_serializer(candidatura).data)