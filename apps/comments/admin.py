from django.contrib import admin
from django.db.models import Count
from django.db.models.query import QuerySet
from django.http import HttpRequest
from django.utils import timezone as tz

from apps.comments.models import CommentReport, CourseComment


class CommentReportInline(admin.TabularInline):
    model = CommentReport
    extra = 0
    can_delete = False
    readonly_fields = ['reporter', 'reason', 'details', 'created_at']

    def has_add_permission(self, request, obj=None):
        return False


class CourseCommentAdmin(admin.ModelAdmin):
    list_display = ['id', 'course', 'author', 'preview', 'status', 'report_count', 'is_anonymous', 'created_at']
    list_filter = ['status', 'is_anonymous', 'created_at']
    list_select_related = ['course', 'author']
    search_fields = ['content', 'course__code', 'author__username']
    readonly_fields = [field.name for field in CourseComment._meta.fields]
    inlines = [CommentReportInline]
    actions = ['approve', 'hide']

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        return super().get_queryset(request).annotate(report_total=Count('reports'))

    def has_add_permission(self, request: HttpRequest):
        return False

    @admin.display(description="Content")
    def preview(self, obj):
        return obj.content[:80]

    @admin.display(description='Reports', ordering='report_total')
    def report_count(self, obj):
        return obj.report_total

    def review(self, request: HttpRequest, queryset: QuerySet, status: CourseComment.Status):
        '''
        Save a moderator's decision on the selected comments.

        Args:
            request: the admin request; its user is stored as the reviewer.
            queryset: the comments ticked in the list.
            status: the new status.

        Returns:
            None; shows a message with the number of comments changed.
        '''

        changed = queryset.exclude(status=CourseComment.Status.DELETED).update(
                status=status,
                reviewed_by=request.user,
                reviewed_at=tz.now(),
            )
        self.message_user(request, f'{changed} comment(s) set to {status}.')

    @admin.action(description='Approve selected comments', permissions=['change'])
    def approve(self, request, queryset):
        self.review(request, queryset,CourseComment.Status.PUBLISHED)

    @admin.action(description='Hide selected comments', permissions=['change'])
    def hide(self, request, queryset):
        self.review(request, queryset, CourseComment.Status.HIDDEN)

admin.site.register(CourseComment, CourseCommentAdmin)