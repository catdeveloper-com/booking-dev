"""Создание или обновление тестового администратора из настроек окружения."""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    """Идемпотентно создаёт суперпользователя для локальных и Docker-проверок."""

    help = "Создаёт или обновляет тестового суперпользователя из настроек TEST_ADMIN_*."

    def handle(self, *args, **options):
        """Создаёт или обновляет настроенного тестового администратора."""
        username = settings.TEST_ADMIN_USERNAME
        password = settings.TEST_ADMIN_PASSWORD
        email = settings.TEST_ADMIN_EMAIL

        if not username or not password:
            self.stderr.write("TEST_ADMIN_USERNAME и TEST_ADMIN_PASSWORD должны быть заданы.")
            return

        user_model = get_user_model()
        user, created = user_model.objects.get_or_create(
            username=username,
            defaults={
                "email": email,
                "is_staff": True,
                "is_superuser": True,
            },
        )

        user.email = email
        user.is_staff = True
        user.is_superuser = True
        user.set_password(password)
        user.save(update_fields=["email", "is_staff", "is_superuser", "password"])

        action = "Создан" if created else "Обновлён"
        self.stdout.write(self.style.SUCCESS(f"{action} тестовый администратор: {username}"))
