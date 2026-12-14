from django.contrib import admin

from .models import (
    Announcement,
    Assignment,
    AssignmentSubmission,
    Classroom,
    DiscussionPost,
    DiscussionThread,
    LearningMaterial,
    Quiz,
    QuizAnswer,
    QuizAttempt,
    QuizChoice,
    QuizQuestion,
)


@admin.register(Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ("title", "offering", "status", "institution", "campus")
    list_filter = ("status", "institution", "campus")
    search_fields = ("title", "offering__subject__name")


@admin.register(LearningMaterial)
class LearningMaterialAdmin(admin.ModelAdmin):
    list_display = ("title", "classroom", "material_type", "status")
    list_filter = ("material_type", "status", "institution", "campus")
    search_fields = ("title", "classroom__title")


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "classroom", "status", "published_at")
    list_filter = ("status", "institution", "campus")
    search_fields = ("title", "body", "classroom__title")


@admin.register(DiscussionThread)
class DiscussionThreadAdmin(admin.ModelAdmin):
    list_display = ("title", "classroom", "status", "published_at")
    list_filter = ("status", "institution", "campus")
    search_fields = ("title", "body", "classroom__title")


@admin.register(DiscussionPost)
class DiscussionPostAdmin(admin.ModelAdmin):
    list_display = ("thread", "student", "author", "created_at")
    list_filter = ("institution", "campus")
    search_fields = ("thread__title", "body", "student__admission_number")


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("title", "classroom", "status", "published_at")
    list_filter = ("status", "institution", "campus")
    search_fields = ("title", "instructions", "classroom__title")


@admin.register(QuizQuestion)
class QuizQuestionAdmin(admin.ModelAdmin):
    list_display = ("quiz", "prompt", "points", "order")
    list_filter = ("institution", "campus")
    search_fields = ("prompt", "quiz__title")


@admin.register(QuizChoice)
class QuizChoiceAdmin(admin.ModelAdmin):
    list_display = ("question", "text", "is_correct", "order")
    list_filter = ("is_correct", "institution")
    search_fields = ("text", "question__prompt", "question__quiz__title")


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ("quiz", "student", "score", "max_score", "submitted_at")
    list_filter = ("institution", "campus")
    search_fields = ("quiz__title", "student__admission_number")


@admin.register(QuizAnswer)
class QuizAnswerAdmin(admin.ModelAdmin):
    list_display = ("attempt", "question", "selected_choice", "is_correct")
    list_filter = ("is_correct", "institution")
    search_fields = ("attempt__quiz__title", "question__prompt")


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ("title", "classroom", "status", "due_at", "max_score")
    list_filter = ("status", "institution", "campus")
    search_fields = ("title", "classroom__title")


@admin.register(AssignmentSubmission)
class AssignmentSubmissionAdmin(admin.ModelAdmin):
    list_display = ("assignment", "student", "status", "submitted_at", "score")
    list_filter = ("status", "institution", "campus")
    search_fields = (
        "assignment__title",
        "student__admission_number",
        "student__last_name",
    )