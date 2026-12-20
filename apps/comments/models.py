from django.db import models
from django.utils import timezone as tz
from django.conf import settings
from django.db.models import Q

from apps.courses.models import Course


class CourseCommentQuerySet(models.QuerySet):
    
    """
    These are the list of query can use in backend comment section
    """

    def published(self):
        """
        Keep only the comments that everyone may read

        Args:
            None

        Returns:
            QuerySet of published comments
        """
        return self.filter(status = CourseComment.Status.PUBLISHED)

    def written_by(self, user):
        """
        Keep only one user's own comments, whatever their status, but excepted the deleted ones

        Args:
            user: the logged-in user/author

        Returns:
            QuerySet of comment written by that user/author
        """
        return self.filter(author = user).exclude(status = CourseComment.Status.DELETED)

    def visible_to(self, user):
        """
        Keep the comments one visitors may open

        Args:
            user: request.user, which can be anonymous too
        
        Returns:
            QuerySet of visible comments
        """
        if not user.is_authenticated:
            return self.published()
        else:
            return self.filter(Q(status = CourseComment.Status.PUBLISHED) | Q(author = user)).exclude(status = CourseComment.Status.DELETED)


class CourseComment(models.Model):
    """
    CourseComment model to store the comment from users on a course.

    `is_anonymous` hides the author from the public. Moderators still see the author in admin.
    `is_edited` is True once the text has been changed.
    `status` decides who can see the comment. Deleting only changes the status, the row stays in db for future reference.
    
    """
    class Status(models.TextChoices):
        PENDING = "pending", "Pending for review"
        PUBLISHED = "published", "Published"
        HIDDEN = "hidden", "Hidden by Mod"
        DELETED = "delete", "Delete by Author"
    
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='course_comments')
    content = models.TextField(max_length=2000)
    is_anonymous = models.BooleanField(default=False)
    is_edited = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    """
    Fields for moderation only:
    - moderation_scores: output probabilities from the model. Exp {"remove" : 0.93}
    - moderation_source: Which model make the decision/ output score (can be none, rule-based or a specific model)
    - model_version: which model file gave the score (the actual model name if the above is model)
    - reviewed_by and reviewed_at : The last moderator decision by who and when
    """

    moderation_scores = models.JSONField(null = True, blank = True)
    moderation_source = models.CharField(max_length = 30, default = "none")
    model_version = models.CharField(max_length= 80, blank= True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete = models.SET_NULL, related_name= "reviewed_comments", null = True, blank= True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    objects = CourseCommentQuerySet.as_manager()

    class Meta:
        """
        Metadata 
        """
        verbose_name_plural = 'Course Comments'
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['course', 'status', '-created_at'], name='comment_course_status_idx'),
        ]

    def __str__(self):
        return f'<Comment #{self.id} on {self.course_id}: {self.status}>'


class CommentReport(models.Model):
    """
    Model for user reports on a comment. Only one per user per comment
    """

    class Reason(models.TextChoices):
        ABUSE = "abuse", "Insults or threatens someone"
        HATE = "hate", "Attacks a group of people"
        SEXUAL = "sexual", "Sexual content"
        PERSONAL_INFO = "personal_info" , "Share personal information"
        SPAM = "spam", "Spam or advertising"
        OTHER = "other", "Something else"

    comment = models.ForeignKey(CourseComment, on_delete=models.CASCADE, related_name='reports')
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='comment_reports')
    reason = models.CharField(max_length= 30, choices= Reason.choices)
    details = models.TextField(max_length= 1000, blank = True)
    created_at = models.DateTimeField(auto_now_add= True)

    class Meta:
        verbose_name_plural = 'Comment Reports'
        ordering = ['-created_at', '-id']
        constraints = [
            models.UniqueConstraint(fields=['comment', 'reporter'], name='one_report_per_user_per_comment'),
        ] # Only one per user per comment

    def __str__(self) -> str:
        return f'<Report #{self.id} on comment {self.comment_id}: {self.reason}>'