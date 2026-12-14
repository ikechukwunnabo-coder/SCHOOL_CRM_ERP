from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.permissions.permissions import (
    HasActiveInstitutionRole,
    HasInstitutionContext,
    HasModuleVerbPermission,
    IsAuthenticatedAndActive,
    IsCampusScoped,
    IsInstitutionScoped,
)
from apps.permissions.services import user_can_access_campus_id

from .models import (
    InventoryCategory,
    InventoryItem,
    StockBalance,
    StockCount,
    StockCountLine,
    StockMovement,
    Store,
)
from .services import complete_stock_count, record_stock_movement, reverse_stock_movement


def serializer_for(model_class, read_only=()):
    class Serializer(serializers.ModelSerializer):
        class Meta:
            model = model_class
            fields = "__all__"
            read_only_fields = [
                "id",
                "created_at",
                "updated_at",
                "created_by",
                "updated_by",
                *read_only,
            ]

    Serializer.__name__ = f"{model_class.__name__}Serializer"
    return Serializer


class ScopedInventoryMixin:
    permission_classes = [
        IsAuthenticatedAndActive,
        HasInstitutionContext,
        HasActiveInstitutionRole,
        HasModuleVerbPermission,
        IsInstitutionScoped,
        IsCampusScoped,
    ]
    module = "inventory"
    verb = "view"
    verb_map = {
        "create": "create",
        "update": "update",
        "partial_update": "update",
        "destroy": "delete_or_archive",
    }

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        user = self.request.user
        qs = self.queryset
        if user.is_superuser:
            return qs
        qs = qs.filter(institution_id=user.institution_id)
        has_campus = any(field.name == "campus" for field in qs.model._meta.fields)
        if has_campus and getattr(user, "campus_id", None):
            qs = qs.filter(Q(campus_id=user.campus_id) | Q(campus_id__isnull=True))
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        extra = {"created_by": user, "updated_by": user}
        if not user.is_superuser:
            extra["institution"] = user.institution
            if any(field.name == "campus" for field in serializer.Meta.model._meta.fields):
                extra["campus"] = user.campus
        serializer.save(**extra)

    def perform_update(self, serializer):
        user = self.request.user
        extra = {"updated_by": user}
        if not user.is_superuser:
            extra["institution"] = user.institution
            if any(field.name == "campus" for field in serializer.Meta.model._meta.fields):
                extra["campus"] = user.campus
        serializer.save(**extra)


class InventoryCategoryViewSet(ScopedInventoryMixin, viewsets.ModelViewSet):
    queryset = InventoryCategory.objects.select_related("institution")
    serializer_class = serializer_for(InventoryCategory)


class StoreViewSet(ScopedInventoryMixin, viewsets.ModelViewSet):
    queryset = Store.objects.select_related("institution", "campus")
    serializer_class = serializer_for(Store)


class InventoryItemSerializer(serializers.ModelSerializer):
    stock_on_hand = serializers.SerializerMethodField()
    is_stock_tracked = serializers.BooleanField(read_only=True)

    class Meta:
        model = InventoryItem
        fields = [
            "id",
            "institution",
            "sku",
            "name",
            "description",
            "category",
            "unit_of_measure",
            "barcode",
            "item_type",
            "reorder_level",
            "minimum_stock_level",
            "maximum_stock_level",
            "is_active",
            "is_stock_tracked",
            "stock_on_hand",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "created_by", "updated_by"]

    def get_stock_on_hand(self, obj):
        value = getattr(obj, "stock_on_hand", None)
        return value if value is not None else None


class InventoryItemViewSet(ScopedInventoryMixin, viewsets.ModelViewSet):
    queryset = InventoryItem.objects.select_related("institution", "category")
    serializer_class = InventoryItemSerializer

    @action(detail=False, methods=["get"])
    def low_stock(self, request):
        balance_filter = Q()
        user = request.user
        if not user.is_superuser and getattr(user, "campus_id", None):
            balance_filter = Q(stock_balances__campus_id=user.campus_id) | Q(
                stock_balances__campus_id__isnull=True
            )
        qs = (
            self.get_queryset()
            .filter(
                is_active=True,
                item_type__in=(
                    InventoryItem.ItemType.CONSUMABLE,
                    InventoryItem.ItemType.STOCK_MANAGED,
                ),
                reorder_level__isnull=False,
            )
            .annotate(
                stock_on_hand=Coalesce(
                    Sum("stock_balances__quantity_on_hand", filter=balance_filter),
                    Decimal("0"),
                )
            )
            .filter(stock_on_hand__lte=F("reorder_level"))
        )
        return Response(self.get_serializer(qs, many=True).data)


class StockBalanceViewSet(ScopedInventoryMixin, viewsets.ReadOnlyModelViewSet):
    queryset = StockBalance.objects.select_related("institution", "campus", "item", "store")
    serializer_class = serializer_for(StockBalance)


class StockMovementSerializer(serializers.ModelSerializer):
    direction = serializers.ChoiceField(
        choices=StockMovement.Direction.choices, required=False
    )

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "item",
            "store",
            "to_store",
            "movement_type",
            "direction",
            "quantity",
            "unit_cost",
            "reference_type",
            "reference_id",
            "reason",
            "occurred_at",
            "approved_by",
            "reversal_of",
            "is_reversed",
            "created_at",
            "created_by",
        ]
        read_only_fields = ["id", "created_at", "created_by", "is_reversed", "reversal_of"]


class StockReversalSerializer(serializers.Serializer):
    reason = serializers.CharField(allow_blank=False)
    approved_by = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.all())


class StockMovementViewSet(
    ScopedInventoryMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = StockMovement.objects.select_related(
        "institution", "campus", "item", "store", "to_store", "created_by", "approved_by"
    )
    serializer_class = StockMovementSerializer
    verb_map = {"create": "create", "reverse": "reverse_or_refund"}

    def perform_create(self, serializer):
        data = serializer.validated_data
        user = self.request.user
        if not user.is_superuser:
            if data["item"].institution_id != user.institution_id:
                raise PermissionDenied("The item is outside your institution scope.")
            for store in (data.get("store"), data.get("to_store")):
                if store and (
                    store.institution_id != user.institution_id
                    or not user_can_access_campus_id(user, store.campus_id)
                ):
                    raise PermissionDenied("The store is outside your scope.")
        movements = record_stock_movement(
            item=data["item"],
            store=data["store"],
            to_store=data.get("to_store"),
            movement_type=data["movement_type"],
            direction=data.get("direction"),
            quantity=data["quantity"],
            unit_cost=data.get("unit_cost"),
            reference_type=data.get("reference_type", ""),
            reference_id=data.get("reference_id", ""),
            reason=data.get("reason", ""),
            occurred_at=data.get("occurred_at"),
            actor=self.request.user,
            approved_by=data.get("approved_by"),
            reversal_of=data.get("reversal_of"),
        )
        serializer.instance = movements[0]

    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        movement = self.get_object()
        serializer = StockReversalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        approved_by = serializer.validated_data["approved_by"]
        user = request.user
        if not user.is_superuser and approved_by.institution_id != user.institution_id:
            raise PermissionDenied("The approver is outside your institution scope.")
        reversals = reverse_stock_movement(
            movement=movement,
            reason=serializer.validated_data["reason"],
            approved_by=approved_by,
            actor=user,
        )
        return Response(
            StockMovementSerializer(reversals, many=True).data,
            status=status.HTTP_201_CREATED,
        )


class StockCountSerializer(serializers.ModelSerializer):
    total_lines = serializers.SerializerMethodField()
    variance_total = serializers.SerializerMethodField()

    class Meta:
        model = StockCount
        fields = [
            "id",
            "institution",
            "campus",
            "store",
            "reference",
            "count_date",
            "notes",
            "status",
            "completed_at",
            "approved_by",
            "reconciliation_reference_id",
            "total_lines",
            "variance_total",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
        ]
        read_only_fields = [
            "id",
            "status",
            "completed_at",
            "approved_by",
            "reconciliation_reference_id",
            "total_lines",
            "variance_total",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
        ]

    def validate(self, attrs):
        store = attrs.get("store") or getattr(self.instance, "store", None)
        campus = attrs.get("campus") or getattr(self.instance, "campus", None)
        if store and campus and store.campus_id and store.campus_id != campus.pk:
            raise ValidationError({"campus": "Campus must match the store campus."})
        return attrs

    def get_total_lines(self, obj):
        return obj.lines.count()

    def get_variance_total(self, obj):
        total = Decimal("0")
        for line in obj.lines.all():
            if line.variance is not None:
                total += line.variance
        return total


class StockCountCompletionSerializer(serializers.Serializer):
    approved_by = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.all())
    reason = serializers.CharField(required=False, allow_blank=True)


class StockCountViewSet(ScopedInventoryMixin, viewsets.ModelViewSet):
    queryset = StockCount.objects.select_related(
        "institution", "campus", "store", "approved_by", "created_by", "updated_by"
    )
    serializer_class = StockCountSerializer
    verb_map = {**ScopedInventoryMixin.verb_map, "complete": "approve"}

    def _validate_store_scope(self, store, user):
        if user.is_superuser:
            return
        if store.institution_id != user.institution_id:
            raise PermissionDenied("The store is outside your institution scope.")
        if not user_can_access_campus_id(user, store.campus_id):
            raise PermissionDenied("The store is outside your campus scope.")

    def perform_create(self, serializer):
        self._validate_store_scope(serializer.validated_data["store"], self.request.user)
        super().perform_create(serializer)

    def perform_update(self, serializer):
        store = serializer.validated_data.get("store", serializer.instance.store)
        self._validate_store_scope(store, self.request.user)
        super().perform_update(serializer)

    def perform_destroy(self, instance):
        if instance.status != StockCount.Status.DRAFT:
            raise ValidationError({"stock_count": "Only draft stock counts can be deleted."})
        super().perform_destroy(instance)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        stock_count = self.get_object()
        serializer = StockCountCompletionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        approved_by = serializer.validated_data["approved_by"]
        user = request.user
        if not user.is_superuser and approved_by.institution_id != user.institution_id:
            raise PermissionDenied("The approver is outside your institution scope.")
        movements = complete_stock_count(
            stock_count=stock_count,
            approved_by=approved_by,
            actor=user,
            reason=serializer.validated_data.get("reason", ""),
        )
        stock_count.refresh_from_db()
        return Response(
            {
                "count": StockCountSerializer(stock_count).data,
                "movements": StockMovementSerializer(movements, many=True).data,
            },
            status=status.HTTP_201_CREATED if movements else status.HTTP_200_OK,
        )


class StockCountLineSerializer(serializers.ModelSerializer):
    variance = serializers.SerializerMethodField()

    class Meta:
        model = StockCountLine
        fields = [
            "id",
            "stock_count",
            "item",
            "expected_quantity",
            "counted_quantity",
            "variance",
            "notes",
            "is_reconciled",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
        ]
        read_only_fields = [
            "id",
            "expected_quantity",
            "variance",
            "is_reconciled",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
        ]

    def get_variance(self, obj):
        return obj.variance

    def validate_counted_quantity(self, value):
        if value is not None and value < 0:
            raise ValidationError("Counted quantity cannot be negative.")
        return value

    def validate(self, attrs):
        stock_count = attrs.get("stock_count") or getattr(self.instance, "stock_count", None)
        item = attrs.get("item") or getattr(self.instance, "item", None)
        if stock_count and stock_count.status != StockCount.Status.DRAFT:
            raise ValidationError({"stock_count": "Lines can only be changed on draft counts."})
        if stock_count and item:
            if item.institution_id != stock_count.institution_id:
                raise ValidationError({"item": "Item must belong to the stock count institution."})
            if not item.is_stock_tracked:
                raise ValidationError({"item": "This item type does not support stock counts."})
        return attrs


class StockCountLineViewSet(ScopedInventoryMixin, viewsets.ModelViewSet):
    queryset = StockCountLine.objects.select_related(
        "stock_count", "item", "created_by", "updated_by"
    )
    serializer_class = StockCountLineSerializer

    def get_queryset(self):
        qs = super().get_queryset().select_related(
            "stock_count__store", "item", "created_by", "updated_by"
        )
        user = self.request.user
        if user.is_superuser or not getattr(user, "campus_id", None):
            return qs
        return qs.filter(
            Q(stock_count__campus_id=user.campus_id) | Q(stock_count__campus_id__isnull=True)
        )

    def _validate_scope(self, stock_count, item, user):
        if user.is_superuser:
            return
        if stock_count.institution_id != user.institution_id:
            raise PermissionDenied("The stock count is outside your institution scope.")
        if not user_can_access_campus_id(user, stock_count.campus_id):
            raise PermissionDenied("The stock count is outside your campus scope.")
        if item.institution_id != user.institution_id:
            raise PermissionDenied("The item is outside your institution scope.")

    def perform_create(self, serializer):
        data = serializer.validated_data
        user = self.request.user
        self._validate_scope(data["stock_count"], data["item"], user)
        balance = StockBalance.objects.filter(
            item=data["item"],
            store=data["stock_count"].store,
        ).first()
        serializer.save(
            expected_quantity=balance.quantity_on_hand if balance else Decimal("0"),
            created_by=user,
            updated_by=user,
        )

    def perform_update(self, serializer):
        data = serializer.validated_data
        stock_count = data.get("stock_count", serializer.instance.stock_count)
        item = data.get("item", serializer.instance.item)
        self._validate_scope(stock_count, item, self.request.user)
        serializer.save(updated_by=self.request.user)

    def perform_destroy(self, instance):
        if instance.stock_count.status != StockCount.Status.DRAFT:
            raise ValidationError({"stock_count": "Lines can only be deleted on draft counts."})
        super().perform_destroy(instance)
