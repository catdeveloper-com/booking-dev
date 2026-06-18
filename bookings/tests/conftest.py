"""Общие pytest-фикстуры для тестов бронирований."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient


@pytest.fixture
def api_client() -> APIClient:
    """Возвращает DRF API-клиент."""
    return APIClient()


@pytest.fixture
def future_datetime() -> str:
    """Возвращает будущую дату в ISO-формате для API-запросов."""
    return (timezone.now() + timedelta(days=1)).isoformat()
