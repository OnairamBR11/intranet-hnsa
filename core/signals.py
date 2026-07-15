"""Sinais do app core.

Gera uma Notificação para o solicitante sempre que o status de um item
enviado por ele (documento, ramal, treinamento ou postagem) muda para
Aprovado ou Reprovado — independentemente de a mudança acontecer pelo
Django Admin ou pela tela de Aprovações Pendentes.
"""
from django.db.models.signals import pre_save
from django.dispatch import receiver

from .models import (Documento, Notificacao, Postagem, Ramal,
                     StatusAprovacao, Treinamento)

ROTULOS = {
    Documento: ('Documento', 'titulo'),
    Ramal: ('Ramal', 'numero'),
    Treinamento: ('Treinamento', 'titulo'),
}


@receiver(pre_save, sender=Documento)
@receiver(pre_save, sender=Ramal)
@receiver(pre_save, sender=Treinamento)
def notificar_decisao_aprovacao(sender, instance, **kwargs):
    if not instance.pk or not instance.solicitante_id:
        return
    try:
        anterior = sender.objects.get(pk=instance.pk)
    except sender.DoesNotExist:
        return
    if anterior.status == instance.status:
        return
    if instance.status not in (StatusAprovacao.APROVADO, StatusAprovacao.REPROVADO):
        return
    rotulo, campo = ROTULOS[sender]
    situacao = 'aprovado' if instance.status == StatusAprovacao.APROVADO else 'reprovado'
    icone = '✅' if situacao == 'aprovado' else '❌'
    Notificacao.objects.create(
        destinatario=instance.solicitante,
        mensagem=f'{icone} {rotulo} "{getattr(instance, campo)}" foi {situacao}.',
    )


@receiver(pre_save, sender=Postagem)
def notificar_aprovacao_postagem(sender, instance, **kwargs):
    if not instance.pk or not instance.autor_id:
        return
    try:
        anterior = sender.objects.get(pk=instance.pk)
    except sender.DoesNotExist:
        return
    if anterior.status == instance.status:
        return
    if instance.status == Postagem.Status.APROVADA:
        Notificacao.objects.create(
            destinatario=instance.autor,
            mensagem=f'✅ Postagem "{instance.titulo}" foi aprovada e já está no portal.',
        )
    elif instance.status == Postagem.Status.REPROVADA:
        Notificacao.objects.create(
            destinatario=instance.autor,
            mensagem=f'❌ Postagem "{instance.titulo}" foi reprovada.',
        )
