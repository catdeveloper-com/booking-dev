"""API-тесты эндпоинтов бронирований."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework.throttling import ScopedRateThrottle

from bookings.models import Booking

pytestmark = pytest.mark.django_db


def build_payload(future_datetime: str) -> dict[str, str]:
    """Формирует корректные данные для создания бронирования."""
    return {
        "name": "FName LName",
        "datetime": future_datetime,
        "service_type": "consultation",
    }


def booking_detail_url(booking: Booking) -> str:
    """Возвращает URL конкретного бронирования через named route."""
    return reverse("booking-detail", kwargs={"pk": booking.id})


@pytest.mark.django_db(transaction=True)
def test_create_booking_enqueues_worker(api_client, future_datetime, monkeypatch):
    """POST booking-list создаёт pending-бронирование и ставит Celery-задачу в очередь."""
    enqueued_booking_ids: list[str] = []
    monkeypatch.setattr(
        "bookings.views.process_booking.delay",
        lambda booking_id: enqueued_booking_ids.append(booking_id),
    )

    response = api_client.post(
        reverse("booking-list"),
        data=build_payload(future_datetime),
        format="json",
    )

    assert response.status_code == 201
    assert response.data["status"] == Booking.Status.PENDING
    assert Booking.objects.count() == 1
    assert enqueued_booking_ids == [response.data["id"]]


def test_create_booking_rejects_past_datetime(api_client):
    """POST booking-list отклоняет записи на прошедшее время."""
    payload = build_payload((timezone.now() - timedelta(days=1)).isoformat())

    response = api_client.post(reverse("booking-list"), data=payload, format="json")

    assert response.status_code == 400
    assert "datetime" in response.data


def test_create_booking_is_rate_limited(api_client, future_datetime, monkeypatch):
    """POST booking-list применяет scoped rate limit на создание бронирований."""
    cache.clear()
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"bookings_create": "2/minute"})
    monkeypatch.setattr("bookings.views.process_booking.delay", lambda booking_id: None)

    payload = build_payload(future_datetime)

    url = reverse("booking-list")
    first_response = api_client.post(url, data=payload, format="json")
    second_response = api_client.post(url, data=payload, format="json")
    throttled_response = api_client.post(url, data=payload, format="json")

    assert first_response.status_code == 201
    assert second_response.status_code == 201
    assert throttled_response.status_code == 429
    cache.clear()


def test_retrieve_booking_status(api_client, future_datetime):
    """GET booking-detail возвращает статус и данные бронирования."""
    booking = Booking.objects.create(
        name="FName LName",
        datetime=timezone.now() + timedelta(days=1),
        service_type="massage",
        status=Booking.Status.CONFIRMED,
    )

    response = api_client.get(booking_detail_url(booking))

    assert response.status_code == 200
    assert response.data["id"] == str(booking.id)
    assert response.data["status"] == Booking.Status.CONFIRMED


def test_list_bookings_filters_by_status_and_paginates(api_client, future_datetime):
    """GET booking-list поддерживает фильтр по статусу и постраничную пагинацию."""
    Booking.objects.create(
        name="FName LName",
        datetime=timezone.now() + timedelta(days=1),
        service_type="consultation",
        status=Booking.Status.PENDING,
    )
    confirmed_booking = Booking.objects.create(
        name="FName LName",
        datetime=timezone.now() + timedelta(days=1),
        service_type="consultation",
        status=Booking.Status.CONFIRMED,
    )

    response = api_client.get(
        reverse("booking-list"),
        {"status": Booking.Status.CONFIRMED, "page_size": 1},
    )

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert response.data["results"][0]["id"] == str(confirmed_booking.id)


def test_list_bookings_rejects_unknown_status(api_client):
    """GET booking-list отклоняет неподдерживаемые значения фильтра status."""
    response = api_client.get(reverse("booking-list"), {"status": "cancelled"})

    assert response.status_code == 400
    assert "status" in response.data


def test_delete_pending_booking(api_client, future_datetime):
    """DELETE booking-detail отменяет только pending-бронирования."""
    booking = Booking.objects.create(
        name="FName LName",
        datetime=timezone.now() + timedelta(days=1),
        service_type="consultation",
        status=Booking.Status.PENDING,
    )

    response = api_client.delete(booking_detail_url(booking))

    assert response.status_code == 204
    assert not Booking.objects.filter(id=booking.id).exists()


@pytest.mark.parametrize(
    "booking_status",
    [Booking.Status.CONFIRMED, Booking.Status.FAILED],
)
def test_delete_processed_booking_returns_bad_request(api_client, future_datetime, booking_status):
    """DELETE booking-detail возвращает 400 для уже обработанных бронирований."""
    booking = Booking.objects.create(
        name="FName LName",
        datetime=timezone.now() + timedelta(days=1),
        service_type="consultation",
        status=booking_status,
    )

    response = api_client.delete(booking_detail_url(booking))

    assert response.status_code == 400
    assert response.data["detail"] == "Only pending bookings can be cancelled."
    assert Booking.objects.filter(id=booking.id).exists()
