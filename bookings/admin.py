"""Настройки админ-панели для бронирований."""

from __future__ import annotations

from django.contrib import admin

from bookings.models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    """Админ-панель для быстрого локального просмотра и отладки."""

    list_display = ("id", "name", "service_type", "datetime", "status", "created_at")
    list_filter = ("status", "service_type")
    search_fields = ("id", "name", "service_type")
    readonly_fields = ("id", "created_at", "updated_at")
