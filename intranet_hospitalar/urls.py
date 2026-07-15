"""
URL configuration for intranet_hospitalar project.

Rotas:
- ``/``       — portal público (app core), sem login.
- ``/admin/`` — administração (TI, RH, Diretoria) via Django Admin.
"""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('core.urls')),
    # Uploads (imagens, PDFs, vídeos): servidos pelo Django também em produção.
    # Para intranet de pequeno porte é suficiente; em alta escala, mova para
    # um servidor web/CDN.
    re_path(r'^media/(?P<path>.*)$', serve,
            {'document_root': settings.MEDIA_ROOT}),
]
