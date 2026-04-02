from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from .models import MailingAttempt, Mailing
import logging

logger = logging.getLogger(__name__)


def send_mailing(mailing_id):
    """Отправка рассылки"""
    try:
        mailing = Mailing.objects.get(id=mailing_id, is_active=True)

        # Проверка времени
        now = timezone.now()
        if now < mailing.start_time:
            return f"Рассылка еще не началась (начало: {mailing.start_time})"
        if now > mailing.end_time:
            return f"Рассылка уже завершена (окончена: {mailing.end_time})"

        # Обновляем статус
        mailing.update_status()
        mailing.save()

        # Отправка писем
        success_count = 0
        for recipient in mailing.recipients.all():
            try:
                result = send_mail(
                    subject=mailing.message.subject,
                    message=mailing.message.body,
                    from_email=settings.EMAIL_HOST_USER,
                    recipient_list=[recipient.email],
                    fail_silently=False,
                )

                if result:
                    status = 'success'
                    response = 'Письмо успешно отправлено'
                    success_count += 1
                else:
                    status = 'failed'
                    response = 'Ошибка при отправке'

                MailingAttempt.objects.create(
                    mailing=mailing,
                    status=status,
                    server_response=response,
                    recipient=recipient.email
                )
            except Exception as e:
                MailingAttempt.objects.create(
                    mailing=mailing,
                    status='failed',
                    server_response=str(e),
                    recipient=recipient.email
                )
                logger.error(f"Ошибка отправки на {recipient.email}: {e}")

        return f"Рассылка завершена. Успешно: {success_count}, Всего: {mailing.recipients.count()}"

    except Mailing.DoesNotExist:
        return "Рассылка не найдена или отключена"


def get_mailing_stats(user):
    """Получение статистики по рассылкам пользователя"""
    mailings = Mailing.objects.filter(owner=user)
    total = mailings.count()
    active = mailings.filter(status='started', is_active=True).count()

    attempts = MailingAttempt.objects.filter(mailing__in=mailings)
    success = attempts.filter(status='success').count()
    failed = attempts.filter(status='failed').count()

    return {
        'total_mailings': total,
        'active_mailings': active,
        'total_attempts': attempts.count(),
        'success_attempts': success,
        'failed_attempts': failed,
        'success_rate': (success / attempts.count() * 100) if attempts.count() > 0 else 0,
    }