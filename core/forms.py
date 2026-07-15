from django import forms

from .models import (Colaborador, Documento, Escala, MensagemOuvidoria,
                     Postagem, Setor, Treinamento)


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
    conselho = forms.CharField(label='Conselho (CRM, COREN...)', max_length=30, required=False)
    numero_conselho = forms.CharField(label='Número do conselho', max_length=30, required=False)
    especialidade = forms.CharField(label='Especialidade', max_length=100, required=False)
    telefone = forms.CharField(label='Telefone', max_length=20, required=False)
    email = forms.EmailField(label='E-mail', required=False)
    cns = forms.CharField(label='CNS (Cartão Nacional de Saúde)', max_length=20, required=False)

    CAMPOS_MV = ['nome_completo', 'cpf', 'conselho', 'numero_conselho',
                 'especialidade', 'telefone', 'email', 'cns']

    class Meta:
        model = Colaborador
        fields = ['nome', 'data_nascimento', 'setor']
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
    """Movimentação de um funcionário para outro setor."""

    colaborador = forms.ModelChoiceField(
        label='Funcionário', queryset=Colaborador.objects.select_related('setor'),
    )
    setor = forms.ModelChoiceField(label='Novo setor', queryset=Setor.objects.all())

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
        if colaborador and setor and colaborador.setor_id == setor.pk:
            self.add_error('setor', 'O funcionário já está lotado neste setor.')
        return dados


class EscalaForm(forms.ModelForm):
    class Meta:
        model = Escala
        fields = ['colaborador', 'setor', 'data_inicio', 'data_fim']
        widgets = {
            'data_inicio': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'data_fim': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }

    def __init__(self, *args, setor_gestor=None, **kwargs):
        super().__init__(*args, **kwargs)
        if setor_gestor is not None:
            # Gestor só escala funcionários e turnos do próprio setor.
            self.fields['colaborador'].queryset = (
                Colaborador.objects.filter(setor=setor_gestor)
            )
            self.fields['setor'].queryset = Setor.objects.filter(pk=setor_gestor.pk)
            self.fields['setor'].initial = setor_gestor
        _estilizar(self.fields)

    def clean(self):
        dados = super().clean()
        inicio, fim = dados.get('data_inicio'), dados.get('data_fim')
        if inicio and fim and fim <= inicio:
            self.add_error('data_fim', 'O fim do plantão deve ser depois do início.')
        return dados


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


class DocumentoForm(forms.ModelForm):
    class Meta:
        model = Documento
        fields = ['titulo', 'categoria', 'arquivo']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilizar(self.fields)


class TreinamentoForm(forms.ModelForm):
    class Meta:
        model = Treinamento
        fields = ['titulo', 'setor', 'descricao', 'arquivo']
        widgets = {
            'descricao': forms.Textarea(attrs={'rows': 3}),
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


class OuvidoriaForm(forms.ModelForm):
    """Manifestação anônima — nenhum dado do usuário é coletado."""

    class Meta:
        model = MensagemOuvidoria
        fields = ['tipologia', 'setor_relacionado', 'prioridade', 'mensagem']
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
