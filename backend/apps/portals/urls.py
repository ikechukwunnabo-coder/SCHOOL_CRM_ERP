from django.urls import path

from .api import (
    ParentPortalChildDetailView,
    ParentPortalView,
    StudentPortalAssignmentSubmitView,
    StudentPortalDiscussionPostCreateView,
    StudentPortalDiscussionPostsView,
    StudentPortalMaterialDownloadView,
    StudentPortalQuizSubmitView,
    StudentPortalReportCardDownloadView,
    StudentPortalSubmissionDownloadView,
    StudentPortalView,
)

urlpatterns = [
    path("parent/", ParentPortalView.as_view(), name="parent-portal"),
    path(
        "parent/children/<uuid:student_id>/",
        ParentPortalChildDetailView.as_view(),
        name="parent-portal-child-detail",
    ),
    path("student/", StudentPortalView.as_view(), name="student-portal"),
    path(
        "student/report-cards/<uuid:report_card_id>/download/",
        StudentPortalReportCardDownloadView.as_view(),
        name="student-portal-report-card-download",
    ),
    path(
        "student/materials/<uuid:material_id>/download/",
        StudentPortalMaterialDownloadView.as_view(),
        name="student-portal-material-download",
    ),
    path(
        "student/assignments/<uuid:assignment_id>/submit/",
        StudentPortalAssignmentSubmitView.as_view(),
        name="student-portal-assignment-submit",
    ),
    path(
        "student/submissions/<uuid:submission_id>/download/",
        StudentPortalSubmissionDownloadView.as_view(),
        name="student-portal-submission-download",
    ),
    path(
        "student/quizzes/<uuid:quiz_id>/submit/",
        StudentPortalQuizSubmitView.as_view(),
        name="student-portal-quiz-submit",
    ),
    path(
        "student/discussions/<uuid:thread_id>/posts/",
        StudentPortalDiscussionPostsView.as_view(),
        name="student-portal-discussion-posts",
    ),
    path(
        "student/discussions/<uuid:thread_id>/reply/",
        StudentPortalDiscussionPostCreateView.as_view(),
        name="student-portal-discussion-reply",
    ),
]

