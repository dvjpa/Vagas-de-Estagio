from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import (
    CadastroView,
    EuView,
    AlterarSenhaView,
    EmpresaViewSet,
    VagaViewSet,
    CurriculoView,
    CandidaturaViewSet,
)

router = DefaultRouter()
router.register("empresas", EmpresaViewSet, basename="empresa")
router.register("vagas", VagaViewSet, basename="vaga")
router.register("candidaturas", CandidaturaViewSet, basename="candidatura")

urlpatterns = [
    path("auth/cadastro/", CadastroView.as_view(), name="auth-cadastro"),
    path("auth/login/", TokenObtainPairView.as_view(), name="auth-login"),
    path("auth/renovar/", TokenRefreshView.as_view(), name="auth-renovar"),
    path("auth/eu/", EuView.as_view(), name="auth-eu"),
    path("auth/alterar-senha/", AlterarSenhaView.as_view(), name="auth-alterar-senha"),
    path("curriculo/", CurriculoView.as_view(), name="curriculo"),
    path("", include(router.urls)),
]