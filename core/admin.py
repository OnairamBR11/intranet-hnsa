from django.contrib import admin

from .models import (Colaborador, Documento, DocumentoVersaoAnterior, Escala,
                     FerramentaTI, FotoEquipe, LinkRapido, MensagemOuvidoria,
                     Notificacao, PaginaSobre, PerfilGestor, Postagem, Ramal,
                     Setor, SolicitacaoAcessoMV, Sugestao, TransferenciaSetor,
                     Treinamento, TreinamentoVersaoAnterior)

admin.site.site_header = 'Intranet — Hospital Nossa Senhora de Aparecida'
admin.site.site_title = 'Intranet HNSA'
admin.site.index_title = 'Administração do Portal Interno'


@admin.register(Postagem)
class PostagemAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'autor', 'data_publicacao', 'status', 'ativo')
    list_filter = ('status', 'ativo', 'data_publicacao')
    search_fields = ('titulo', 'resumo', 'conteudo')
    list_editable = ('status', 'ativo')
    date_hierarchy = 'data_publicacao'
    actions = ['aprovar_postagens']

    @admin.action(description='Aprovar postagens selecionadas')
    def aprovar_postagens(self, request, queryset):
        atualizadas = queryset.update(status=Postagem.Status.APROVADA)
        self.message_user(request, f'{atualizadas} postagem(ns) aprovada(s).')


@admin.register(FotoEquipe)
class FotoEquipeAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'enviado_por', 'data_envio', 'status')
    list_filter = ('status', 'data_envio')
    search_fields = ('legenda',)
    list_editable = ('status',)


@admin.register(LinkRapido)
class LinkRapidoAdmin(admin.ModelAdmin):
    list_display = ('nome', 'url', 'icone', 'ordem')
    search_fields = ('nome', 'url')
    list_editable = ('ordem',)


@admin.register(Setor)
class SetorAdmin(admin.ModelAdmin):
    list_display = ('nome', 'gestor', 'ramal_principal', 'localizacao', 'email_contato')
    list_filter = ('gestor',)
    search_fields = ('nome', 'localizacao', 'ramal_principal')


@admin.register(Colaborador)
class ColaboradorAdmin(admin.ModelAdmin):
    list_display = ('nome', 'cargo', 'data_nascimento', 'setor')
    list_filter = ('setor', 'cargo')
    search_fields = ('nome', 'cargo', 'setor__nome')
    autocomplete_fields = ('setor',)


@admin.register(TransferenciaSetor)
class TransferenciaSetorAdmin(admin.ModelAdmin):
    list_display = ('colaborador', 'setor_origem', 'setor_destino',
                    'solicitante', 'data_solicitacao', 'status')
    list_filter = ('status', 'setor_destino', 'data_solicitacao')
    search_fields = ('colaborador__nome',)
    date_hierarchy = 'data_solicitacao'


@admin.register(SolicitacaoAcessoMV)
class SolicitacaoAcessoMVAdmin(admin.ModelAdmin):
    list_display = ('nome_completo', 'conselho', 'numero_conselho',
                    'especialidade', 'data_solicitacao', 'status')
    list_filter = ('status', 'conselho', 'data_solicitacao')
    search_fields = ('nome_completo', 'cpf', 'cns', 'email', 'numero_conselho')
    list_editable = ('status',)
    date_hierarchy = 'data_solicitacao'
    actions = ['concluir_solicitacoes']

    @admin.action(description='Marcar como concluídas (acesso MV liberado)')
    def concluir_solicitacoes(self, request, queryset):
        atualizadas = queryset.update(status=SolicitacaoAcessoMV.Status.CONCLUIDA)
        self.message_user(request, f'{atualizadas} solicitação(ões) concluída(s).')


@admin.register(Escala)
class EscalaAdmin(admin.ModelAdmin):
    list_display = ('colaborador', 'setor', 'categoria', 'data_inicio',
                    'data_fim', 'em_andamento')
    list_filter = ('categoria', 'setor', 'data_inicio')
    search_fields = ('colaborador__nome', 'setor__nome')
    autocomplete_fields = ('colaborador', 'setor')
    date_hierarchy = 'data_inicio'

    @admin.display(boolean=True, description='Em andamento')
    def em_andamento(self, obj):
        return obj.ativa


@admin.register(Sugestao)
class SugestaoAdmin(admin.ModelAdmin):
    list_display = ('nome_remetente', 'setor', 'email', 'data_envio')
    list_filter = ('setor', 'data_envio')
    search_fields = ('nome_remetente', 'setor', 'email', 'mensagem')
    readonly_fields = ('nome_remetente', 'setor', 'email', 'mensagem', 'data_envio')
    date_hierarchy = 'data_envio'

    def has_add_permission(self, request):
        # Sugestões só entram pelo formulário público do portal.
        return False


@admin.register(Ramal)
class RamalAdmin(admin.ModelAdmin):
    list_display = ('setor', 'nome_contato', 'numero', 'is_urgencia', 'status')
    list_filter = ('status', 'is_urgencia', 'setor')
    search_fields = ('setor', 'nome_contato', 'numero')
    list_editable = ('is_urgencia', 'status')


@admin.register(Documento)
class DocumentoAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'categoria', 'setor_destino', 'solicitante',
                    'data_atualizacao', 'status', 'versao', 'oculto',
                    'exclusao_solicitada')
    list_filter = ('status', 'categoria', 'setor_destino', 'oculto',
                   'exclusao_solicitada', 'data_atualizacao')
    search_fields = ('titulo',)
    list_editable = ('status',)


@admin.register(DocumentoVersaoAnterior)
class DocumentoVersaoAnteriorAdmin(admin.ModelAdmin):
    list_display = ('documento', 'versao', 'substituido_por', 'data_substituicao')
    list_filter = ('data_substituicao',)


@admin.register(Treinamento)
class TreinamentoAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'categoria', 'setor', 'solicitante',
                    'data_publicacao', 'status', 'versao', 'oculto',
                    'exclusao_solicitada')
    list_filter = ('status', 'categoria', 'setor', 'oculto',
                   'exclusao_solicitada', 'data_publicacao')
    search_fields = ('titulo', 'descricao')
    list_editable = ('status',)


@admin.register(TreinamentoVersaoAnterior)
class TreinamentoVersaoAnteriorAdmin(admin.ModelAdmin):
    list_display = ('treinamento', 'versao', 'substituido_por', 'data_substituicao')
    list_filter = ('data_substituicao',)


@admin.register(FerramentaTI)
class FerramentaTIAdmin(admin.ModelAdmin):
    list_display = ('nome', 'versao', 'enviado_por', 'data_atualizacao')
    search_fields = ('nome', 'descricao')


@admin.register(PerfilGestor)
class PerfilGestorAdmin(admin.ModelAdmin):
    list_display = ('user', 'setor')
    list_filter = ('setor',)
    search_fields = ('user__username', 'user__first_name', 'setor__nome')
    autocomplete_fields = ('setor',)


@admin.register(PaginaSobre)
class PaginaSobreAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'atualizado_por', 'atualizado_em')

    def has_add_permission(self, request):
        # Registro único — só é editado, nunca criado outro pela mão do admin.
        return not PaginaSobre.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Notificacao)
class NotificacaoAdmin(admin.ModelAdmin):
    list_display = ('destinatario', 'mensagem', 'lida', 'data_criacao')
    list_filter = ('lida', 'data_criacao')
    search_fields = ('destinatario__username', 'mensagem')


@admin.register(MensagemOuvidoria)
class MensagemOuvidoriaAdmin(admin.ModelAdmin):
    list_display = ('tipologia', 'setor_relacionado', 'prioridade', 'email', 'data_envio')
    list_filter = ('tipologia', 'prioridade', 'setor_relacionado', 'data_envio')
    search_fields = ('mensagem', 'email')
    readonly_fields = ('tipologia', 'setor_relacionado', 'prioridade',
                       'email', 'mensagem', 'data_envio')
    date_hierarchy = 'data_envio'

    def has_add_permission(self, request):
        # Manifestações só entram pelo formulário anônimo da ouvidoria.
        return False
