"""Тесты логики Celery-воркера для бронирований."""

from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from django.utils import timezone

from bookings.models import Booking
from bookings.services import ExternalServiceError
from bookings.tasks import process_booking

pytestmark = pytest.mark.django_db


def create_pending_booking() -> Booking:
    """Создаёт pending-бронирование для тестов воркера."""
    return Booking.objects.create(
        name="FName LName",
        datetime=timezone.now() + timedelta(days=1),
        service_type="consultation",
        status=Booking.Status.PENDING,
    )


def test_process_booking_confirms_pending_booking(monkeypatch):
    """Воркер подтверждает бронирование и логирует mock-уведомление при успехе."""
    booking = create_pending_booking()
    monkeypatch.setattr("bookings.tasks.confirmation_client.confirm", lambda booking: None)

    result = process_booking.apply(args=[str(booking.id)]).get()

    booking.refresh_from_db()
    assert result == "confirmed"
    assert booking.status == Booking.Status.CONFIRMED
    assert booking.notification_sent_at is not None


def test_process_booking_is_idempotent_for_confirmed_booking(monkeypatch):
    """Воркер не обрабатывает повторно уже подтверждённые бронирования."""
    booking = create_pending_booking()
    booking.status = Booking.Status.CONFIRMED
    booking.save(update_fields=["status", "updated_at"])

    def fail_if_called(_booking: Booking) -> None:
        raise AssertionError("External confirmation must not be called twice.")

    monkeypatch.setattr("bookings.tasks.confirmation_client.confirm", fail_if_called)

    result = process_booking.apply(args=[str(booking.id)]).get()

    booking.refresh_from_db()
    assert result == "already_processed"
    assert booking.status == Booking.Status.CONFIRMED


def test_process_booking_marks_failed_after_final_retry(monkeypatch):
    """Воркер помечает бронирование как failed, если финальная retry-попытка тоже упала."""
    booking = create_pending_booking()

    def raise_external_error(_booking: Booking) -> None:
        raise ExternalServiceError("Service is unavailable.")

    monkeypatch.setattr("bookings.tasks.confirmation_client.confirm", raise_external_error)
    monkeypatch.setattr(process_booking, "max_retries", 0)

    result = process_booking.apply(args=[str(booking.id)]).get()

    booking.refresh_from_db()
    assert result == "failed"
    assert booking.status == Booking.Status.FAILED
    assert booking.error_message == "Service is unavailable."


def test_process_booking_skips_missing_booking():
    """Воркер считает отсутствующие бронирования безопасными no-op случаями."""
    result = process_booking.apply(args=[str(uuid4())]).get()

    assert result == "not_found"
