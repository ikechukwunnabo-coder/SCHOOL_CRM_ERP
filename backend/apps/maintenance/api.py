from django.db.models import Q
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.core.throttling import WebhookRateThrottle
from apps.inventory.models import InventoryItem, Store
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
    MaintenanceRequest,
    WorkOrder,
    WorkOrderDispatch,
    WorkOrderDispatchEvent,
    WorkOrderPartIssue,
    WorkOrderUpdate,
)
from .services import (
    MAINTENANCE_PROVIDER_CALLBACK_STATUSES,
    acknowledge_work_order_dispatch,
    assign_work_order,
    cancel_work_order,
    complete_work_order,
    create_request,
    create_work_order,
    dispatch_work_order,
    issue_work_order_part,
    process_maintenance_provider_webhook,
    send_sla_reminders,
    start_work_order,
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


MaintenanceRequestSerializer = serializer_for(
    MaintenanceRequest, read_only=("source", "status")
)
class WorkOrderSerializer(
    serializer_for(
        WorkOrder,
        read_only=(
            "request",
            "asset",
            "vehicle",
            "title",
            "status",
            "started_at",
            "completed_at",
            "journal_entry",
        ),
    )
):
    parts_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True
    )
    sla_breached = serializers.BooleanField(read_only=True)


WorkOrderPartIssueSerializer = serializer_for(
    WorkOrderPartIssue, read_only=("stock_movement", "issued_at", "issued_by")
)
WorkOrderDispatchSerializer = serializer_for(
    WorkOrderDispatch,
    read_only=(
        "work_order",
        "dispatched_at",
        "acknowledged_at",
        "delivery_attempted_at",
        "delivery_error",
    ),
)
WorkOrderDispatchEventSerializer = serializer_for(WorkOrderDispatchEvent)
WorkOrderUpdateSerializer = serializer_for(WorkOrderUpdate)


class WorkOrderCreateSerializer(serializers.Serializer):
    assigned_to = serializers.UUIDField(required=False)
    vendor = serializers.CharField(max_length=150, required=False, allow_blank=True)
    scheduled_at = serializers.DateTimeField(required=False)
    estimated_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class WorkOrderAssignSerializer(serializers.Serializer):
    assigned_to = serializers.UUIDField()
    notes = serializers.CharField(required=False, allow_blank=True)


class WorkOrderActionSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)


class WorkOrderCompleteSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)
    actual_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False
    )


class WorkOrderDispatchCreateSerializer(serializers.Serializer):
    provider = serializers.CharField(max_length=150)
    provider_reference = serializers.CharField(
        max_length=120, required=False, allow_blank=True
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class WorkOrderDispatchAcknowledgeSerializer(serializers.Serializer):
    provider_reference = serializers.CharField(
        max_length=120, required=False, allow_blank=True
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class MaintenanceProviderWebhookSerializer(serializers.Serializer):
    event_id = serializers.CharField(max_length=120)
    dispatch = serializers.UUIDField()
    provider = serializers.CharField(
        max_length=150, required=False, allow_blank=True
    )
    provider_reference = serializers.CharField(
        max_length=120, required=False, allow_blank=True
    )
    status = serializers.ChoiceField(
        choices=list(MAINTENANCE_PROVIDER_CALLBACK_STATUSES)
    )
    detail = serializers.CharField(required=False, allow_blank=True)


class WorkOrderSlaReminderSerializer(serializers.Serializer):
    window_minutes = serializers.IntegerField(required=False, min_value=0)


class WorkOrderPartIssueCreateSerializer(serializers.Serializer):
    item = serializers.UUIDField()
    store = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=14, decimal_places=3)
    unit_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class ScopedMaintenanceMixin:
    permission_classes = [
        IsAuthenticatedAndActive,
        HasInstitutionContext,
        HasActiveInstitutionRole,
        HasModuleVerbPermission,
        IsInstitutionScoped,
        IsCampusScoped,
    ]
    module = "maintenance"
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
        queryset = self.queryset
        if user.is_superuser:
            return queryset
        queryset = queryset.filter(institution_id=user.institution_id)
        if getattr(user, "campus_id", None):
            queryset = queryset.filter(Q(campus_id=user.campus_id) | Q(campus_id__isnull=True))
        return queryset

    def _validate_related(self, data, user):
        if user.is_superuser:
            return
        for name in ("campus", "asset", "vehicle", "requested_by", "assigned_to"):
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
        data = serializer.validated_data
        self._validate_related(data, user)
        institution = data.get("institution") or user.institution
        if institution is None:
            raise ValidationError({"institution": "This field is required for superusers."})
        campus = data.get("campus")
        if not user.is_superuser:
            institution = user.institution
            campus = user.campus
        request = create_request(
            institution=institution,
            campus=campus,
            asset=data.get("asset"),
            vehicle=data.get("vehicle"),
            title=data["title"],
            description=data.get("description", ""),
            priority=data.get("priority", MaintenanceRequest.Priority.MEDIUM),
            location=data.get("location", ""),
            requested_by=user,
            actor=user,
            notes=data.get("notes", ""),
        )
        serializer.instance = request

    def perform_update(self, serializer):
        self._validate_related(serializer.validated_data, self.request.user)
        extra = {"updated_by": self.request.user}
        if not self.request.user.is_superuser:
            extra["institution"] = self.request.user.institution
            extra["campus"] = self.request.user.campus
        serializer.save(**extra)


class MaintenanceRequestViewSet(ScopedMaintenanceMixin, viewsets.ModelViewSet):
    queryset = MaintenanceRequest.objects.select_related(
        "institution", "campus", "asset", "vehicle", "requested_by"
    )
    serializer_class = MaintenanceRequestSerializer
    verb_map = {
        **ScopedMaintenanceMixin.verb_map,
        "create_work_order": "create",
    }

    @action(detail=True, methods=["post"])
    def create_work_order(self, request, pk=None):
        maintenance_request = self.get_object()
        serializer = WorkOrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        work_order = create_work_order(
            request=maintenance_request,
            assigned_to=serializer.validated_data.get("assigned_to"),
            vendor=serializer.validated_data.get("vendor", ""),
            scheduled_at=serializer.validated_data.get("scheduled_at"),
            estimated_cost=serializer.validated_data.get("estimated_cost"),
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(WorkOrderSerializer(work_order).data, status=201)


class WorkOrderViewSet(ScopedMaintenanceMixin, viewsets.ReadOnlyModelViewSet):
    queryset = WorkOrder.objects.select_related(
        "institution",
        "campus",
        "request",
        "asset",
        "vehicle",
        "assigned_to",
        "journal_entry",
    )
    serializer_class = WorkOrderSerializer
    verb_map = {
        **ScopedMaintenanceMixin.verb_map,
        "assign": "assign",
        "start": "maintain",
        "complete": "maintain",
        "cancel": "maintain",
        "issue_part": "maintain",
        "dispatch_provider": "maintain",
        "acknowledge_dispatch": "maintain",
        "send_sla_reminders": "maintain",
    }

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        work_order = self.get_object()
        serializer = WorkOrderAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        work_order = assign_work_order(
            work_order=work_order,
            assigned_to=serializer.validated_data["assigned_to"],
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(WorkOrderSerializer(work_order).data)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        work_order = self.get_object()
        serializer = WorkOrderActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        work_order = start_work_order(
            work_order=work_order,
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(WorkOrderSerializer(work_order).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        work_order = self.get_object()
        serializer = WorkOrderCompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        work_order = complete_work_order(
            work_order=work_order,
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
            actual_cost=serializer.validated_data.get("actual_cost"),
        )
        return Response(WorkOrderSerializer(work_order).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        work_order = self.get_object()
        serializer = WorkOrderActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        work_order = cancel_work_order(
            work_order=work_order,
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(WorkOrderSerializer(work_order).data)

    @action(detail=True, methods=["post"], url_path="dispatch")
    def dispatch_provider(self, request, pk=None):
        work_order = self.get_object()
        serializer = WorkOrderDispatchCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dispatch = dispatch_work_order(
            work_order=work_order,
            provider=serializer.validated_data["provider"],
            provider_reference=serializer.validated_data.get(
                "provider_reference", ""
            ),
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(WorkOrderDispatchSerializer(dispatch).data, status=201)

    @action(detail=True, methods=["post"], url_path="acknowledge-dispatch")
    def acknowledge_dispatch(self, request, pk=None):
        work_order = self.get_object()
        serializer = WorkOrderDispatchAcknowledgeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dispatch = acknowledge_work_order_dispatch(
            work_order=work_order,
            provider_reference=serializer.validated_data.get(
                "provider_reference", ""
            ),
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(WorkOrderDispatchSerializer(dispatch).data)

    @action(detail=False, methods=["post"], url_path="send-sla-reminders")
    def send_sla_reminders(self, request):
        serializer = WorkOrderSlaReminderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reminders = send_sla_reminders(
            queryset=self.get_queryset(),
            window_minutes=serializer.validated_data.get("window_minutes"),
            actor=request.user,
        )
        return Response({"count": len(reminders)})

    @action(detail=True, methods=["post"], url_path="issue-part")
    def issue_part(self, request, pk=None):
        work_order = self.get_object()
        serializer = WorkOrderPartIssueCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = InventoryItem.objects.filter(
            pk=serializer.validated_data["item"],
            institution_id=work_order.institution_id,
        ).first()
        if item is None:
            raise ValidationError({"item": "Unknown inventory item."})
        store = Store.objects.filter(
            pk=serializer.validated_data["store"],
            institution_id=work_order.institution_id,
        ).first()
        if store is None:
            raise ValidationError({"store": "Unknown inventory store."})
        issue = issue_work_order_part(
            work_order=work_order,
            item=item,
            store=store,
            quantity=serializer.validated_data["quantity"],
            unit_cost=serializer.validated_data.get("unit_cost"),
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(WorkOrderPartIssueSerializer(issue).data, status=201)


class WorkOrderUpdateViewSet(ScopedMaintenanceMixin, viewsets.ReadOnlyModelViewSet):
    queryset = WorkOrderUpdate.objects.select_related(
        "institution", "campus", "work_order", "actor"
    )
    serializer_class = WorkOrderUpdateSerializer


class WorkOrderPartIssueViewSet(ScopedMaintenanceMixin, viewsets.ReadOnlyModelViewSet):
    queryset = WorkOrderPartIssue.objects.select_related(
        "institution", "campus", "work_order", "item", "store", "issued_by"
    )
    serializer_class = WorkOrderPartIssueSerializer


class WorkOrderDispatchViewSet(ScopedMaintenanceMixin, viewsets.ReadOnlyModelViewSet):
    queryset = WorkOrderDispatch.objects.select_related(
        "institution", "campus", "work_order"
    )
    serializer_class = WorkOrderDispatchSerializer


class WorkOrderDispatchEventViewSet(
    ScopedMaintenanceMixin, viewsets.ReadOnlyModelViewSet
):
    queryset = WorkOrderDispatchEvent.objects.select_related(
        "institution", "campus", "dispatch", "dispatch__work_order"
    )
    serializer_class = WorkOrderDispatchEventSerializer


class MaintenanceProviderWebhookViewSet(viewsets.ViewSet):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [WebhookRateThrottle]

    @action(detail=False, methods=["post"], url_path="receive")
    def receive(self, request):
        serializer = MaintenanceProviderWebhookSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        signature = request.headers.get("X-Maintenance-Signature", "")
        event = process_maintenance_provider_webhook(
            raw_body=request.body or b"",
            signature=signature,
            payload=request.data if isinstance(request.data, dict) else {},
        )
        return Response(
            {
                "id": str(event.id),
                "provider": event.provider,
                "event_id": event.event_id,
                "status": event.status,
                "dispatch_id": str(event.dispatch_id),
                "work_order_id": str(event.dispatch.work_order_id),
            }
        )
