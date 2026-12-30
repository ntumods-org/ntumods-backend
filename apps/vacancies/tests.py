from datetime import date, datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import OperationalError
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.courses.models import Course
from apps.vacancies.models import CourseVacancy, VacancyChange, VacancyWindow
from apps.vacancies.services import ReaderState, get_reader_state


def singapore(day, hour, minute=0, second=0):
    '''
    Make a time in January 2027.

    Args:
        day: day of the month.
        hour, minute, second: time of day in Singapore.

    Returns:
        datetime with the Singapore timezone.
    '''
    return datetime(2027, 1, day, hour, minute, second, tzinfo=ZoneInfo('Asia/Singapore'))


class BaseVacancyTestCase(APITestCase):
    NOW = singapore(12, 10)
    NUMBERS = [
        {'index': '10294', 'vacancies': 3, 'waitlist': 0},
        {'index': '10295', 'vacancies': 0, 'waitlist': 12},
    ]

    @classmethod
    def setUpTestData(cls):
        cls.course = Course.objects.create(code='SC1007', name='DATA STRUCTURES', academic_units=3)
        cls.other_course = Course.objects.create(code='MH1100', name='CALCULUS I', academic_units=4)
        cls.window = VacancyWindow.objects.create(
            name='AY2026-27 Semester 2 add/drop',
            starts_on=date(2027, 1, 11),
            ends_on=date(2027, 1, 22),
        )

    def setUp(self):
        cache.clear()

    def make_vacancy(self, **fields):
        '''
        Save numbers directly, as the reader would.

        Args:
            fields: values that replace the defaults (SC1007, answered by NTU 10 seconds ago).

        Returns:
            CourseVacancy.
        '''
        read_at = self.NOW - timedelta(seconds=10)
        defaults = {
            'course': self.course,
            'semester': '2026 2',
            'indexes': self.NUMBERS,
            'checked_at': read_at,
            'attempted_at': read_at,
        }
        return CourseVacancy.objects.create(**{**defaults, **fields})


class VacancyWindowTestCase(BaseVacancyTestCase):
    def test_runs_three_days_before_and_after(self):
        days = [7, 8, 11, 22, 25, 26]
        covered = [day for day in days if self.window.covers(date(2027, 1, day))]
        self.assertEqual(covered, [8, 11, 22, 25])

    def test_last_day_before_first_day_is_rejected(self):
        window = VacancyWindow(name='Typo', starts_on=date(2027, 1, 22), ends_on=date(2027, 1, 11))
        with self.assertRaisesMessage(ValidationError, 'The last day is before the first day.'):
            window.full_clean()


class ReaderStateTestCase(BaseVacancyTestCase):
    def test_off_season_outside_the_window(self):
        self.make_vacancy()
        states = {day: get_reader_state(singapore(day, 12)) for day in [7, 8, 25, 26]}
        self.assertEqual(states[7], ReaderState.OFF_SEASON)
        self.assertNotEqual(states[8], ReaderState.OFF_SEASON)
        self.assertNotEqual(states[25], ReaderState.OFF_SEASON)
        self.assertEqual(states[26], ReaderState.OFF_SEASON)

    def test_days_are_counted_in_singapore_time(self):
        just_after_midnight = singapore(8, 0, 30).astimezone(ZoneInfo('UTC'))
        self.assertEqual(just_after_midnight.day, 7)
        self.assertEqual(get_reader_state(just_after_midnight), ReaderState.CLOSED)

    def test_closed_outside_ntu_hours(self):
        opens, closes = singapore(12, 9), singapore(12, 22)
        self.make_vacancy(checked_at=closes)
        self.assertEqual(get_reader_state(opens - timedelta(seconds=1)), ReaderState.CLOSED)
        self.assertEqual(get_reader_state(closes - timedelta(seconds=1)), ReaderState.LIVE)
        self.assertEqual(get_reader_state(closes), ReaderState.CLOSED)

    def test_live_while_ntu_answers(self):
        self.make_vacancy()
        self.assertEqual(get_reader_state(self.NOW), ReaderState.LIVE)

    def test_live_if_any_course_was_read_recently(self):
        self.make_vacancy()
        self.make_vacancy(course=self.other_course, checked_at=self.NOW - timedelta(hours=2))
        self.assertEqual(get_reader_state(self.NOW), ReaderState.LIVE)

    def test_ntu_down_when_we_try_but_get_no_answer(self):
        self.make_vacancy(checked_at=self.NOW - timedelta(minutes=20))
        self.assertEqual(get_reader_state(self.NOW), ReaderState.NTU_DOWN)

    def test_stopped_when_our_reader_is_silent(self):
        silent_since = self.NOW - timedelta(minutes=3)
        self.make_vacancy(checked_at=silent_since, attempted_at=silent_since)
        self.assertEqual(get_reader_state(self.NOW), ReaderState.STOPPED)

    def test_stopped_when_nothing_was_ever_read(self):
        self.assertEqual(get_reader_state(self.NOW), ReaderState.STOPPED)

    def test_no_false_alarm_while_the_reader_starts_at_nine(self):
        last_night = singapore(11, 21, 59)
        self.make_vacancy(checked_at=last_night, attempted_at=last_night)
        self.assertEqual(get_reader_state(singapore(12, 9, 2, 59)), ReaderState.CLOSED)
        self.assertEqual(get_reader_state(singapore(12, 9, 3)), ReaderState.STOPPED)


class VacancyListTestCase(BaseVacancyTestCase):
    URL = reverse('vacancies:vacancy-list')

    def get(self, codes, now=None):
        '''
        Ask the API for some courses at a chosen time.

        Args:
            codes: text for the `codes` part of the URL.
            now: the time to pretend it is; the default is `NOW`.

        Returns:
            Response.
        '''
        with patch('apps.vacancies.views.timezone.now', return_value=now or self.NOW):
            return self.client.get(self.URL, {'codes': codes})

    def test_numbers_and_state(self):
        vacancy = self.make_vacancy(changed_at=self.NOW - timedelta(minutes=5))
        resp = self.get('SC1007')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {
            'state': 'live',
            'courses': [{
                'code': 'SC1007',
                'semester': '2026 2',
                'listed': True,
                'checked_at': vacancy.checked_at.isoformat(),
                'changed_at': vacancy.changed_at.isoformat(),
                'indexes': self.NUMBERS,
            }],
        })

    def test_missing_number_is_null_not_zero(self):
        self.make_vacancy(indexes=[{'index': '10294', 'vacancies': None, 'waitlist': None}])
        index = self.get('SC1007').data['courses'][0]['indexes'][0]
        self.assertIsNone(index['vacancies'])
        self.assertIsNone(index['waitlist'])

    def test_courses_come_back_in_the_order_asked(self):
        self.make_vacancy()
        self.make_vacancy(course=self.other_course)
        for codes in ['SC1007,MH1100', 'MH1100,SC1007']:
            courses = self.get(codes).data['courses']
            self.assertEqual([course['code'] for course in courses], codes.split(','))

    def test_small_letters_spaces_and_repeats_are_fine(self):
        self.make_vacancy()
        courses = self.get(' sc1007 ,SC1007,,').data['courses']
        self.assertEqual([course['code'] for course in courses], ['SC1007'])

    def test_unknown_codes_are_left_out(self):
        self.make_vacancy()
        resp = self.get('XX9999,SC1007')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([course['code'] for course in resp.data['courses']], ['SC1007'])
        self.assertFalse(CourseVacancy.objects.filter(course_id='XX9999').exists())

    def test_course_not_read_yet(self):
        course = self.get('SC1007').data['courses'][0]
        self.assertIsNone(course['checked_at'])
        self.assertEqual(course['indexes'], [])

    def test_at_most_ten_courses(self):
        codes = [f'SC{number}' for number in range(1000, 1011)]
        self.assertEqual(self.get(','.join(codes[:10])).status_code, 200)
        self.assertEqual(self.get(','.join(codes)).status_code, 400)

    def test_no_codes_gives_only_the_state(self):
        self.make_vacancy()
        self.assertEqual(self.client.get(self.URL).data['courses'], [])
        self.assertEqual(self.get('').json(), {'state': 'live', 'courses': []})

    def test_first_view_tells_the_reader(self):
        self.get('SC1007')
        self.assertEqual(CourseVacancy.objects.get(course=self.course).requested_at, self.NOW)

    def test_view_time_is_saved_at_most_once_a_minute(self):
        self.make_vacancy(requested_at=self.NOW)
        saved = []
        for seconds in [59, 60]:
            cache.clear()
            self.get('SC1007', self.NOW + timedelta(seconds=seconds))
            saved.append(CourseVacancy.objects.get(course=self.course).requested_at - self.NOW)
        self.assertEqual(saved, [timedelta(0), timedelta(seconds=60)])

    def test_saving_view_time_keeps_the_numbers(self):
        before = self.make_vacancy()
        self.get('SC1007')
        after = CourseVacancy.objects.get(course=self.course)
        for field in ['semester', 'indexes', 'listed', 'checked_at', 'attempted_at', 'changed_at']:
            self.assertEqual(getattr(after, field), getattr(before, field), field)

    def test_numbers_still_show_if_view_time_cannot_be_saved(self):
        self.make_vacancy()
        with patch.object(CourseVacancy.objects, 'bulk_create', side_effect=OperationalError):
            with self.assertLogs('apps.vacancies.services', 'WARNING'):
                resp = self.get('SC1007')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['courses'][0]['indexes'], self.NUMBERS)

    def test_repeated_requests_skip_the_database(self):
        self.make_vacancy()
        first = self.get('SC1007')
        with self.assertNumQueries(0):
            second = self.get('SC1007')
        self.assertEqual(second.content, first.content)
        self.assertEqual(first.headers['Cache-Control'], 'max-age=15')

    def test_ten_courses_take_as_many_queries_as_one(self):
        courses = [Course(code=f'SC{number}', name='COURSE', academic_units=3) for number in range(2000, 2010)]
        Course.objects.bulk_create(courses)
        with self.assertNumQueries(5):
            self.get('SC2000')
        with self.assertNumQueries(5):
            self.get(','.join(course.code for course in courses[1:]))

    def test_shown_in_swagger(self):
        paths = self.client.get('/', {'format': 'openapi'}).json()['paths']
        self.assertEqual(paths['/vacancies/']['get']['parameters'][0]['name'], 'codes')


class VacancyAdminTestCase(BaseVacancyTestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser('admin'))
        self.make_vacancy()
        VacancyChange.objects.create(
            course=self.course, semester='2026 2', index='10294', vacancies=3, waitlist=0, seen_at=self.NOW,
        )

    def test_window_list_shows_when_the_reader_runs(self):
        resp = self.client.get(reverse('admin:vacancies_vacancywindow_changelist'))
        self.assertContains(resp, '08 Jan 2027 to 25 Jan 2027')

    def test_reader_rows_can_be_seen_but_not_changed(self):
        for model, key in [('coursevacancy', 'SC1007'), ('vacancychange', VacancyChange.objects.get().pk)]:
            page = reverse(f'admin:vacancies_{model}_change', args=[key])
            self.assertEqual(self.client.get(reverse(f'admin:vacancies_{model}_changelist')).status_code, 200)
            self.assertEqual(self.client.get(page).status_code, 200)
            self.assertEqual(self.client.post(page, {}).status_code, 403)
