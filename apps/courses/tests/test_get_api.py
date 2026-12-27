from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.test import APIClient, APITestCase


class BaseAPITestCase(APITestCase):
    @classmethod
    def setUpTestData(self):
        self.superuser = User.objects.create_superuser('admin')
        self.client_anonymous = APIClient()
        self.client_superuser = APIClient()
        self.client_superuser.force_authenticate(user=self.superuser)


class CourseListAPITestCase(BaseAPITestCase):
    fixtures = ['sample_data.json']
    ENDPOINT = reverse('courses:course-list')
    
    def test_get_success(self):
        resp = self.client_anonymous.get(self.ENDPOINT)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 20)
        self.assertEqual(resp.data['total_pages'], 2)
        
    def test_search_icontains_1(self):
        resp = self.client_anonymous.get(self.ENDPOINT, {'search__icontains': 'math'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 3)
        self.assertEqual(resp.data['results'][0]['code'], 'MH1300')
        self.assertEqual(resp.data['results'][0]['name'], 'FOUNDATIONS OF MATHEMATICS')
        self.assertEqual(resp.data['results'][1]['code'], 'MH1810')
        self.assertEqual(resp.data['results'][1]['name'], 'MATHEMATICS 1')
        self.assertEqual(resp.data['results'][2]['code'], 'MH1811')
        self.assertEqual(resp.data['results'][2]['name'], 'MATHEMATICS 2')
        
    def test_search_icontains_2(self):
        # Multi-term search is AND across terms, OR across code/name within each term.
        # 'sc' matches code SC* and the word SCIENCE; 'intro' matches INTRODUCTION.
        # Only SC2207 satisfies both.
        resp = self.client_anonymous.get(self.ENDPOINT, {'search__icontains': 'sc intro'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 1)
        self.assertEqual(resp.data['results'][0]['code'], 'SC2207')
        self.assertEqual(resp.data['results'][0]['name'], 'INTRODUCTION TO DATABASES')

    def test_search_icontains_no_match_when_one_term_missing(self):
        # 'MH1201' matches no course; under AND semantics the whole query returns 0.
        resp = self.client_anonymous.get(self.ENDPOINT, {'search__icontains': 'MH1201 lin'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 0)

    def test_page_past_the_end_returns_last_page(self):
        last = self.client_anonymous.get(self.ENDPOINT, {'page': 2})
        for page in [99, 'last']:
            resp = self.client_anonymous.get(self.ENDPOINT, {'page': page})
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.data['results'], last.data['results'])
            self.assertIsNone(resp.data['next'])

    def test_empty_page_returns_first_page(self):
        first = self.client_anonymous.get(self.ENDPOINT)
        resp = self.client_anonymous.get(self.ENDPOINT, {'page': ''})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['results'], first.data['results'])

    def test_invalid_page_returns_404(self):
        for page in ['abc', '1.5', '0', '-1']:
            resp = self.client_anonymous.get(self.ENDPOINT, {'page': page})
            self.assertEqual(resp.status_code, 404)
            self.assertEqual(resp.data['detail'], 'Invalid page.')


class CourseIndexDetailAPITestCase(BaseAPITestCase):
    fixtures = ['sample_data.json']
    ENDPOINT = (lambda _, course_index: reverse('courses:course-index-detail', kwargs={'index': course_index}))
    
    def test_fail_not_found(self):
        resp = self.client_anonymous.get(self.ENDPOINT('00000'))
        self.assertEqual(resp.status_code, 404)
    
    def test_get_success(self):
        resp = self.client_anonymous.get(self.ENDPOINT('70181'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['index'], '70181')


class CourseDetailAPITestCase(BaseAPITestCase):
    fixtures = ['sample_data.json']
    ENDPOINT = (lambda _, course_code: reverse('courses:course-detail', kwargs={'code': course_code}))
    
    def test_fail_not_found(self):
        resp = self.client_anonymous.get(self.ENDPOINT('00000'))
        self.assertEqual(resp.status_code, 404)
    
    def test_get_success(self):
        resp = self.client_anonymous.get(self.ENDPOINT('MH1100'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['code'], 'MH1100')
        self.assertEqual(resp.data['name'], 'CALCULUS I')
