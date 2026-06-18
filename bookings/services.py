"""Доменные сервисы, используемые Celery-воркером."""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass

from django.conf import settings
from django.utils import timezone

from bookings.models import Booking

logger = logging.getLogger(__name__)


class ExternalServiceError(RuntimeError):
    """Исключение при сбое mock-сервиса подтверждения бронирования."""


@dataclass
class BookingConfirmationClient:
    """Mock-клиент, подтверждающий бронирования через внешний сервис."""

    failure_probability: float

    def confirm(self, booking: Booking) -> None:
        """Подтверждает бронирование или выбрасывает имитированную ошибку внешнего сервиса.

        Args:
            booking: Pending-бронирование, которое нужно подтвердить.

        Raises:
            ExternalServiceError: Если mock-сервис завершился ошибкой.
        """
        if random.random() < self.failure_probability:  # noqa: S311
            raise ExternalServiceError("Mock external service failure.")

        logger.info(
            "booking_external_confirmation_succeeded",
            extra={"booking_id": str(booking.id), "service_type": booking.service_type},
        )


@dataclass
class NotificationClient:
    """Mock-клиент уведомлений, записывающий структурированные логи."""

    def send_booking_confirmed(self, booking: Booking) -> None:
        """Логирует mock-уведомление о подтверждении бронирования.

        Args:
            booking: Подтверждённое бронирование.
        """
        booking.notification_sent_at = timezone.now()
        booking.save(update_fields=["notification_sent_at", "updated_at"])

        logger.info(
            "booking_confirmation_notification_sent",
            extra={
                "booking_id": str(booking.id),
                "customer_name": booking.name,
                "service_type": booking.service_type,
                "appointment_datetime": booking.datetime.isoformat(),
            },
        )


confirmation_client = BookingConfirmationClient(
    failure_probability=settings.BOOKING_EXTERNAL_FAILURE_PROBABILITY,
)
notification_client = NotificationClient()
