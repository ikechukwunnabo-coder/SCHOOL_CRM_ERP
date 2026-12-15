from django.http import FileResponse, Http404
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.storage import private_document_storage
from apps.lms.models import AssignmentSubmission, LearningMaterial
from apps.lms.serializers import (
    AssignmentSubmissionSerializer,
    DiscussionPostCreateSerializer,
    DiscussionPostSerializer,
    QuizAttemptCreateSerializer,
    QuizAttemptSerializer,
    SubmissionCreateSerializer,
)
from apps.lms.services import (
    LmsPermissionDenied,
    create_discussion_post,
    published_assignment_for_student,
    published_discussion_for_student,
    published_material_for_student,
    published_quiz_for_student,
    submit_assignment,
    submit_quiz_attempt,
)
from apps.permissions.permissions import (
    HasActiveInstitutionRole,
    HasInstitutionContext,
    HasModuleVerbPermission,
    IsAuthenticatedAndActive,
)

from . import services

BASE_PERMISSIONS = [
    IsAuthenticatedAndActive,
    HasInstitutionContext,
    HasActiveInstitutionRole,
    HasModuleVerbPermission,
]


class ParentPortalView(APIView):
    permission_classes = BASE_PERMISSIONS
    module = "portals"
    verb = "view"

    def get(self, request):
        return Response(services.parent_portal_payload(request.user))


class ParentPortalChildDetailView(APIView):
    permission_classes = BASE_PERMISSIONS
    module = "portals"
    verb = "view"

    def get(self, request, student_id):
        payload = services.parent_child_payload(request.user, student_id)
        if payload is None:
            raise Http404
        return Response(payload)


class StudentPortalView(APIView):
    permission_classes = BASE_PERMISSIONS
    module = "portals"
    verb = "view"

    def get(self, request):
        payload = services.student_portal_payload(request.user)
        if payload is None:
            raise Http404
        return Response(payload)


class StudentPortalReportCardDownloadView(APIView):
    permission_classes = BASE_PERMISSIONS
    module = "portals"
    verb = "view"

    def get(self, request, report_card_id):
        from apps.examinations.models import ReportCard
        from apps.examinations.services import prepare_report_card_download

        student = services.student_for_user(request.user)
        if student is None:
            raise Http404
        card = ReportCard.objects.filter(
            pk=report_card_id,
            student=student,
            status=ReportCard.Status.PUBLISHED,
        ).select_related("institution", "student", "session", "term").first()
        if card is None or not card.file:
            raise Http404
        file_handle = prepare_report_card_download(request.user, report_card=card)
        return FileResponse(
            file_handle.open("rb"),
            as_attachment=True,
            filename=f"{card.reference}-v{card.version}.pdf",
            content_type="application/pdf",
        )


class StudentPortalMaterialDownloadView(APIView):
    permission_classes = BASE_PERMISSIONS
    module = "portals"
    verb = "view"

    def get(self, request, material_id):
        student = services.student_for_user(request.user)
        if student is None:
            raise Http404
        material = published_material_for_student(student, material_id)
        if (
            material is None
            or material.material_type != LearningMaterial.MaterialType.FILE
            or not material.file
        ):
            raise Http404
        filename = material.file.name.rsplit("/", 1)[-1]
        return FileResponse(
            private_document_storage().open(material.file.name, "rb"),
            as_attachment=True,
            filename=filename,
        )


class StudentPortalAssignmentSubmitView(APIView):
    permission_classes = BASE_PERMISSIONS
    module = "portals"
    verb = "submit"

    def post(self, request, assignment_id):
        student = services.student_for_user(request.user)
        if student is None:
            raise Http404
        assignment = published_assignment_for_student(student, assignment_id)
        if assignment is None:
            raise Http404
        serializer = SubmissionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            submission = submit_assignment(
                student,
                assignment,
                actor=request.user,
                **serializer.validated_data,
            )
        except LmsPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        except ValueError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(
            AssignmentSubmissionSerializer(submission).data,
            status=status.HTTP_201_CREATED,
        )


class StudentPortalSubmissionDownloadView(APIView):
    permission_classes = BASE_PERMISSIONS
    module = "portals"
    verb = "view"

    def get(self, request, submission_id):
        student = services.student_for_user(request.user)
        if student is None:
            raise Http404
        submission = AssignmentSubmission.objects.filter(
            pk=submission_id,
            student=student,
        ).first()
        if submission is None or not submission.file:
            raise Http404
        filename = submission.file.name.rsplit("/", 1)[-1]
        return FileResponse(
            private_document_storage().open(submission.file.name, "rb"),
            as_attachment=True,
            filename=filename,
        )


class StudentPortalDiscussionPostsView(APIView):
    permission_classes = BASE_PERMISSIONS
    module = "portals"
    verb = "view"

    def get(self, request, thread_id):
        student = services.student_for_user(request.user)
        if student is None:
            raise Http404
        thread = published_discussion_for_student(student, thread_id)
        if thread is None:
            raise Http404
        rows = thread.posts.select_related("student", "author").filter(is_hidden=False)
        return Response(DiscussionPostSerializer(rows, many=True).data)


class StudentPortalQuizSubmitView(APIView):
    permission_classes = BASE_PERMISSIONS
    module = "portals"
    verb = "submit"

    def post(self, request, quiz_id):
        student = services.student_for_user(request.user)
        if student is None:
            raise Http404
        quiz = published_quiz_for_student(student, quiz_id)
        if quiz is None:
            raise Http404
        serializer = QuizAttemptCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            attempt = submit_quiz_attempt(
                student,
                quiz,
                actor=request.user,
                answers=serializer.validated_data["answers"],
            )
        except LmsPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        except ValueError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(
            QuizAttemptSerializer(attempt).data,
            status=status.HTTP_201_CREATED,
        )


class StudentPortalDiscussionPostCreateView(APIView):
    permission_classes = BASE_PERMISSIONS
    module = "portals"
    verb = "submit"

    def post(self, request, thread_id):
        student = services.student_for_user(request.user)
        if student is None:
            raise Http404
        thread = published_discussion_for_student(student, thread_id)
        if thread is None:
            raise Http404
        serializer = DiscussionPostCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            post = create_discussion_post(
                student,
                thread,
                actor=request.user,
                **serializer.validated_data,
            )
        except LmsPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        except ValueError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(DiscussionPostSerializer(post).data, status=status.HTTP_201_CREATED)