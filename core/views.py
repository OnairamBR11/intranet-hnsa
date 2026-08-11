import csv
import io
from datetime import date, datetime, time, timedelta
from functools import wraps

from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import PermissionDenied
from django.db.models import Count, F, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import (ColaboradorForm, CompletarColaboradorForm,
                    DocumentoForm, DocumentoNovaVersaoForm,
                    EscalaAutomaticaForm, FerramentaTIForm, FotoEquipeForm,
                    ImportacaoColaboradoresForm, MovimentacaoForm,
                    OuvidoriaForm, PaginaSobreForm, PostagemGestorForm,
                    TreinamentoForm, TreinamentoNovaVersaoForm)
from .models import (Colaborador, Documento, DocumentoVersaoAnterior, Escala,
                     FerramentaTI, FotoEquipe, LinkRapido, Notificacao,
                     PaginaSobre, PerfilGestor, Postagem, Ramal, Setor,
                     SolicitacaoAcessoMV, StatusAprovacao, Sugestao,
                     TransferenciaSetor,
                     Treinamento, TreinamentoVersaoAnterior)


# ─────────────────────────────────────────────────────────────────────────────
# Permissões e escopo
# ─────────────────────────────────────────────────────────────────────────────

def eh_gestor(user):
    return user.is_authenticated and (
        user.is_superuser or user.groups.filter(name='Gestores').exists()
    )


def eh_ti(user):
    return user.is_superuser or user.groups.filter(name='TI').exists()


def gestor_required(view_func):
    """Exige login e vínculo ao grupo 'Gestores' (ou superusuário)."""
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not eh_gestor(request.user):
            raise PermissionDenied('Acesso restrito a gestores.')
        return view_func(request, *args, **kwargs)
    return wrapper


def superuser_required(view_func):
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied('Acesso restrito a administradores.')
        return view_func(request, *args, **kwargs)
    return wrapper


def ti_required(view_func):
    """Exige login e vínculo ao grupo 'TI' (ou superusuário)."""
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not eh_ti(request.user):
            raise PermissionDenied('Acesso restrito à equipe de TI.')
        return view_func(request, *args, **kwargs)
    return wrapper


def escopo_setor(request):
    """Escopo rígido do painel do gestor.

    Retorna None para superusuários (sem restrição), o Setor do perfil
    do gestor, ou False quando o gestor ainda não tem perfil vinculado.
    """
    if request.user.is_superuser:
        return None
    perfil = getattr(request.user, 'perfil_gestor', None)
    return perfil.setor if perfil else False


def destino_pos_login(user):
    if eh_ti(user):
        return '/admin/'
    if eh_gestor(user):
        return 'core:gestor'
    return 'core:home'


# ─────────────────────────────────────────────────────────────────────────────
# Autenticação
# ─────────────────────────────────────────────────────────────────────────────

def login_view(request):
    if request.user.is_authenticated:
        return redirect(destino_pos_login(request.user))

    form = AuthenticationForm(request, data=request.POST or None)
    for campo in form.fields.values():
        campo.widget.attrs.setdefault('class', 'input')

    if request.method == 'POST' and form.is_valid():
        auth_login(request, form.get_user())
        proximo = request.POST.get('next') or request.GET.get('next')
        if proximo and url_has_allowed_host_and_scheme(proximo, allowed_hosts={request.get_host()}):
            return redirect(proximo)
        return redirect(destino_pos_login(form.get_user()))

    return render(request, 'core/login.html', {'form': form})


@require_POST
def logout_view(request):
    auth_logout(request)
    messages.success(request, 'Você saiu do portal.')
    return redirect('core:home')


# ─────────────────────────────────────────────────────────────────────────────
# Página inicial (apenas resumos, carrossel e links rápidos)
# ─────────────────────────────────────────────────────────────────────────────

def _escalas_ativas():
    agora = timezone.now()
    return (Escala.objects
            .filter(data_inicio__lte=agora, data_fim__gte=agora)
            .select_related('colaborador', 'setor'))


def home(request):
    hoje = timezone.localdate()

    contexto = {
        'postagens': Postagem.objects.filter(
            ativo=True, status=Postagem.Status.APROVADA,
        ),
        'fotos_equipe': FotoEquipe.objects.filter(status=StatusAprovacao.APROVADO)[:12],
        'links_rapidos': LinkRapido.objects.all(),
        # Aniversariantes do mês atual cujo dia ainda não passou
        'aniversariantes': Colaborador.objects.filter(
            data_nascimento__month=hoje.month,
            data_nascimento__day__gte=hoje.day,
        ).select_related('setor').order_by('data_nascimento__day'),
        # Card de pesquisa rápida de ramais na home
        'ramais': Ramal.objects.filter(status=StatusAprovacao.APROVADO),
        'resumo': {
            'documentos': Documento.objects.filter(
                status=StatusAprovacao.APROVADO, oculto=False).count(),
            'ramais': Ramal.objects.filter(
                status=StatusAprovacao.APROVADO).count(),
            'treinamentos': Treinamento.objects.filter(
                status=StatusAprovacao.APROVADO, oculto=False).count(),
            'plantoes_agora': _escalas_ativas().count(),
        },
    }
    return render(request, 'core/home.html', contexto)


@require_POST
def enviar_sugestao(request):
    mensagem = request.POST.get('mensagem', '').strip()
    if mensagem:
        Sugestao.objects.create(
            nome_remetente=request.POST.get('nome_remetente', '').strip() or None,
            setor=request.POST.get('setor', '').strip(),
            email=request.POST.get('email', '').strip(),
            mensagem=mensagem,
        )
        messages.success(
            request,
            'Sugestão enviada! Obrigado por contribuir com a melhoria contínua.',
        )
    else:
        messages.error(request, 'Escreva sua sugestão antes de enviar.')
    return redirect('core:home')


@require_POST
def parabenizar_colaborador(request, pk):
    """Incrementa o contador de parabéns (gamificação dos aniversariantes)."""
    colaborador = get_object_or_404(Colaborador, pk=pk)
    Colaborador.objects.filter(pk=pk).update(parabens_count=F('parabens_count') + 1)
    colaborador.refresh_from_db(fields=['parabens_count'])
    return JsonResponse({'id': colaborador.pk, 'parabens': colaborador.parabens_count})


# ─────────────────────────────────────────────────────────────────────────────
# Páginas dedicadas (conteúdo desacoplado da home)
# ─────────────────────────────────────────────────────────────────────────────

def documentos_pagina(request):
    # Uma única consulta (com join em setor_destino) em vez de até duas
    # consultas por categoria — os documentos já vêm ordenados por
    # categoria (Documento.Meta.ordering), então o agrupamento é só Python.
    aprovados = (Documento.objects
                 .filter(status=StatusAprovacao.APROVADO, oculto=False)
                 .select_related('setor_destino'))
    por_categoria = {}
    for documento in aprovados:
        por_categoria.setdefault(documento.categoria, []).append(documento)
    documentos_por_categoria = [
        (rotulo, por_categoria[valor])
        for valor, rotulo in Documento.Categoria.choices
        if valor in por_categoria
    ]
    return render(request, 'core/documentos.html',
                  {'documentos_por_categoria': documentos_por_categoria})


def ramais_pagina(request):
    ramais = Ramal.objects.filter(status=StatusAprovacao.APROVADO)
    return render(request, 'core/ramais.html', {'ramais': ramais})


def plantoes_pagina(request):
    return render(request, 'core/plantoes.html', {
        'plantoes_agora': _escalas_ativas().order_by('setor__nome'),
        'categorias_escala': Escala.Categoria.choices,
    })


def api_escalas(request):
    """JSON de escalas.

    - Sem parâmetros (ou com start/end do FullCalendar): lista de eventos.
    - Com ?dia=AAAA-MM-DD: detalhe dos plantões daquele dia (painel lateral).
    - ?categoria=MEDICA|MULTI|ADMIN|TI restringe à categoria de escala informada.
    """
    categoria = request.GET.get('categoria')
    base = Escala.objects.all()
    if categoria in Escala.Categoria.values:
        base = base.filter(categoria=categoria)

    dia = request.GET.get('dia')
    if dia:
        try:
            data = date.fromisoformat(dia)
        except ValueError:
            return JsonResponse({'dia': dia, 'plantoes': []})
        tz = timezone.get_current_timezone()
        inicio_dia = datetime.combine(data, time.min, tzinfo=tz)
        fim_dia = datetime.combine(data, time.max, tzinfo=tz)
        escalas = (base
                   .filter(data_inicio__lte=fim_dia, data_fim__gte=inicio_dia)
                   .select_related('colaborador', 'setor')
                   .order_by('setor__nome', 'data_inicio'))
        plantoes = [{
            'colaborador': e.colaborador.nome,
            'setor': e.setor.nome,
            'inicio': timezone.localtime(e.data_inicio).strftime('%d/%m %H:%M'),
            'fim': timezone.localtime(e.data_fim).strftime('%d/%m %H:%M'),
            'ativa': e.ativa,
        } for e in escalas]
        return JsonResponse({'dia': dia, 'plantoes': plantoes})

    qs = base.select_related('colaborador', 'setor')
    inicio, fim = request.GET.get('start'), request.GET.get('end')
    try:
        if inicio and fim:
            dt_inicio = datetime.fromisoformat(inicio)
            dt_fim = datetime.fromisoformat(fim)
            tz = timezone.get_current_timezone()
            if timezone.is_naive(dt_inicio):
                dt_inicio = timezone.make_aware(dt_inicio, tz)
            if timezone.is_naive(dt_fim):
                dt_fim = timezone.make_aware(dt_fim, tz)
            qs = qs.filter(data_inicio__lt=dt_fim, data_fim__gt=dt_inicio)
    except ValueError:
        pass
    eventos = [{
        'id': e.pk,
        'title': f'{e.colaborador.nome} — {e.setor.nome}',
        'start': timezone.localtime(e.data_inicio).isoformat(),
        'end': timezone.localtime(e.data_fim).isoformat(),
    } for e in qs]
    return JsonResponse(eventos, safe=False)


def sobre(request):
    """Página institucional: história do hospital e a OSS mantenedora."""
    return render(request, 'core/sobre.html', {'pagina': PaginaSobre.carregar()})


@gestor_required
def sobre_editar(request):
    pagina = PaginaSobre.carregar()
    if request.method == 'POST':
        form = PaginaSobreForm(request.POST, request.FILES, instance=pagina)
        if form.is_valid():
            pagina = form.save(commit=False)
            pagina.atualizado_por = request.user
            pagina.save()
            messages.success(request, 'Página "Sobre" atualizada.')
            return redirect('core:sobre')
    else:
        form = PaginaSobreForm(instance=pagina)
    return render(request, 'core/sobre_editar.html', {'form': form})


def ouvidoria(request):
    """Ouvidoria anônima: nenhum vínculo com o usuário logado é gravado."""
    if request.method == 'POST':
        form = OuvidoriaForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                'Manifestação registrada anonimamente. Obrigado por contribuir.',
            )
            return redirect('core:ouvidoria')
    else:
        form = OuvidoriaForm()
    return render(request, 'core/ouvidoria.html', {'form': form})


# ─────────────────────────────────────────────────────────────────────────────
# Postagens, setores e treinamentos (público)
# ─────────────────────────────────────────────────────────────────────────────

def postagem_detalhe(request, pk):
    postagem = get_object_or_404(
        Postagem, pk=pk, ativo=True, status=Postagem.Status.APROVADA,
    )
    return render(request, 'core/postagem_detalhe.html', {'postagem': postagem})


def setores_lista(request):
    return render(request, 'core/setores.html', {'setores': Setor.objects.all()})


def setor_detalhe(request, pk):
    setor = get_object_or_404(Setor.objects.select_related('gestor'), pk=pk)
    return render(request, 'core/setor_detalhe.html', {
        'setor': setor,
        'colaboradores': setor.colaboradores.all(),
    })


def treinamentos_lista(request):
    """Bibliotecas de treinamento: um card por categoria que tenha vídeos
    publicados, com a contagem de vídeos da área."""
    totais = dict(Treinamento.objects
                  .filter(status=StatusAprovacao.APROVADO, oculto=False)
                  .values_list('categoria')
                  .annotate(total=Count('pk')))
    bibliotecas = [
        {'valor': valor, 'rotulo': rotulo, 'total': totais[valor]}
        for valor, rotulo in Treinamento.Categoria.choices
        if valor in totais
    ]
    return render(request, 'core/treinamentos.html', {
        'bibliotecas': bibliotecas,
    })


def treinamentos_categoria(request, categoria):
    """Vídeos de uma categoria em grade de miniaturas (4 por linha); o clique
    abre o vídeo expandido em um modal por cima da página."""
    rotulos = dict(Treinamento.Categoria.choices)
    if categoria not in rotulos:
        raise Http404('Categoria de treinamento inexistente.')
    treinamentos = (Treinamento.objects
                    .filter(status=StatusAprovacao.APROVADO, oculto=False,
                            categoria=categoria)
                    .select_related('setor'))
    return render(request, 'core/treinamentos_categoria.html', {
        'categoria': categoria,
        'categoria_rotulo': rotulos[categoria],
        'treinamentos': treinamentos,
    })


# ─────────────────────────────────────────────────────────────────────────────
# Ferramentas de TI (instaladores/programas — restrito ao grupo TI)
# ─────────────────────────────────────────────────────────────────────────────

@ti_required
def ti_ferramentas(request):
    ferramentas = FerramentaTI.objects.select_related('enviado_por')
    return render(request, 'core/ti_ferramentas.html', {
        'ferramentas': ferramentas,
        'form_ferramenta': FerramentaTIForm(),
    })


@ti_required
@require_POST
def ti_enviar_ferramenta(request):
    form = FerramentaTIForm(request.POST, request.FILES)
    if form.is_valid():
        ferramenta = form.save(commit=False)
        ferramenta.enviado_por = request.user
        ferramenta.save()
        messages.success(request, f'Ferramenta "{ferramenta.nome}" publicada.')
        return redirect('core:ti_ferramentas')
    ferramentas = FerramentaTI.objects.select_related('enviado_por')
    return render(request, 'core/ti_ferramentas.html', {
        'ferramentas': ferramentas,
        'form_ferramenta': form,
    })


# ─────────────────────────────────────────────────────────────────────────────
# Notificações (sininho)
# ─────────────────────────────────────────────────────────────────────────────

@login_required
@require_POST
def notificacoes_marcar_lidas(request):
    atualizadas = request.user.notificacoes.filter(lida=False).update(lida=True)
    return JsonResponse({'ok': True, 'marcadas': atualizadas})


# ─────────────────────────────────────────────────────────────────────────────
# Aprovações pendentes (governança — somente superusuários)
# ─────────────────────────────────────────────────────────────────────────────

MODELOS_APROVACAO = {
    'documento': Documento,
    'ramal': Ramal,
    'treinamento': Treinamento,
    'postagem': Postagem,
    'foto_equipe': FotoEquipe,
}

MODELOS_EXCLUSAO = {
    'documento_exclusao': Documento,
    'treinamento_exclusao': Treinamento,
}


def _transferencias_visiveis(request):
    """Transferências pendentes que o usuário pode decidir: superusuário vê
    todas; gestor vê as destinadas ao seu setor."""
    pendentes = (TransferenciaSetor.objects
                 .filter(status=TransferenciaSetor.Status.PENDENTE)
                 .select_related('colaborador', 'setor_origem',
                                 'setor_destino', 'solicitante'))
    if request.user.is_superuser:
        return pendentes
    perfil = getattr(request.user, 'perfil_gestor', None)
    if perfil is None:
        return pendentes.none()
    return pendentes.filter(setor_destino=perfil.setor)


@login_required
def aprovacoes(request):
    """Central de aprovações: conteúdo (superusuários) e transferências
    de setor (superusuários + gestor do setor de destino)."""
    if not (request.user.is_superuser or eh_gestor(request.user)):
        raise PermissionDenied('Acesso restrito a gestores e administradores.')

    contexto = {'transferencias_pendentes': _transferencias_visiveis(request)}
    if request.user.is_superuser:
        contexto.update({
            'documentos_pendentes': Documento.objects.filter(
                status=StatusAprovacao.PENDENTE).select_related('solicitante'),
            'ramais_pendentes': Ramal.objects.filter(
                status=StatusAprovacao.PENDENTE).select_related('solicitante'),
            'treinamentos_pendentes': Treinamento.objects.filter(
                status=StatusAprovacao.PENDENTE).select_related('solicitante', 'setor'),
            'postagens_pendentes': Postagem.objects.filter(
                status=Postagem.Status.PENDENTE).select_related('autor'),
            'fotos_equipe_pendentes': FotoEquipe.objects.filter(
                status=StatusAprovacao.PENDENTE).select_related('enviado_por'),
            'documentos_exclusao_pendente': Documento.objects.filter(
                exclusao_solicitada=True).select_related(
                    'setor_destino', 'exclusao_solicitada_por'),
            'treinamentos_exclusao_pendente': Treinamento.objects.filter(
                exclusao_solicitada=True).select_related(
                    'setor', 'exclusao_solicitada_por'),
        })
    # len() em vez de .count(): força a avaliação e preenche o cache do
    # queryset, que o template reaproveita ao iterar cada lista logo
    # depois — evita uma consulta COUNT redundante para cada uma.
    contexto['total_pendentes'] = sum(
        len(qs) for chave, qs in contexto.items() if chave != 'total_pendentes'
    )
    return render(request, 'core/aprovacoes.html', contexto)


def _decidir_transferencia(request, decisao):
    transferencia = get_object_or_404(
        TransferenciaSetor.objects.select_related('colaborador', 'setor_destino'),
        pk=request.POST.get('pk'), status=TransferenciaSetor.Status.PENDENTE,
    )
    perfil = getattr(request.user, 'perfil_gestor', None)
    pode_decidir = request.user.is_superuser or (
        perfil is not None and perfil.setor_id == transferencia.setor_destino_id
    )
    if not pode_decidir:
        raise PermissionDenied('Apenas o gestor do setor de destino pode decidir.')

    colaborador = transferencia.colaborador
    if decisao == 'APROVADO':
        transferencia.status = TransferenciaSetor.Status.ACEITO
        colaborador.setor = transferencia.setor_destino
        colaborador.save(update_fields=['setor'])
        resultado = 'aceita'
        icone = '✅'
    else:
        transferencia.status = TransferenciaSetor.Status.RECUSADO
        resultado = 'recusada'
        icone = '❌'
    transferencia.save(update_fields=['status'])

    if transferencia.solicitante:
        Notificacao.objects.create(
            destinatario=transferencia.solicitante,
            mensagem=(f'{icone} Transferência de "{colaborador.nome}" para '
                      f'"{transferencia.setor_destino}" foi {resultado}.'),
        )
    messages.success(
        request,
        f'Transferência de "{colaborador.nome}" {resultado}.',
    )
    return redirect('core:aprovacoes')


@login_required
@require_POST
def aprovacoes_decidir(request):
    tipo = request.POST.get('tipo')
    decisao = request.POST.get('decisao')
    if decisao not in ('APROVADO', 'REPROVADO'):
        messages.error(request, 'Solicitação de aprovação inválida.')
        return redirect('core:aprovacoes')

    if tipo == 'transferencia':
        return _decidir_transferencia(request, decisao)

    if tipo in MODELOS_EXCLUSAO:
        if not request.user.is_superuser:
            raise PermissionDenied('Acesso restrito a administradores.')
        modelo = MODELOS_EXCLUSAO[tipo]
        item = get_object_or_404(modelo, pk=request.POST.get('pk'), exclusao_solicitada=True)
        titulo = str(item)
        if decisao == 'APROVADO':
            item.delete()
            messages.success(
                request,
                f'{modelo._meta.verbose_name.capitalize()} "{titulo}" excluído definitivamente.',
            )
        else:
            item.exclusao_solicitada = False
            item.exclusao_solicitada_por = None
            item.save(update_fields=['exclusao_solicitada', 'exclusao_solicitada_por'])
            messages.success(
                request,
                f'Exclusão de "{titulo}" reprovada — o item permanece oculto até o '
                'gestor decidir reexibi-lo.',
            )
        return redirect('core:aprovacoes')

    # Conteúdo (documentos, ramais, treinamentos, postagens): só superusuários
    if not request.user.is_superuser:
        raise PermissionDenied('Acesso restrito a administradores.')
    modelo = MODELOS_APROVACAO.get(tipo)
    if not modelo:
        messages.error(request, 'Solicitação de aprovação inválida.')
        return redirect('core:aprovacoes')

    item = get_object_or_404(modelo, pk=request.POST.get('pk'))
    if modelo is Postagem:
        item.status = (Postagem.Status.APROVADA if decisao == 'APROVADO'
                       else Postagem.Status.REPROVADA)
    else:
        item.status = decisao
    item.save()  # o signal notifica o solicitante/autor

    verbo = 'aprovado' if decisao == 'APROVADO' else 'reprovado'
    messages.success(request, f'{modelo._meta.verbose_name.capitalize()} "{item}" {verbo}.')
    return redirect('core:aprovacoes')


# ─────────────────────────────────────────────────────────────────────────────
# Painel do Gestor
# ─────────────────────────────────────────────────────────────────────────────

def _forms_gestor(setor_gestor):
    return {
        'form_colaborador': ColaboradorForm(setor_gestor=setor_gestor),
        'form_movimentacao': MovimentacaoForm(setor_gestor=setor_gestor),
        'form_escala': EscalaAutomaticaForm(setor_gestor=setor_gestor),
        'form_postagem': PostagemGestorForm(),
        'form_documento': DocumentoForm(),
        'form_treinamento': TreinamentoForm(),
        'form_foto_equipe': FotoEquipeForm(),
        'form_importacao': ImportacaoColaboradoresForm(),
    }


def _colaboradores_do_escopo(escopo):
    if escopo is None:
        return Colaborador.objects.select_related('setor')
    return Colaborador.objects.filter(setor=escopo).select_related('setor')


@gestor_required
def gestor_painel(request, forms_com_erro=None, aba_ativa=None):
    escopo = escopo_setor(request)
    if escopo is False:
        return render(request, 'core/gestor.html', {'sem_perfil': True})

    agora = timezone.now()
    colaboradores = _colaboradores_do_escopo(escopo)
    escalas = Escala.objects.filter(data_fim__gte=agora)
    documentos_historico = Documento.objects.select_related('setor_destino')
    treinamentos_historico = Treinamento.objects.select_related('setor')
    if escopo is not None:
        escalas = escalas.filter(setor=escopo)
        documentos_historico = documentos_historico.filter(setor_destino=escopo)
        treinamentos_historico = treinamentos_historico.filter(setor=escopo)

    contexto = _forms_gestor(escopo)
    if forms_com_erro:
        contexto.update(forms_com_erro)
    contexto.update({
        'aba_ativa': aba_ativa or request.GET.get('aba', 'funcionarios'),
        'setor_gestor': escopo,
        'colaboradores_escopo': colaboradores,
        'colaboradores_incompletos': colaboradores.filter(
            Q(data_nascimento__isnull=True) | Q(cargo='')),
        'form_completar': CompletarColaboradorForm(),
        'escalas_futuras': escalas.select_related('colaborador', 'setor')[:10],
        'documentos_historico': documentos_historico,
        'treinamentos_historico': treinamentos_historico,
        'form_documento_versao': DocumentoNovaVersaoForm(),
        'form_treinamento_versao': TreinamentoNovaVersaoForm(),
        'postagens_pendentes': Postagem.objects.filter(
            status=Postagem.Status.PENDENTE)[:10],
        'acessos_mv_pendentes': SolicitacaoAcessoMV.objects.filter(
            status=SolicitacaoAcessoMV.Status.PENDENTE,
        ).count(),
    })
    return render(request, 'core/gestor.html', contexto)


def _exigir_escopo(request):
    """Retorna o escopo do gestor, ou None (superuser). PermissionDenied se
    o gestor não tem perfil vinculado a um setor."""
    escopo = escopo_setor(request)
    if escopo is False:
        raise PermissionDenied(
            'Seu usuário gestor ainda não está vinculado a um setor. '
            'Solicite à TI o cadastro do seu Perfil de Gestor.'
        )
    return escopo


@gestor_required
@require_POST
def gestor_cadastrar_funcionario(request):
    escopo = _exigir_escopo(request)
    form = ColaboradorForm(request.POST, setor_gestor=escopo)
    if form.is_valid():
        colaborador = form.save()
        if form.cleaned_data['requer_acesso_mv']:
            SolicitacaoAcessoMV.objects.create(
                colaborador=colaborador,
                nome_completo=form.cleaned_data['nome_completo'],
                data_nascimento=form.cleaned_data['data_nascimento'],
                cpf=form.cleaned_data['cpf'],
                conselho=form.cleaned_data['conselho'],
                numero_conselho=form.cleaned_data['numero_conselho'],
                especialidade=form.cleaned_data['especialidade'],
                telefone=form.cleaned_data['telefone'],
                email=form.cleaned_data['email'],
                cns=form.cleaned_data['cns'],
            )
            messages.success(
                request,
                f'Funcionário "{colaborador.nome}" cadastrado. A solicitação de '
                'acesso ao MV foi registrada e ficará pendente até a TI concluir.',
            )
        else:
            messages.success(request, f'Funcionário "{colaborador.nome}" cadastrado.')
        return redirect('core:gestor')
    return gestor_painel(request, {'form_colaborador': form}, 'funcionarios')


@gestor_required
@require_POST
def gestor_movimentar_funcionario(request):
    escopo = _exigir_escopo(request)
    form = MovimentacaoForm(request.POST, setor_gestor=escopo)
    if form.is_valid():
        colaborador = form.cleaned_data['colaborador']
        destino = form.cleaned_data['setor']
        # O setor NÃO muda agora: cria-se uma solicitação pendente que o
        # gestor do setor de destino precisa aceitar.
        transferencia = TransferenciaSetor.objects.create(
            colaborador=colaborador,
            setor_origem=colaborador.setor,
            setor_destino=destino,
            solicitante=request.user,
        )
        gestores_destino = set(
            perfil.user for perfil in
            PerfilGestor.objects.filter(setor=destino).select_related('user')
        )
        if destino.gestor:
            gestores_destino.add(destino.gestor)
        gestores_destino.discard(request.user)
        mensagem_notificacao = (
            f'🔁 Transferência solicitada: "{colaborador.nome}" '
            f'({colaborador.setor or "sem setor"} → {destino}). '
            'Avalie na tela de Aprovações.'
        )
        Notificacao.objects.bulk_create([
            Notificacao(destinatario=gestor_destino, mensagem=mensagem_notificacao)
            for gestor_destino in gestores_destino
        ])
        messages.success(
            request,
            f'Solicitação de transferência de "{colaborador.nome}" para '
            f'"{destino}" registrada. O gestor do setor de destino foi '
            'notificado e precisa aceitar para efetivar a mudança.',
        )
        return redirect('core:gestor')
    return gestor_painel(request, {'form_movimentacao': form}, 'movimentacao')


@gestor_required
@require_POST
def gestor_criar_escala(request):
    escopo = _exigir_escopo(request)
    form = EscalaAutomaticaForm(request.POST, setor_gestor=escopo)
    if form.is_valid():
        escalas = form.gerar_escalas()
        Escala.objects.bulk_create(escalas)
        rotulo_tipo = dict(EscalaAutomaticaForm.TIPOS)[form.cleaned_data['tipo']]
        messages.success(
            request,
            f'Escala {rotulo_tipo} criada para '
            f'"{form.cleaned_data["colaborador"]}": {len(escalas)} plantão(ões) '
            f'gerado(s) automaticamente.',
        )
        return redirect(f"{reverse('core:gestor')}?aba=escalas")
    return gestor_painel(request, {'form_escala': form}, 'escalas')


@gestor_required
@require_POST
def gestor_permutar_escala(request):
    """Permuta: troca o funcionário escalado entre dois plantões já
    cadastrados, mantendo data/hora/setor/categoria de cada um."""
    escopo = _exigir_escopo(request)
    escalas = Escala.objects.filter(data_fim__gte=timezone.now())
    if escopo is not None:
        escalas = escalas.filter(setor=escopo)

    pk_a = request.POST.get('escala_a')
    pk_b = request.POST.get('escala_b')
    if not pk_a or not pk_b or pk_a == pk_b:
        messages.error(request, 'Selecione dois plantões diferentes para permutar.')
        return redirect(f"{reverse('core:gestor')}?aba=escalas")

    escala_a = get_object_or_404(escalas, pk=pk_a)
    escala_b = get_object_or_404(escalas, pk=pk_b)
    escala_a.colaborador_id, escala_b.colaborador_id = (
        escala_b.colaborador_id, escala_a.colaborador_id,
    )
    Escala.objects.bulk_update([escala_a, escala_b], ['colaborador'])
    messages.success(
        request,
        f'Permuta realizada: "{escala_b.colaborador}" e "{escala_a.colaborador}" '
        f'trocaram de plantão.',
    )
    return redirect(f"{reverse('core:gestor')}?aba=escalas")


@gestor_required
@require_POST
def gestor_escala_remover(request, pk):
    """Remove um plantão da escala (ex.: escalado por engano, funcionário
    desligado, etc.)."""
    escopo = _exigir_escopo(request)
    escalas = Escala.objects.all()
    if escopo is not None:
        escalas = escalas.filter(setor=escopo)
    escala = get_object_or_404(escalas, pk=pk)
    descricao = str(escala)
    escala.delete()
    messages.success(request, f'Escala removida: {descricao}.')
    return redirect(f"{reverse('core:gestor')}?aba=escalas")


@gestor_required
@require_POST
def gestor_sugerir_postagem(request):
    form = PostagemGestorForm(request.POST, request.FILES)
    if form.is_valid():
        postagem = form.save(commit=False)
        postagem.status = Postagem.Status.PENDENTE
        postagem.autor = request.user
        postagem.save()
        messages.success(
            request,
            f'Postagem "{postagem.titulo}" enviada para aprovação. Você será '
            'notificado quando ela for avaliada.',
        )
        return redirect('core:gestor')
    return gestor_painel(request, {'form_postagem': form}, 'postagens')


@gestor_required
@require_POST
def gestor_enviar_foto_equipe(request):
    form = FotoEquipeForm(request.POST, request.FILES)
    if form.is_valid():
        foto = form.save(commit=False)
        foto.status = StatusAprovacao.PENDENTE
        foto.enviado_por = request.user
        foto.save()
        messages.success(
            request,
            'Foto enviada para aprovação. Ela aparecerá no carrossel da Home '
            'assim que for avaliada.',
        )
        return redirect('core:gestor')
    return gestor_painel(request, {'form_foto_equipe': form}, 'fotos_equipe')


@gestor_required
@require_POST
def gestor_enviar_documento(request):
    form = DocumentoForm(request.POST, request.FILES)
    if form.is_valid():
        documento = form.save(commit=False)
        documento.solicitante = request.user
        documento.status = StatusAprovacao.PENDENTE
        documento.save()
        messages.success(
            request,
            f'Documento "{documento.titulo}" enviado para aprovação. Você será '
            'notificado quando ele for avaliado.',
        )
        return redirect('core:gestor')
    return gestor_painel(request, {'form_documento': form}, 'documentos')


@gestor_required
@require_POST
def gestor_enviar_treinamento(request):
    form = TreinamentoForm(request.POST, request.FILES)
    if form.is_valid():
        treinamento = form.save(commit=False)
        treinamento.solicitante = request.user
        treinamento.status = StatusAprovacao.PENDENTE
        treinamento.save()
        messages.success(
            request,
            f'Treinamento "{treinamento.titulo}" enviado para aprovação. Você '
            'será notificado quando ele for avaliado.',
        )
        return redirect('core:gestor')
    return gestor_painel(request, {'form_treinamento': form}, 'treinamentos')


# ─────────────────────────────────────────────────────────────────────────────
# Ciclo de vida de Documentos e Treinamentos (ocultar / versionar / excluir)
# ─────────────────────────────────────────────────────────────────────────────

def _no_escopo_do_gestor(request, setor_id):
    """Superusuário gerencia tudo; gestor só o que é do próprio setor."""
    escopo = _exigir_escopo(request)
    return escopo is None or escopo.pk == setor_id


@gestor_required
@require_POST
def gestor_documento_ocultar(request, pk):
    documento = get_object_or_404(Documento, pk=pk)
    if not _no_escopo_do_gestor(request, documento.setor_destino_id):
        raise PermissionDenied('Este documento não é do seu setor.')
    documento.oculto = not documento.oculto
    documento.save(update_fields=['oculto'])
    messages.success(
        request,
        f'Documento "{documento.titulo}" {"ocultado" if documento.oculto else "reexibido"}.',
    )
    return redirect(f"{reverse('core:gestor')}?aba=documentos")


@gestor_required
@require_POST
def gestor_documento_nova_versao(request, pk):
    documento = get_object_or_404(Documento, pk=pk)
    if not _no_escopo_do_gestor(request, documento.setor_destino_id):
        raise PermissionDenied('Este documento não é do seu setor.')
    form = DocumentoNovaVersaoForm(request.POST, request.FILES)
    if form.is_valid():
        DocumentoVersaoAnterior.objects.create(
            documento=documento, versao=documento.versao,
            arquivo=documento.arquivo, substituido_por=request.user,
        )
        documento.arquivo = form.cleaned_data['arquivo']
        documento.versao += 1
        documento.save(update_fields=['arquivo', 'versao'])
        messages.success(
            request, f'Nova versão (v{documento.versao}) enviada para '
            f'"{documento.titulo}".',
        )
    else:
        messages.error(request, ' '.join(
            e for erros in form.errors.values() for e in erros))
    return redirect(f"{reverse('core:gestor')}?aba=documentos")


@gestor_required
@require_POST
def gestor_documento_solicitar_exclusao(request, pk):
    documento = get_object_or_404(Documento, pk=pk)
    if not _no_escopo_do_gestor(request, documento.setor_destino_id):
        raise PermissionDenied('Este documento não é do seu setor.')
    documento.exclusao_solicitada = True
    documento.exclusao_solicitada_por = request.user
    documento.oculto = True
    documento.save(update_fields=['exclusao_solicitada', 'exclusao_solicitada_por', 'oculto'])
    messages.success(
        request,
        f'Exclusão de "{documento.titulo}" solicitada — aguardando aprovação do administrador.',
    )
    return redirect(f"{reverse('core:gestor')}?aba=documentos")


@gestor_required
@require_POST
def gestor_documento_cancelar_exclusao(request, pk):
    documento = get_object_or_404(Documento, pk=pk)
    if not _no_escopo_do_gestor(request, documento.setor_destino_id):
        raise PermissionDenied('Este documento não é do seu setor.')
    documento.exclusao_solicitada = False
    documento.exclusao_solicitada_por = None
    documento.save(update_fields=['exclusao_solicitada', 'exclusao_solicitada_por'])
    messages.success(request, f'Solicitação de exclusão de "{documento.titulo}" cancelada.')
    return redirect(f"{reverse('core:gestor')}?aba=documentos")


@gestor_required
@require_POST
def gestor_treinamento_ocultar(request, pk):
    treinamento = get_object_or_404(Treinamento, pk=pk)
    if not _no_escopo_do_gestor(request, treinamento.setor_id):
        raise PermissionDenied('Este treinamento não é do seu setor.')
    treinamento.oculto = not treinamento.oculto
    treinamento.save(update_fields=['oculto'])
    messages.success(
        request,
        f'Treinamento "{treinamento.titulo}" {"ocultado" if treinamento.oculto else "reexibido"}.',
    )
    return redirect(f"{reverse('core:gestor')}?aba=treinamentos")


@gestor_required
@require_POST
def gestor_treinamento_nova_versao(request, pk):
    treinamento = get_object_or_404(Treinamento, pk=pk)
    if not _no_escopo_do_gestor(request, treinamento.setor_id):
        raise PermissionDenied('Este treinamento não é do seu setor.')
    form = TreinamentoNovaVersaoForm(request.POST, request.FILES)
    if form.is_valid():
        TreinamentoVersaoAnterior.objects.create(
            treinamento=treinamento, versao=treinamento.versao,
            arquivo=treinamento.arquivo, substituido_por=request.user,
        )
        treinamento.arquivo = form.cleaned_data['arquivo']
        treinamento.versao += 1
        treinamento.save(update_fields=['arquivo', 'versao'])
        messages.success(
            request, f'Nova versão (v{treinamento.versao}) enviada para '
            f'"{treinamento.titulo}".',
        )
    else:
        messages.error(request, ' '.join(
            e for erros in form.errors.values() for e in erros))
    return redirect(f"{reverse('core:gestor')}?aba=treinamentos")


@gestor_required
@require_POST
def gestor_treinamento_solicitar_exclusao(request, pk):
    treinamento = get_object_or_404(Treinamento, pk=pk)
    if not _no_escopo_do_gestor(request, treinamento.setor_id):
        raise PermissionDenied('Este treinamento não é do seu setor.')
    treinamento.exclusao_solicitada = True
    treinamento.exclusao_solicitada_por = request.user
    treinamento.oculto = True
    treinamento.save(update_fields=['exclusao_solicitada', 'exclusao_solicitada_por', 'oculto'])
    messages.success(
        request,
        f'Exclusão de "{treinamento.titulo}" solicitada — aguardando aprovação do administrador.',
    )
    return redirect(f"{reverse('core:gestor')}?aba=treinamentos")


@gestor_required
@require_POST
def gestor_treinamento_cancelar_exclusao(request, pk):
    treinamento = get_object_or_404(Treinamento, pk=pk)
    if not _no_escopo_do_gestor(request, treinamento.setor_id):
        raise PermissionDenied('Este treinamento não é do seu setor.')
    treinamento.exclusao_solicitada = False
    treinamento.exclusao_solicitada_por = None
    treinamento.save(update_fields=['exclusao_solicitada', 'exclusao_solicitada_por'])
    messages.success(request, f'Solicitação de exclusão de "{treinamento.titulo}" cancelada.')
    return redirect(f"{reverse('core:gestor')}?aba=treinamentos")


# ─────────────────────────────────────────────────────────────────────────────
# Importação em lote de colaboradores (CSV/XLSX)
# ─────────────────────────────────────────────────────────────────────────────

CABECALHO_IMPORTACAO = ['nome', 'data_nascimento', 'setor', 'cargo']


def _interpretar_data(valor):
    if valor in (None, ''):
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    for formato in ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y'):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    return None


def _linhas_da_planilha(arquivo):
    """Gera listas [nome, data_nascimento, setor, cargo] a partir de CSV/XLSX."""
    colunas = len(CABECALHO_IMPORTACAO)
    nome = arquivo.name.lower()
    if nome.endswith('.xlsx'):
        import openpyxl
        pasta = openpyxl.load_workbook(arquivo, read_only=True, data_only=True)
        try:
            for linha in pasta.active.iter_rows(min_row=2, values_only=True):
                valores = list(linha[:colunas])
                yield valores + [None] * (colunas - len(valores))
        finally:
            pasta.close()
    else:
        texto = arquivo.read().decode('utf-8-sig', errors='replace')
        primeira = texto.splitlines()[0] if texto.splitlines() else ''
        separador = ';' if primeira.count(';') >= primeira.count(',') else ','
        leitor = csv.reader(io.StringIO(texto), delimiter=separador)
        next(leitor, None)  # cabeçalho
        for linha in leitor:
            if any(str(c).strip() for c in linha):
                valores = [c.strip() for c in linha[:colunas]]
                yield valores + [None] * (colunas - len(valores))


@gestor_required
def gestor_template_importacao(request):
    """Gera o template XLSX vazio com os cabeçalhos corretos."""
    import openpyxl
    pasta = openpyxl.Workbook()
    aba = pasta.active
    aba.title = 'Colaboradores'
    aba.append(CABECALHO_IMPORTACAO)
    aba.column_dimensions['A'].width = 40
    aba.column_dimensions['B'].width = 20
    aba.column_dimensions['C'].width = 30
    aba.column_dimensions['D'].width = 30
    resposta = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    resposta['Content-Disposition'] = 'attachment; filename="template_colaboradores.xlsx"'
    pasta.save(resposta)
    return resposta


@gestor_required
@require_POST
def gestor_importar_colaboradores(request):
    escopo = _exigir_escopo(request)
    form = ImportacaoColaboradoresForm(request.POST, request.FILES)
    if not form.is_valid():
        return gestor_painel(request, {'form_importacao': form}, 'importacao')

    criados = incompletos = ignorados = 0
    try:
        for nome, nascimento, setor_nome, cargo in _linhas_da_planilha(
                form.cleaned_data['arquivo']):
            nome = str(nome).strip() if nome else ''
            if not nome:
                ignorados += 1
                continue
            data_nascimento = _interpretar_data(nascimento)
            cargo = str(cargo).strip() if cargo else ''
            if escopo is not None:
                setor = escopo  # gestor: sempre o próprio setor
            else:
                setor = None
                if setor_nome:
                    setor = Setor.objects.filter(
                        nome__iexact=str(setor_nome).strip()).first()
            Colaborador.objects.create(
                nome=nome, data_nascimento=data_nascimento,
                setor=setor, cargo=cargo,
            )
            criados += 1
            if data_nascimento is None or setor is None or not cargo:
                incompletos += 1
    except Exception:
        messages.error(
            request,
            'Não foi possível ler a planilha. Confira se o arquivo segue o template.',
        )
        return redirect(f"{reverse('core:gestor')}?aba=importacao")

    resumo = f'Importação concluída: {criados} colaborador(es) criado(s)'
    if incompletos:
        resumo += f', {incompletos} incompleto(s) para revisar abaixo'
    if ignorados:
        resumo += f', {ignorados} linha(s) ignorada(s) sem nome'
    messages.success(request, resumo + '.')
    return redirect(f"{reverse('core:gestor')}?aba=importacao")


@gestor_required
@require_POST
def gestor_completar_colaborador(request, pk):
    escopo = _exigir_escopo(request)
    colaborador = get_object_or_404(_colaboradores_do_escopo(escopo), pk=pk)
    form = CompletarColaboradorForm(request.POST)
    if form.is_valid():
        colaborador.data_nascimento = form.cleaned_data['data_nascimento']
        colaborador.cargo = form.cleaned_data['cargo']
        if colaborador.setor_id is None and escopo is not None:
            colaborador.setor = escopo
        colaborador.save()
        messages.success(request, f'Cadastro de "{colaborador.nome}" completado.')
    else:
        messages.error(request, 'Informe uma data de nascimento e um cargo válidos.')
    return redirect(f"{reverse('core:gestor')}?aba=importacao")
