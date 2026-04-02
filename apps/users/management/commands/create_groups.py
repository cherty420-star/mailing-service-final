from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from apps.users.models import User
from apps.mailings.models import Mailing, Recipient, Message


class Command(BaseCommand):
    help = 'Создание групп и прав доступа'

    def handle(self, *args, **options):
        # Создаем группу Менеджеры
        managers_group, created = Group.objects.get_or_create(name='Менеджеры')

        # Права для менеджеров
        permissions = [
            ('can_view_all_mailings', Mailing),
            ('can_view_all_recipients', Recipient),
            ('can_view_all_messages', Message),
            ('can_disable_mailings', Mailing),
            ('can_block_users', User),
        ]

        for codename, model in permissions:
            try:
                content_type = ContentType.objects.get_for_model(model)
                permission = Permission.objects.get(codename=codename, content_type=content_type)
                managers_group.permissions.add(permission)
            except Permission.DoesNotExist:
                self.stdout.write(self.style.WARNING(f"Permission {codename} not found"))

        self.stdout.write(self.style.SUCCESS('Группы и права успешно созданы'))