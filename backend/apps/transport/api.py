from django.db.models import Q
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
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
    Route,
    RouteStop,
    StudentRouteAssignment,
    TransportStaff,
    Vehicle,
    VehicleFuelLog,
)
from .services import (
    assign_student_to_route,
    record_vehicle_fuel,
    set_vehicle_status,
    unassign_student,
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


VehicleSerializer = serializer_for(Vehicle, read_only=("status",))
TransportStaffSerializer = serializer_for(TransportStaff)
RouteSerializer = serializer_for(Route)
RouteStopSerializer = serializer_for(RouteStop)
StudentRouteAssignmentSerializer = serializer_for(
    StudentRouteAssignment, read_only=("status", "effective_end")
)
VehicleFuelLogSerializer = serializer_for(VehicleFuelLog, read_only=("total_cost",))


class VehicleStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Vehicle.Status.choices)
    notes = serializers.CharField(required=False, allow_blank=True)


class AssignmentActionSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)


class ScopedTransportMixin:
    permission_classes = [
        IsAuthenticatedAndActive,
        HasInstitutionContext,
        HasActiveInstitutionRole,
        HasModuleVerbPermission,
        IsInstitutionScoped,
        IsCampusScoped,
    ]
    module = "transport"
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
        for name in (
            "campus",
            "employee",
            "student",
            "route",
            "vehicle",
            "pickup_stop",
            "dropoff_stop",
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
        extra = {"created_by": user, "updated_by": user}
        if not user.is_superuser:
            extra["institution"] = user.institution
            extra["campus"] = user.campus
        serializer.save(**extra)

    def perform_update(self, serializer):
        self._validate_related(serializer.validated_data, self.request.user)
        extra = {"updated_by": self.request.user}
        if not self.request.user.is_superuser:
            extra["institution"] = self.request.user.institution
            extra["campus"] = self.request.user.campus
        serializer.save(**extra)


class VehicleViewSet(ScopedTransportMixin, viewsets.ModelViewSet):
    queryset = Vehicle.objects.select_related("institution", "campus")
    serializer_class = VehicleSerializer
    verb_map = {**ScopedTransportMixin.verb_map, "set_status": "update"}

    @action(detail=True, methods=["post"])
    def set_status(self, request, pk=None):
        vehicle = self.get_object()
        serializer = VehicleStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        vehicle = set_vehicle_status(
            vehicle=vehicle,
            status=serializer.validated_data["status"],
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(VehicleSerializer(vehicle).data)


class VehicleFuelLogViewSet(
    ScopedTransportMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = VehicleFuelLog.objects.select_related(
        "institution", "campus", "vehicle"
    )
    serializer_class = VehicleFuelLogSerializer

    def perform_create(self, serializer):
        data = serializer.validated_data
        user = self.request.user
        self._validate_related(data, user)
        fuel_log = record_vehicle_fuel(
            vehicle=data["vehicle"],
            logged_on=data.get("logged_on"),
            odometer_reading=data["odometer_reading"],
            fuel_type=data["fuel_type"],
            litres=data["litres"],
            unit_cost=data["unit_cost"],
            station=data.get("station", ""),
            receipt_reference=data.get("receipt_reference", ""),
            notes=data.get("notes", ""),
            actor=user,
        )
        serializer.instance = fuel_log


class TransportStaffViewSet(ScopedTransportMixin, viewsets.ModelViewSet):
    queryset = TransportStaff.objects.select_related(
        "institution", "campus", "employee"
    )
    serializer_class = TransportStaffSerializer


class RouteViewSet(ScopedTransportMixin, viewsets.ModelViewSet):
    queryset = Route.objects.select_related("institution", "campus")
    serializer_class = RouteSerializer


class RouteStopViewSet(ScopedTransportMixin, viewsets.ModelViewSet):
    queryset = RouteStop.objects.select_related("institution", "campus", "route")
    serializer_class = RouteStopSerializer


class StudentRouteAssignmentViewSet(ScopedTransportMixin, viewsets.ModelViewSet):
    queryset = StudentRouteAssignment.objects.select_related(
        "institution",
        "campus",
        "student",
        "route",
        "pickup_stop",
        "dropoff_stop",
    )
    serializer_class = StudentRouteAssignmentSerializer
    verb_map = {**ScopedTransportMixin.verb_map, "unassign": "update"}

    def perform_create(self, serializer):
        data = serializer.validated_data
        user = self.request.user
        self._validate_related(data, user)
        assignment = assign_student_to_route(
            student=data["student"],
            route=data["route"],
            pickup_stop=data.get("pickup_stop"),
            dropoff_stop=data.get("dropoff_stop"),
            effective_start=data.get("effective_start"),
            actor=user,
            notes=data.get("notes", ""),
        )
        serializer.instance = assignment

    @action(detail=True, methods=["post"])
    def unassign(self, request, pk=None):
        assignment = self.get_object()
        serializer = AssignmentActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = unassign_student(
            assignment=assignment,
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(StudentRouteAssignmentSerializer(assignment).data)
