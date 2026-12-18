import os
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator, MinLengthValidator, RegexValidator
from django.db import models
from django.utils import timezone


def validar_pdf(arquivo):
    ext = os.path.splitext(arquivo.name)[1].lower()
    if ext != ".pdf":
        raise ValidationError("O arquivo deve ser um PDF.")
    if arquivo.size > 2 * 1024 * 1024:
        raise ValidationError("O arquivo PDF deve ter no máximo 2 MB.")


cnpj_validator = RegexValidator(
    regex=r"^\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}$",
    message="O CNPJ deve seguir o formato 00.000.000/0000-00.",
)


class Empresa(models.Model):
    nome = models.CharField(max_length=100)
    cnpj = models.CharField(max_length=18, unique=True, validators=[cnpj_validator])
    area = models.CharField(max_length=100)
    cidade = models.CharField(max_length=100)
    site = models.URLField(blank=True, null=True)
    descricao = models.TextField(blank=True, null=True)
    logo = models.ImageField(upload_to="empresas/logos/", blank=True, null=True)

    def __str__(self):
        return self.nome


class Vaga(models.Model):
    class Modalidade(models.TextChoices):
        PRESENCIAL = "presencial", "Presencial"
        REMOTO = "remoto", "Remoto"
        HIBRIDO = "hibrido", "Híbrido"

    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="vagas")
    titulo = models.CharField(max_length=150)
    descricao = models.TextField()
    requisitos = models.TextField()
    modalidade = models.CharField(max_length=20, choices=Modalidade.choices)
    carga_horaria = models.IntegerField(validators=[MinValueValidator(10), MaxValueValidator(30)])
    bolsa = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0)])
    quantidade = models.IntegerField(validators=[MinValueValidator(1)])
    prazo = models.DateField()

    @property
    def aprovados_count(self):
        return self.candidaturas.filter(status=Candidatura.Status.APROVADA).count()

    @property
    def aberta(self):
        return timezone.localdate() <= self.prazo and self.aprovados_count < self.quantidade

    def __str__(self):
        return f"{self.titulo} ({self.empresa.nome})"


class Curriculo(models.Model):
    class Curso(models.TextChoices):
        INFORMATICA = "informatica", "Informática"
        ELETROTECNICA = "eletrotecnica", "Eletrotécnica"
        EDIFICACOES = "edificacoes", "Edificações"
        OUTRO = "outro", "Outro"

    estudante = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="curriculo")
    curso = models.CharField(max_length=20, choices=Curso.choices)
    periodo = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(8)])
    telefone = models.CharField(max_length=20)
    linkedin = models.URLField(blank=True, null=True)
    github = models.URLField(blank=True, null=True)
    resumo = models.TextField()
    arquivo = models.FileField(upload_to="curriculos/", validators=[validar_pdf])

    def __str__(self):
        return f"Currículo - {self.estudante.first_name or self.estudante.username}"


class Candidatura(models.Model):
    class Status(models.TextChoices):
        ENVIADA = "enviada", "Enviada"
        EM_ANALISE = "em_analise", "Em análise"
        ENTREVISTA = "entrevista", "Entrevista"
        APROVADA = "aprovada", "Aprovada"
        REPROVADA = "reprovada", "Reprovada"
        DESISTIU = "desistiu", "Desistiu"

    STATUS_ATIVOS = [Status.ENVIADA, Status.EM_ANALISE, Status.ENTREVISTA]

    estudante = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="candidaturas")
    vaga = models.ForeignKey(Vaga, on_delete=models.CASCADE, related_name="candidaturas")
    carta = models.TextField(validators=[MinLengthValidator(100)])
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ENVIADA)
    data_entrevista = models.DateTimeField(blank=True, null=True)
    feedback = models.TextField(blank=True, null=True)
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("estudante", "vaga")

    def __str__(self):
        return f"{self.estudante.username} -> {self.vaga.titulo} ({self.status})"