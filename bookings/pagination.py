"""Классы пагинации для API бронирований."""

from __future__ import annotations

from rest_framework.pagination import PageNumberPagination


class BookingPagination(PageNumberPagination):
    """Небольшая постраничная пагинация с возможностью переопределить размер страницы."""

    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100
