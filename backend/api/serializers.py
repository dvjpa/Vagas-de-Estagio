from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import serializers
from .models import Empresa, Vaga, Curriculo, Candidatura

User = get_user_model()


class CadastroSerializer(serializers.Serializer):
    nome = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    senha = serializers.CharField(write_only=True)

    def validate_email(self, value):
        email = value.lower().strip()
        if User.objects.filter(username=email).exists() or User.objects.filter(email=email).exists():
            raise serializers.ValidationError("Este e-mail já está cadastrado.")
        return email

    def validate_senha(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        email = validated_data["email"]
        return User.objects.create_user(
            username=email,
            email=email,
            first_name=validated_data["nome"].strip(),
            password=validated_data["senha"],
            is_staff=False,
        )


class PerfilSerializer(serializers.ModelSerializer):
    nome = serializers.CharField(source="first_name", max_length=150)

    class Meta:
        model = User
        fields = ["id", "nome", "email", "is_staff"]
        read_only_fields = ["id", "email", "is_staff"]


class AlterarSenhaSerializer(serializers.Serializer):
    senha_atual = serializers.CharField(write_only=True)
    nova_senha = serializers.CharField(write_only=True)

    def validate_senha_atual(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Senha atual incorreta.")
        return value

    def validate_nova_senha(self, value):
        validate_password(value, user=self.context["request"].user)
        return value


class VagaResumoSerializer(serializers.ModelSerializer):
    aberta = serializers.BooleanField(read_only=True)

    class Meta:
        model = Vaga
        fields = ["id", "titulo", "modalidade", "carga_horaria", "bolsa", "quantidade", "prazo", "aberta"]


class EmpresaSerializer(serializers.ModelSerializer):
    vagas_abertas = serializers.SerializerMethodField()

    class Meta:
        model = Empresa
        fields = ["id", "nome", "cnpj", "area", "cidade", "site", "descricao", "logo", "vagas_abertas"]

    def get_vagas_abertas(self, obj):
        if self.context.get("detalhe"):
            abertas = [v for v in obj.vagas.all() if v.aberta]
            return VagaResumoSerializer(abertas, many=True).data
        return sum(1 for v in obj.vagas.all() if v.aberta)


class EmpresaResumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Empresa
        fields = ["id", "nome", "area", "cidade", "logo"]


class VagaSerializer(serializers.ModelSerializer):
    aberta = serializers.BooleanField(read_only=True)
    total_candidaturas = serializers.SerializerMethodField()
    ja_candidatou = serializers.SerializerMethodField()
    aprovados = serializers.IntegerField(source="aprovados_count", read_only=True)

    class Meta:
        model = Vaga
        fields = [
            "id", "empresa", "titulo", "descricao", "requisitos", "modalidade",
            "carga_horaria", "bolsa", "quantidade", "aprovados", "prazo",
            "aberta", "total_candidaturas", "ja_candidatou",
        ]

    def validate_prazo(self, value):
        if not self.instance and value < timezone.localdate():
            raise serializers.ValidationError("O prazo não pode estar no passado ao criar a vaga.")
        return value

    def get_total_candidaturas(self, obj):
        request = self.context.get("request")
        if request and request.user.is_authenticated and request.user.is_staff:
            return obj.candidaturas.count()
        return None

    def get_ja_candidatou(self, obj):
        request = self.context.get("request")
        if request and request.user.is_authenticated and not request.user.is_staff:
            return obj.candidaturas.filter(
                estudante=request.user,
                status__in=Candidatura.STATUS_ATIVOS,
            ).exists()
        return False

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["empresa"] = EmpresaResumoSerializer(instance.empresa, context=self.context).data
        request = self.context.get("request")
        if not (request and request.user.is_authenticated and request.user.is_staff):
            data.pop("total_candidaturas", None)
        return data


class CurriculoSerializer(serializers.ModelSerializer):
    estudante_nome = serializers.CharField(source="estudante.first_name", read_only=True)
    estudante_email = serializers.EmailField(source="estudante.email", read_only=True)

    class Meta:
        model = Curriculo
        fields = [
            "id", "estudante", "estudante_nome", "estudante_email",
            "curso", "periodo", "telefone", "linkedin", "github", "resumo", "arquivo",
        ]
        read_only_fields = ["estudante"]


class CandidaturaSerializer(serializers.ModelSerializer):
    estudante_nome = serializers.CharField(source="estudante.first_name", read_only=True)
    estudante_curso = serializers.CharField(source="estudante.curriculo.curso", read_only=True, default="")
    estudante_periodo = serializers.IntegerField(source="estudante.curriculo.periodo", read_only=True, default=None)
    vaga_titulo = serializers.CharField(source="vaga.titulo", read_only=True)
    empresa_nome = serializers.CharField(source="vaga.empresa.nome", read_only=True)
    curriculo = serializers.SerializerMethodField()

    class Meta:
        model = Candidatura
        fields = [
            "id", "estudante", "estudante_nome", "estudante_curso", "estudante_periodo",
            "vaga", "vaga_titulo", "empresa_nome", "carta", "status",
            "data_entrevista", "feedback", "criada_em", "curriculo",
        ]
        read_only_fields = ["estudante", "status", "data_entrevista", "feedback", "criada_em"]

    def get_curriculo(self, obj):
        request = self.context.get("request")
        if self.context.get("detalhe") and request and request.user.is_staff:
            curriculo = getattr(obj.estudante, "curriculo", None)
            if curriculo:
                return CurriculoSerializer(curriculo, context=self.context).data
        return None

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if data.get("curriculo") is None:
            data.pop("curriculo", None)
        return data

    def validate(self, attrs):
        user = self.context["request"].user
        vaga = attrs["vaga"]

        if not hasattr(user, "curriculo"):
            raise serializers.ValidationError({"detail": "Cadastre seu currículo antes de se candidatar."})

        if not vaga.aberta:
            raise serializers.ValidationError({"detail": "Esta vaga não está aberta para candidaturas."})

        if Candidatura.objects.filter(estudante=user, vaga=vaga).exists():
            raise serializers.ValidationError({"detail": "Você já se candidatou a esta vaga."})

        ativas = Candidatura.objects.filter(estudante=user, status__in=Candidatura.STATUS_ATIVOS).count()
        if ativas >= 5:
            raise serializers.ValidationError({"detail": "Limite de 5 candidaturas ativas atingido."})

        return attrs