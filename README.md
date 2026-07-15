# Intranet — Hospital Nossa Senhora de Aparecida

Portal interno (intranet) desenvolvido com **Python 3 + Django 6 + Bootstrap 5 (CDN)**, com visual baseado no design system *Broadsheet* (tipografia Source Serif 4 e paleta ciano institucional).

## Funcionalidades

### Portal público (sem login)
- **Home enxuta** — carrossel de postagens aprovadas, links rápidos, cards-resumo ("Portal em Números") e aniversariantes.
- **Aniversariantes gamificados** — só aparecem os do mês cujo dia ainda não passou; botão 🎉 envia parabéns via Fetch API e incrementa o contador sem recarregar a página.
- **`/ramais/`** — tabela completa com busca (a busca do cabeçalho leva direto para cá) e destaque vermelho para ramais de **urgência** (`is_urgencia`).
- **`/documentos/`** — biblioteca completa com abas por categoria.
- **`/plantoes/`** — calendário dinâmico (FullCalendar via CDN) alimentado pela API `/api/escalas/`; clicar em um dia abre um modal com os profissionais de plantão, horários e setores.
- **`/ouvidoria/`** — contatos oficiais + formulário 100% anônimo (tipologia, setor, prioridade, mensagem), visível somente no admin.
- **Setores, Treinamentos (feed Reels), postagens e caixa de sugestões** — como antes.

### Governança (fluxo de aprovação)
- `Documento`, `Ramal` e `Treinamento` têm `status` (Pendente/Aprovado/Reprovado) e `solicitante`; as páginas públicas exibem **apenas aprovados**.
- **`/aprovacoes/`** (superusuários) — central "Aprovações Pendentes" com botões Aprovar/Reprovar para documentos, ramais, treinamentos e postagens.
- **Sininho de notificações** na navbar (badge de não lidas): o solicitante é notificado automaticamente (via signals) quando seu item é aprovado ou reprovado; abrir o dropdown marca como lidas.

### Painel do Gestor (`/gestor/` — grupo "Gestores")
- **Escopo rígido por setor**: cada gestor precisa de um **Perfil de Gestor** (admin → Perfis de gestores) vinculando-o a um único setor; todas as queries de colaboradores, movimentações e escalas ficam restritas a ele. Superusuários enxergam tudo.
- Cadastro de funcionários (com fluxo de acesso MV), movimentação, escalas, postagens, documentos e treinamentos (os três últimos entram **pendentes de aprovação**).
- **Importação em lote (CSV/XLSX)** com botão "Baixar Template Vazio"; linhas com dados essenciais vazios são salvas e listadas na tabela de **Incompletos**, com preenchimento manual na própria interface.

## Rotas

| Rota | Acesso | Descrição |
|---|---|---|
| `/` | Público | Home (carrossel, links rápidos, resumos, aniversariantes) |
| `/documentos/`, `/ramais/`, `/plantoes/` | Público | Páginas dedicadas (apenas conteúdo aprovado) |
| `/ouvidoria/` | Público | Contatos + manifestação anônima |
| `/postagem/<id>/`, `/setores/`, `/setores/<id>/`, `/treinamentos/` | Público | Conteúdo institucional |
| `/api/escalas/` (`?dia=AAAA-MM-DD`) | Público | JSON do calendário de plantões |
| `/api/parabens/<id>/` (POST) | Público | Incrementa o contador de parabéns |
| `/login/` e `/logout/` | Público | Autenticação |
| `/gestor/` (+ sub-rotas: importar, template, completar, etc.) | Grupo Gestores | Painel do gestor (escopo por setor) |
| `/aprovacoes/` | Superusuários | Central de aprovações pendentes |
| `/notificacoes/marcar-lidas/` (POST) | Autenticado | Marca as notificações como lidas |
| `/admin/` | Grupo TI / superusuários | Administração completa |

**Redirecionamento pós-login:** superusuário ou grupo **TI** → `/admin/` · grupo **Gestores** → `/gestor/` · demais → `/`.

## Como rodar

```powershell
# 1. Ativar o ambiente virtual (já criado em .\venv)
.\venv\Scripts\Activate.ps1

# (em uma máquina nova: python -m venv venv; .\venv\Scripts\pip install -r requirements.txt)

# 2. Aplicar as migrações
python manage.py migrate

# 3. Criar os grupos de acesso "Gestores" e "TI"
python manage.py criar_grupos

# 4. Criar o primeiro administrador
python manage.py createsuperuser

# 5. (Opcional) Carregar dados de exemplo (links, setores, ramais e aniversariantes)
python manage.py loaddata dados_exemplo

# 6. Iniciar o servidor
python manage.py runserver
```

- Portal: http://127.0.0.1:8000/
- Admin: http://127.0.0.1:8000/admin/

Depois, no admin (Usuários), vincule cada usuário ao grupo adequado: gestores ao grupo **Gestores**; equipe de TI ao grupo **TI** (marcando também "Membro da equipe" para entrarem no `/admin/`).

Para cada gestor, crie também um **Perfil de Gestor** (admin → Perfis de gestores) apontando para o setor dele — sem esse vínculo o painel `/gestor/` fica bloqueado.

Para disponibilizar na rede interna: `python manage.py runserver 0.0.0.0:8000` e acesse pelo IP do servidor.

## Estrutura

```
INTRANET/
├── intranet_hospitalar/   # Configurações do projeto (settings, urls)
├── core/                  # App principal
│   ├── models.py          # Postagem, LinkRapido, Setor, Colaborador, Escala,
│   │                      # SolicitacaoAcessoMV, Sugestao, Ramal, Documento, Treinamento
│   ├── forms.py           # Formulários do painel do gestor
│   ├── views.py           # Views públicas, login e painel do gestor
│   ├── management/commands/criar_grupos.py
│   └── fixtures/dados_exemplo.json
├── templates/             # base.html + páginas em templates/core/
├── static/css/style.css   # Tokens do design system + componentes
├── media/                 # Uploads (imagens, PDFs, vídeos, fotos de equipe)
└── requirements.txt
```

## Deploy em produção (Docker / EasyPanel)

O projeto inclui um `Dockerfile` pronto: Gunicorn + WhiteNoise (estáticos), migrações
automáticas no boot e dados persistentes (SQLite + uploads) em `/data` — monte um
**volume** nesse caminho.

Variáveis de ambiente:

| Variável | Exemplo | Descrição |
|---|---|---|
| `DJANGO_SECRET_KEY` | *(chave longa aleatória)* | Obrigatória em produção |
| `DJANGO_DEBUG` | `False` | Desliga o modo debug |
| `DJANGO_ALLOWED_HOSTS` | `intranet.seudominio.com.br` | Hosts aceitos (separar por vírgula) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://intranet.seudominio.com.br` | Necessário para formulários via HTTPS |
| `DJANGO_DATA_DIR` | `/data` | Já definida no Dockerfile |

Após o primeiro deploy, rode no console do container:
`python manage.py criar_grupos` e `python manage.py createsuperuser`.

## Observações de produção

- Postagens: qualquer proporção de imagem funciona — o sistema recorta para 1600×600 automaticamente.
- Vídeos de treinamento: MP4 ou WebM, máximo 50 MB (validado no backend).
- O portal contém dados de funcionários — se publicado na internet, use HTTPS,
  senhas fortes e considere restringir o acesso (VPN ou autenticação no proxy).
