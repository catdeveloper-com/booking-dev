"""Django-проект сервиса бронирований."""

from .celery import app as celery_app

__all__ = ("celery_app",)
