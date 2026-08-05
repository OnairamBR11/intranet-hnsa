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
    path('treinamentos/<int:pk>/', views.treinamentos_setor, name='treinamentos_setor'),
    path('documentos/', views.documentos_pagina, name='documentos'),
    path('ramais/', views.ramais_pagina, name='ramais'),
    path('plantoes/', views.plantoes_pagina, name='plantoes'),
    path('ouvidoria/', views.ouvidoria, name='ouvidoria'),
    path('sobre/', views.sobre, name='sobre'),

    # APIs (JSON)
    path('api/escalas/', views.api_escalas, name='api_escalas'),
    path('api/parabens/<int:pk>/', views.parabenizar_colaborador, name='parabenizar'),
    path('notificacoes/marcar-lidas/', views.notificacoes_marcar_lidas,
         name='notificacoes_marcar_lidas'),

    # Aprovações (superusuários)
    path('aprovacoes/', views.aprovacoes, name='aprovacoes'),
    path('aprovacoes/decidir/', views.aprovacoes_decidir, name='aprovacoes_decidir'),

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
    path('gestor/postagens/nova/', views.gestor_sugerir_postagem,
         name='gestor_sugerir_postagem'),
    path('gestor/documentos/novo/', views.gestor_enviar_documento,
         name='gestor_enviar_documento'),
    path('gestor/treinamentos/novo/', views.gestor_enviar_treinamento,
         name='gestor_enviar_treinamento'),
]
