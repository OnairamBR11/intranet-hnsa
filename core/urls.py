from django.urls import path

from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('sugestoes/enviar/', views.enviar_sugestao, name='enviar_sugestao'),

    # Autenticação
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Conteúdo público
    path('postagem/<int:pk>/', views.postagem_detalhe, name='postagem_detalhe'),
    path('setores/', views.setores_lista, name='setores'),
    path('setores/<int:pk>/', views.setor_detalhe, name='setor_detalhe'),
    path('treinamentos/', views.treinamentos_lista, name='treinamentos'),
    path('treinamentos/<str:categoria>/', views.treinamentos_categoria,
         name='treinamentos_categoria'),
    path('documentos/', views.documentos_pagina, name='documentos'),
    path('ramais/', views.ramais_pagina, name='ramais'),
    path('plantoes/', views.plantoes_pagina, name='plantoes'),
    path('ouvidoria/', views.ouvidoria, name='ouvidoria'),
    path('sobre/', views.sobre, name='sobre'),
    path('sobre/editar/', views.sobre_editar, name='sobre_editar'),

    # APIs (JSON)
    path('api/escalas/', views.api_escalas, name='api_escalas'),
    path('api/parabens/<int:pk>/', views.parabenizar_colaborador, name='parabenizar'),
    path('notificacoes/marcar-lidas/', views.notificacoes_marcar_lidas,
         name='notificacoes_marcar_lidas'),

    # Aprovações (superusuários)
    path('aprovacoes/', views.aprovacoes, name='aprovacoes'),
    path('aprovacoes/decidir/', views.aprovacoes_decidir, name='aprovacoes_decidir'),

    # Ferramentas de TI (restrito ao grupo TI)
    path('ti/ferramentas/', views.ti_ferramentas, name='ti_ferramentas'),
    path('ti/ferramentas/enviar/', views.ti_enviar_ferramenta,
         name='ti_enviar_ferramenta'),

    # Painel do Gestor
    path('gestor/', views.gestor_painel, name='gestor'),
    path('gestor/funcionarios/novo/', views.gestor_cadastrar_funcionario,
         name='gestor_cadastrar_funcionario'),
    path('gestor/funcionarios/importar/', views.gestor_importar_colaboradores,
         name='gestor_importar'),
    path('gestor/funcionarios/template/', views.gestor_template_importacao,
         name='gestor_template_importacao'),
    path('gestor/funcionarios/<int:pk>/completar/', views.gestor_completar_colaborador,
         name='gestor_completar_colaborador'),
    path('gestor/movimentar/', views.gestor_movimentar_funcionario,
         name='gestor_movimentar'),
    path('gestor/escalas/nova/', views.gestor_criar_escala, name='gestor_criar_escala'),
    path('gestor/escalas/permutar/', views.gestor_permutar_escala,
         name='gestor_permutar_escala'),
    path('gestor/escalas/<int:pk>/remover/', views.gestor_escala_remover,
         name='gestor_escala_remover'),
    path('gestor/postagens/nova/', views.gestor_sugerir_postagem,
         name='gestor_sugerir_postagem'),
    path('gestor/fotos-equipe/nova/', views.gestor_enviar_foto_equipe,
         name='gestor_enviar_foto_equipe'),
    path('gestor/documentos/novo/', views.gestor_enviar_documento,
         name='gestor_enviar_documento'),
    path('gestor/treinamentos/novo/', views.gestor_enviar_treinamento,
         name='gestor_enviar_treinamento'),

    # Ciclo de vida de Documentos e Treinamentos
    path('gestor/documentos/<int:pk>/ocultar/', views.gestor_documento_ocultar,
         name='gestor_documento_ocultar'),
    path('gestor/documentos/<int:pk>/nova-versao/', views.gestor_documento_nova_versao,
         name='gestor_documento_nova_versao'),
    path('gestor/documentos/<int:pk>/solicitar-exclusao/',
         views.gestor_documento_solicitar_exclusao,
         name='gestor_documento_solicitar_exclusao'),
    path('gestor/documentos/<int:pk>/cancelar-exclusao/',
         views.gestor_documento_cancelar_exclusao,
         name='gestor_documento_cancelar_exclusao'),
    path('gestor/treinamentos/<int:pk>/ocultar/', views.gestor_treinamento_ocultar,
         name='gestor_treinamento_ocultar'),
    path('gestor/treinamentos/<int:pk>/nova-versao/', views.gestor_treinamento_nova_versao,
         name='gestor_treinamento_nova_versao'),
    path('gestor/treinamentos/<int:pk>/solicitar-exclusao/',
         views.gestor_treinamento_solicitar_exclusao,
         name='gestor_treinamento_solicitar_exclusao'),
    path('gestor/treinamentos/<int:pk>/cancelar-exclusao/',
         views.gestor_treinamento_cancelar_exclusao,
         name='gestor_treinamento_cancelar_exclusao'),
]
