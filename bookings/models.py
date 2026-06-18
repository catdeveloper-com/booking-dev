"""Модели базы данных для бронирования встреч."""

from __future__ import annotations

import uuid

from django.db import models


class Booking(models.Model):
    """Бронирование встречи, созданное через публичное API."""

    class Status(models.TextChoices):
        """Допустимые статусы обработки бронирования."""

        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    datetime = models.DateTimeField()
    service_type = models.CharField(max_length=100)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    error_message = models.TextField(blank=True)
    notification_sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        """Метаданные модели."""

        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"], name="booking_status_created_idx"),
        ]

    def __str__(self) -> str:
        """Возвращает человекочитаемое представление бронирования."""
        return f"{self.name} - {self.service_type} - {self.status}"
