from django.db import models
from django.utils import timezone as tz
from django.conf import settings

from apps.courses.models import Course
class CourseComment(models.Model):
    """
    CourseComment model to store the comment from users
    
    """
    class Status(models.TextChoices):
        PENDING = "Pending", "Pending for review"
        PUBLISHED = "Published", "published"
        HIDDEN = "Hidden", "Hidden by Author"
        DELETE = "Delete", "Delete by Author"
    
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='course_comments')
    content = models.TextField(max_length=2000)
    is_anonymous = models.BooleanField(default=False)
    is_edited = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)


    def __str__(self):
        return f'<Comment #{self.id} on {self.course_id}: {self.status}>'


