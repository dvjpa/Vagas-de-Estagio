import io
from datetime import timedelta
from PIL import Image, ImageDraw
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from api.models import Empresa, Vaga, Curriculo, Candidatura

User = get_user_model()

PDF_EXEMPLO = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj "
    b"2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj "
    b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R>>endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF"
)


def gerar_logo(cor_hex, iniciais):
    img = Image.new("RGB", (200, 200), color=cor_hex)
    draw = ImageDraw.Draw(img)
    draw.text((75, 90), iniciais, fill="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return ContentFile(buf.getvalue(), name=f"logo_{iniciais.lower()}.png")


class Command(BaseCommand):
    help = "Popula o banco de dados com empresas, vagas, currículos e candidaturas de exemplo"

    def handle(self, *args, **kwargs):
        admin, _ = User.objects.get_or_create(
            username="admin@campus.edu.br",
            defaults={
                "email": "admin@campus.edu.br",
                "first_name": "Coordenação de Estágios",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        admin.set_password("Admin@123")
        admin.save()

        dados_estudantes = [
            ("Ana Beatriz Silva", "ana@aluno.edu.br", "informatica", 6),
            ("Bruno Henrique Costa", "bruno@aluno.edu.br", "eletrotecnica", 4),
            ("Carla Mendes Souza", "carla@aluno.edu.br", "edificacoes", 5),
        ]
        estudantes = []
        for idx, (nome, email, curso, periodo) in enumerate(dados_estudantes, start=1):
            user, _ = User.objects.get_or_create(
                username=email,
                defaults={"email": email, "first_name": nome, "is_staff": False},
            )
            user.set_password("Aluno@123")
            user.save()

            Curriculo.objects.update_or_create(
                estudante=user,
                defaults={
                    "curso": curso,
                    "periodo": periodo,
                    "telefone": f"(84) 99800-100{idx}",
                    "linkedin": f"https://linkedin.com/in/estudante{idx}",
                    "github": f"https://github.com/estudante{idx}",
                    "resumo": f"Estudante do {periodo}º período de {curso}, buscando primeira experiência prática.",
                    "arquivo": ContentFile(PDF_EXEMPLO, name=f"curriculo_{idx}.pdf"),
                },
            )
            estudantes.append(user)

        dados_empresas = [
            ("Potiguar Tech", "12.345.678/0001-01", "Desenvolvimento Web", "Natal", "#2563EB", "PT"),
            ("Solaris Energia", "12.345.678/0001-02", "Automação e Elétrica", "Parnamirim", "#D97706", "SE"),
            ("Construtora Dunas", "12.345.678/0001-03", "Construção Civil", "Natal", "#059669", "CD"),
            ("NorteCloud Redes", "12.345.678/0001-04", "Redes e Infraestrutura", "Macaíba", "#7C3AED", "NC"),
            ("InovaData Sistemas", "12.345.678/0001-05", "Ciência de Dados", "Natal", "#DC2626", "ID"),
            ("EletroSul Engenharia", "12.345.678/0001-06", "Projetos Elétricos", "São Gonçalo", "#0891B2", "ES"),
        ]
        empresas = []
        for nome, cnpj, area, cidade, cor, sigla in dados_empresas:
            emp, _ = Empresa.objects.get_or_create(
                cnpj=cnpj,
                defaults={
                    "nome": nome,
                    "area": area,
                    "cidade": cidade,
                    "site": f"https://{sigla.lower()}.example.com",
                    "descricao": f"Empresa parceira atuante na área de {area} em {cidade}.",
                    "logo": gerar_logo(cor, sigla),
                },
            )
            empresas.append(emp)

        hoje = timezone.localdate()
        vagas = []
        titulos = [
            "Desenvolvedor(a) Frontend React",
            "Suporte de Redes e Servidores",
            "Auxiliar de Projetos Elétricos",
            "Acompanhamento de Obras",
            "Desenvolvedor(a) Backend Python",
            "Manutenção Industrial",
            "Orçamentista de Engenharia",
            "QA e Testes de Software",
            "Infraestrutura Cloud",
            "Desenho Técnico AutoCAD",
            "Análise de Dados Jr",
            "Sistemas Embarcados",
        ]
        modalidades = ["remoto", "presencial", "hibrido"]

        for i, titulo in enumerate(titulos):
            prazo = hoje - timedelta(days=3) if i < 2 else hoje + timedelta(days=(i + 1) * 4)
            vaga, _ = Vaga.objects.get_or_create(
                titulo=titulo,
                empresa=empresas[i % 6],
                defaults={
                    "descricao": f"Atuação supervisionada na área de {titulo} junto à equipe técnica.",
                    "requisitos": "Conhecimentos básicos da área, proatividade e trabalho em equipe.",
                    "modalidade": modalidades[i % 3],
                    "carga_horaria": 20 if i % 2 == 0 else 30,
                    "bolsa": 900 + (i * 50),
                    "quantidade": 1 if i == 2 else 2,
                    "prazo": prazo,
                },
            )
            vagas.append(vaga)

        cenarios = [
            (estudantes[0], vagas[2], Candidatura.Status.APROVADA, "Excelente perfil técnico para a vaga."),
            (estudantes[1], vagas[2], Candidatura.Status.REPROVADA, "As vagas foram preenchidas"),
            (estudantes[0], vagas[3], Candidatura.Status.ENTREVISTA, "Entrevista confirmada via Google Meet."),
            (estudantes[1], vagas[4], Candidatura.Status.EM_ANALISE, ""),
            (estudantes[2], vagas[5], Candidatura.Status.ENVIADA, ""),
            (estudantes[2], vagas[6], Candidatura.Status.DESISTIU, ""),
        ]
        for est, vaga, st, fb in cenarios:
            Candidatura.objects.get_or_create(
                estudante=est,
                vaga=vaga,
                defaults={
                    "carta": (
                        "Prezados, gostaria de me candidatar a esta oportunidade de estágio. "
                        "Tenho grande interesse em desenvolver minhas habilidades práticas na empresa."
                    ),
                    "status": st,
                    "data_entrevista": timezone.now() + timedelta(days=3) if st == Candidatura.Status.ENTREVISTA else None,
                    "feedback": fb,
                },
            )

        self.stdout.write(self.style.SUCCESS("Seed concluído com sucesso!"))
        self.stdout.write("Admin: admin@campus.edu.br / Admin@123")
        self.stdout.write("Estudantes: ana@aluno.edu.br, bruno@aluno.edu.br, carla@aluno.edu.br / Aluno@123")