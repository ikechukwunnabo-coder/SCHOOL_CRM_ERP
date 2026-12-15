from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.academics.models import SubjectOffering
from apps.core.models import AuditableModel, InstitutionScopedModel
from apps.core.storage import private_document_storage


class Classroom(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="lms_classrooms",
        null=True,
        blank=True,
    )
    offering = models.OneToOneField(
        SubjectOffering,
        on_delete=models.PROTECT,
        related_name="lms_classroom",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lms_classrooms_published",
    )

    class Meta:
        ordering = ["offering__session__code", "offering__class_level__code", "title"]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.offering_id})"


class LearningMaterial(InstitutionScopedModel, AuditableModel):
    class MaterialType(models.TextChoices):
        FILE = "file", "File"
        LINK = "link", "Link"
        NOTE = "note", "Note"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="lms_materials",
        null=True,
        blank=True,
    )
    classroom = models.ForeignKey(
        Classroom,
        on_delete=models.PROTECT,
        related_name="materials",
    )
    title = models.CharField(max_length=250)
    description = models.TextField(blank=True)
    material_type = models.CharField(max_length=20, choices=MaterialType.choices)
    file = models.FileField(
        storage=private_document_storage,
        upload_to="lms/materials/%Y/%m/",
        max_length=500,
        blank=True,
    )
    external_url = models.URLField(max_length=500, blank=True)
    content = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lms_materials_published",
    )

    class Meta:
        ordering = ["classroom__offering__subject__name", "title"]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
            models.Index(fields=["classroom", "status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(material_type="file", file__gt="")
                    | models.Q(material_type="link", external_url__gt="")
                    | models.Q(material_type="note", content__gt="")
                ),
                name="ck_lms_material_has_source",
            )
        ]

    def __str__(self):
        return f"{self.title} - {self.material_type}"


class Announcement(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="lms_announcements",
        null=True,
        blank=True,
    )
    classroom = models.ForeignKey(
        Classroom,
        on_delete=models.PROTECT,
        related_name="announcements",
    )
    title = models.CharField(max_length=250)
    body = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lms_announcements_published",
    )

    class Meta:
        ordering = ["-published_at", "-created_at", "title"]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
            models.Index(fields=["classroom", "status", "published_at"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.classroom_id})"


class Assignment(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CLOSED = "closed", "Closed"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="lms_assignments",
        null=True,
        blank=True,
    )
    classroom = models.ForeignKey(
        Classroom,
        on_delete=models.PROTECT,
        related_name="assignments",
    )
    title = models.CharField(max_length=250)
    description = models.TextField(blank=True)
    instructions = models.TextField(blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    max_score = models.PositiveIntegerField(default=100)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lms_assignments_published",
    )

    class Meta:
        ordering = ["-due_at", "-created_at", "title"]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
            models.Index(fields=["classroom", "status", "due_at"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.classroom_id})"

    @property
    def is_open(self):
        if self.status != self.Status.PUBLISHED:
            return False
        return self.due_at is None or self.due_at >= timezone.now()


class DiscussionThread(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        LOCKED = "locked", "Locked"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="lms_discussion_threads",
        null=True,
        blank=True,
    )
    classroom = models.ForeignKey(
        Classroom,
        on_delete=models.PROTECT,
        related_name="discussion_threads",
    )
    title = models.CharField(max_length=250)
    body = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lms_discussion_threads_published",
    )

    class Meta:
        ordering = ["-published_at", "-created_at", "title"]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
            models.Index(fields=["classroom", "status", "published_at"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.classroom_id})"


class DiscussionPost(InstitutionScopedModel, AuditableModel):
    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="lms_discussion_posts",
        null=True,
        blank=True,
    )
    thread = models.ForeignKey(
        DiscussionThread,
        on_delete=models.CASCADE,
        related_name="posts",
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="lms_discussion_posts",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="lms_discussion_posts_authored",
    )
    body = models.TextField()
    is_hidden = models.BooleanField(default=False)
    hidden_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lms_discussion_posts_hidden",
    )
    hidden_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["thread", "created_at"]),
            models.Index(fields=["institution", "campus", "created_at"]),
        ]

    def __str__(self):
        return f"Post {self.id} ({self.thread_id})"


class AssignmentSubmission(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        GRADED = "graded", "Graded"
        RETURNED = "returned", "Returned"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="lms_assignment_submissions",
        null=True,
        blank=True,
    )
    assignment = models.ForeignKey(
        Assignment,
        on_delete=models.PROTECT,
        related_name="submissions",
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="lms_assignment_submissions",
    )
    text_response = models.TextField(blank=True)
    file = models.FileField(
        storage=private_document_storage,
        upload_to="lms/submissions/%Y/%m/",
        max_length=500,
        blank=True,
    )
    submitted_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.SUBMITTED
    )
    score = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    teacher_comment = models.TextField(blank=True)
    graded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lms_submissions_graded",
    )
    graded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-submitted_at", "-created_at"]
        indexes = [
            models.Index(fields=["assignment", "student"]),
            models.Index(fields=["institution", "campus", "status"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["assignment", "student"],
                name="uq_lms_assignment_submission_student",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(text_response__gt="") | models.Q(file__gt="")
                ),
                name="ck_lms_submission_has_response",
            ),
        ]

    def __str__(self):
        return f"{self.assignment_id}:{self.student_id}"


class Quiz(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CLOSED = "closed", "Closed"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="lms_quizzes",
        null=True,
        blank=True,
    )
    classroom = models.ForeignKey(
        Classroom,
        on_delete=models.PROTECT,
        related_name="quizzes",
    )
    title = models.CharField(max_length=250)
    instructions = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    available_from = models.DateTimeField(null=True, blank=True)
    available_until = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lms_quizzes_published",
    )
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lms_quizzes_closed",
    )

    class Meta:
        ordering = ["-published_at", "-created_at", "title"]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
            models.Index(fields=["classroom", "status", "published_at"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.classroom_id})"

    @property
    def max_score(self):
        return sum(self.questions.values_list("points", flat=True))


class QuizQuestion(InstitutionScopedModel, AuditableModel):
    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="lms_quiz_questions",
        null=True,
        blank=True,
    )
    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name="questions",
    )
    prompt = models.TextField()
    points = models.PositiveSmallIntegerField(default=1)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["quiz", "order", "created_at"]
        indexes = [
            models.Index(fields=["quiz", "order"]),
            models.Index(fields=["institution", "campus"]),
        ]

    def __str__(self):
        return f"{self.quiz_id}:{self.order}"


class QuizChoice(InstitutionScopedModel, AuditableModel):
    question = models.ForeignKey(
        QuizQuestion,
        on_delete=models.CASCADE,
        related_name="choices",
    )
    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["question", "order", "created_at"]
        indexes = [
            models.Index(fields=["question", "order"]),
        ]

    def __str__(self):
        return f"{self.question_id}:{self.order}"


class QuizAttempt(InstitutionScopedModel, AuditableModel):
    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="lms_quiz_attempts",
        null=True,
        blank=True,
    )
    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.PROTECT,
        related_name="attempts",
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="lms_quiz_attempts",
    )
    submitted_at = models.DateTimeField(default=timezone.now)
    score = models.PositiveIntegerField(default=0)
    max_score = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-submitted_at", "-created_at"]
        indexes = [
            models.Index(fields=["quiz", "student"]),
            models.Index(fields=["institution", "campus", "submitted_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["quiz", "student"],
                name="uq_lms_quiz_attempt_student",
            )
        ]

    def __str__(self):
        return f"{self.quiz_id}:{self.student_id}"


class QuizAnswer(InstitutionScopedModel, AuditableModel):
    attempt = models.ForeignKey(
        QuizAttempt,
        on_delete=models.CASCADE,
        related_name="answers",
    )
    question = models.ForeignKey(
        QuizQuestion,
        on_delete=models.PROTECT,
        related_name="answers",
    )
    selected_choice = models.ForeignKey(
        QuizChoice,
        on_delete=models.PROTECT,
        related_name="answers",
    )
    is_correct = models.BooleanField(default=False)
    points_awarded = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["attempt", "question__order"]
        indexes = [
            models.Index(fields=["attempt", "question"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "question"],
                name="uq_lms_quiz_answer_question",
            )
        ]

    def __str__(self):
        return f"{self.attempt_id}:{self.question_id}"
