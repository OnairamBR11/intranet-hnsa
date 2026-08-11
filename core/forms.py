import calendar
from datetime import date, datetime, time, timedelta

from django import forms
from django.utils import timezone

from .models import (Colaborador, Documento, Escala, FerramentaTI, FotoEquipe,
                     MensagemOuvidoria, PaginaSobre, Postagem, Setor,
                     SolicitacaoAcessoMV, TransferenciaSetor, Treinamento)


def _estilizar(campos):
    """Aplica as classes visuais do portal aos widgets dos formulários."""
    for campo in campos.values():
        widget = campo.widget
        if isinstance(widget, (forms.Select, forms.SelectMultiple)):
            widget.attrs.setdefault('class', 'form-select input')
        elif isinstance(widget, forms.CheckboxInput):
            widget.attrs.setdefault('class', 'form-check-input')
        elif not isinstance(widget, forms.FileInput):
            widget.attrs.setdefault('class', 'input')
        else:
            widget.attrs.setdefault('class', 'form-control input')


class ColaboradorForm(forms.ModelForm):
    """Cadastro de funcionário, com solicitação opcional de acesso ao MV."""

    requer_acesso_mv = forms.BooleanField(
        label='Requer acesso ao sistema MV?', required=False,
    )
    # Campos exigidos apenas quando o acesso ao MV é solicitado
    nome_completo = forms.CharField(label='Nome completo', max_length=200, required=False)
    cpf = forms.CharField(label='CPF', max_length=14, required=False)
    conselho = forms.ChoiceField(
        label='Conselho', required=False,
        choices=[('', 'Selecione...')] + list(SolicitacaoAcessoMV.Conselho.choices),
    )
    numero_conselho = forms.CharField(label='Número do conselho', max_length=30, required=False)
    especialidade = forms.CharField(label='Especialidade', max_length=100, required=False)
    telefone = forms.CharField(label='Telefone', max_length=20, required=False)
    email = forms.EmailField(label='E-mail', required=False)
    cns = forms.CharField(label='CNS (Cartão Nacional de Saúde)', max_length=20, required=False)

    CAMPOS_MV = ['nome_completo', 'cpf', 'conselho', 'numero_conselho',
                 'especialidade', 'telefone', 'email', 'cns']

    class Meta:
        model = Colaborador
        fields = ['nome', 'cargo', 'data_nascimento', 'setor']
        widgets = {
            'data_nascimento': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, setor_gestor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['setor'].required = True
        self.fields['data_nascimento'].required = True
        if setor_gestor is not None:
            # Gestor com escopo rígido: só cadastra no próprio setor.
            self.fields['setor'].queryset = Setor.objects.filter(pk=setor_gestor.pk)
            self.fields['setor'].initial = setor_gestor
        _estilizar(self.fields)

    def clean(self):
        dados = super().clean()
        if dados.get('requer_acesso_mv'):
            for nome_campo in self.CAMPOS_MV:
                if not dados.get(nome_campo):
                    self.add_error(
                        nome_campo,
                        'Obrigatório quando o acesso ao sistema MV é solicitado.',
                    )
        return dados


class MovimentacaoForm(forms.Form):
    """Solicitação de transferência de funcionário para outro setor.

    A mudança só se concretiza quando o gestor do setor de destino aceita.
    """

    colaborador = forms.ModelChoiceField(
        label='Funcionário', queryset=Colaborador.objects.select_related('setor'),
    )
    setor = forms.ModelChoiceField(label='Setor de destino', queryset=Setor.objects.all())

    def __init__(self, *args, setor_gestor=None, **kwargs):
        super().__init__(*args, **kwargs)
        if setor_gestor is not None:
            # Gestor só movimenta funcionários do próprio setor.
            self.fields['colaborador'].queryset = (
                Colaborador.objects.filter(setor=setor_gestor).select_related('setor')
            )
        _estilizar(self.fields)

    def clean(self):
        dados = super().clean()
        colaborador = dados.get('colaborador')
        setor = dados.get('setor')
        if colaborador and setor:
            if colaborador.setor_id == setor.pk:
                self.add_error('setor', 'O funcionário já está lotado neste setor.')
            elif TransferenciaSetor.objects.filter(
                    colaborador=colaborador,
                    status=TransferenciaSetor.Status.PENDENTE).exists():
                self.add_error(
                    'colaborador',
                    'Já existe uma transferência pendente para este funcionário. '
                    'Aguarde a decisão do setor de destino.',
                )
        return dados


class EscalaAutomaticaForm(forms.Form):
    """Geração automática de escalas: ciclos 12x36/12x60 ou dias específicos."""

    TIPO_12X36 = '12X36'
    TIPO_12X60 = '12X60'
    TIPO_DEMANDA = 'DEMANDA'
    TIPO_DIARISTA = 'DIARISTA'
    TIPOS = (
        (TIPO_12X36, '12x36 (trabalha 12h, folga 36h)'),
        (TIPO_12X60, '12x60 (trabalha 12h, folga 60h)'),
        (TIPO_DEMANDA, 'Sob demanda / dias específicos'),
        (TIPO_DIARISTA, 'Diarista (seg. a sex., 08h às 17h)'),
    )
    TURNOS = (
        ('DIURNO', 'Diurno (07h às 19h)'),
        ('NOTURNO', 'Noturno (19h às 07h)'),
    )
    # Intervalo entre inícios de plantão: 12h + folga
    CICLO_DIAS = {TIPO_12X36: 2, TIPO_12X60: 3}

    colaborador = forms.ModelChoiceField(
        label='Funcionário', queryset=Colaborador.objects.select_related('setor'),
    )
    setor = forms.ModelChoiceField(label='Setor do plantão', queryset=Setor.objects.all())
    categoria = forms.ChoiceField(label='Categoria da escala',
                                  choices=Escala.Categoria.choices)
    tipo = forms.ChoiceField(label='Tipo de escala', choices=TIPOS)
    turno = forms.ChoiceField(label='Turno', choices=TURNOS)
    data_inicial = forms.DateField(
        label='Data inicial', required=False,
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    mes_referencia = forms.CharField(
        label='Mês/Ano', required=False,
        widget=forms.DateInput(attrs={'type': 'month'}),
        help_text='A escala é gerada da data inicial até o fim deste mês.',
    )
    datas_especificas = forms.CharField(
        label='Datas escolhidas', required=False,
        widget=forms.HiddenInput(),
    )

    def __init__(self, *args, setor_gestor=None, **kwargs):
        super().__init__(*args, **kwargs)
        if setor_gestor is not None:
            # Gestor só escala funcionários e turnos do próprio setor.
            self.fields['colaborador'].queryset = (
                Colaborador.objects.filter(setor=setor_gestor).select_related('setor')
            )
            self.fields['setor'].queryset = Setor.objects.filter(pk=setor_gestor.pk)
            self.fields['setor'].initial = setor_gestor
        _estilizar(self.fields)

    def clean(self):
        dados = super().clean()
        tipo = dados.get('tipo')

        # Escala Médica é exclusiva para médicos; as demais categorias
        # (Multidisciplinar, Administrativa, TI) são para os demais profissionais.
        colaborador = dados.get('colaborador')
        categoria = dados.get('categoria')
        if colaborador and categoria:
            if categoria == Escala.Categoria.MEDICA and not colaborador.eh_medico:
                self.add_error(
                    'categoria',
                    f'A Escala Médica é exclusiva para médicos — o cargo de '
                    f'"{colaborador.nome}" é "{colaborador.cargo or "não informado"}".',
                )
            elif categoria != Escala.Categoria.MEDICA and colaborador.eh_medico:
                self.add_error(
                    'categoria',
                    'Médicos devem ser escalados na Escala Médica.',
                )

        if tipo in self.CICLO_DIAS or tipo == self.TIPO_DIARISTA:
            data_inicial = dados.get('data_inicial')
            mes_texto = (dados.get('mes_referencia') or '').strip()
            if not data_inicial:
                self.add_error('data_inicial', 'Informe a data do primeiro plantão.')
            if not mes_texto:
                self.add_error('mes_referencia', 'Informe o mês/ano da escala.')
            elif data_inicial:
                try:
                    ano, mes = (int(p) for p in mes_texto.split('-')[:2])
                    date(ano, mes, 1)
                except (ValueError, TypeError):
                    self.add_error('mes_referencia', 'Use o formato AAAA-MM.')
                else:
                    if (data_inicial.year, data_inicial.month) != (ano, mes):
                        self.add_error(
                            'data_inicial',
                            'A data inicial precisa estar dentro do mês/ano escolhido.',
                        )
                    dados['ano'], dados['mes'] = ano, mes

        elif tipo == self.TIPO_DEMANDA:
            texto = (dados.get('datas_especificas') or '').strip()
            datas = []
            for pedaco in filter(None, (p.strip() for p in texto.split(','))):
                try:
                    datas.append(date.fromisoformat(pedaco))
                except ValueError:
                    self.add_error('datas_especificas', f'Data inválida: {pedaco}.')
                    break
            if not datas and not self.errors.get('datas_especificas'):
                self.add_error('datas_especificas',
                               'Adicione pelo menos um dia de plantão.')
            dados['lista_datas'] = sorted(set(datas))

        return dados

    def _janela_do_turno(self, dia):
        """Início e fim do plantão de 12h no dia informado."""
        hora_inicio = time(7, 0) if self.cleaned_data['turno'] == 'DIURNO' else time(19, 0)
        tz = timezone.get_current_timezone()
        inicio = datetime.combine(dia, hora_inicio, tzinfo=tz)
        return inicio, inicio + timedelta(hours=12)

    def _janela_diarista(self, dia):
        """Diarista: turno comercial fixo, 08h às 17h — o campo turno é ignorado."""
        tz = timezone.get_current_timezone()
        inicio = datetime.combine(dia, time(8, 0), tzinfo=tz)
        return inicio, inicio + timedelta(hours=9)

    def gerar_escalas(self):
        """Monta (sem salvar) a lista de Escalas conforme o tipo escolhido."""
        dados = self.cleaned_data
        tipo = dados['tipo']

        if tipo in self.CICLO_DIAS:
            passo = timedelta(days=self.CICLO_DIAS[tipo])
            ultimo_dia = date(dados['ano'], dados['mes'],
                              calendar.monthrange(dados['ano'], dados['mes'])[1])
            dias, dia = [], dados['data_inicial']
            while dia <= ultimo_dia:
                dias.append(dia)
                dia += passo
            janela = self._janela_do_turno
        elif tipo == self.TIPO_DIARISTA:
            ultimo_dia = date(dados['ano'], dados['mes'],
                              calendar.monthrange(dados['ano'], dados['mes'])[1])
            dias, dia = [], dados['data_inicial']
            while dia <= ultimo_dia:
                if dia.weekday() < 5:  # segunda(0) a sexta(4)
                    dias.append(dia)
                dia += timedelta(days=1)
            janela = self._janela_diarista
        else:
            dias = dados['lista_datas']
            janela = self._janela_do_turno

        escalas = []
        for dia in dias:
            inicio, fim = janela(dia)
            escalas.append(Escala(
                colaborador=dados['colaborador'], setor=dados['setor'],
                categoria=dados['categoria'],
                data_inicio=inicio, data_fim=fim,
            ))
        return escalas


class PostagemGestorForm(forms.ModelForm):
    """Sugestão de postagem enviada pelo gestor — entra com aprovação pendente."""

    class Meta:
        model = Postagem
        fields = ['titulo', 'imagem', 'resumo', 'conteudo']
        widgets = {
            'resumo': forms.Textarea(attrs={'rows': 3}),
            'conteudo': forms.Textarea(attrs={'rows': 6}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilizar(self.fields)


class FotoEquipeForm(forms.ModelForm):
    """Foto enviada pelo gestor para o carrossel de equipe da Home."""

    class Meta:
        model = FotoEquipe
        fields = ['legenda', 'imagem']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilizar(self.fields)


class DocumentoForm(forms.ModelForm):
    class Meta:
        model = Documento
        fields = ['titulo', 'categoria', 'setor_destino', 'arquivo']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['setor_destino'].empty_label = 'GERAL (todos os setores)'
        _estilizar(self.fields)


class TreinamentoForm(forms.ModelForm):
    class Meta:
        model = Treinamento
        fields = ['titulo', 'categoria', 'setor', 'descricao', 'arquivo']
        widgets = {
            'descricao': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['setor'].required = False
        self.fields['setor'].empty_label = 'Nenhum (só a categoria)'
        _estilizar(self.fields)


class DocumentoNovaVersaoForm(forms.ModelForm):
    """Só o arquivo — reaproveita os validators do campo para a nova versão."""

    class Meta:
        model = Documento
        fields = ['arquivo']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilizar(self.fields)


class TreinamentoNovaVersaoForm(forms.ModelForm):
    """Só o arquivo — reaproveita os validators do campo para a nova versão."""

    class Meta:
        model = Treinamento
        fields = ['arquivo']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilizar(self.fields)


class FerramentaTIForm(forms.ModelForm):
    """Upload de instaladores/programas de uso interno da equipe de TI."""

    class Meta:
        model = FerramentaTI
        fields = ['nome', 'descricao', 'versao', 'arquivo']
        widgets = {
            'descricao': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilizar(self.fields)


class ImportacaoColaboradoresForm(forms.Form):
    """Upload de planilha (CSV ou XLSX) para importação em lote."""

    arquivo = forms.FileField(
        label='Planilha de colaboradores',
        help_text='CSV ou XLSX seguindo o template. Colunas: nome, '
                  'data_nascimento (DD/MM/AAAA), setor.',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilizar(self.fields)

    def clean_arquivo(self):
        arquivo = self.cleaned_data['arquivo']
        if not arquivo.name.lower().endswith(('.csv', '.xlsx')):
            raise forms.ValidationError('Envie um arquivo .csv ou .xlsx.')
        return arquivo


class CompletarColaboradorForm(forms.Form):
    """Preenchimento manual dos dados faltantes de um cadastro importado."""

    data_nascimento = forms.DateField(
        label='Data de nascimento',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'input'}),
    )
    cargo = forms.CharField(
        label='Cargo', max_length=100,
        widget=forms.TextInput(attrs={'class': 'input', 'placeholder': 'Cargo'}),
    )


class OuvidoriaForm(forms.ModelForm):
    """Manifestação anônima — e-mail é opcional e só serve para dar retorno."""

    class Meta:
        model = MensagemOuvidoria
        fields = ['tipologia', 'setor_relacionado', 'prioridade', 'email', 'mensagem']
        widgets = {
            'mensagem': forms.Textarea(attrs={
                'rows': 5,
                'placeholder': 'Descreva sua manifestação. Não inclua dados '
                               'que possam identificá-lo, se preferir manter o anonimato.',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['setor_relacionado'].empty_label = 'Não sei / não se aplica'
        _estilizar(self.fields)


class PaginaSobreForm(forms.ModelForm):
    class Meta:
        model = PaginaSobre
        fields = [
            'hero_titulo', 'hero_texto', 'hero_imagem',
            'historia_texto', 'historia_imagem',
            'missao', 'visao', 'valores',
            'oss_texto', 'oss_imagem',
        ]
        widgets = {
            'hero_texto': forms.Textarea(attrs={'rows': 3}),
            'historia_texto': forms.Textarea(attrs={'rows': 6}),
            'missao': forms.Textarea(attrs={'rows': 2}),
            'visao': forms.Textarea(attrs={'rows': 2}),
            'valores': forms.Textarea(attrs={'rows': 2}),
            'oss_texto': forms.Textarea(attrs={'rows': 5}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilizar(self.fields)
