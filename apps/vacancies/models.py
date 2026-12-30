from datetime import timedelta

from django.db import models
from django.db.models import F, Q

from apps.courses.models import Course


class CourseVacancy(models.Model):
    '''
    The latest vacancies and waitlists of one course, read from NTU's Check Vacancies page.

    The reader in the `scraper` repo (`pkg/vacancy`) writes every field except `requested_at`,
    which the API writes. If you change a column here, change the reader too.

    `semester` is the semester shown on NTU's page, e.g. '2026 2'. Empty until the first good read.
    `indexes` is a list such as [{"index": "10294", "vacancies": 3, "waitlist": 12}].
    A number is null when NTU's page doesn't show one.
    `listed` is False when NTU says the course isn't offered. The last numbers are kept.
    `checked_at` is when NTU last answered for this course.
    `attempted_at` is when the reader last tried, whether or not NTU answered.
    `changed_at` is when a number last changed.
    `requested_at` is when a student last asked for this course, so the reader checks it more often.

    There is no link to CourseIndex because the scraper deletes and recreates those rows on every run.
    '''
    course = models.OneToOneField(Course, on_delete=models.CASCADE, primary_key=True, related_name='vacancy')
    semester = models.CharField(max_length=10, blank=True)
    indexes = models.JSONField(default=list, blank=True)
    listed = models.BooleanField(default=True)
    checked_at = models.DateTimeField(null=True, blank=True)
    attempted_at = models.DateTimeField(null=True, blank=True)
    changed_at = models.DateTimeField(null=True, blank=True)
    requested_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name_plural = 'Course Vacancies'
        ordering = ['course']

    def __str__(self):
        return f'<Vacancies of {self.course_id}, checked {self.checked_at}>'


class VacancyChange(models.Model):
    '''
    One row each time an index's vacancies or waitlist change. Written by the reader, for the history.

    The first read of an index also adds a row, so the history has a starting point.
    `seen_at` is when the reader first saw these numbers.
    `previous_check_at` is the last time NTU answered before that, so the change happened between the two.
    The gap is long if NTU was down. It is empty on the course's first read of a semester.
    '''
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='vacancy_changes', db_index=False)
    semester = models.CharField(max_length=10)
    index = models.CharField(max_length=5)
    vacancies = models.IntegerField(null=True)
    waitlist = models.IntegerField(null=True)
    seen_at = models.DateTimeField()
    previous_check_at = models.DateTimeField(null=True)

    class Meta:
        verbose_name_plural = 'Vacancy Changes'
        ordering = ['-id']
        indexes = [
            models.Index(fields=['course', 'seen_at'], name='vacancy_change_course_idx'),
        ]

    def __str__(self):
        return f'<{self.course_id} {self.index}: {self.vacancies} vacancies, {self.waitlist} waiting>'


class VacancyWindow(models.Model):
    '''
    A course registration or add/drop period. The reader only runs during these, which keeps it cheap.

    `starts_on` and `ends_on` are NTU's own dates.
    `margin_days` is added before and after them, so 11 to 22 January runs from 8 to 25 January.
    '''
    name = models.CharField(max_length=100, help_text='For example: AY2026-27 Semester 2 add/drop')
    starts_on = models.DateField(help_text="NTU's first day. Don't add the extra days yourself.")
    ends_on = models.DateField(help_text="NTU's last day.")
    margin_days = models.PositiveSmallIntegerField(default=3, help_text='Extra days to run before and after.')

    class Meta:
        verbose_name_plural = 'Vacancy Windows'
        ordering = ['-starts_on']
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_on__gte=F('starts_on')),
                name='vacancy_window_ends_after_start',
                violation_error_message='The last day is before the first day.',
            ),
        ]

    @property
    def runs_from(self):
        return self.starts_on - timedelta(days=self.margin_days)

    @property
    def runs_until(self):
        return self.ends_on + timedelta(days=self.margin_days)

    def covers(self, day):
        '''
        Tell whether the reader runs on a given day because of this window.

        Args:
            day: a date in Singapore.

        Returns:
            True from `runs_from` to `runs_until`, both included.
        '''
        return self.runs_from <= day <= self.runs_until

    def __str__(self):
        return f'<{self.name}: {self.starts_on} to {self.ends_on}>'
