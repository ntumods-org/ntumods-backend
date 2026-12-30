from django.contrib import admin

from apps.vacancies.models import CourseVacancy, VacancyChange, VacancyWindow


class ReadOnlyAdmin(admin.ModelAdmin):
    '''
    Admin page for rows the reader writes. People can look but not edit.
    '''
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class CourseVacancyAdmin(ReadOnlyAdmin):
    list_display = ['course_id', 'semester', 'listed', 'checked_at', 'attempted_at', 'changed_at', 'requested_at']
    list_filter = ['listed', 'semester']
    search_fields = ['course__code']


class VacancyChangeAdmin(ReadOnlyAdmin):
    list_display = ['course_id', 'index', 'vacancies', 'waitlist', 'seen_at', 'previous_check_at', 'semester']
    search_fields = ['=course__code', '=index']
    show_full_result_count = False


class VacancyWindowAdmin(admin.ModelAdmin):
    list_display = ['name', 'starts_on', 'ends_on', 'reader_runs']

    @admin.display(description='Reader runs')
    def reader_runs(self, obj):
        return f'{obj.runs_from:%d %b %Y} to {obj.runs_until:%d %b %Y}'


admin.site.register(CourseVacancy, CourseVacancyAdmin)
admin.site.register(VacancyChange, VacancyChangeAdmin)
admin.site.register(VacancyWindow, VacancyWindowAdmin)
