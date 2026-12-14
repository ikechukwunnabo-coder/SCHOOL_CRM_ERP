from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.audit.services import log_event
from apps.core.exceptions import ConflictError
from apps.institutions.models import Campus, Institution
from apps.permissions.permissions import (
    HasActiveInstitutionRole,
    HasInstitutionContext,
    HasModuleVerbPermission,
    IsAuthenticatedAndActive,
    IsCampusScoped,
    IsInstitutionScoped,
)
from apps.permissions.services import user_can_access_campus_id

from .barcodes import barcode_svg
from .models import (
    Asset,
    AssetAccountingPolicy,
    AssetAssignment,
    AssetCategory,
    AssetDepreciation,
    AssetDisposalRequest,
    AssetMaintenanceSchedule,
)
from .policy import (
    PolicyError,
    approve_asset_accounting_policy,
    ensure_default_asset_accounting_policy,
    resolve_asset_accounting_policy,
    retire_asset_accounting_policy,
    serialize_resolved_policy,
)
from .services import (
    approve_disposal_request,
    assign_asset,
    complete_maintenance,
    create_asset,
    dispose_asset,
    record_depreciation,
    record_disposal_proceeds,
    reject_disposal_request,
    request_disposal,
    return_asset_to_store,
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


AssetCategorySerializer = serializer_for(AssetCategory)


class AssetSerializer(serializers.ModelSerializer):
    current_book_value = serializers.SerializerMethodField()

    class Meta:
        model = Asset
        fields = [
            "id",
            "institution",
            "campus",
            "category",
            "item",
            "store",
            "procurement_grn_line",
            "asset_tag",
            "serial_number",
            "name",
            "description",
            "purchase_date",
            "purchase_cost",
            "depreciation_method",
            "useful_life_months",
            "residual_value",
            "accumulated_depreciation",
            "depreciation_posted_through",
            "current_book_value",
            "status",
            "assigned_to",
            "assigned_at",
            "disposal_date",
            "disposal_reason",
            "notes",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
        ]
        read_only_fields = [
            "id",
            "institution",
            "asset_tag",
            "status",
            "accumulated_depreciation",
            "depreciation_posted_through",
            "current_book_value",
            "assigned_to",
            "assigned_at",
            "disposal_date",
            "disposal_reason",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
        ]

    def get_current_book_value(self, obj):
        cost = Decimal(str(obj.purchase_cost or 0))
        accumulated = Decimal(str(obj.accumulated_depreciation or 0))
        return cost - accumulated


AssetAssignmentSerializer = serializer_for(AssetAssignment)
AssetDepreciationSerializer = serializer_for(AssetDepreciation)
AssetMaintenanceScheduleSerializer = serializer_for(
    AssetMaintenanceSchedule,
    read_only=("status", "completed_at", "completed_by"),
)


class AssetAssignSerializer(serializers.Serializer):
    assigned_to = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.all())
    notes = serializers.CharField(required=False, allow_blank=True)


class AssetReturnSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)


class AssetDisposeSerializer(serializers.Serializer):
    reason = serializers.CharField(allow_blank=False)


class AssetDepreciationRequestSerializer(serializers.Serializer):
    period = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)


class MaintenanceCompleteSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)
    create_next = serializers.BooleanField(default=False)
    next_date = serializers.DateField(required=False)


AssetDisposalRequestSerializer = serializer_for(
    AssetDisposalRequest,
    read_only=(
        "status",
        "requested_at",
        "requested_by",
        "approved_by",
        "approved_at",
        "rejection_reason",
        "journal_entry",
        "proceeds_amount",
        "proceeds_recorded_at",
        "proceeds_recorded_by",
        "proceeds_journal_entry",
    ),
)


class AssetDisposalRequestCreateSerializer(serializers.Serializer):
    reason = serializers.CharField(allow_blank=False)


class AssetDisposalRejectSerializer(serializers.Serializer):
    reason = serializers.CharField(allow_blank=False)


class AssetDisposalProceedsSerializer(serializers.Serializer):
    proceeds_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.01")
    )


class AssetAccountingPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = AssetAccountingPolicy
        fields = "__all__"
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
            "status",
            "approved_by",
            "approved_at",
        ]

    def validate(self, attrs):
        instance = self.instance
        institution = attrs.get("institution") or getattr(instance, "institution", None)
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if institution is None and user is not None and not getattr(user, "is_superuser", False):
            institution = getattr(user, "institution", None)
        if institution is None:
            raise ValidationError({"institution": "An institution is required."})
        campus = attrs.get("campus")
        if campus is None and instance is not None:
            campus = instance.campus
        if campus is not None and campus.institution_id != institution.pk:
            raise ValidationError({"campus": "The campus is outside the institution scope."})
        account_fields = (
            "depreciation_expense_account",
            "accumulated_depreciation_account",
            "asset_cost_account",
            "disposal_loss_account",
            "disposal_proceeds_account",
            "disposal_gain_account",
        )
        for field in account_fields:
            account = attrs.get(field)
            if field not in attrs and instance is not None:
                account = getattr(instance, field)
            if account is not None and (
                account.institution_id != institution.pk or not account.is_active
            ):
                raise ValidationError(
                    {field: "The ledger account must be active and in the policy institution."}
                )
        effective_from = attrs.get("effective_from")
        if effective_from is None and instance is not None:
            effective_from = instance.effective_from
        effective_to = attrs.get("effective_to")
        if effective_to is None and instance is not None:
            effective_to = instance.effective_to
        if effective_from and effective_to and effective_to < effective_from:
            raise ValidationError({"effective_to": "Effective end must follow effective start."})
        method = attrs.get("depreciation_method")
        if method is None and instance is not None:
            method = instance.depreciation_method
        life = attrs.get("useful_life_months")
        if life is None and instance is not None:
            life = instance.useful_life_months
        if method == Asset.DepreciationMethod.STRAIGHT_LINE and not life:
            raise ValidationError(
                {"useful_life_months": "Straight-line policies require a useful life."}
            )
        residual = attrs.get("residual_value")
        if residual is None and instance is not None:
            residual = instance.residual_value
        if Decimal(str(residual or 0)) < 0:
            raise ValidationError({"residual_value": "Residual value cannot be negative."})
        return attrs


class ScopedAssetMixin:
    permission_classes = [
        IsAuthenticatedAndActive,
        HasInstitutionContext,
        HasActiveInstitutionRole,
        HasModuleVerbPermission,
        IsInstitutionScoped,
        IsCampusScoped,
    ]
    module = "asset_management"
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
        for name in (
            "campus",
            "category",
            "item",
            "store",
            "procurement_grn_line",
            "asset",
            "depreciation_expense_account",
            "accumulated_depreciation_account",
            "asset_cost_account",
            "disposal_loss_account",
            "disposal_proceeds_account",
            "disposal_gain_account",
        ):
            value = data.get(name)
            if value is None:
                continue
            institution_id = getattr(value, "institution_id", None)
            if institution_id and institution_id != user.institution_id:
                raise PermissionDenied(f"The {name} is outside your institution scope.")
            campus_id = getattr(value, "campus_id", None)
            if campus_id is not None and not user_can_access_campus_id(user, campus_id):
                raise PermissionDenied(f"The {name} is outside your campus scope.")

    def perform_create(self, serializer):
        user = self.request.user
        self._validate_related(serializer.validated_data, user)
        institution = user.institution if not user.is_superuser else None
        if institution is None:
            raise PermissionDenied("An institution context is required to create an asset.")
        data = serializer.validated_data
        asset = create_asset(
            institution=institution,
            campus=data.get("campus"),
            category=data["category"],
            name=data["name"],
            serial_number=data.get("serial_number", ""),
            item=data.get("item"),
            store=data.get("store"),
            procurement_grn_line=data.get("procurement_grn_line"),
            description=data.get("description", ""),
            purchase_date=data.get("purchase_date"),
            purchase_cost=data.get("purchase_cost"),
            depreciation_method=data.get("depreciation_method"),
            useful_life_months=data.get("useful_life_months"),
            residual_value=data.get("residual_value"),
            notes=data.get("notes", ""),
            actor=user,
        )
        serializer.instance = asset

    def perform_update(self, serializer):
        self._validate_related(serializer.validated_data, self.request.user)
        serializer.save(updated_by=self.request.user)


class AssetCategoryViewSet(ScopedAssetMixin, viewsets.ModelViewSet):
    queryset = AssetCategory.objects.select_related("institution")
    serializer_class = AssetCategorySerializer

    def perform_create(self, serializer):
        user = self.request.user
        extra = {"created_by": user, "updated_by": user}
        if not user.is_superuser:
            extra["institution"] = user.institution
        serializer.save(**extra)


class AssetViewSet(ScopedAssetMixin, viewsets.ModelViewSet):
    queryset = Asset.objects.select_related(
        "institution",
        "campus",
        "category",
        "item",
        "store",
        "procurement_grn_line",
        "assigned_to",
    )
    serializer_class = AssetSerializer
    verb_map = {
        **ScopedAssetMixin.verb_map,
        "assign": "assign",
        "return_to_store": "return_to_store",
        "dispose": "dispose",
        "request_disposal": "dispose",
        "approve_disposal": "approve",
        "reject_disposal": "approve",
        "record_proceeds": "approve",
        "depreciate": "depreciate",
        "barcode": "print",
    }

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        asset = self.get_object()
        serializer = AssetAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assigned_to = serializer.validated_data["assigned_to"]
        user = request.user
        if not user.is_superuser and assigned_to.institution_id != user.institution_id:
            raise PermissionDenied("The assignee is outside your institution scope.")
        assignment = assign_asset(
            asset=asset,
            assigned_to=assigned_to,
            actor=user,
            notes=serializer.validated_data.get("notes", ""),
        )
        asset.refresh_from_db()
        return Response(
            {
                "assignment": AssetAssignmentSerializer(assignment).data,
                "asset": AssetSerializer(asset).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def return_to_store(self, request, pk=None):
        asset = self.get_object()
        serializer = AssetReturnSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        asset = return_asset_to_store(
            asset=asset,
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(AssetSerializer(asset).data)

    @action(detail=True, methods=["post"])
    def dispose(self, request, pk=None):
        asset = self.get_object()
        serializer = AssetDisposeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        asset = dispose_asset(
            asset=asset,
            reason=serializer.validated_data["reason"],
            actor=request.user,
        )
        return Response(AssetSerializer(asset).data)

    @action(detail=True, methods=["post"], url_path="request-disposal")
    def request_disposal(self, request, pk=None):
        asset = self.get_object()
        serializer = AssetDisposalRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        disposal_request = request_disposal(
            asset=asset,
            reason=serializer.validated_data["reason"],
            actor=request.user,
        )
        return Response(
            AssetDisposalRequestSerializer(disposal_request).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="approve-disposal")
    def approve_disposal(self, request, pk=None):
        asset = self.get_object()
        pending = (
            AssetDisposalRequest.objects.filter(
                asset=asset, status=AssetDisposalRequest.Status.PENDING
            )
            .order_by("-requested_at")
            .first()
        )
        if pending is None:
            return Response(
                {"detail": "No pending disposal request exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        disposal_request = approve_disposal_request(
            disposal_request=pending, actor=request.user
        )
        asset.refresh_from_db()
        return Response(
            {
                "disposal_request": AssetDisposalRequestSerializer(disposal_request).data,
                "asset": AssetSerializer(asset).data,
            }
        )

    @action(detail=True, methods=["post"], url_path="record-proceeds")
    def record_proceeds(self, request, pk=None):
        asset = self.get_object()
        serializer = AssetDisposalProceedsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        disposed = (
            AssetDisposalRequest.objects.filter(
                asset=asset, status=AssetDisposalRequest.Status.DISPOSED
            )
            .order_by("-approved_at", "-requested_at")
            .first()
        )
        if disposed is None:
            return Response(
                {"detail": "No disposed asset request exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        disposal_request = record_disposal_proceeds(
            disposal_request=disposed,
            proceeds_amount=serializer.validated_data["proceeds_amount"],
            actor=request.user,
        )
        asset.refresh_from_db()
        return Response(
            {
                "disposal_request": AssetDisposalRequestSerializer(disposal_request).data,
                "asset": AssetSerializer(asset).data,
            }
        )

    @action(detail=True, methods=["post"], url_path="reject-disposal")
    def reject_disposal(self, request, pk=None):
        asset = self.get_object()
        serializer = AssetDisposalRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pending = (
            AssetDisposalRequest.objects.filter(
                asset=asset, status=AssetDisposalRequest.Status.PENDING
            )
            .order_by("-requested_at")
            .first()
        )
        if pending is None:
            return Response(
                {"detail": "No pending disposal request exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        disposal_request = reject_disposal_request(
            disposal_request=pending,
            reason=serializer.validated_data["reason"],
            actor=request.user,
        )
        return Response(AssetDisposalRequestSerializer(disposal_request).data)

    @action(detail=True, methods=["post"])
    def depreciate(self, request, pk=None):
        asset = self.get_object()
        serializer = AssetDepreciationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        entry = record_depreciation(
            asset=asset,
            period=data.get("period"),
            notes=data.get("notes", ""),
            actor=request.user,
        )
        return Response(
            AssetDepreciationSerializer(entry).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get"])
    def barcode(self, request, pk=None):
        asset = self.get_object()
        value = asset.asset_tag
        return Response(
            {
                "asset_id": str(asset.id),
                "asset_tag": value,
                "barcode": value,
                "barcode_svg": barcode_svg(value),
                "label_title": asset.name,
            }
        )


class AssetAssignmentViewSet(
    ScopedAssetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = AssetAssignment.objects.select_related(
        "institution", "campus", "asset", "assigned_to", "assigned_by"
    )
    serializer_class = AssetAssignmentSerializer


class AssetDepreciationViewSet(
    ScopedAssetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = AssetDepreciation.objects.select_related(
        "institution", "campus", "asset", "posted_by"
    )
    serializer_class = AssetDepreciationSerializer


class AssetMaintenanceScheduleViewSet(ScopedAssetMixin, viewsets.ModelViewSet):
    queryset = AssetMaintenanceSchedule.objects.select_related(
        "institution", "campus", "asset", "completed_by"
    )
    serializer_class = AssetMaintenanceScheduleSerializer
    verb_map = {
        **ScopedAssetMixin.verb_map,
        "complete": "maintain",
    }

    def perform_create(self, serializer):
        user = self.request.user
        self._validate_related(serializer.validated_data, user)
        extra = {"created_by": user, "updated_by": user}
        if not user.is_superuser:
            extra["institution"] = user.institution
            extra["campus"] = user.campus
        serializer.save(**extra)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        schedule = self.get_object()
        serializer = MaintenanceCompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        schedule, next_schedule = complete_maintenance(
            schedule=schedule,
            actor=request.user,
            notes=data.get("notes", ""),
            create_next=data["create_next"],
            next_date=data.get("next_date"),
        )
        return Response(
            {
                "schedule": AssetMaintenanceScheduleSerializer(schedule).data,
                "next_schedule": (
                    AssetMaintenanceScheduleSerializer(next_schedule).data
                    if next_schedule
                    else None
                ),
            }
        )


class AssetDisposalRequestViewSet(
    ScopedAssetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = AssetDisposalRequest.objects.select_related(
        "institution", "campus", "asset", "requested_by", "approved_by", "journal_entry"
    )
    serializer_class = AssetDisposalRequestSerializer


class AssetAccountingPolicyViewSet(ScopedAssetMixin, viewsets.ModelViewSet):
    queryset = AssetAccountingPolicy.objects.select_related(
        "institution",
        "campus",
        "depreciation_expense_account",
        "accumulated_depreciation_account",
            "asset_cost_account",
            "disposal_loss_account",
            "disposal_proceeds_account",
            "disposal_gain_account",
        )
    serializer_class = AssetAccountingPolicySerializer
    verb = "configure"
    verb_map = {
        **ScopedAssetMixin.verb_map,
        "resolve": "configure",
        "bootstrap": "configure",
        "approve": "approve",
        "retire": "configure",
    }

    def _policy_context(self, request):
        user = request.user
        if user.is_superuser:
            institution_id = request.query_params.get("institution")
            if not institution_id:
                raise ValidationError(
                    {"institution": "An institution query parameter is required."}
                )
            institution = get_object_or_404(Institution, pk=institution_id)
            campus_id = request.query_params.get("campus")
            campus = get_object_or_404(Campus, pk=campus_id) if campus_id else None
        else:
            institution = user.institution
            campus = getattr(user, "campus", None)
        if institution is None:
            raise ValidationError({"institution": "An institution context is required."})
        if campus is not None and campus.institution_id != institution.pk:
            raise ValidationError({"campus": "The campus is outside the institution scope."})
        return institution, campus

    def perform_create(self, serializer):
        user = self.request.user
        self._validate_related(serializer.validated_data, user)
        extra = {
            "created_by": user,
            "updated_by": user,
            "status": AssetAccountingPolicy.Status.DRAFT,
            "is_active": False,
            "approved_by": None,
            "approved_at": None,
        }
        if not user.is_superuser:
            extra["institution"] = user.institution
            extra.setdefault("campus", user.campus)
        serializer.save(**extra)

    def perform_update(self, serializer):
        if serializer.instance.status != AssetAccountingPolicy.Status.DRAFT:
            raise ConflictError("Only draft policies can be edited; retire the active policy.")
        self._validate_related(serializer.validated_data, self.request.user)
        serializer.save(updated_by=self.request.user)

    def perform_destroy(self, instance):
        if instance.status != AssetAccountingPolicy.Status.DRAFT:
            raise ConflictError("Only draft policies can be deleted; retire the active policy.")
        super().perform_destroy(instance)

    @action(detail=True, methods=["post"])
    def approve(self, request, *args, **kwargs):
        policy = self.get_object()
        try:
            approved = approve_asset_accounting_policy(
                policy=policy, actor=request.user
            )
        except PolicyError as exc:
            raise ConflictError(str(exc)) from exc
        log_event(
            "asset_management.policy_approved",
            actor=request.user,
            target_type="asset_management.AssetAccountingPolicy",
            target_id=str(approved.pk),
            institution_id=approved.institution_id,
            campus_id=approved.campus_id,
            metadata={"code": approved.code},
            request=request,
        )
        return Response(self.get_serializer(approved).data)

    @action(detail=True, methods=["post"])
    def retire(self, request, *args, **kwargs):
        policy = self.get_object()
        try:
            retired = retire_asset_accounting_policy(policy=policy, actor=request.user)
        except PolicyError as exc:
            raise ConflictError(str(exc)) from exc
        log_event(
            "asset_management.policy_retired",
            actor=request.user,
            target_type="asset_management.AssetAccountingPolicy",
            target_id=str(retired.pk),
            institution_id=retired.institution_id,
            campus_id=retired.campus_id,
            metadata={"code": retired.code},
            request=request,
        )
        return Response(self.get_serializer(retired).data)

    @action(detail=False, methods=["get"])
    def resolve(self, request):
        institution, campus = self._policy_context(request)
        policy = resolve_asset_accounting_policy(
            institution=institution, campus=campus, as_of=request.query_params.get("as_of")
        )
        return Response(serialize_resolved_policy(policy))

    @action(detail=False, methods=["post"])
    def bootstrap(self, request):
        institution, campus = self._policy_context(request)
        as_of = request.data.get("as_of")
        policy = ensure_default_asset_accounting_policy(
            institution=institution,
            campus=campus,
            as_of=as_of,
            actor=request.user,
        )
        return Response(
            AssetAccountingPolicySerializer(policy).data,
            status=status.HTTP_201_CREATED,
        )
