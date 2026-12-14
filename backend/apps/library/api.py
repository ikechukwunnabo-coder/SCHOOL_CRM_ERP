from django.core.files.base import ContentFile
from django.db.models import Q
from django.http import FileResponse
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.core.barcodes import barcode_svg
from apps.core.storage import prepare_document_upload, private_document_storage
from apps.core.throttling import PublicRateThrottle, WebhookRateThrottle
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

from .models import (
    Book,
    BookCopy,
    BookLoan,
    BookReservation,
    CatalogueImportBatch,
    DigitalResource,
    LibraryCategory,
    LibraryFine,
    LibraryMember,
)
from .services import (
    cancel_reservation,
    import_catalogue,
    import_catalogue_file,
    import_marc_catalogue_file,
    issue_book,
    process_library_notification_webhook,
    renew_loan,
    reserve_book,
    return_book,
    settle_fine,
    validate_external_url,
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


LibraryCategorySerializer = serializer_for(LibraryCategory)
BookSerializer = serializer_for(Book)
BookCopySerializer = serializer_for(BookCopy, read_only=("status",))
LibraryMemberSerializer = serializer_for(LibraryMember)


class BookLoanSerializer(serializers.ModelSerializer):
    due_at = serializers.DateTimeField(required=False)

    class Meta:
        model = BookLoan
        fields = [
            "id",
            "copy",
            "member",
            "due_at",
            "issued_at",
            "returned_at",
            "renewal_count",
            "status",
            "notes",
            "issued_by",
            "created_at",
            "created_by",
        ]
        read_only_fields = [
            "id",
            "issued_at",
            "returned_at",
            "renewal_count",
            "status",
            "issued_by",
            "created_at",
            "created_by",
        ]


BookReservationSerializer = serializer_for(
    BookReservation,
    read_only=("status", "fulfilled_at"),
)
LibraryFineSerializer = serializer_for(
    LibraryFine,
    read_only=("status", "paid_at", "assessed_at"),
)


class BookReturnSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)
    fine_per_day = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False
    )


class BookRenewSerializer(serializers.Serializer):
    days = serializers.IntegerField(min_value=1)
    notes = serializers.CharField(required=False, allow_blank=True)


class LibraryFineActionSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)


class CatalogueImportRequestSerializer(serializers.Serializer):
    source = serializers.CharField(max_length=120)
    rows = serializers.JSONField()
    institution = serializers.UUIDField(required=False)


class CatalogueFileImportSerializer(serializers.Serializer):
    file = serializers.FileField()
    source = serializers.CharField(max_length=120, required=False, allow_blank=True)
    institution = serializers.UUIDField(required=False)


class CatalogueMarcFileImportSerializer(serializers.Serializer):
    file = serializers.FileField()
    source = serializers.CharField(max_length=120, required=False, allow_blank=True)
    institution = serializers.UUIDField(required=False)


class DigitalResourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = DigitalResource
        fields = "__all__"
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
        ]

    def validate(self, attrs):
        instance = self.instance
        file_present = bool(attrs.get("file")) or (
            instance is not None and bool(instance.file) and "file" not in attrs
        )
        external_url = attrs.get("external_url")
        if external_url is None and instance is not None:
            external_url = instance.external_url
        url_present = bool(str(external_url or "").strip())
        if file_present == url_present:
            raise serializers.ValidationError(
                "Provide either a file or an external URL, but not both."
            )
        if url_present:
            attrs["external_url"] = validate_external_url(external_url)
        return attrs


class LibraryNotificationWebhookSerializer(serializers.Serializer):
    provider = serializers.CharField(max_length=40)
    event_id = serializers.CharField(max_length=120)
    notification = serializers.UUIDField()
    status = serializers.CharField(max_length=40)
    detail = serializers.CharField(required=False, allow_blank=True)


CatalogueImportBatchSerializer = serializer_for(
    CatalogueImportBatch,
    read_only=(
        "status",
        "total_rows",
        "imported_books",
        "imported_copies",
        "failed_rows",
        "error_log",
        "completed_at",
    ),
)


class ScopedLibraryMixin:
    permission_classes = [
        IsAuthenticatedAndActive,
        HasInstitutionContext,
        HasActiveInstitutionRole,
        HasModuleVerbPermission,
        IsInstitutionScoped,
        IsCampusScoped,
    ]
    module = "library"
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
        for name in ("campus", "category", "book", "copy", "member", "user", "loan"):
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


class LibraryCategoryViewSet(ScopedLibraryMixin, viewsets.ModelViewSet):
    queryset = LibraryCategory.objects.select_related("institution")
    serializer_class = LibraryCategorySerializer


class BookViewSet(ScopedLibraryMixin, viewsets.ModelViewSet):
    queryset = Book.objects.select_related("institution", "category")
    serializer_class = BookSerializer
    verb_map = {**ScopedLibraryMixin.verb_map, "opac": "view"}

    @action(detail=False, methods=["get"])
    def opac(self, request):
        queryset = self.get_queryset().filter(is_active=True)
        term = request.query_params.get("q", "").strip()
        title = request.query_params.get("title", "").strip()
        author = request.query_params.get("author", "").strip()
        isbn = request.query_params.get("isbn", "").strip()
        subject = request.query_params.get("subject", "").strip()
        if term:
            queryset = queryset.filter(
                Q(title__icontains=term)
                | Q(author__icontains=term)
                | Q(isbn__icontains=term)
                | Q(subject__icontains=term)
            )
        if title:
            queryset = queryset.filter(title__icontains=title)
        if author:
            queryset = queryset.filter(author__icontains=author)
        if isbn:
            queryset = queryset.filter(isbn__icontains=isbn)
        if subject:
            queryset = queryset.filter(subject__icontains=subject)

        results = []
        campus_id = getattr(request.user, "campus_id", None)
        for book in queryset:
            copies = BookCopy.objects.filter(
                book=book, status=BookCopy.Status.AVAILABLE
            )
            if not request.user.is_superuser and campus_id:
                copies = copies.filter(Q(campus_id=campus_id) | Q(campus_id__isnull=True))
            data = BookSerializer(book).data
            data["available_copies"] = copies.count()
            results.append(data)
        return Response(results)


class BookCopyViewSet(ScopedLibraryMixin, viewsets.ModelViewSet):
    queryset = BookCopy.objects.select_related("institution", "campus", "book")
    serializer_class = BookCopySerializer
    verb_map = {**ScopedLibraryMixin.verb_map, "barcode": "print"}

    @action(detail=True, methods=["get"])
    def barcode(self, request, pk=None):
        copy = self.get_object()
        return Response(
            {
                "copy_id": str(copy.pk),
                "barcode": copy.barcode,
                "accession_number": copy.accession_number,
                "book_title": copy.book.title,
                "barcode_svg": barcode_svg(copy.barcode),
            }
        )


class LibraryMemberViewSet(ScopedLibraryMixin, viewsets.ModelViewSet):
    queryset = LibraryMember.objects.select_related("institution", "campus", "user")
    serializer_class = LibraryMemberSerializer


class BookLoanViewSet(ScopedLibraryMixin, viewsets.ModelViewSet):
    queryset = BookLoan.objects.select_related(
        "institution", "campus", "copy", "copy__book", "member", "issued_by"
    )
    serializer_class = BookLoanSerializer
    verb_map = {
        **ScopedLibraryMixin.verb_map,
        "return_book": "return_book",
        "renew": "renew",
    }

    def perform_create(self, serializer):
        data = serializer.validated_data
        user = self.request.user
        self._validate_related(data, user)
        loan = issue_book(
            copy=data["copy"],
            member=data["member"],
            due_at=data.get("due_at"),
            actor=user,
            notes=data.get("notes", ""),
        )
        serializer.instance = loan

    @action(detail=True, methods=["post"])
    def return_book(self, request, pk=None):
        loan = self.get_object()
        serializer = BookReturnSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        returned_loan, fine = return_book(
            loan=loan,
            actor=request.user,
            fine_per_day=serializer.validated_data.get("fine_per_day"),
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(
            {
                "loan": BookLoanSerializer(returned_loan).data,
                "fine": LibraryFineSerializer(fine).data if fine else None,
            }
        )

    @action(detail=True, methods=["post"])
    def renew(self, request, pk=None):
        loan = self.get_object()
        serializer = BookRenewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        loan = renew_loan(
            loan=loan,
            days=serializer.validated_data["days"],
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(BookLoanSerializer(loan).data)


class BookReservationViewSet(ScopedLibraryMixin, viewsets.ModelViewSet):
    queryset = BookReservation.objects.select_related(
        "institution", "campus", "book", "member"
    )
    serializer_class = BookReservationSerializer

    def perform_create(self, serializer):
        data = serializer.validated_data
        user = self.request.user
        self._validate_related(data, user)
        serializer.instance = reserve_book(
            book=data["book"],
            member=data["member"],
            actor=user,
            expires_at=data.get("expires_at"),
            notes=data.get("notes", ""),
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        reservation = self.get_object()
        serializer = LibraryFineActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reservation = cancel_reservation(
            reservation=reservation,
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(BookReservationSerializer(reservation).data)


class LibraryFineViewSet(
    ScopedLibraryMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = LibraryFine.objects.select_related(
        "institution", "campus", "loan", "member"
    )
    serializer_class = LibraryFineSerializer
    verb_map = {**ScopedLibraryMixin.verb_map, "pay": "approve", "waive": "approve"}

    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        fine = self.get_object()
        serializer = LibraryFineActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fine = settle_fine(
            fine=fine,
            action="paid",
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(LibraryFineSerializer(fine).data)

    @action(detail=True, methods=["post"])
    def waive(self, request, pk=None):
        fine = self.get_object()
        serializer = LibraryFineActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fine = settle_fine(
            fine=fine,
            action="waived",
            actor=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(LibraryFineSerializer(fine).data)


class CatalogueImportViewSet(
    ScopedLibraryMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = CatalogueImportBatch.objects.select_related("institution")
    serializer_class = CatalogueImportBatchSerializer
    verb_map = {
        **ScopedLibraryMixin.verb_map,
        "create": "import",
        "upload": "import",
        "marc": "import",
    }

    def _resolve_import_context(self, data, user):
        campus = None
        if user.is_superuser:
            institution_id = data.get("institution")
            if not institution_id:
                raise serializers.ValidationError(
                    {"institution": "This field is required for superusers."}
                )
            institution = Institution.objects.filter(pk=institution_id).first()
            if institution is None:
                raise serializers.ValidationError({"institution": "Unknown institution."})
        else:
            institution = user.institution
            campus = getattr(user, "campus", None)
        return institution, campus

    def create(self, request, *args, **kwargs):
        serializer = CatalogueImportRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        institution, campus = self._resolve_import_context(
            serializer.validated_data, request.user
        )
        batch = import_catalogue(
            rows=serializer.validated_data["rows"],
            source=serializer.validated_data["source"],
            institution=institution,
            campus=campus,
            actor=request.user,
        )
        return Response(CatalogueImportBatchSerializer(batch).data, status=201)

    @action(detail=False, methods=["post"], parser_classes=[MultiPartParser, FormParser])
    def upload(self, request):
        serializer = CatalogueFileImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        institution, campus = self._resolve_import_context(
            serializer.validated_data, request.user
        )
        uploaded = serializer.validated_data["file"]
        source = serializer.validated_data.get("source") or uploaded.name
        try:
            batch = import_catalogue_file(
                uploaded=uploaded,
                source=source,
                institution=institution,
                campus=campus,
                actor=request.user,
            )
        except ValidationError as exc:
            raise serializers.ValidationError(exc.detail) from exc
        return Response(CatalogueImportBatchSerializer(batch).data, status=201)

    @action(detail=False, methods=["post"], parser_classes=[MultiPartParser, FormParser])
    def marc(self, request):
        serializer = CatalogueMarcFileImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        institution, campus = self._resolve_import_context(
            serializer.validated_data, request.user
        )
        uploaded = serializer.validated_data["file"]
        source = serializer.validated_data.get("source") or uploaded.name
        try:
            batch = import_marc_catalogue_file(
                uploaded=uploaded,
                source=source,
                institution=institution,
                campus=campus,
                actor=request.user,
            )
        except ValidationError as exc:
            raise serializers.ValidationError(exc.detail) from exc
        return Response(CatalogueImportBatchSerializer(batch).data, status=201)


class DigitalResourceViewSet(ScopedLibraryMixin, viewsets.ModelViewSet):
    queryset = DigitalResource.objects.select_related("institution", "campus")
    serializer_class = DigitalResourceSerializer
    verb_map = {**ScopedLibraryMixin.verb_map, "download": "view"}

    def _prepare_file(self, serializer):
        uploaded = serializer.validated_data.get("file")
        if not uploaded:
            return
        try:
            name, _content_type, _size = prepare_document_upload(uploaded)
        except ValueError as exc:
            raise serializers.ValidationError({"file": f"Invalid file: {exc}"}) from exc
        uploaded.seek(0)
        serializer.validated_data["file"] = ContentFile(uploaded.read(), name=name)

    def perform_create(self, serializer):
        self._prepare_file(serializer)
        super().perform_create(serializer)

    def perform_update(self, serializer):
        self._prepare_file(serializer)
        super().perform_update(serializer)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        resource = self.get_object()
        if resource.external_url:
            return Response({"external_url": resource.external_url})
        if not resource.file:
            return Response(
                {"detail": "No downloadable resource file exists."},
                status=status.HTTP_404_NOT_FOUND,
            )
        filename = resource.file.name.rsplit("/", 1)[-1]
        return FileResponse(
            private_document_storage().open(resource.file.name, "rb"),
            as_attachment=True,
            filename=filename,
        )


class PublicLibraryViewSet(viewsets.ViewSet):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PublicRateThrottle]

    def _institution(self, request):
        institution_id = str(request.query_params.get("institution", "")).strip()
        if not institution_id:
            raise serializers.ValidationError(
                {"institution": "An institution is required."}
            )
        institution = Institution.objects.filter(
            pk=institution_id, is_active=True
        ).first()
        if institution is None:
            raise serializers.ValidationError({"institution": "Unknown institution."})
        return institution

    def _campus(self, request, institution):
        campus_id = str(request.query_params.get("campus", "")).strip()
        if not campus_id:
            return None
        campus = Campus.objects.filter(
            pk=campus_id, institution=institution, is_active=True
        ).first()
        if campus is None:
            raise serializers.ValidationError({"campus": "Unknown campus."})
        return campus

    @action(detail=False, methods=["get"], url_path="opac")
    def opac(self, request):
        institution = self._institution(request)
        campus = self._campus(request, institution)
        queryset = Book.objects.filter(institution=institution, is_active=True)
        term = request.query_params.get("q", "").strip()
        title = request.query_params.get("title", "").strip()
        author = request.query_params.get("author", "").strip()
        isbn = request.query_params.get("isbn", "").strip()
        subject = request.query_params.get("subject", "").strip()
        if term:
            queryset = queryset.filter(
                Q(title__icontains=term)
                | Q(author__icontains=term)
                | Q(isbn__icontains=term)
                | Q(subject__icontains=term)
            )
        if title:
            queryset = queryset.filter(title__icontains=title)
        if author:
            queryset = queryset.filter(author__icontains=author)
        if isbn:
            queryset = queryset.filter(isbn__icontains=isbn)
        if subject:
            queryset = queryset.filter(subject__icontains=subject)

        results = []
        for book in queryset[:100]:
            copies = BookCopy.objects.filter(
                book=book, status=BookCopy.Status.AVAILABLE
            )
            if campus is not None:
                copies = copies.filter(Q(campus=campus) | Q(campus__isnull=True))
            results.append(
                {
                    "id": str(book.id),
                    "title": book.title,
                    "author": book.author,
                    "isbn": book.isbn,
                    "publisher": book.publisher,
                    "subject": book.subject,
                    "edition": book.edition,
                    "language": book.language,
                    "available_copies": copies.count(),
                }
            )
        return Response(results)

    @action(detail=False, methods=["get"], url_path="digital-resources")
    def digital_resources(self, request):
        institution = self._institution(request)
        campus = self._campus(request, institution)
        queryset = DigitalResource.objects.filter(
            institution=institution,
            is_active=True,
            access_level=DigitalResource.AccessLevel.PUBLIC,
        )
        if campus is not None:
            queryset = queryset.filter(Q(campus=campus) | Q(campus__isnull=True))
        data = [
            {
                "id": str(resource.id),
                "title": resource.title,
                "description": resource.description,
                "resource_type": resource.resource_type,
                "external_url": resource.external_url,
            }
            for resource in queryset[:100]
        ]
        return Response(data)


class LibraryNotificationWebhookViewSet(viewsets.ViewSet):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [WebhookRateThrottle]

    @action(detail=False, methods=["post"], url_path="receive")
    def receive(self, request):
        serializer = LibraryNotificationWebhookSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        signature = request.headers.get("X-Library-Signature", "")
        event = process_library_notification_webhook(
            provider=serializer.validated_data["provider"],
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
                "notification_id": str(event.notification_id)
                if event.notification_id
                else None,
            }
        )
