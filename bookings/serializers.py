"""Сериализаторы для API бронирований."""

from __future__ import annotations

from django.utils import timezone
from rest_framework import serializers

from bookings.models import Booking


class BookingCreateSerializer(serializers.ModelSerializer):
    """Проверяет входящие данные для создания бронирования."""

    class Meta:
        """Метаданные сериализатора."""

        model = Booking
        fields = ("name", "datetime", "service_type")
        extra_kwargs = {
            "name": {
                "help_text": "Имя клиента, для которого создаётся бронирование.",
            },
            "datetime": {
                "help_text": "Дата и время встречи в будущем, например 2030-01-01T10:00:00Z.",
            },
            "service_type": {
                "help_text": "Тип услуги, например consultation, massage или haircut.",
            },
        }

    def validate_datetime(self, value):
        """Проверяет, что бронирование создаётся на будущий момент времени.

        Args:
            value: Распознанная дата и время встречи.

        Returns:
            Проверенная дата и время.

        Raises:
            serializers.ValidationError: Если дата и время находятся в прошлом.
        """
        if value <= timezone.now():
            raise serializers.ValidationError("Booking datetime must be in the future.")
        return value


class BookingReadSerializer(serializers.ModelSerializer):
    """Представляет бронирования, возвращаемые API-эндпоинтами."""

    class Meta:
        """Метаданные сериализатора."""

        model = Booking
        fields = (
            "id",
            "name",
            "datetime",
            "service_type",
            "status",
            "error_message",
            "notification_sent_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields
        extra_kwargs = {
            "id": {"help_text": "UUID бронирования."},
            "name": {"help_text": "Имя клиента."},
            "datetime": {"help_text": "Дата и время встречи."},
            "service_type": {"help_text": "Тип услуги."},
            "status": {"help_text": "Текущий статус обработки бронирования."},
            "error_message": {"help_text": "Текст ошибки обработки, если статус failed."},
            "notification_sent_at": {"help_text": "Время mock-отправки уведомления."},
            "created_at": {"help_text": "Время создания записи."},
            "updated_at": {"help_text": "Время последнего обновления записи."},
        }
