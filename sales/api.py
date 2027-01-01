"""ویوهای API بخش فروش (نسخهٔ v1)."""
from django.db.models import Count, Max, Q, Sum
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api import validation_error
from sales.formatting import money
from sales.models import Order, Product
from sales.serializers import (
    CustomerRowSerializer,
    OrderSerializer,
    OrderStatusSerializer,
    ProductSerializer,
)

ORDER_STATUS_CODES = {code for code, _label in Order.Status.choices}
ORDER_ORDERING_OPTIONS = {
    "created_at",
    "-created_at",
    "order_date",
    "-order_date",
    "total_price",
    "-total_price",
}


class OwnerScopedMixin:
    """
    همهٔ کوئری‌ها به مالک درخواست‌کننده محدود می‌شوند (AC-13).
    درخواست روی داده کاربر دیگر به ۴۰۴ می‌رسد و وجود داده افشا نمی‌شود.
    """

    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user)


class ProductViewSet(OwnerScopedMixin, viewsets.ModelViewSet):
    """فهرست/ایجاد/ویرایش/حذف محصول؛ فیلتر is_active و جست‌وجوی q."""

    queryset = Product.objects.all()
    serializer_class = ProductSerializer

    def perform_create(self, serializer):
        # مالکیت همیشه از کاربر احراز‌هویت‌شده تعیین می‌شود، نه از بدنهٔ درخواست (AC-13)
        serializer.save(owner=self.request.user)

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params

        is_active = params.get("is_active")
        if is_active is not None and is_active != "":
            normalized = is_active.strip().lower()
            if normalized in {"true", "1", "yes"}:
                queryset = queryset.filter(is_active=True)
            elif normalized in {"false", "0", "no"}:
                queryset = queryset.filter(is_active=False)
            else:
                raise validation_error({"is_active": ["مقدار باید true یا false باشد."]})

        query = (params.get("q") or "").strip()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query) | Q(description__icontains=query)
            )
        return queryset

    @action(detail=True, methods=["post"], url_path="toggle")
    def toggle(self, request, pk=None):
        """فعال/غیرفعال کردن محصول (AC-04)."""
        product = self.get_object()
        product.is_active = not product.is_active
        product.save(update_fields=["is_active", "updated_at"])
        return Response(self.get_serializer(product).data)


class OrderViewSet(OwnerScopedMixin, viewsets.ModelViewSet):
    """فهرست/ایجاد/ویرایش/حذف سفارش؛ فیلتر status، product و جست‌وجوی q."""

    queryset = Order.objects.select_related("product").all()
    serializer_class = OrderSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params

        status = params.get("status")
        if status:
            if status not in ORDER_STATUS_CODES:
                raise validation_error({"status": ["وضعیت سفارش نامعتبر است."]})
            queryset = queryset.filter(status=status)

        product = params.get("product")
        if product:
            if not product.isdigit():
                raise validation_error({"product": ["شناسه محصول باید عدد باشد."]})
            queryset = queryset.filter(product_id=int(product))

        query = (params.get("q") or "").strip()
        if query:
            search = (
                Q(customer_name__icontains=query)
                | Q(phone__icontains=query)
                | Q(product_name_snapshot__icontains=query)
            )
            if query.isdigit():
                search |= Q(id=int(query))
            queryset = queryset.filter(search)

        ordering = params.get("ordering")
        if ordering:
            if ordering not in ORDER_ORDERING_OPTIONS:
                raise validation_error({"ordering": ["مقدار مرتب‌سازی نامعتبر است."]})
            return queryset.order_by(ordering, "-id")
        return queryset

    @action(detail=True, methods=["post"], url_path="status")
    def status(self, request, pk=None):
        """تغییر وضعیت سفارش؛ completed_at در سرور مدیریت می‌شود (AC-08)."""
        order = self.get_object()
        payload = OrderStatusSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        order.status = payload.validated_data["status"]
        order.save()
        return Response(self.get_serializer(order).data)


class CustomerListView(GenericAPIView):
    """
    تجمیع مشتریان از سفارش‌های کاربر (AC: ایزولاسیون مالکیت).
    خروجی: نام، تلفن، تعداد سفارش، مجموع خریدهای تکمیل‌شده و آخرین سفارش.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = CustomerRowSerializer

    def get_queryset(self):
        queryset = Order.objects.filter(owner=self.request.user)
        query = (self.request.query_params.get("q") or "").strip()
        if query:
            queryset = queryset.filter(
                Q(customer_name__icontains=query) | Q(phone__icontains=query)
            )
        return (
            queryset.values("customer_name", "phone")
            .annotate(
                orders_count=Count("id"),
                completed_total=Sum("total_price", filter=Q(status=Order.Status.DONE), default=0),
                last_order_date=Max("order_date"),
            )
            .order_by("-last_order_date", "customer_name")
        )

    def get(self, request, *args, **kwargs):
        rows = self.get_queryset()
        page = self.paginate_queryset(rows)
        if page is not None:
            return self.get_paginated_response(self.serializer_class(page, many=True).data)
        return Response(
            {
                "count": len(rows),
                "results": self.serializer_class(rows, many=True).data,
            }
        )


class SalesSummaryView(APIView):
    """
    خلاصهٔ آماری فروش.

    قاعدهٔ گزارش‌گیری (AC-09، AC-10): درآمد و محصولات پرفروش فقط از سفارش‌های
    «تکمیل‌شده» (status=done) محاسبه می‌شوند؛ سفارش‌های «جدید»، «در حال پیگیری»
    و «لغوشده» در این دو شاخص شمرده نمی‌شوند.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        orders = Order.objects.filter(owner=request.user)

        counts = orders.aggregate(
            new=Count("id", filter=Q(status=Order.Status.NEW)),
            pending=Count("id", filter=Q(status=Order.Status.PENDING)),
            done=Count("id", filter=Q(status=Order.Status.DONE)),
            cancelled=Count("id", filter=Q(status=Order.Status.CANCELLED)),
            total=Count("id"),
        )

        completed = orders.filter(status=Order.Status.DONE)
        revenue = completed.aggregate(
            completed_total=Sum("total_price", default=0),
            completed_orders=Count("id"),
        )

        bestsellers = (
            completed.values("product_id", "product_name_snapshot")
            .annotate(
                quantity=Sum("quantity", default=0),
                revenue=Sum("total_price", default=0),
                orders_count=Count("id"),
            )
            .order_by("-quantity", "product_name_snapshot")[:20]
        )

        return Response(
            {
                "counts": counts,
                "revenue": {
                    "completed_total": money(revenue["completed_total"]),
                    "completed_orders": revenue["completed_orders"],
                },
                "bestsellers": [
                    {
                        "product": row["product_id"],
                        "name": row["product_name_snapshot"],
                        "quantity": row["quantity"],
                        "revenue": money(row["revenue"]),
                        "orders_count": row["orders_count"],
                    }
                    for row in bestsellers
                ],
            }
        )
