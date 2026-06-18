"""Конфигурация приложения бронирований."""

from __future__ import annotations

from django.apps import AppConfig


class BookingsConfig(AppConfig):
    """Настраивает приложение бронирований."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "bookings"
