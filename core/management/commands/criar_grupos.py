from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = ('Cria os grupos de acesso "Gestores" e "TI". '
            'Gestores acessam o painel /gestor/; TI recebe todas as '
            'permissões do app core para usar o /admin/ '
            '(o usuário também precisa da flag "membro da equipe").')

    def handle(self, *args, **options):
        gestores, criado = Group.objects.get_or_create(name='Gestores')
        self.stdout.write(self.style.SUCCESS(
            f'Grupo "Gestores" {"criado" if criado else "já existia"}.'
        ))

        ti, criado = Group.objects.get_or_create(name='TI')
        permissoes_core = Permission.objects.filter(content_type__app_label='core')
        ti.permissions.set(permissoes_core)
        self.stdout.write(self.style.SUCCESS(
            f'Grupo "TI" {"criado" if criado else "já existia"} — '
            f'{permissoes_core.count()} permissões do app core atribuídas.'
        ))

        self.stdout.write(
            'Vincule os usuários aos grupos pelo Django Admin '
            '(Usuários > Grupos). Usuários do grupo TI que forem usar o '
            '/admin/ também precisam da opção "Membro da equipe" marcada.'
        )
