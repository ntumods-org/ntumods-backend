import logging
from datetime import datetime, time, timedelta

from django.db import DatabaseError
from django.db.models import Max, TextChoices
from django.utils import timezone

from apps.courses.models import Course
from apps.vacancies.models import CourseVacancy, VacancyWindow


logger = logging.getLogger(__name__)

NTU_OPENS = time(9)
NTU_CLOSES = time(22)
READER_SILENT_AFTER = timedelta(minutes=3)
SAVE_REQUEST_EVERY = timedelta(minutes=1)


class ReaderState(TextChoices):
    '''
    What the frontend should tell students about the numbers.
    '''
    LIVE = 'live', 'Numbers are updating'
    CLOSED = 'closed', "NTU's page is closed for the night"
    NTU_DOWN = 'ntu_down', "We are trying but NTU isn't answering"
    STOPPED = 'stopped', 'Our own reader is not running, so the team needs to look'
    OFF_SEASON = 'off_season', 'Not a course registration or add/drop period'


def get_reader_state(now):
    '''
    Work out whether the numbers are updating, and if not, why.

    Args:
        now: the current time, with a timezone.

    Returns:
        ReaderState. Just after 9am it stays CLOSED until the reader has had time to start.
    '''
    today = timezone.localdate(now)
    if not any(window.covers(today) for window in VacancyWindow.objects.all()):
        return ReaderState.OFF_SEASON
    if not NTU_OPENS <= timezone.localtime(now).time() < NTU_CLOSES:
        return ReaderState.CLOSED

    last = CourseVacancy.objects.aggregate(checked=Max('checked_at'), attempted=Max('attempted_at'))
    silent_since = now - READER_SILENT_AFTER
    if last['checked'] and last['checked'] > silent_since:
        return ReaderState.LIVE
    if last['attempted'] and last['attempted'] > silent_since:
        return ReaderState.NTU_DOWN
    if silent_since < timezone.make_aware(datetime.combine(today, NTU_OPENS)):
        return ReaderState.CLOSED
    return ReaderState.STOPPED


def get_vacancies(codes, now):
    '''
    Get the latest numbers of some courses, and note that students are looking at them.

    Args:
        codes: list of course codes in capital letters.
        now: the current time, with a timezone.

    Returns:
        List of CourseVacancy in the same order as `codes`. Codes that aren't in our database are
        left out. A course the reader hasn't reached yet comes back with no indexes.
    '''
    found = CourseVacancy.objects.in_bulk(codes)
    unread = Course.objects.filter(code__in=[code for code in codes if code not in found])
    found.update({code: CourseVacancy(course_id=code) for code in unread.values_list('code', flat=True)})
    save_request_time(found.values(), now)
    return [found[code] for code in codes if code in found]


def save_request_time(vacancies, now):
    '''
    Save when students last asked for some courses, at most once a minute per course.

    This is only a hint for the reader, so a failure is logged and students still get their numbers.
    Rows are saved in code order so two requests can't lock each other out.

    Args:
        vacancies: the CourseVacancy objects being shown. New ones get a row in the database.
        now: the current time, with a timezone.

    Returns:
        None.
    '''
    due = [
        CourseVacancy(course_id=vacancy.course_id, requested_at=now)
        for vacancy in sorted(vacancies, key=lambda vacancy: vacancy.course_id)
        if vacancy.requested_at is None or vacancy.requested_at <= now - SAVE_REQUEST_EVERY
    ]
    try:
        CourseVacancy.objects.bulk_create(
            due,
            update_conflicts=True,
            unique_fields=['course'],
            update_fields=['requested_at'],
        )
    except DatabaseError:
        logger.warning('Could not save when courses were requested', exc_info=True)
