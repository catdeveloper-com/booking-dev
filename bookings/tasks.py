"""Celery-задачи для асинхронной обработки бронирований."""

from __future__ import annotations

import logging
from typing import Any

from celery import shared_task
from django.conf import settings
from django.db import transaction

from bookings.models import Booking
from bookings.services import ExternalServiceError, confirmation_client, notification_client

logger = logging.getLogger(__name__)


def calculate_retry_countdown(retries: int) -> int:
    """Рассчитывает задержку экспоненциального backoff для следующей попытки.

    Args:
        retries: Количество retry-попыток, уже выполненных Celery.

    Returns:
        Задержка в секундах перед следующей retry-попыткой.
    """
    return min(2 ** (retries + 1), 60)


@shared_task(bind=True, max_retries=settings.BOOKING_TASK_MAX_RETRIES)
def process_booking(self: Any, booking_id: str) -> str:
    """Подтверждает ожидающее бронирование и логирует mock-уведомление.

    Задача намеренно сделана идемпотентной: отсутствующие и уже обработанные
    бронирования считаются безопасными no-op случаями. Блокировка строки не даёт
    двум воркерам параллельно обработать одно и то же ожидающее бронирование.

    Args:
        self: Связанный экземпляр Celery-задачи.
        booking_id: UUID бронирования для обработки.

    Returns:
        Маркер результата обработки для логов и тестов.
    """
    with transaction.atomic():
        try:
            booking = Booking.objects.select_for_update().get(id=booking_id)
        except Booking.DoesNotExist:
            logger.info("booking_task_skipped_not_found", extra={"booking_id": booking_id})
            return "not_found"

        if booking.status != Booking.Status.PENDING:
            logger.info(
                "booking_task_skipped_already_processed",
                extra={"booking_id": str(booking.id), "status": booking.status},
            )
            return "already_processed"

        try:
            confirmation_client.confirm(booking)
        except ExternalServiceError as exc:
            if self.request.retries >= self.max_retries:
                booking.status = Booking.Status.FAILED
                booking.error_message = str(exc)
                booking.save(update_fields=["status", "error_message", "updated_at"])
                logger.warning(
                    "booking_task_failed_after_retries",
                    extra={"booking_id": str(booking.id), "error": str(exc)},
                )
                return "failed"

            logger.warning(
                "booking_task_retry_scheduled",
                extra={
                    "booking_id": str(booking.id),
                    "retry_number": self.request.retries + 1,
                    "error": str(exc),
                },
            )
            raise self.retry(
                exc=exc,
                countdown=calculate_retry_countdown(self.request.retries),
            ) from exc

        booking.status = Booking.Status.CONFIRMED
        booking.error_message = ""
        booking.save(update_fields=["status", "error_message", "updated_at"])
        notification_client.send_booking_confirmed(booking)

    logger.info("booking_task_confirmed", extra={"booking_id": str(booking.id)})
    return "confirmed"
