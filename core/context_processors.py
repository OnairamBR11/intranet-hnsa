from .views import eh_gestor, eh_ti


def perfil(request):
    """Disponibiliza nos templates o perfil de acesso do usuário logado."""
    user = request.user
    return {
        'usuario_eh_gestor': eh_gestor(user),
        'usuario_eh_ti': user.is_authenticated and eh_ti(user),
    }


def notificacoes(request):
    """Sininho: contagem de não lidas e notificações recentes do usuário."""
    if not request.user.is_authenticated:
        return {}
    minhas = request.user.notificacoes.all()
    return {
        'notif_nao_lidas': minhas.filter(lida=False).count(),
        'notificacoes_recentes': minhas[:8],
    }
