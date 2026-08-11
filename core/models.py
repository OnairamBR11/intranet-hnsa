import unicodedata

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone
from PIL import Image, ImageOps

# Tamanho padrão das imagens do carrossel (largura x altura)
TAMANHO_CARROSSEL = (1600, 600)

LIMITE_VIDEO_MB = 50


def validar_tamanho_video(arquivo):
    if arquivo.size > LIMITE_VIDEO_MB * 1024 * 1024:
        raise ValidationError(f'O vídeo deve ter no máximo {LIMITE_VIDEO_MB} MB.')


def padronizar_imagem_carrossel(caminho):
    """Redimensiona e recorta a imagem (no disco) para o tamanho padrão do
    carrossel — compartilhado por Postagem e FotoEquipe."""
    try:
        with Image.open(caminho) as img:
            if img.size == TAMANHO_CARROSSEL:
                return
            img = ImageOps.exif_transpose(img)
            if img.mode not in ('RGB', 'RGBA'):
                img = img.convert('RGB')
            ajustada = ImageOps.fit(
                img, TAMANHO_CARROSSEL,
                method=Image.Resampling.LANCZOS, centering=(0.5, 0.5),
            )
            ajustada.save(caminho, quality=88)
    except (FileNotFoundError, OSError):
        # Imagem inacessível ou corrompida: mantém o arquivo original.
        pass


class StatusAprovacao(models.TextChoices):
    """Fluxo de governança dos conteúdos enviados ao portal."""
    PENDENTE = 'PENDENTE', 'Pendente'
    APROVADO = 'APROVADO', 'Aprovado'
    REPROVADO = 'REPROVADO', 'Reprovado'


class Setor(models.Model):
    nome = models.CharField('Nome', max_length=100, unique=True)
    gestor = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Gestor',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='setores_geridos',
    )
    horario_funcionamento = models.CharField(
        'Horário de funcionamento', max_length=100, blank=True,
        help_text='Ex.: Seg a Sex, 07h às 19h — Plantão 24h',
    )
    ramal_principal = models.CharField('Ramal principal', max_length=20, blank=True)
    localizacao = models.CharField('Localização no hospital', max_length=150, blank=True)
    email_contato = models.EmailField('E-mail de contato', blank=True)
    foto_equipe = models.ImageField('Foto da equipe', upload_to='setores/', blank=True)
    thumbnail = models.ImageField(
        'Thumbnail (biblioteca de treinamentos)', upload_to='setores/thumbs/',
        blank=True,
        help_text='Imagem de capa exibida na biblioteca de treinamentos do setor.',
    )

    class Meta:
        verbose_name = 'Setor'
        verbose_name_plural = 'Setores'
        ordering = ['nome']

    def __str__(self):
        return self.nome


class Postagem(models.Model):
    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Aprovação pendente'
        APROVADA = 'APROVADA', 'Aprovada'
        REPROVADA = 'REPROVADA', 'Reprovada'

    titulo = models.CharField('Título', max_length=200)
    imagem = models.ImageField('Imagem do carrossel', upload_to='postagens/')
    resumo = models.TextField('Resumo', help_text='Texto curto exibido no carrossel.')
    conteudo = models.TextField('Conteúdo', blank=True)
    data_publicacao = models.DateTimeField('Data de publicação', auto_now_add=True)
    ativo = models.BooleanField('Ativo', default=True)
    status = models.CharField('Status de aprovação', max_length=10,
                              choices=Status.choices, default=Status.APROVADA,
                              db_index=True)
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Autor',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='postagens',
    )

    class Meta:
        verbose_name = 'Postagem'
        verbose_name_plural = 'Postagens'
        ordering = ['-data_publicacao']

    def __str__(self):
        return self.titulo

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.imagem:
            padronizar_imagem_carrossel(self.imagem.path)


class FotoEquipe(models.Model):
    """Foto enviada por um gestor para o carrossel de equipe da Home."""

    imagem = models.ImageField('Foto', upload_to='fotos_equipe/')
    legenda = models.CharField(
        'Legenda (opcional)', max_length=200, blank=True,
        help_text='Ex.: nome do colaborador, do setor ou da ocasião.',
    )
    data_envio = models.DateTimeField('Data de envio', auto_now_add=True)
    status = models.CharField('Status de aprovação', max_length=10,
                              choices=StatusAprovacao.choices,
                              default=StatusAprovacao.PENDENTE, db_index=True)
    enviado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Enviado por',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='fotos_equipe_enviadas',
    )

    class Meta:
        verbose_name = 'Foto da Equipe'
        verbose_name_plural = 'Fotos da Equipe'
        ordering = ['-data_envio']

    def __str__(self):
        return self.legenda or f'Foto da equipe #{self.pk}'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.imagem:
            padronizar_imagem_carrossel(self.imagem.path)


class LinkRapido(models.Model):
    nome = models.CharField('Nome', max_length=100)
    url = models.URLField('URL')
    icone = models.CharField(
        'Ícone', max_length=50, default='bi-link-45deg',
        help_text='Classe do Bootstrap Icons, ex.: bi-people, bi-headset, bi-envelope. '
                  'Veja https://icons.getbootstrap.com/',
    )
    ordem = models.IntegerField('Ordem de exibição', default=0)

    class Meta:
        verbose_name = 'Link rápido'
        verbose_name_plural = 'Links rápidos'
        ordering = ['ordem', 'nome']

    def __str__(self):
        return self.nome


class PaginaSobre(models.Model):
    """Conteúdo editável da página /sobre/ — registro único (singleton)."""

    hero_titulo = models.CharField(
        'Título de abertura', max_length=200,
        default='Hospital Nossa Senhora de Aparecida',
    )
    hero_texto = models.TextField(
        'Texto de abertura',
        default='Cuidando de vidas com humanização, técnica e compromisso com '
                'a comunidade. Conheça nossa história e a organização que '
                'mantém este hospital em movimento.',
    )
    hero_imagem = models.ImageField(
        'Foto da fachada', upload_to='sobre/', null=True, blank=True,
    )
    historia_texto = models.TextField(
        'Nossa história', default=(
            'Fundado com a missão de acolher e cuidar, o Hospital Nossa Senhora de '
            'Aparecida nasceu do esforço conjunto da comunidade e de profissionais '
            'dedicados à saúde. Desde o início, o compromisso foi o mesmo: oferecer '
            'atendimento humanizado sem abrir mão da técnica e da segurança do '
            'paciente.\n\n'
            'Ao longo dos anos, o hospital ampliou suas alas, modernizou o centro '
            'cirúrgico e consolidou o atendimento de urgência e emergência como '
            'referência para a região.\n\n'
            'Hoje, a equipe multiprofissional do hospital atua de forma integrada — '
            'da recepção à alta — para que cada paciente seja tratado com a '
            'dignidade que merece.'
        ),
        help_text='Um parágrafo por linha em branco.',
    )
    historia_imagem = models.ImageField(
        'Foto do acervo histórico', upload_to='sobre/', null=True, blank=True,
    )
    missao = models.TextField('Missão', default='Promover saúde com excelência e humanização.')
    visao = models.TextField('Visão', default='Ser referência regional em cuidado integral.')
    valores = models.TextField(
        'Valores',
        default='Ética, acolhimento, segurança do paciente e melhoria contínua.',
    )
    oss_texto = models.TextField(
        'Sobre a OSS mantenedora', default=(
            'A Organização Social de Saúde Hospital Tricentenário é a entidade '
            'gestora responsável pela administração desta unidade, unindo gestão '
            'profissional e vocação pública a serviço da comunidade.\n\n'
            'Com foco em resultados assistenciais e transparência, a OSS coordena '
            'investimentos, contratos de gestão e programas de qualidade que '
            'sustentam o dia a dia do hospital.'
        ),
        help_text='Um parágrafo por linha em branco.',
    )
    oss_imagem = models.ImageField(
        'Logo/sede da OSS', upload_to='sobre/', null=True, blank=True,
    )
    atualizado_em = models.DateTimeField('Última atualização', auto_now=True)
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Atualizado por',
        on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )

    class Meta:
        verbose_name = 'Página Sobre'
        verbose_name_plural = 'Página Sobre'

    def __str__(self):
        return 'Conteúdo da página /sobre/'

    @classmethod
    def carregar(cls):
        """Sempre há exatamente um registro — cria com os valores padrão na
        primeira vez que a página for acessada."""
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Colaborador(models.Model):
    nome = models.CharField('Nome', max_length=150)
    cargo = models.CharField(
        'Cargo', max_length=100, default='',
        help_text='Ex.: Médico(a), Enfermeiro(a), Técnico(a) de Enfermagem, Recepcionista.',
    )
    data_nascimento = models.DateField(
        'Data de nascimento', null=True, blank=True,
        help_text='Pode ficar vazio em importações; o cadastro fica marcado como incompleto.',
    )
    setor = models.ForeignKey(
        Setor, verbose_name='Setor',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='colaboradores',
    )
    parabens_count = models.IntegerField('Parabéns recebidos', default=0)

    class Meta:
        verbose_name = 'Colaborador'
        verbose_name_plural = 'Colaboradores'
        ordering = ['nome']

    def __str__(self):
        return self.nome

    @property
    def esta_completo(self):
        return (self.data_nascimento is not None and self.setor_id is not None
                and bool(self.cargo.strip()))

    @property
    def eh_medico(self):
        """Detecta cargos médicos ('Médico', 'Medica plantonista', etc.)."""
        cargo = unicodedata.normalize('NFKD', self.cargo or '')
        cargo = cargo.encode('ascii', 'ignore').decode().lower()
        return 'medic' in cargo


class TransferenciaSetor(models.Model):
    """Movimentação de colaborador entre setores, sujeita ao aceite do destino."""

    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        ACEITO = 'ACEITO', 'Aceito'
        RECUSADO = 'RECUSADO', 'Recusado'

    colaborador = models.ForeignKey(
        Colaborador, verbose_name='Colaborador',
        on_delete=models.CASCADE, related_name='transferencias',
    )
    setor_origem = models.ForeignKey(
        Setor, verbose_name='Setor de origem',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='transferencias_saida',
    )
    setor_destino = models.ForeignKey(
        Setor, verbose_name='Setor de destino',
        on_delete=models.CASCADE, related_name='transferencias_entrada',
    )
    solicitante = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Solicitante',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='transferencias_solicitadas',
    )
    status = models.CharField('Status', max_length=10,
                              choices=Status.choices, default=Status.PENDENTE)
    data_solicitacao = models.DateTimeField('Data da solicitação', auto_now_add=True)

    class Meta:
        verbose_name = 'Transferência de setor'
        verbose_name_plural = 'Transferências de setor'
        ordering = ['status', '-data_solicitacao']

    def __str__(self):
        return (f'{self.colaborador} — {self.setor_origem or "sem setor"} → '
                f'{self.setor_destino} ({self.get_status_display()})')


class PerfilGestor(models.Model):
    """Vincula rigidamente um usuário gestor a um único setor.

    Todas as ações do painel /gestor/ ficam restritas ao setor deste perfil
    (superusuários não precisam de perfil e enxergam tudo).
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, verbose_name='Usuário',
        on_delete=models.CASCADE, related_name='perfil_gestor',
    )
    setor = models.ForeignKey(
        Setor, verbose_name='Setor',
        on_delete=models.PROTECT, related_name='perfis_gestores',
    )

    class Meta:
        verbose_name = 'Perfil de gestor'
        verbose_name_plural = 'Perfis de gestores'

    def __str__(self):
        return f'{self.user.get_username()} — {self.setor}'


class SolicitacaoAcessoMV(models.Model):
    """Pedido de acesso ao sistema MV gerado no cadastro de funcionários.

    A TI acompanha e conclui as solicitações pelo Django Admin,
    filtrando pelos acessos com status "Pendente".
    """

    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        CONCLUIDA = 'CONCLUIDA', 'Concluída'

    class Conselho(models.TextChoices):
        CRM = 'CRM', 'CRM'
        COREN = 'COREN', 'COREN'
        CREFITO = 'CREFITO', 'CREFITO'
        CRESS = 'CRESS', 'CRESS'
        CRN = 'CRN', 'CRN'
        CRTR = 'CRTR', 'CRTR'
        CRF = 'CRF', 'CRF'
        CREFONO = 'CREFONO', 'CREFONO'
        CRP = 'CRP', 'CRP'
        CRO = 'CRO', 'CRO'

    colaborador = models.ForeignKey(
        Colaborador, verbose_name='Colaborador',
        on_delete=models.CASCADE, related_name='solicitacoes_mv',
    )
    nome_completo = models.CharField('Nome completo', max_length=200)
    data_nascimento = models.DateField('Data de nascimento')
    cpf = models.CharField('CPF', max_length=14)
    conselho = models.CharField('Conselho', max_length=10, choices=Conselho.choices)
    numero_conselho = models.CharField('Número do conselho', max_length=30)
    especialidade = models.CharField('Especialidade', max_length=100)
    telefone = models.CharField('Telefone', max_length=20)
    email = models.EmailField('E-mail')
    cns = models.CharField('CNS (Cartão Nacional de Saúde)', max_length=20)
    status = models.CharField('Status', max_length=10,
                              choices=Status.choices, default=Status.PENDENTE)
    data_solicitacao = models.DateTimeField('Data da solicitação', auto_now_add=True)

    class Meta:
        verbose_name = 'Solicitação de acesso MV'
        verbose_name_plural = 'Solicitações de acesso MV'
        ordering = ['status', '-data_solicitacao']

    def __str__(self):
        return f'{self.nome_completo} — {self.get_status_display()}'


class Escala(models.Model):
    class Categoria(models.TextChoices):
        MEDICA = 'MEDICA', 'Escala Médica'
        MULTIDISCIPLINAR = 'MULTI', 'Escala Multidisciplinar'
        ADMINISTRATIVO = 'ADMIN', 'Escala Administrativa'
        TI = 'TI', 'Escala de TI'

    colaborador = models.ForeignKey(
        Colaborador, verbose_name='Colaborador',
        on_delete=models.CASCADE, related_name='escalas',
    )
    setor = models.ForeignKey(
        Setor, verbose_name='Setor',
        on_delete=models.CASCADE, related_name='escalas',
    )
    categoria = models.CharField(
        'Categoria', max_length=6, choices=Categoria.choices,
        default=Categoria.MULTIDISCIPLINAR, db_index=True,
    )
    data_inicio = models.DateTimeField('Início do plantão')
    data_fim = models.DateTimeField('Fim do plantão')

    class Meta:
        verbose_name = 'Escala'
        verbose_name_plural = 'Escalas'
        ordering = ['data_inicio']

    def __str__(self):
        return (f'{self.colaborador} — {self.setor} '
                f'({self.data_inicio:%d/%m %H:%M} às {self.data_fim:%d/%m %H:%M})')

    @property
    def ativa(self):
        """Indica se o plantão está em andamento neste momento."""
        agora = timezone.now()
        return self.data_inicio <= agora <= self.data_fim


class Sugestao(models.Model):
    nome_remetente = models.CharField('Nome (opcional)', max_length=150, blank=True, null=True)
    setor = models.CharField('Setor', max_length=100, blank=True)
    email = models.EmailField(
        'E-mail (opcional)', blank=True,
        help_text='Só é usado para dar retorno sobre a sugestão, se informado.',
    )
    mensagem = models.TextField('Mensagem')
    data_envio = models.DateTimeField('Data de envio', auto_now_add=True)

    class Meta:
        verbose_name = 'Sugestão'
        verbose_name_plural = 'Sugestões'
        ordering = ['-data_envio']

    def __str__(self):
        remetente = self.nome_remetente or 'Anônimo'
        return f'{remetente} — {self.data_envio:%d/%m/%Y %H:%M}'


class Ramal(models.Model):
    setor = models.CharField('Setor', max_length=100)
    nome_contato = models.CharField('Nome / Local', max_length=150)
    numero = models.CharField('Número do ramal', max_length=20)
    is_urgencia = models.BooleanField(
        'Ramal de urgência', default=False,
        help_text='Ramais críticos são destacados em vermelho no portal.',
    )
    status = models.CharField('Status de aprovação', max_length=10,
                              choices=StatusAprovacao.choices,
                              default=StatusAprovacao.PENDENTE, db_index=True)
    solicitante = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Solicitante',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ramais_enviados',
    )

    class Meta:
        verbose_name = 'Ramal'
        verbose_name_plural = 'Ramais'
        ordering = ['-is_urgencia', 'setor', 'nome_contato']

    def __str__(self):
        return f'{self.setor} — {self.numero}'


class Documento(models.Model):
    class Categoria(models.TextChoices):
        POP = 'POP', 'POP'
        PROTOCOLO = 'PROTOCOLO', 'Protocolo'
        TERMO = 'TERMO', 'Termo'
        FLUXOGRAMA = 'FLUXOGRAMA', 'Fluxograma'
        OUTRO = 'OUTRO', 'Outro'

    titulo = models.CharField('Título', max_length=200)
    categoria = models.CharField('Categoria', max_length=20,
                                 choices=Categoria.choices, default=Categoria.POP)
    setor_destino = models.ForeignKey(
        Setor, verbose_name='Setor de destino',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='documentos',
        help_text='Em branco = documento GERAL (todos os setores).',
    )
    arquivo = models.FileField('Arquivo (PDF)', upload_to='documentos/')
    data_atualizacao = models.DateTimeField('Data de atualização', auto_now=True)
    status = models.CharField('Status de aprovação', max_length=10,
                              choices=StatusAprovacao.choices,
                              default=StatusAprovacao.PENDENTE, db_index=True)
    solicitante = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Solicitante',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='documentos_enviados',
    )
    oculto = models.BooleanField(
        'Oculto da listagem pública', default=False,
        help_text='Some da listagem pública sem apagar o documento nem seu histórico.',
    )
    versao = models.PositiveIntegerField('Versão', default=1)
    exclusao_solicitada = models.BooleanField('Exclusão solicitada', default=False)
    exclusao_solicitada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Exclusão solicitada por',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='documentos_exclusao_solicitada',
    )

    class Meta:
        verbose_name = 'Documento'
        verbose_name_plural = 'Documentos'
        ordering = ['categoria', 'titulo']

    def __str__(self):
        return f'{self.get_categoria_display()} — {self.titulo}'


class DocumentoVersaoAnterior(models.Model):
    """Arquivo substituído ao enviar uma nova versão de um Documento."""

    documento = models.ForeignKey(
        Documento, verbose_name='Documento', on_delete=models.CASCADE,
        related_name='versoes_anteriores',
    )
    versao = models.PositiveIntegerField('Versão')
    arquivo = models.FileField('Arquivo', upload_to='documentos/versoes/')
    data_substituicao = models.DateTimeField('Data da substituição', auto_now_add=True)
    substituido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Substituído por',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='+',
    )

    class Meta:
        verbose_name = 'Versão anterior de documento'
        verbose_name_plural = 'Versões anteriores de documentos'
        ordering = ['-versao']

    def __str__(self):
        return f'{self.documento.titulo} — v{self.versao}'


class Treinamento(models.Model):
    class Categoria(models.TextChoices):
        FARMACIA = 'FARMACIA', 'Farmácia'
        MEDICOS = 'MEDICOS', 'Médicos'
        ENFERMEIROS = 'ENFERMEIROS', 'Enfermeiros'
        TECNICOS = 'TECNICOS', 'Técnicos'
        GESTAO = 'GESTAO', 'Gestão'
        OPERACIONAIS = 'OPERACIONAIS', 'Operacionais'
        TI = 'TI', 'TI'
        MULTIDISCIPLINAR = 'MULTIDISCIPLINAR', 'Multidisciplinar'

    titulo = models.CharField('Título', max_length=200)
    categoria = models.CharField(
        'Categoria', max_length=20, choices=Categoria.choices,
        default=Categoria.MULTIDISCIPLINAR, db_index=True,
        help_text='Biblioteca de conteúdo em que o vídeo será publicado.',
    )
    setor = models.ForeignKey(
        Setor, verbose_name='Setor (opcional)',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='treinamentos',
        help_text='Vínculo opcional com um setor específico, além da categoria.',
    )
    descricao = models.TextField('Descrição')
    arquivo = models.FileField(
        'Arquivo de vídeo', upload_to='treinamentos/',
        validators=[
            FileExtensionValidator(['mp4', 'webm'],
                                   'Envie apenas vídeos nos formatos MP4 ou WebM.'),
            validar_tamanho_video,
        ],
        help_text=f'MP4 ou WebM, no máximo {LIMITE_VIDEO_MB} MB.',
    )
    data_publicacao = models.DateTimeField('Data de publicação', auto_now_add=True)
    status = models.CharField('Status de aprovação', max_length=10,
                              choices=StatusAprovacao.choices,
                              default=StatusAprovacao.PENDENTE, db_index=True)
    solicitante = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Solicitante',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='treinamentos_enviados',
    )
    oculto = models.BooleanField(
        'Oculto da listagem pública', default=False,
        help_text='Some da listagem pública sem apagar o vídeo nem seu histórico.',
    )
    versao = models.PositiveIntegerField('Versão', default=1)
    exclusao_solicitada = models.BooleanField('Exclusão solicitada', default=False)
    exclusao_solicitada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Exclusão solicitada por',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='treinamentos_exclusao_solicitada',
    )

    class Meta:
        verbose_name = 'Treinamento'
        verbose_name_plural = 'Treinamentos'
        ordering = ['-data_publicacao']

    def __str__(self):
        return self.titulo


class TreinamentoVersaoAnterior(models.Model):
    """Arquivo substituído ao enviar uma nova versão de um Treinamento."""

    treinamento = models.ForeignKey(
        Treinamento, verbose_name='Treinamento', on_delete=models.CASCADE,
        related_name='versoes_anteriores',
    )
    versao = models.PositiveIntegerField('Versão')
    arquivo = models.FileField('Arquivo', upload_to='treinamentos/versoes/')
    data_substituicao = models.DateTimeField('Data da substituição', auto_now_add=True)
    substituido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Substituído por',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='+',
    )

    class Meta:
        verbose_name = 'Versão anterior de treinamento'
        verbose_name_plural = 'Versões anteriores de treinamentos'
        ordering = ['-versao']

    def __str__(self):
        return f'{self.treinamento.titulo} — v{self.versao}'


class FerramentaTI(models.Model):
    """Instaladores e programas de uso interno da equipe de TI.

    Sem fluxo de aprovação: conteúdo restrito ao grupo TI, que já é
    responsável por ele — visível e gerenciável apenas por quem tem acesso.
    """

    nome = models.CharField('Nome', max_length=150)
    descricao = models.TextField('Descrição', blank=True)
    versao = models.CharField('Versão', max_length=30, blank=True)
    arquivo = models.FileField('Arquivo', upload_to='ti_ferramentas/')
    data_atualizacao = models.DateTimeField('Data de atualização', auto_now=True)
    enviado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Enviado por',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ferramentas_ti_enviadas',
    )

    class Meta:
        verbose_name = 'Ferramenta de TI'
        verbose_name_plural = 'Ferramentas de TI'
        ordering = ['nome']

    def __str__(self):
        return f'{self.nome} ({self.versao})' if self.versao else self.nome


class Notificacao(models.Model):
    destinatario = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='Destinatário',
        on_delete=models.CASCADE, related_name='notificacoes',
    )
    mensagem = models.CharField('Mensagem', max_length=255)
    lida = models.BooleanField('Lida', default=False, db_index=True)
    data_criacao = models.DateTimeField('Data de criação', auto_now_add=True)

    class Meta:
        verbose_name = 'Notificação'
        verbose_name_plural = 'Notificações'
        ordering = ['-data_criacao']

    def __str__(self):
        return f'{self.destinatario} — {self.mensagem[:50]}'


class MensagemOuvidoria(models.Model):
    """Manifestação anônima da ouvidoria — sem qualquer vínculo com usuário."""

    class Tipologia(models.TextChoices):
        RECLAMACAO = 'RECLAMACAO', 'Reclamação'
        ELOGIO = 'ELOGIO', 'Elogio'
        SUGESTAO = 'SUGESTAO', 'Sugestão'

    class Prioridade(models.TextChoices):
        BAIXA = 'BAIXA', 'Baixa'
        MEDIA = 'MEDIA', 'Média'
        ALTA = 'ALTA', 'Alta'

    tipologia = models.CharField('Tipologia', max_length=12,
                                 choices=Tipologia.choices)
    setor_relacionado = models.ForeignKey(
        Setor, verbose_name='Setor relacionado',
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name='mensagens_ouvidoria',
    )
    prioridade = models.CharField('Prioridade', max_length=6,
                                  choices=Prioridade.choices,
                                  default=Prioridade.MEDIA)
    email = models.EmailField(
        'E-mail (opcional, para retorno)', blank=True,
        help_text='Deixe em branco para manter a manifestação totalmente anônima.',
    )
    mensagem = models.TextField('Mensagem')
    data_envio = models.DateTimeField('Data de envio', auto_now_add=True)

    class Meta:
        verbose_name = 'Mensagem da ouvidoria'
        verbose_name_plural = 'Mensagens da ouvidoria'
        ordering = ['-data_envio']

    def __str__(self):
        return f'{self.get_tipologia_display()} ({self.get_prioridade_display()}) — {self.data_envio:%d/%m/%Y}'
