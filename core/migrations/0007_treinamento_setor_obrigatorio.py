import django.db.models.deletion
from django.db import migrations, models


def vincular_treinamentos_sem_setor(apps, schema_editor):
    """Garante que nenhum treinamento fique sem setor antes do NOT NULL."""
    Treinamento = apps.get_model('core', 'Treinamento')
    Setor = apps.get_model('core', 'Setor')
    orfaos = Treinamento.objects.filter(setor__isnull=True)
    if orfaos.exists():
        setor_padrao = Setor.objects.order_by('pk').first()
        if setor_padrao is None:
            setor_padrao = Setor.objects.create(nome='Geral')
        orfaos.update(setor=setor_padrao)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0006_colaborador_cargo_escala_categoria_setor_thumbnail_and_more'),
    ]

    operations = [
        migrations.RunPython(vincular_treinamentos_sem_setor,
                             migrations.RunPython.noop),
        migrations.AlterField(
            model_name='treinamento',
            name='setor',
            field=models.ForeignKey(
                help_text='Biblioteca de conteúdo em que o vídeo será publicado.',
                on_delete=django.db.models.deletion.PROTECT,
                related_name='treinamentos', to='core.setor',
                verbose_name='Setor',
            ),
        ),
    ]
