from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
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
from apps.students.models import Student

from .models import (
    Hostel,
    HostelAttendance,
    HostelBed,
    HostelIncident,
    HostelOccupancy,
    HostelRoom,
    HostelRoommatePreference,
    HostelWarden,
)
from .services import (
    allocate_bed,
    check_out,
    record_hostel_attendance,
    report_incident,
    set_bed_status,
    set_roommate_preference,
    suggest_roommates,
    update_hostel_attendance,
    update_incident_status,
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


HostelSerializer = serializer_for(Hostel)
HostelRoomSerializer = serializer_for(HostelRoom)
HostelBedSerializer = serializer_for(HostelBed, read_only=("status",))
HostelWardenSerializer = serializer_for(HostelWarden)
HostelOccupancySerializer = serializer_for(
    HostelOccupancy, read_only=("status", "check_in_at", "check_out_at")
)
HostelIncidentSerializer = serializer_for(
    HostelIncident,
    read_only=(
        "status",
        "reported_at",
        "reported_by",
        "resolved_at",
        "resolved_by",
        "closed_at",
    ),
)
HostelAttendanceSerializer = serializer_for(
    HostelAttendance,
    read_only=("campus", "hostel", "marked_by", "marked_at"),
)


class HostelRoommatePreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = HostelRoommatePreference
        fields = "__all__"
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
            "institution",
            "campus",
        ]
        validators = []


class BedStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=HostelBed.Status.choices)
    notes = serializers.CharField(required=False, allow_blank=True)


class OccupancyActionSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)


class IncidentStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=HostelIncident.Status.choices)
    notes = serializers.CharField(required=False, allow_blank=True)
    action_taken = serializers.CharField(required=False, allow_blank=True)


class HostelAttendanceStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=HostelAttendance.Status.choices)
    notes = serializers.CharField(required=False, allow_blank=True)


class ScopedHostelMixin:
    permission_classes = [
        IsAuthenticatedAndActive,
        HasInstitutionContext,
        HasActiveInstitutionRole,
        HasModuleVerbPermission,
        IsInstitutionScoped,
        IsCampusScoped,
    ]
    module = "hostel"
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
            "hostel",
            "room",
            "bed",
            "employee",
            "student",
            "preferred_student",
            "occupancy",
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


class HostelViewSet(ScopedHostelMixin, viewsets.ModelViewSet):
    queryset = Hostel.objects.select_related("institution", "campus")
    serializer_class = HostelSerializer


class HostelRoomViewSet(ScopedHostelMixin, viewsets.ModelViewSet):
    queryset = HostelRoom.objects.select_related("institution", "campus", "hostel")
    serializer_class = HostelRoomSerializer


class HostelBedViewSet(ScopedHostelMixin, viewsets.ModelViewSet):
    queryset = HostelBed.objects.select_related(
        "institution", "campus", "room", "room__hostel"
    )
    serializer_class = HostelBedSerializer
    verb_map = {**ScopedHostelMixin.verb_map, "set_status": "update"}

    @action(detail=True, methods=["post"])
    def set_status(self, request, pk=None):
        bed = self.get_object()
        serializer = BedStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        bed = set_bed_status(
            bed=bed,
            status=serializer.validated_data["status"],
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(HostelBedSerializer(bed).data)


class HostelWardenViewSet(ScopedHostelMixin, viewsets.ModelViewSet):
    queryset = HostelWarden.objects.select_related(
        "institution", "campus", "hostel", "employee"
    )
    serializer_class = HostelWardenSerializer


class HostelOccupancyViewSet(ScopedHostelMixin, viewsets.ModelViewSet):
    queryset = HostelOccupancy.objects.select_related(
        "institution", "campus", "student", "bed", "bed__room", "bed__room__hostel"
    )
    serializer_class = HostelOccupancySerializer
    verb_map = {**ScopedHostelMixin.verb_map, "check_out": "update"}

    def perform_create(self, serializer):
        data = serializer.validated_data
        user = self.request.user
        self._validate_related(data, user)
        occupancy = allocate_bed(
            student=data["student"],
            bed=data["bed"],
            actor=user,
            notes=data.get("notes", ""),
        )
        serializer.instance = occupancy

    @action(detail=True, methods=["post"])
    def check_out(self, request, pk=None):
        occupancy = self.get_object()
        serializer = OccupancyActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        occupancy = check_out(
            occupancy=occupancy,
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(HostelOccupancySerializer(occupancy).data)


class HostelIncidentViewSet(
    ScopedHostelMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = HostelIncident.objects.select_related(
        "institution",
        "campus",
        "hostel",
        "room",
        "bed",
        "student",
        "reported_by",
        "resolved_by",
    )
    serializer_class = HostelIncidentSerializer
    verb_map = {**ScopedHostelMixin.verb_map, "set_status": "update"}

    def perform_create(self, serializer):
        data = serializer.validated_data
        user = self.request.user
        self._validate_related(data, user)
        incident = report_incident(
            hostel=data["hostel"],
            incident_type=data["incident_type"],
            description=data["description"],
            severity=data.get("severity", HostelIncident.Severity.MEDIUM),
            room=data.get("room"),
            bed=data.get("bed"),
            student=data.get("student"),
            reported_at=data.get("reported_at"),
            action_taken=data.get("action_taken", ""),
            notes=data.get("notes", ""),
            actor=user,
        )
        serializer.instance = incident

    @action(detail=True, methods=["post"])
    def set_status(self, request, pk=None):
        incident = self.get_object()
        serializer = IncidentStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        incident = update_incident_status(
            incident=incident,
            status=serializer.validated_data["status"],
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
            action_taken=serializer.validated_data.get("action_taken", ""),
        )
        return Response(HostelIncidentSerializer(incident).data)


class HostelAttendanceViewSet(
    ScopedHostelMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = HostelAttendance.objects.select_related(
        "institution",
        "campus",
        "hostel",
        "occupancy",
        "occupancy__student",
        "occupancy__bed",
        "occupancy__bed__room",
        "marked_by",
    )
    serializer_class = HostelAttendanceSerializer
    verb_map = {**ScopedHostelMixin.verb_map, "set_status": "update"}

    def perform_create(self, serializer):
        data = serializer.validated_data
        user = self.request.user
        occupancy = data["occupancy"]
        self._validate_related(data, user)
        self._validate_related({"hostel": occupancy.bed.room.hostel}, user)
        attendance = record_hostel_attendance(
            occupancy=occupancy,
            attendance_date=data.get("attendance_date") or timezone.localdate(),
            period=data["period"],
            status=data["status"],
            notes=data.get("notes", ""),
            actor=user,
        )
        serializer.instance = attendance

    @action(detail=True, methods=["post"])
    def set_status(self, request, pk=None):
        attendance = self.get_object()
        serializer = HostelAttendanceStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attendance = update_hostel_attendance(
            attendance=attendance,
            status=serializer.validated_data["status"],
            notes=serializer.validated_data.get("notes", ""),
            actor=request.user,
        )
        return Response(HostelAttendanceSerializer(attendance).data)


class HostelRoommatePreferenceViewSet(
    ScopedHostelMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    queryset = HostelRoommatePreference.objects.select_related(
        "institution",
        "campus",
        "student",
        "preferred_student",
    )
    serializer_class = HostelRoommatePreferenceSerializer

    def perform_create(self, serializer):
        data = serializer.validated_data
        user = self.request.user
        self._validate_related(data, user)
        preference = set_roommate_preference(
            student=data["student"],
            preferred_student=data["preferred_student"],
            preference_type=data.get(
                "preference_type",
                HostelRoommatePreference.PreferenceType.PREFER,
            ),
            status=data.get("status", HostelRoommatePreference.Status.ACTIVE),
            notes=data.get("notes", ""),
            actor=user,
        )
        serializer.instance = preference

    @action(detail=False, methods=["get"])
    def suggest(self, request):
        student_id = request.query_params.get("student")
        if not student_id:
            raise ValidationError({"student": "A student is required."})
        students = Student.objects.all()
        user = request.user
        if not user.is_superuser:
            students = students.filter(institution_id=user.institution_id)
            if getattr(user, "campus_id", None):
                students = students.filter(
                    Q(campus_id=user.campus_id) | Q(campus_id__isnull=True)
                )
        student = get_object_or_404(students, pk=student_id)
        try:
            limit = int(request.query_params.get("limit", 10))
        except (TypeError, ValueError):
            raise ValidationError({"limit": "Limit must be an integer."}) from None
        limit = max(1, min(limit, 50))
        return Response(suggest_roommates(student=student, limit=limit))
