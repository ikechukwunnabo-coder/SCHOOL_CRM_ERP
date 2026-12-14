from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.asset_management.models import Asset
from apps.inventory.models import Store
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
    GoodsReceivedNote,
    GoodsReceivedNoteLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequisition,
    PurchaseRequisitionLine,
    Supplier,
    SupplierQuotation,
    SupplierQuotationLine,
    SupplierReturn,
    SupplierReturnAsset,
    SupplierReturnLine,
)
from .services import (
    accept_quotation,
    approve_purchase_order,
    approve_requisition,
    create_purchase_order_from_quotation,
    create_supplier_return,
    receive_goods,
    receive_quotation,
    reject_quotation,
    reject_requisition,
    submit_requisition,
)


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


SupplierSerializer = serializer_for(Supplier)
PurchaseRequisitionSerializer = serializer_for(
    PurchaseRequisition,
    read_only=(
        "status",
        "approved_by",
        "approved_at",
        "submitted_by",
        "submitted_at",
        "rejected_by",
        "rejected_at",
        "decision_notes",
    ),
)
PurchaseRequisitionLineSerializer = serializer_for(PurchaseRequisitionLine)
SupplierQuotationSerializer = serializer_for(
    SupplierQuotation,
    read_only=(
        "status",
        "received_by",
        "received_at",
        "accepted_by",
        "accepted_at",
        "rejected_by",
        "rejected_at",
        "decision_notes",
    ),
)
SupplierQuotationLineSerializer = serializer_for(SupplierQuotationLine)
PurchaseOrderSerializer = serializer_for(
    PurchaseOrder,
    read_only=("status", "approved_by", "approved_at", "total_amount"),
)
PurchaseOrderLineSerializer = serializer_for(
    PurchaseOrderLine,
    read_only=("received_quantity",),
)
GoodsReceivedNoteSerializer = serializer_for(
    GoodsReceivedNote,
    read_only=("status", "inventory_reference_id"),
)
GoodsReceivedNoteLineSerializer = serializer_for(
    GoodsReceivedNoteLine,
    read_only=("inventory_movement_reference_id", "asset_routing_required"),
)
SupplierReturnSerializer = serializer_for(
    SupplierReturn,
    read_only=("status",),
)


class SupplierReturnAssetSerializer(serializers.ModelSerializer):
    asset_tag = serializers.CharField(source="asset.asset_tag", read_only=True)
    serial_number = serializers.CharField(source="asset.serial_number", read_only=True)
    name = serializers.CharField(source="asset.name", read_only=True)
    status = serializers.CharField(source="asset.status", read_only=True)

    class Meta:
        model = SupplierReturnAsset
        fields = (
            "id",
            "supplier_return_line",
            "asset",
            "asset_tag",
            "serial_number",
            "name",
            "status",
            "created_at",
        )
        read_only_fields = fields


class SupplierReturnLineSerializer(serializers.ModelSerializer):
    returned_assets = SupplierReturnAssetSerializer(many=True, read_only=True)

    class Meta:
        model = SupplierReturnLine
        fields = "__all__"
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
            "supplier_return",
            "grn_line",
            "item",
            "quantity_returned",
            "unit_cost",
            "inventory_movement_reference_id",
            "notes",
        ]


class ScopedProcurementMixin:
    permission_classes = [
        IsAuthenticatedAndActive,
        HasInstitutionContext,
        HasActiveInstitutionRole,
        HasModuleVerbPermission,
        IsInstitutionScoped,
        IsCampusScoped,
    ]
    module = "procurement"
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

    def _validate_related(self, data, user):
        if user.is_superuser:
            return
        related_names = (
            "campus",
            "supplier",
            "requisition",
            "quotation",
            "item",
            "store",
            "purchase_order",
            "order_line",
            "grn",
            "grn_line",
            "order",
        )
        for name in related_names:
            value = data.get(name)
            if value is None:
                continue
            institution_id = getattr(value, "institution_id", None)
            if institution_id and institution_id != user.institution_id:
                raise PermissionDenied(f"The {name} is outside your institution scope.")
            campus_id = getattr(value, "campus_id", None)
            if campus_id is not None and not user_can_access_campus_id(user, campus_id):
                raise PermissionDenied(f"The {name} is outside your campus scope.")

    def _validate_transition_user(self, user):
        if (
            not self.request.user.is_superuser
            and user.institution_id != self.request.user.institution_id
        ):
            raise PermissionDenied("The user is outside your institution scope.")

    def perform_create(self, serializer):
        user = self.request.user
        self._validate_related(serializer.validated_data, user)
        extra = {"created_by": user, "updated_by": user}
        if not user.is_superuser:
            extra["institution"] = user.institution
            if any(field.name == "campus" for field in serializer.Meta.model._meta.fields):
                extra["campus"] = user.campus
        serializer.save(**extra)

    def perform_update(self, serializer):
        self._validate_related(serializer.validated_data, self.request.user)
        extra = {"updated_by": self.request.user}
        if not self.request.user.is_superuser:
            extra["institution"] = self.request.user.institution
            if any(field.name == "campus" for field in serializer.Meta.model._meta.fields):
                extra["campus"] = self.request.user.campus
        serializer.save(**extra)


class SupplierViewSet(ScopedProcurementMixin, viewsets.ModelViewSet):
    queryset = Supplier.objects.select_related("institution", "campus")
    serializer_class = SupplierSerializer


class PurchaseRequisitionViewSet(ScopedProcurementMixin, viewsets.ModelViewSet):
    queryset = PurchaseRequisition.objects.select_related(
        "institution",
        "campus",
        "requested_by",
        "approved_by",
        "submitted_by",
        "rejected_by",
    )
    serializer_class = PurchaseRequisitionSerializer
    verb_map = {
        **ScopedProcurementMixin.verb_map,
        "submit": "submit",
        "approve": "approve",
        "reject": "reject",
    }

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        requisition = self.get_object()
        serializer = RequisitionSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        requisition = submit_requisition(
            requisition=requisition,
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(PurchaseRequisitionSerializer(requisition).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        requisition = self.get_object()
        serializer = RequisitionApprovalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        approved_by = serializer.validated_data["approved_by"]
        self._validate_transition_user(approved_by)
        requisition = approve_requisition(
            requisition=requisition,
            approved_by=approved_by,
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(PurchaseRequisitionSerializer(requisition).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        requisition = self.get_object()
        serializer = RequisitionRejectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rejected_by = serializer.validated_data["rejected_by"]
        self._validate_transition_user(rejected_by)
        requisition = reject_requisition(
            requisition=requisition,
            rejected_by=rejected_by,
            actor=request.user,
            notes=serializer.validated_data["notes"],
        )
        return Response(PurchaseRequisitionSerializer(requisition).data)


class PurchaseRequisitionLineViewSet(ScopedProcurementMixin, viewsets.ModelViewSet):
    queryset = PurchaseRequisitionLine.objects.select_related(
        "institution", "requisition", "item"
    )
    serializer_class = PurchaseRequisitionLineSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser or not getattr(user, "campus_id", None):
            return qs
        return qs.filter(
            Q(requisition__campus_id=user.campus_id)
            | Q(requisition__campus_id__isnull=True)
        )


class SupplierQuotationViewSet(ScopedProcurementMixin, viewsets.ModelViewSet):
    queryset = SupplierQuotation.objects.select_related(
        "institution",
        "campus",
        "supplier",
        "requisition",
        "received_by",
        "accepted_by",
        "rejected_by",
    )
    serializer_class = SupplierQuotationSerializer
    verb_map = {
        **ScopedProcurementMixin.verb_map,
        "receive": "receive",
        "accept": "accept",
        "reject": "reject",
        "create_purchase_order": "create",
    }

    @action(detail=True, methods=["post"])
    def receive(self, request, pk=None):
        quotation = self.get_object()
        serializer = QuotationReceiptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        quotation = receive_quotation(
            quotation=quotation,
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(SupplierQuotationSerializer(quotation).data)

    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        quotation = self.get_object()
        serializer = QuotationAcceptanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        accepted_by = serializer.validated_data["accepted_by"]
        self._validate_transition_user(accepted_by)
        quotation = accept_quotation(
            quotation=quotation,
            accepted_by=accepted_by,
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(SupplierQuotationSerializer(quotation).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        quotation = self.get_object()
        serializer = QuotationRejectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rejected_by = serializer.validated_data["rejected_by"]
        self._validate_transition_user(rejected_by)
        quotation = reject_quotation(
            quotation=quotation,
            rejected_by=rejected_by,
            actor=request.user,
            notes=serializer.validated_data["notes"],
        )
        return Response(SupplierQuotationSerializer(quotation).data)

    @action(detail=True, methods=["post"], url_path="create-purchase-order")
    def create_purchase_order(self, request, pk=None):
        quotation = self.get_object()
        serializer = PurchaseOrderFromQuotationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        order = create_purchase_order_from_quotation(
            quotation=quotation,
            reference=data.get("reference", ""),
            order_date=data.get("order_date"),
            notes=data.get("notes", ""),
            actor=request.user,
        )
        return Response(
            PurchaseOrderSerializer(order).data,
            status=status.HTTP_201_CREATED,
        )


class SupplierQuotationLineViewSet(ScopedProcurementMixin, viewsets.ModelViewSet):
    queryset = SupplierQuotationLine.objects.select_related("institution", "quotation", "item")
    serializer_class = SupplierQuotationLineSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser or not getattr(user, "campus_id", None):
            return qs
        return qs.filter(
            Q(quotation__campus_id=user.campus_id) | Q(quotation__campus_id__isnull=True)
        )


class RequisitionSubmitSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)


class RequisitionApprovalSerializer(serializers.Serializer):
    approved_by = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.all())
    notes = serializers.CharField(required=False, allow_blank=True)


class RequisitionRejectionSerializer(serializers.Serializer):
    rejected_by = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.all())
    notes = serializers.CharField()


class QuotationReceiptSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)


class QuotationAcceptanceSerializer(serializers.Serializer):
    accepted_by = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.all())
    notes = serializers.CharField(required=False, allow_blank=True)


class QuotationRejectionSerializer(serializers.Serializer):
    rejected_by = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.all())
    notes = serializers.CharField()


class PurchaseOrderFromQuotationSerializer(serializers.Serializer):
    reference = serializers.CharField(max_length=80, required=False, allow_blank=True)
    order_date = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)


class SupplierReturnLineRequestSerializer(serializers.Serializer):
    grn_line = serializers.PrimaryKeyRelatedField(queryset=GoodsReceivedNoteLine.objects.all())
    quantity_returned = serializers.DecimalField(max_digits=14, decimal_places=3)
    asset_ids = serializers.PrimaryKeyRelatedField(
        queryset=Asset.objects.all(),
        many=True,
        required=False,
        allow_empty=False,
    )
    unit_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, allow_null=True
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class SupplierReturnRequestSerializer(serializers.Serializer):
    reference = serializers.CharField(max_length=80, required=False, allow_blank=True)
    returned_date = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)
    lines = SupplierReturnLineRequestSerializer(many=True)


class PurchaseOrderApprovalSerializer(serializers.Serializer):
    approved_by = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.all())


class GoodsReceiptLineSerializer(serializers.Serializer):
    order_line = serializers.PrimaryKeyRelatedField(queryset=PurchaseOrderLine.objects.all())
    quantity_received = serializers.DecimalField(max_digits=14, decimal_places=3)
    unit_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, allow_null=True
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class GoodsReceiptSerializer(serializers.Serializer):
    store = serializers.PrimaryKeyRelatedField(queryset=Store.objects.all())
    reference = serializers.CharField(max_length=80, required=False, allow_blank=True)
    received_date = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)
    lines = GoodsReceiptLineSerializer(many=True)


class PurchaseOrderViewSet(ScopedProcurementMixin, viewsets.ModelViewSet):
    queryset = PurchaseOrder.objects.select_related(
        "institution", "campus", "supplier", "requisition", "quotation", "approved_by"
    )
    serializer_class = PurchaseOrderSerializer
    verb_map = {
        **ScopedProcurementMixin.verb_map,
        "approve": "approve",
        "receive": "receive",
    }

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        order = self.get_object()
        serializer = PurchaseOrderApprovalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        approved_by = serializer.validated_data["approved_by"]
        user = request.user
        if not user.is_superuser and approved_by.institution_id != user.institution_id:
            raise PermissionDenied("The approver is outside your institution scope.")
        order = approve_purchase_order(
            order=order,
            approved_by=approved_by,
            actor=user,
        )
        return Response(PurchaseOrderSerializer(order).data)

    @action(detail=True, methods=["post"])
    def receive(self, request, pk=None):
        order = self.get_object()
        serializer = GoodsReceiptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user
        self._validate_related(data, user)
        for line in data["lines"]:
            self._validate_related(line, user)
        grn = receive_goods(
            order=order,
            store=data["store"],
            lines=data["lines"],
            actor=user,
            received_by=user,
            reference=data.get("reference", ""),
            received_date=data.get("received_date"),
            notes=data.get("notes", ""),
        )
        return Response(
            GoodsReceivedNoteSerializer(grn).data,
            status=status.HTTP_201_CREATED,
        )


class PurchaseOrderLineViewSet(ScopedProcurementMixin, viewsets.ModelViewSet):
    queryset = PurchaseOrderLine.objects.select_related("institution", "order", "item")
    serializer_class = PurchaseOrderLineSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser or not getattr(user, "campus_id", None):
            return qs
        return qs.filter(Q(order__campus_id=user.campus_id) | Q(order__campus_id__isnull=True))


class GoodsReceivedNoteViewSet(
    ScopedProcurementMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = GoodsReceivedNote.objects.select_related(
        "institution", "campus", "purchase_order", "store", "received_by"
    )
    serializer_class = GoodsReceivedNoteSerializer
    verb_map = {
        **ScopedProcurementMixin.verb_map,
        "return_goods": "return_to_supplier",
    }

    @action(detail=True, methods=["post"], url_path="return")
    def return_goods(self, request, pk=None):
        grn = self.get_object()
        serializer = SupplierReturnRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        self._validate_related(data, request.user)
        for line in data["lines"]:
            self._validate_related(line, request.user)
        supplier_return = create_supplier_return(
            grn=grn,
            lines=data["lines"],
            actor=request.user,
            returned_by=request.user,
            reference=data.get("reference", ""),
            returned_date=data.get("returned_date"),
            notes=data.get("notes", ""),
        )
        return Response(
            SupplierReturnSerializer(supplier_return).data,
            status=status.HTTP_201_CREATED,
        )


class GoodsReceivedNoteLineViewSet(
    ScopedProcurementMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = GoodsReceivedNoteLine.objects.select_related(
        "institution", "grn", "order_line", "item"
    )
    serializer_class = GoodsReceivedNoteLineSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser or not getattr(user, "campus_id", None):
            return qs
        return qs.filter(Q(grn__campus_id=user.campus_id) | Q(grn__campus_id__isnull=True))


class SupplierReturnViewSet(
    ScopedProcurementMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = SupplierReturn.objects.select_related(
        "institution", "campus", "grn", "returned_by"
    )
    serializer_class = SupplierReturnSerializer


class SupplierReturnLineViewSet(
    ScopedProcurementMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = SupplierReturnLine.objects.select_related(
        "institution", "supplier_return", "grn_line", "item"
    ).prefetch_related("returned_assets__asset")
    serializer_class = SupplierReturnLineSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser or not getattr(user, "campus_id", None):
            return qs
        return qs.filter(
            Q(supplier_return__campus_id=user.campus_id)
            | Q(supplier_return__campus_id__isnull=True)
        )


class SupplierReturnAssetViewSet(
    ScopedProcurementMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = SupplierReturnAsset.objects.select_related(
        "institution",
        "supplier_return_line__supplier_return",
        "asset",
    )
    serializer_class = SupplierReturnAssetSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser or not getattr(user, "campus_id", None):
            return qs
        return qs.filter(
            Q(supplier_return_line__supplier_return__campus_id=user.campus_id)
            | Q(supplier_return_line__supplier_return__campus_id__isnull=True)
        )
