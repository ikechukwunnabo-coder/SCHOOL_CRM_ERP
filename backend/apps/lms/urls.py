from rest_framework.routers import DefaultRouter

from .api import (
    AnnouncementViewSet,
    AssignmentSubmissionViewSet,
    AssignmentViewSet,
    ClassroomViewSet,
    DiscussionThreadViewSet,
    LearningMaterialViewSet,
    QuizAttemptViewSet,
    QuizQuestionViewSet,
    QuizViewSet,
)

router = DefaultRouter()
router.register("classrooms", ClassroomViewSet, basename="lms-classroom")
router.register("materials", LearningMaterialViewSet, basename="lms-material")
router.register("announcements", AnnouncementViewSet, basename="lms-announcement")
router.register("discussions", DiscussionThreadViewSet, basename="lms-discussion")
router.register("quizzes", QuizViewSet, basename="lms-quiz")
router.register("quiz-questions", QuizQuestionViewSet, basename="lms-quiz-question")
router.register("quiz-attempts", QuizAttemptViewSet, basename="lms-quiz-attempt")
router.register("assignments", AssignmentViewSet, basename="lms-assignment")
router.register(
    "submissions",
    AssignmentSubmissionViewSet,
    basename="lms-submission",
)

urlpatterns = router.urls
