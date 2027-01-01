"""سریالایزرهای API فروش (محصول و سفارش)."""
import datetime

from django.db import transaction
from rest_framework import serializers

from core.api import product_inactive, product_not_found
from sales.models import MAX_MONEY, Order, Product
from subscriptions.services import consume_order_quota, get_subscription


class StrictFieldsMixin:
    """
    رد فیلدهای ناشناخته/فقط‌خواندنی در بدنهٔ درخواست.
    مثال: ارسال total_price یا status در PATCH سفارش خطای اعتبارسنجی می‌دهد.
    """

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            writable = {name for name, field in self.fields.items() if not field.read_only}
            unknown = sorted(set(data.keys()) - writable)
            if unknown:
                raise serializers.ValidationError(
                    {key: ["این فیلد در این درخواست مجاز نیست."] for key in unknown}
                )
        return super().to_internal_value(data)


class ProductSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    owner = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "owner",
            "name",
            "price",
            "description",
            "stock",
            "image",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "owner", "created_at", "updated_at"]

    def validate_name(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("نام محصول الزامی است.")
        return value

    def validate_price(self, value):
        if value is None or value < 0 or value > MAX_MONEY:
            raise serializers.ValidationError(
                "قیمت باید عددی صحیح و بین ۰ تا ۹٫۹۹۹٫۹۹۹٫۹۹۹ تومان باشد."
            )
        return value


class OrderSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    owner = serializers.PrimaryKeyRelatedField(read_only=True)
    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(),
        required=False,
        allow_null=True,
        error_messages={
            "does_not_exist": "محصول انتخاب‌شده یافت نشد.",
            "incorrect_type": "شناسه محصول باید عدد باشد.",
            "null": "شناسه محصول نمی‌تواند تهی باشد.",
        },
    )
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    product_image_url = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id",
            "owner",
            "product",
            "product_name_snapshot",
            "unit_price_snapshot",
            "customer_name",
            "phone",
            "quantity",
            "total_price",
            "order_date",
            "status",
            "status_label",
            "description",
            "completed_at",
            "created_at",
            "product_image_url",
        ]
        read_only_fields = [
            "id",
            "owner",
            "total_price",
            "status",
            "status_label",
            "completed_at",
            "created_at",
            "product_image_url",
        ]
        extra_kwargs = {
            # در سفارش بدون محصول، این دو فیلد از ورودی خوانده می‌شوند (AC-06)؛
            # در سفارش دارای محصول، سرور مقدار آن‌ها را از خود محصول تعیین می‌کند.
            "product_name_snapshot": {"required": False, "allow_blank": True},
            "unit_price_snapshot": {"required": False},
        }

    def get_product_image_url(self, obj):
        if obj.product and obj.product.image:
            return obj.product.image.url
        return None

    def validate_customer_name(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("نام مشتری الزامی است.")
        return value

    def validate_order_date(self, value):
        if value and value > datetime.date.today():
            raise serializers.ValidationError("تاریخ سفارش نمی‌تواند در آینده باشد.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        instance = self.instance
        product_supplied = "product" in attrs
        product = attrs.get("product") if product_supplied else (instance.product if instance else None)

        if product is not None:
            if product.owner_id != user.id:
                # محصول کاربر دیگر: پاسخ ۴۰۰ بدون افشای وجود داده (AC-13)
                raise product_not_found()
            if not product.is_active and not (
                instance is not None and instance.product_id == product.id
            ):
                raise product_inactive()

            product_changed = instance is None or instance.product_id != product.id
            if product_changed:
                attrs["product_name_snapshot"] = product.name
                attrs["unit_price_snapshot"] = product.price
            else:
                # محصول تغییر نکرده است: snapshot اصلی دست‌نخورده می‌ماند (AC-07)
                attrs.pop("unit_price_snapshot", None)
                attrs.pop("product_name_snapshot", None)
            return attrs

        # ---------------- سفارش بدون محصول (AC-06) ----------------
        snapshot_name = attrs.get("product_name_snapshot")
        if snapshot_name is None and instance is not None:
            snapshot_name = instance.product_name_snapshot
        snapshot_name = (snapshot_name or "").strip()
        if not snapshot_name:
            raise serializers.ValidationError(
                {"product_name_snapshot": ["نام کالا یا شرح سفارش الزامی است."]}
            )
        attrs["product_name_snapshot"] = snapshot_name

        unit_price = attrs.get("unit_price_snapshot")
        if unit_price is None and instance is not None:
            # در ویرایش‌های بدون قیمت، قیمت ثبت‌شدهٔ قبلی حفظ می‌شود.
            unit_price = instance.unit_price_snapshot
        if unit_price is None:
            raise serializers.ValidationError(
                {"unit_price_snapshot": ["قیمت واحد الزامی است."]}
            )
        if unit_price < 0 or unit_price > MAX_MONEY:
            raise serializers.ValidationError(
                {"unit_price_snapshot": ["قیمت باید عددی صحیح و بین ۰ تا ۹٫۹۹۹٫۹۹۹٫۹۹۹ تومان باشد."]}
            )
        attrs["unit_price_snapshot"] = unit_price
        return attrs

    def create(self, validated_data):
        user = self.context["request"].user
        with transaction.atomic():
            # کنترل سقف ماهانه پلن و مصرف یک واحد سهمیه (AC-12)
            consume_order_quota(get_subscription(user))
            validated_data["owner"] = user
            return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data.pop("owner", None)
        with transaction.atomic():
            return super().update(instance, validated_data)


class OrderStatusSerializer(StrictFieldsMixin, serializers.Serializer):
    """بدنهٔ تغییر وضعیت سفارش (AC-08)."""

    status = serializers.ChoiceField(choices=Order.Status.choices)


class CustomerRowSerializer(StrictFieldsMixin, serializers.Serializer):
    """یک ردیف تجمیع مشتری (خروجی محاسبه‌شده از سفارش‌ها)."""

    customer_name = serializers.CharField()
    phone = serializers.CharField(allow_blank=True)
    orders_count = serializers.IntegerField()
    completed_total = serializers.DecimalField(max_digits=12, decimal_places=0)
    last_order_date = serializers.DateField()
