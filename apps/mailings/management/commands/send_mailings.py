from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.mailings.models import Mailing
from apps.mailings.services import send_mailing


class Command(BaseCommand):
    help = 'Отправка активных рассылок'

    def add_arguments(self, parser):
        parser.add_argument('--mailing_id', type=int, help='ID конкретной рассылки')

    def handle(self, *args, **options):
        if options['mailing_id']:
            mailings = Mailing.objects.filter(id=options['mailing_id'], is_active=True)
        else:
            now = timezone.now()
            mailings = Mailing.objects.filter(
                start_time__lte=now,
                end_time__gte=now,
                is_active=True,
                status='started'
            )

        if not mailings:
            self.stdout.write(self.style.WARNING('Нет рассылок для отправки'))
            return

        for mailing in mailings:
            self.stdout.write(f"Отправка рассылки #{mailing.id}...")
            result = send_mailing(mailing.id)
            self.stdout.write(self.style.SUCCESS(result))