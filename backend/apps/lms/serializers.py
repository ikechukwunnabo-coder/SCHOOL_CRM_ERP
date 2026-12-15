from rest_framework import serializers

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
from .services import validate_external_url


class ClassroomSerializer(serializers.ModelSerializer):
    offering_label = serializers.SerializerMethodField()
    subject = serializers.SerializerMethodField()
    session = serializers.SerializerMethodField()
    class_level = serializers.SerializerMethodField()

    class Meta:
        model = Classroom
        fields = [
            "id",
            "offering",
            "offering_label",
            "subject",
            "session",
            "class_level",
            "campus",
            "title",
            "description",
            "status",
            "published_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "campus",
            "status",
            "published_at",
            "created_at",
            "updated_at",
        ]

    def get_offering_label(self, obj):
        offering = obj.offering
        return f"{offering.subject.name} - {offering.class_level.name}"

    def get_subject(self, obj):
        return {
            "id": obj.offering.subject_id,
            "name": obj.offering.subject.name,
            "code": obj.offering.subject.code,
        }

    def get_session(self, obj):
        return {
            "id": obj.offering.session_id,
            "name": obj.offering.session.name,
            "code": obj.offering.session.code,
        }

    def get_class_level(self, obj):
        return {
            "id": obj.offering.class_level_id,
            "name": obj.offering.class_level.name,
            "code": obj.offering.class_level.code,
        }


class AnnouncementSerializer(serializers.ModelSerializer):
    classroom_title = serializers.CharField(source="classroom.title", read_only=True)
    subject = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = [
            "id",
            "classroom",
            "classroom_title",
            "subject",
            "campus",
            "title",
            "body",
            "status",
            "published_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "classroom_title",
            "subject",
            "campus",
            "status",
            "published_at",
            "created_at",
            "updated_at",
        ]

    def get_subject(self, obj):
        subject = obj.classroom.offering.subject
        return {
            "id": subject.id,
            "name": subject.name,
            "code": subject.code,
        }


class LearningMaterialSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True, required=False, allow_null=True)
    classroom_title = serializers.CharField(source="classroom.title", read_only=True)
    subject = serializers.SerializerMethodField()
    has_file = serializers.SerializerMethodField()
    filename = serializers.SerializerMethodField()

    class Meta:
        model = LearningMaterial
        fields = [
            "id",
            "classroom",
            "classroom_title",
            "subject",
            "campus",
            "title",
            "description",
            "material_type",
            "file",
            "filename",
            "has_file",
            "external_url",
            "content",
            "status",
            "published_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "classroom_title",
            "campus",
            "filename",
            "has_file",
            "status",
            "published_at",
            "created_at",
            "updated_at",
        ]

    def get_subject(self, obj):
        subject = obj.classroom.offering.subject
        return {
            "id": subject.id,
            "name": subject.name,
            "code": subject.code,
        }

    def get_has_file(self, obj):
        return bool(obj.file)

    def get_filename(self, obj):
        return obj.file.name.rsplit("/", 1)[-1] if obj.file else ""

    def validate(self, attrs):
        instance = self.instance
        material_type = attrs.get(
            "material_type",
            instance.material_type if instance else None,
        )
        file = attrs.get("file", instance.file if instance else None)
        external_url = attrs.get(
            "external_url",
            instance.external_url if instance else "",
        )
        content = attrs.get("content", instance.content if instance else "")
        if material_type == LearningMaterial.MaterialType.FILE and not file:
            raise serializers.ValidationError(
                {"file": "A file is required for file materials."}
            )
        if material_type == LearningMaterial.MaterialType.LINK and not external_url:
            raise serializers.ValidationError(
                {"external_url": "An HTTPS URL is required for link materials."}
            )
        if material_type == LearningMaterial.MaterialType.NOTE and not content.strip():
            raise serializers.ValidationError(
                {"content": "Note content is required for note materials."}
            )
        if external_url:
            try:
                validate_external_url(external_url)
            except ValueError as exc:
                raise serializers.ValidationError(
                    {"external_url": str(exc)}
                ) from exc
        return attrs


class AssignmentSerializer(serializers.ModelSerializer):
    classroom_title = serializers.CharField(source="classroom.title", read_only=True)
    subject = serializers.SerializerMethodField()
    submission_count = serializers.SerializerMethodField()
    graded_count = serializers.SerializerMethodField()
    is_open = serializers.BooleanField(read_only=True)

    class Meta:
        model = Assignment
        fields = [
            "id",
            "classroom",
            "classroom_title",
            "subject",
            "campus",
            "title",
            "description",
            "instructions",
            "due_at",
            "max_score",
            "status",
            "is_open",
            "published_at",
            "submission_count",
            "graded_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "classroom_title",
            "subject",
            "campus",
            "status",
            "is_open",
            "published_at",
            "submission_count",
            "graded_count",
            "created_at",
            "updated_at",
        ]

    def get_subject(self, obj):
        subject = obj.classroom.offering.subject
        return {
            "id": subject.id,
            "name": subject.name,
            "code": subject.code,
        }

    def get_submission_count(self, obj):
        annotated = getattr(obj, "submission_count", None)
        return annotated if annotated is not None else obj.submissions.count()

    def get_graded_count(self, obj):
        annotated = getattr(obj, "graded_count", None)
        if annotated is not None:
            return annotated
        return obj.submissions.filter(
            status=AssignmentSubmission.Status.GRADED
        ).count()


class AssignmentSubmissionSerializer(serializers.ModelSerializer):
    assignment_title = serializers.CharField(source="assignment.title", read_only=True)
    student = serializers.SerializerMethodField()
    has_file = serializers.SerializerMethodField()
    filename = serializers.SerializerMethodField()
    is_late = serializers.SerializerMethodField()
    graded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = AssignmentSubmission
        fields = [
            "id",
            "assignment",
            "assignment_title",
            "student",
            "status",
            "text_response",
            "has_file",
            "filename",
            "is_late",
            "submitted_at",
            "score",
            "teacher_comment",
            "graded_by_name",
            "graded_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_student(self, obj):
        return {
            "id": obj.student_id,
            "admission_number": obj.student.admission_number,
            "full_name": obj.student.full_name,
        }

    def get_has_file(self, obj):
        return bool(obj.file)

    def get_filename(self, obj):
        return obj.file.name.rsplit("/", 1)[-1] if obj.file else ""

    def get_is_late(self, obj):
        due_at = obj.assignment.due_at
        return bool(due_at and obj.submitted_at and obj.submitted_at > due_at)

    def get_graded_by_name(self, obj):
        if obj.graded_by is None:
            return ""
        return getattr(obj.graded_by, "full_name", "") or obj.graded_by.email


class SubmissionCreateSerializer(serializers.Serializer):
    text_response = serializers.CharField(required=False, allow_blank=True, default="")
    file = serializers.FileField(required=False, allow_null=True)

    def validate(self, attrs):
        if not (attrs.get("text_response") or "").strip() and not attrs.get("file"):
            raise serializers.ValidationError(
                "Provide a text response or upload a file."
            )
        return attrs


class DiscussionThreadSerializer(serializers.ModelSerializer):
    classroom_title = serializers.CharField(source="classroom.title", read_only=True)
    subject = serializers.SerializerMethodField()
    post_count = serializers.SerializerMethodField()

    class Meta:
        model = DiscussionThread
        fields = [
            "id",
            "classroom",
            "classroom_title",
            "subject",
            "campus",
            "title",
            "body",
            "status",
            "published_at",
            "post_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "classroom_title",
            "subject",
            "campus",
            "status",
            "published_at",
            "post_count",
            "created_at",
            "updated_at",
        ]

    def get_subject(self, obj):
        subject = obj.classroom.offering.subject
        return {"id": subject.id, "name": subject.name, "code": subject.code}

    def get_post_count(self, obj):
        annotated = getattr(obj, "post_count", None)
        return annotated if annotated is not None else obj.posts.count()


class DiscussionPostSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    student = serializers.SerializerMethodField()

    class Meta:
        model = DiscussionPost
        fields = [
            "id",
            "thread",
            "campus",
            "student",
            "author",
            "author_name",
            "body",
            "is_hidden",
            "hidden_by",
            "hidden_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "thread",
            "campus",
            "student",
            "author",
            "author_name",
            "is_hidden",
            "hidden_by",
            "hidden_at",
            "created_at",
            "updated_at",
        ]

    def get_author_name(self, obj):
        user = obj.author
        full = f"{getattr(user, 'first_name', '')} {getattr(user, 'last_name', '')}".strip()
        return full or user.email

    def get_student(self, obj):
        if not obj.student_id:
            return None
        student = obj.student
        return {
            "id": student.id,
            "admission_number": student.admission_number,
            "full_name": f"{student.first_name} {student.last_name}".strip(),
        }


class DiscussionPostCreateSerializer(serializers.Serializer):
    body = serializers.CharField(allow_blank=False, trim_whitespace=True)


class DiscussionPostModerationSerializer(serializers.Serializer):
    hidden = serializers.BooleanField()


class SubmissionReviewSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            AssignmentSubmission.Status.GRADED,
            AssignmentSubmission.Status.RETURNED,
        ]
    )
    score = serializers.DecimalField(
        max_digits=7,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=0,
    )
    teacher_comment = serializers.CharField(
        required=False, allow_blank=True, default=""
    )


class QuizChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuizChoice
        fields = ["id", "question", "text", "is_correct", "order"]
        read_only_fields = fields


class QuizQuestionSerializer(serializers.ModelSerializer):
    quiz_title = serializers.CharField(source="quiz.title", read_only=True)
    choices = QuizChoiceSerializer(many=True, read_only=True)

    class Meta:
        model = QuizQuestion
        fields = [
            "id",
            "quiz",
            "quiz_title",
            "campus",
            "prompt",
            "points",
            "order",
            "choices",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "quiz",
            "quiz_title",
            "campus",
            "choices",
            "created_at",
            "updated_at",
        ]


class QuizSerializer(serializers.ModelSerializer):
    classroom_title = serializers.CharField(source="classroom.title", read_only=True)
    subject = serializers.SerializerMethodField()
    question_count = serializers.SerializerMethodField()
    attempt_count = serializers.SerializerMethodField()
    max_score = serializers.SerializerMethodField()

    class Meta:
        model = Quiz
        fields = [
            "id",
            "classroom",
            "classroom_title",
            "subject",
            "campus",
            "title",
            "instructions",
            "status",
            "available_from",
            "available_until",
            "published_at",
            "closed_at",
            "question_count",
            "attempt_count",
            "max_score",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "classroom_title",
            "subject",
            "campus",
            "status",
            "published_at",
            "closed_at",
            "question_count",
            "attempt_count",
            "max_score",
            "created_at",
            "updated_at",
        ]

    def get_subject(self, obj):
        subject = obj.classroom.offering.subject
        return {"id": subject.id, "name": subject.name, "code": subject.code}

    def get_question_count(self, obj):
        annotated = getattr(obj, "question_count", None)
        return annotated if annotated is not None else obj.questions.count()

    def get_attempt_count(self, obj):
        annotated = getattr(obj, "attempt_count", None)
        return annotated if annotated is not None else obj.attempts.count()

    def get_max_score(self, obj):
        annotated = getattr(obj, "total_points", None)
        return annotated if annotated is not None else obj.max_score

    def validate(self, attrs):
        available_from = attrs.get(
            "available_from",
            getattr(self.instance, "available_from", None),
        )
        available_until = attrs.get(
            "available_until",
            getattr(self.instance, "available_until", None),
        )
        if available_from and available_until and available_from > available_until:
            raise serializers.ValidationError(
                {"available_until": "Availability must end after it starts."}
            )
        return attrs


class QuizChoiceInputSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=500, trim_whitespace=True)
    is_correct = serializers.BooleanField(default=False)
    order = serializers.IntegerField(required=False, min_value=0)


class QuizQuestionCreateSerializer(serializers.Serializer):
    quiz = serializers.PrimaryKeyRelatedField(queryset=Quiz.objects.all())
    prompt = serializers.CharField(trim_whitespace=True)
    points = serializers.IntegerField(min_value=1, default=1)
    order = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    choices = QuizChoiceInputSerializer(many=True, allow_empty=False)

    def validate_choices(self, value):
        if len(value) < 2:
            raise serializers.ValidationError(
                "Provide at least two answer choices."
            )
        if sum(1 for choice in value if choice.get("is_correct")) != 1:
            raise serializers.ValidationError(
                "Mark exactly one answer choice as correct."
            )
        return value


class QuizAnswerSerializer(serializers.ModelSerializer):
    question_prompt = serializers.CharField(source="question.prompt", read_only=True)
    selected_choice_text = serializers.CharField(
        source="selected_choice.text", read_only=True
    )

    class Meta:
        model = QuizAnswer
        fields = [
            "id",
            "question",
            "question_prompt",
            "selected_choice",
            "selected_choice_text",
            "is_correct",
            "points_awarded",
        ]
        read_only_fields = fields


class QuizAttemptSerializer(serializers.ModelSerializer):
    quiz_title = serializers.CharField(source="quiz.title", read_only=True)
    student = serializers.SerializerMethodField()
    answers = QuizAnswerSerializer(many=True, read_only=True)

    class Meta:
        model = QuizAttempt
        fields = [
            "id",
            "quiz",
            "quiz_title",
            "student",
            "score",
            "max_score",
            "submitted_at",
            "answers",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_student(self, obj):
        return {
            "id": obj.student_id,
            "admission_number": obj.student.admission_number,
            "full_name": obj.student.full_name,
        }


class QuizAnswerInputSerializer(serializers.Serializer):
    question = serializers.UUIDField()
    choice = serializers.UUIDField()


class QuizAttemptCreateSerializer(serializers.Serializer):
    answers = QuizAnswerInputSerializer(many=True, allow_empty=False)


class QuizAttemptReviewSerializer(serializers.Serializer):
    score = serializers.IntegerField(min_value=0)