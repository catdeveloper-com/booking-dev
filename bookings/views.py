"""API-представления для бронирований."""

from __future__ import annotations

from django.db import transaction
from django.http import Http404
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from bookings.models import Booking
from bookings.serializers import BookingCreateSerializer, BookingReadSerializer
from bookings.tasks import process_booking

BOOKING_CREATED_EXAMPLE = OpenApiExample(
    "Созданное бронирование",
    value={
        "id": "9d1f3f61-5a5a-49c5-b1c9-95a9d7690b19",
        "name": "FName LName",
        "datetime": "2030-01-01T10:00:00Z",
        "service_type": "consultation",
        "status": "pending",
        "error_message": "",
        "notification_sent_at": None,
        "created_at": "2026-06-18T10:00:00Z",
        "updated_at": "2026-06-18T10:00:00Z",
    },
    response_only=True,
)

BOOKING_CREATE_EXAMPLE = OpenApiExample(
    "Запрос на создание бронирования",
    value={
        "name": "FName LName",
        "datetime": "2030-01-01T10:00:00Z",
        "service_type": "consultation",
    },
    request_only=True,
)


class BookingViewSet(viewsets.ModelViewSet):
    """Предоставляет CRUD-подобные эндпоинты для бронирования встреч."""

    http_method_names = ["get", "post", "delete", "head", "options"]
    parser_classes = [JSONParser, FormParser, MultiPartParser]
    queryset = Booking.objects.all()

    def get_serializer_class(self):
        """Возвращает класс сериализатора на основе текущего действия."""
        if self.action == "create":
            return BookingCreateSerializer
        return BookingReadSerializer

    def get_throttles(self):
        """Применяет простой rate limit только к созданию бронирований."""
        if self.action == "create":
            self.throttle_scope = "bookings_create"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    def filter_queryset(self, queryset):
        """Фильтрует бронирования по query-параметру status, если он передан."""
        queryset = super().filter_queryset(queryset)
        booking_status = self.request.query_params.get("status")
        if booking_status is None:
            return queryset

        if booking_status not in Booking.Status.values:
            allowed = ", ".join(Booking.Status.values)
            raise ValidationError({"status": f"Unsupported status. Allowed values: {allowed}."})

        return queryset.filter(status=booking_status)

    @extend_schema(
        tags=["Bookings"],
        summary="Список бронирований",
        description=(
            "Возвращает постраничный список бронирований с опциональным фильтром по статусу."
        ),
        parameters=[
            OpenApiParameter(
                name="status",
                type=str,
                location=OpenApiParameter.QUERY,
                enum=Booking.Status.values,
                description="Фильтр по статусу бронирования.",
                required=False,
            ),
            OpenApiParameter(
                name="page",
                type=int,
                location=OpenApiParameter.QUERY,
                description="Номер страницы.",
                required=False,
            ),
            OpenApiParameter(
                name="page_size",
                type=int,
                location=OpenApiParameter.QUERY,
                description="Размер страницы, максимум 100.",
                required=False,
            ),
        ],
        responses={200: BookingReadSerializer(many=True)},
    )
    def list(self, request, *args, **kwargs):
        """Возвращает список бронирований."""
        return super().list(request, *args, **kwargs)

    @extend_schema(
        tags=["Bookings"],
        summary="Получить бронирование",
        description="Возвращает детали бронирования и текущий статус обработки.",
        responses={
            200: BookingReadSerializer,
            404: OpenApiResponse(description="Бронирование не найдено."),
        },
        examples=[BOOKING_CREATED_EXAMPLE],
    )
    def retrieve(self, request, *args, **kwargs):
        """Возвращает бронирование по UUID."""
        return super().retrieve(request, *args, **kwargs)

    @extend_schema(
        tags=["Bookings"],
        summary="Создать бронирование",
        description=(
            "Создаёт бронирование в статусе pending и после коммита транзакции "
            "ставит Celery-задачу на асинхронное подтверждение."
        ),
        request={
            "application/x-www-form-urlencoded": BookingCreateSerializer,
            "application/json": BookingCreateSerializer,
            "multipart/form-data": BookingCreateSerializer,
        },
        responses={
            201: BookingReadSerializer,
            400: OpenApiResponse(description="Некорректные входные данные."),
            429: OpenApiResponse(description="Превышен rate limit создания бронирований."),
        },
        examples=[BOOKING_CREATE_EXAMPLE, BOOKING_CREATED_EXAMPLE],
    )
    def create(self, request, *args, **kwargs):
        """Создаёт ожидающее бронирование и ставит его в очередь на асинхронную обработку."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = serializer.save(status=Booking.Status.PENDING)

        transaction.on_commit(lambda: process_booking.delay(str(booking.id)))

        response_serializer = BookingReadSerializer(booking, context=self.get_serializer_context())
        headers = self.get_success_headers(response_serializer.data)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    @extend_schema(
        tags=["Bookings"],
        summary="Отменить pending-бронирование",
        description=(
            "Удаляет бронирование только если оно ещё находится в статусе pending."
        ),
        responses={
            204: OpenApiResponse(description="Бронирование отменено."),
            400: OpenApiResponse(description="Бронирование уже обработано."),
            404: OpenApiResponse(description="Бронирование не найдено."),
        },
    )
    def destroy(self, request, *args, **kwargs):
        """Отменяет бронирование удалением, пока оно находится в статусе pending."""
        with transaction.atomic():
            try:
                booking = Booking.objects.select_for_update().get(pk=kwargs["pk"])
            except Booking.DoesNotExist as exc:
                raise Http404 from exc
            if booking.status != Booking.Status.PENDING:
                return Response(
                    {"detail": "Only pending bookings can be cancelled."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            booking.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)
