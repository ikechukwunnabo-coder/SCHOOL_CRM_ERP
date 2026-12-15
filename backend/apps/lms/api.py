from django.core.files.base import ContentFile
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import MethodNotAllowed, PermissionDenied
from rest_framework.response import Response

from apps.core.storage import (
    prepare_document_upload,
    private_document_storage,
)
from apps.permissions.permissions import (
    HasActiveInstitutionRole,
    HasInstitutionContext,
    HasModuleVerbPermission,
    IsAuthenticatedAndActive,
)

from .models import (
    Announcement,
    Assignment,
    AssignmentSubmission,
    Classroom,
    DiscussionThread,
    LearningMaterial,
    Quiz,
    QuizAttempt,
    QuizQuestion,
)
from .serializers import (
    AnnouncementSerializer,
    AssignmentSerializer,
    AssignmentSubmissionSerializer,
    ClassroomSerializer,
    DiscussionPostCreateSerializer,
    DiscussionPostModerationSerializer,
    DiscussionPostSerializer,
    DiscussionThreadSerializer,
    LearningMaterialSerializer,
    QuizAttemptReviewSerializer,
    QuizAttemptSerializer,
    QuizQuestionCreateSerializer,
    QuizQuestionSerializer,
    QuizSerializer,
    SubmissionReviewSerializer,
)
from .services import (
    LmsPermissionDenied,
    create_quiz_question,
    create_staff_discussion_post,
    ensure_offering_access,
    moderate_discussion_post,
    review_assignment_submission,
    review_quiz_attempt,
    validate_quiz_for_publish,
    visible_lms_queryset,
)

BASE_PERMISSIONS = [
    IsAuthenticatedAndActive,
    HasInstitutionContext,
    HasActiveInstitutionRole,
    HasModuleVerbPermission,
]


class LmsScopedViewSet(viewsets.ModelViewSet):
    permission_classes = BASE_PERMISSIONS
    module = "lms"
    verb_map = {"download": "view"}
    offering_lookup = "classroom__offering_id"

    def _visible_queryset(self, queryset):
        return visible_lms_queryset(
            self.request.user,
            queryset,
            self.offering_lookup,
        )

    def _prepare_file(self, serializer):
        uploaded = serializer.validated_data.get("file")
        if not uploaded:
            return
        try:
            name, _content_type, _size = prepare_document_upload(uploaded)
        except ValueError as exc:
            raise serializers.ValidationError(
                {"file": f"Invalid file: {exc}"}
            ) from exc
        uploaded.seek(0)
        serializer.validated_data["file"] = ContentFile(
            uploaded.read(),
            name=name,
        )

    def _save_with_scope(self, serializer, *, offering):
        try:
            ensure_offering_access(self.request.user, offering)
        except LmsPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        serializer.save(
            institution_id=offering.institution_id,
            campus_id=offering.campus_id,
            created_by=(
                serializer.instance.created_by
                if serializer.instance
                else self.request.user
            ),
            updated_by=self.request.user,
        )


class ClassroomViewSet(LmsScopedViewSet):
    queryset = Classroom.objects.select_related(
        "institution",
        "campus",
        "offering",
        "offering__subject",
        "offering__session",
        "offering__class_level",
    )
    serializer_class = ClassroomSerializer
    filterset_fields = ["offering", "status", "campus"]
    offering_lookup = "offering_id"

    def get_queryset(self):
        return self._visible_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self._save_with_scope(
            serializer,
            offering=serializer.validated_data["offering"],
        )

    def perform_update(self, serializer):
        offering = serializer.validated_data.get(
            "offering",
            serializer.instance.offering,
        )
        self._save_with_scope(serializer, offering=offering)

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        classroom = self.get_object()
        if classroom.status != Classroom.Status.PUBLISHED:
            classroom.status = Classroom.Status.PUBLISHED
            classroom.published_at = timezone.now()
            classroom.published_by = request.user
            classroom.updated_by = request.user
            classroom.save(
                update_fields=[
                    "status",
                    "published_at",
                    "published_by",
                    "updated_by",
                    "updated_at",
                ]
            )
        return Response(self.get_serializer(classroom).data)


class LearningMaterialViewSet(LmsScopedViewSet):
    queryset = LearningMaterial.objects.select_related(
        "institution",
        "campus",
        "classroom",
        "classroom__offering",
        "classroom__offering__subject",
    )
    serializer_class = LearningMaterialSerializer
    filterset_fields = ["classroom", "material_type", "status"]

    def get_queryset(self):
        return self._visible_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self._prepare_file(serializer)
        self._save_with_scope(
            serializer,
            offering=serializer.validated_data["classroom"].offering,
        )

    def perform_update(self, serializer):
        self._prepare_file(serializer)
        classroom = serializer.validated_data.get(
            "classroom",
            serializer.instance.classroom,
        )
        self._save_with_scope(serializer, offering=classroom.offering)

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        material = self.get_object()
        if material.status != LearningMaterial.Status.PUBLISHED:
            material.status = LearningMaterial.Status.PUBLISHED
            material.published_at = timezone.now()
            material.published_by = request.user
            material.updated_by = request.user
            material.save(
                update_fields=[
                    "status",
                    "published_at",
                    "published_by",
                    "updated_by",
                    "updated_at",
                ]
            )
        return Response(self.get_serializer(material).data)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        material = self.get_object()
        if (
            material.material_type != LearningMaterial.MaterialType.FILE
            or not material.file
        ):
            return Response(
                {"detail": "No downloadable material file exists."},
                status=status.HTTP_404_NOT_FOUND,
            )
        filename = material.file.name.rsplit("/", 1)[-1]
        return FileResponse(
            private_document_storage().open(material.file.name, "rb"),
            as_attachment=True,
            filename=filename,
        )


class AnnouncementViewSet(LmsScopedViewSet):
    queryset = Announcement.objects.select_related(
        "institution",
        "campus",
        "classroom",
        "classroom__offering",
        "classroom__offering__subject",
        "published_by",
    )
    serializer_class = AnnouncementSerializer
    filterset_fields = ["classroom", "status", "campus"]

    def get_queryset(self):
        return self._visible_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self._save_with_scope(
            serializer,
            offering=serializer.validated_data["classroom"].offering,
        )

    def perform_update(self, serializer):
        classroom = serializer.validated_data.get(
            "classroom",
            serializer.instance.classroom,
        )
        self._save_with_scope(serializer, offering=classroom.offering)

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        announcement = self.get_object()
        if announcement.status != Announcement.Status.PUBLISHED:
            announcement.status = Announcement.Status.PUBLISHED
            announcement.published_at = timezone.now()
            announcement.published_by = request.user
            announcement.updated_by = request.user
            announcement.save(
                update_fields=[
                    "status",
                    "published_at",
                    "published_by",
                    "updated_by",
                    "updated_at",
                ]
            )
        return Response(self.get_serializer(announcement).data)


class DiscussionThreadViewSet(LmsScopedViewSet):
    queryset = DiscussionThread.objects.select_related(
        "institution",
        "campus",
        "classroom",
        "classroom__offering",
        "classroom__offering__subject",
        "published_by",
    ).annotate(post_count=Count("posts", distinct=True))
    serializer_class = DiscussionThreadSerializer
    filterset_fields = ["classroom", "status", "campus"]
    verb_map = {
        "download": "view",
        "lock": "update",
        "posts": "view",
        "reply": "update",
        "moderate_post": "update",
    }

    def get_queryset(self):
        return self._visible_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self._save_with_scope(
            serializer,
            offering=serializer.validated_data["classroom"].offering,
        )

    def perform_update(self, serializer):
        classroom = serializer.validated_data.get(
            "classroom",
            serializer.instance.classroom,
        )
        self._save_with_scope(serializer, offering=classroom.offering)

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        thread = self.get_object()
        if thread.status == DiscussionThread.Status.DRAFT:
            thread.status = DiscussionThread.Status.PUBLISHED
            thread.published_at = timezone.now()
            thread.published_by = request.user
            thread.updated_by = request.user
            thread.save(
                update_fields=[
                    "status",
                    "published_at",
                    "published_by",
                    "updated_by",
                    "updated_at",
                ]
            )
        return Response(self.get_serializer(thread).data)

    @action(detail=True, methods=["post"])
    def lock(self, request, pk=None):
        thread = self.get_object()
        if thread.status != DiscussionThread.Status.LOCKED:
            thread.status = DiscussionThread.Status.LOCKED
            thread.updated_by = request.user
            thread.save(update_fields=["status", "updated_by", "updated_at"])
        return Response(self.get_serializer(thread).data)

    @action(detail=True, methods=["get"])
    def posts(self, request, pk=None):
        thread = self.get_object()
        rows = thread.posts.select_related("student", "author").all()
        return Response(DiscussionPostSerializer(rows, many=True).data)

    @action(detail=True, methods=["post"])
    def reply(self, request, pk=None):
        thread = self.get_object()
        serializer = DiscussionPostCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            post = create_staff_discussion_post(
                request.user,
                thread,
                **serializer.validated_data,
            )
        except ValueError as exc:
            raise serializers.ValidationError({"detail": str(exc)}) from exc
        return Response(
            DiscussionPostSerializer(post).data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=["post"],
        url_path=r"posts/(?P<post_pk>[^/.]+)/moderate",
    )
    def moderate_post(self, request, pk=None, post_pk=None):
        thread = self.get_object()
        post = thread.posts.select_related("student", "author").filter(pk=post_pk).first()
        if post is None:
            raise Http404
        serializer = DiscussionPostModerationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = moderate_discussion_post(
            request.user,
            post,
            **serializer.validated_data,
        )
        return Response(DiscussionPostSerializer(post).data)


class QuizViewSet(LmsScopedViewSet):
    queryset = Quiz.objects.select_related(
        "institution",
        "campus",
        "classroom",
        "classroom__offering",
        "classroom__offering__subject",
    ).annotate(
        question_count=Count("questions", distinct=True),
        attempt_count=Count("attempts", distinct=True),
    )
    serializer_class = QuizSerializer
    filterset_fields = ["classroom", "status", "campus"]
    verb_map = {"download": "view", "close": "update"}

    def get_queryset(self):
        return self._visible_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self._save_with_scope(
            serializer,
            offering=serializer.validated_data["classroom"].offering,
        )

    def perform_update(self, serializer):
        classroom = serializer.validated_data.get(
            "classroom",
            serializer.instance.classroom,
        )
        self._save_with_scope(serializer, offering=classroom.offering)

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        quiz = self.get_object()
        if quiz.status == Quiz.Status.DRAFT:
            try:
                validate_quiz_for_publish(quiz)
            except ValueError as exc:
                raise serializers.ValidationError({"detail": str(exc)}) from exc
            quiz.status = Quiz.Status.PUBLISHED
            quiz.published_at = timezone.now()
            quiz.published_by = request.user
            quiz.updated_by = request.user
            quiz.save(
                update_fields=[
                    "status",
                    "published_at",
                    "published_by",
                    "updated_by",
                    "updated_at",
                ]
            )
        return Response(self.get_serializer(quiz).data)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        quiz = self.get_object()
        if quiz.status != Quiz.Status.CLOSED:
            quiz.status = Quiz.Status.CLOSED
            quiz.closed_at = timezone.now()
            quiz.closed_by = request.user
            quiz.updated_by = request.user
            quiz.save(
                update_fields=[
                    "status",
                    "closed_at",
                    "closed_by",
                    "updated_by",
                    "updated_at",
                ]
            )
        return Response(self.get_serializer(quiz).data)


class QuizQuestionViewSet(LmsScopedViewSet):
    queryset = QuizQuestion.objects.select_related(
        "institution",
        "campus",
        "quiz",
        "quiz__classroom",
        "quiz__classroom__offering",
    ).prefetch_related("choices")
    serializer_class = QuizQuestionSerializer
    filterset_fields = ["quiz"]
    offering_lookup = "quiz__classroom__offering_id"

    def get_queryset(self):
        return self._visible_queryset(super().get_queryset())

    def get_serializer_class(self):
        if self.action == "create":
            return QuizQuestionCreateSerializer
        return QuizQuestionSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        quiz = serializer.validated_data["quiz"]
        try:
            ensure_offering_access(request.user, quiz.classroom.offering)
        except LmsPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        choices = serializer.validated_data["choices"]
        question = create_quiz_question(
            request.user,
            quiz,
            prompt=serializer.validated_data["prompt"],
            points=serializer.validated_data["points"],
            order=serializer.validated_data.get("order"),
            choices=choices,
        )
        return Response(
            QuizQuestionSerializer(question).data,
            status=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        self._save_with_scope(
            serializer,
            offering=serializer.instance.quiz.classroom.offering,
        )


class QuizAttemptViewSet(LmsScopedViewSet):
    queryset = QuizAttempt.objects.select_related(
        "institution",
        "campus",
        "quiz",
        "quiz__classroom",
        "student",
    ).prefetch_related(
        "answers__question",
        "answers__selected_choice",
    )
    serializer_class = QuizAttemptSerializer
    filterset_fields = ["quiz", "student"]
    offering_lookup = "quiz__classroom__offering_id"
    verb_map = {"download": "view", "review": "update"}
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return self._visible_queryset(super().get_queryset())

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        attempt = self.get_object()
        serializer = QuizAttemptReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            attempt = review_quiz_attempt(
                request.user,
                attempt,
                **serializer.validated_data,
            )
        except ValueError as exc:
            raise serializers.ValidationError({"detail": str(exc)}) from exc
        return Response(self.get_serializer(attempt).data)


class AssignmentViewSet(LmsScopedViewSet):
    queryset = Assignment.objects.select_related(
        "institution",
        "campus",
        "classroom",
        "classroom__offering",
        "classroom__offering__subject",
    ).annotate(
        submission_count=Count("submissions", distinct=True),
        graded_count=Count(
            "submissions",
            filter=Q(submissions__status=AssignmentSubmission.Status.GRADED),
            distinct=True,
        ),
    ).order_by("-due_at", "-created_at", "title")
    serializer_class = AssignmentSerializer
    filterset_fields = ["classroom", "status", "campus"]

    def get_queryset(self):
        return self._visible_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self._save_with_scope(
            serializer,
            offering=serializer.validated_data["classroom"].offering,
        )

    def perform_update(self, serializer):
        classroom = serializer.validated_data.get(
            "classroom",
            serializer.instance.classroom,
        )
        self._save_with_scope(serializer, offering=classroom.offering)

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        assignment = self.get_object()
        if assignment.status != Assignment.Status.PUBLISHED:
            assignment.status = Assignment.Status.PUBLISHED
            assignment.published_at = timezone.now()
            assignment.published_by = request.user
            assignment.updated_by = request.user
            assignment.save(
                update_fields=[
                    "status",
                    "published_at",
                    "published_by",
                    "updated_by",
                    "updated_at",
                ]
            )
        return Response(self.get_serializer(assignment).data)


class AssignmentSubmissionViewSet(LmsScopedViewSet):
    queryset = AssignmentSubmission.objects.select_related(
        "institution",
        "campus",
        "assignment",
        "assignment__classroom",
        "assignment__classroom__offering",
        "student",
        "graded_by",
    )
    serializer_class = AssignmentSubmissionSerializer
    filterset_fields = ["assignment", "student", "status"]
    offering_lookup = "assignment__classroom__offering_id"
    verb_map = {"download": "view", "review": "update"}
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return self._visible_queryset(super().get_queryset())

    def create(self, request, *args, **kwargs):
        raise MethodNotAllowed(request.method)

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        submission = self.get_object()
        serializer = SubmissionReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            submission = review_assignment_submission(
                request.user,
                submission,
                **serializer.validated_data,
            )
        except ValueError as exc:
            raise serializers.ValidationError({"detail": str(exc)}) from exc
        return Response(self.get_serializer(submission).data)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        submission = self.get_object()
        if not submission.file:
            return Response(
                {"detail": "No submission file exists."},
                status=status.HTTP_404_NOT_FOUND,
            )
        filename = submission.file.name.rsplit("/", 1)[-1]
        return FileResponse(
            private_document_storage().open(submission.file.name, "rb"),
            as_attachment=True,
            filename=filename,
        )