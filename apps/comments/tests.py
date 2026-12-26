from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APIClient, APITestCase

from apps.comments.models import CommentReport, CourseComment
from apps.comments.services import ModerationResult
from apps.courses.models import Course


Status = CourseComment.Status


class BaseCommentTestCase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.course = Course.objects.create(code='MH1100', name='CALCULUS I', academic_units=4)
        cls.other_course = Course.objects.create(code='SC1007', name='DATA STRUCTURES', academic_units=3)
        cls.alice = User.objects.create_user('alice')
        cls.bob = User.objects.create_user('bob')
        cls.admin = User.objects.create_superuser('admin')
        cls.list_url = reverse('comments:course-comment-list', kwargs={'code': 'MH1100'})
        cls.me_url = reverse('comments:my-comment-list')

    def setUp(self):
        cache.clear()
        self.anonymous = APIClient()
        self.alice_client = self.login(self.alice)
        self.bob_client = self.login(self.bob)

    def login(self, user):
        '''
        Make a client that acts as one user, without a real login.

        Args:
            user: the user to act as.

        Returns:
            APIClient.
        '''
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def make_comment(self, **fields):
        '''
        Save a comment directly, skipping the API.

        Args:
            fields: values that replace the defaults (Alice's published comment on MH1100).

        Returns:
            CourseComment.
        '''
        defaults = {
            'course': self.course,
            'author': self.alice,
            'content': 'Clear lectures, hard finals.',
            'status': Status.PUBLISHED,
        }
        return CourseComment.objects.create(**{**defaults, **fields})

    def detail_url(self, comment):
        return reverse('comments:comment-detail', kwargs={'pk': comment.pk})

    def report_url(self, comment):
        return reverse('comments:comment-report', kwargs={'pk': comment.pk})


class CommentListTestCase(BaseCommentTestCase):
    def test_only_published_comments_of_this_course(self):
        shown = self.make_comment()
        self.make_comment(course=self.other_course)
        for status in [Status.PENDING, Status.HIDDEN, Status.DELETED]:
            self.make_comment(status=status)
        resp = self.anonymous.get(self.list_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([item['id'] for item in resp.data['results']], [shown.id])

    def test_newest_first(self):
        first, second = self.make_comment(), self.make_comment()
        resp = self.anonymous.get(self.list_url)
        self.assertEqual([item['id'] for item in resp.data['results']], [second.id, first.id])

    def test_unknown_course(self):
        resp = self.anonymous.get(reverse('comments:course-comment-list', kwargs={'code': 'XX0000'}))
        self.assertEqual(resp.status_code, 404)

    def test_anonymous_comment_hides_author(self):
        self.make_comment(is_anonymous=True)
        resp = self.bob_client.get(self.list_url)
        self.assertEqual(resp.data['results'][0]['author_name'], 'Anonymous')
        self.assertNotIn('alice', resp.content.decode())
        self.assertNotIn('author', resp.data['results'][0])

    def test_named_comment_shows_author(self):
        self.make_comment()
        resp = self.bob_client.get(self.list_url)
        self.assertEqual(resp.data['results'][0]['author_name'], 'alice')
        self.assertFalse(resp.data['results'][0]['is_mine'])

    def test_page_size_is_capped(self):
        CourseComment.objects.bulk_create([
            CourseComment(course=self.course, author=self.alice, content='ok', status=Status.PUBLISHED)
            for _ in range(60)
        ])
        resp = self.anonymous.get(self.list_url, {'page_size': 1000})
        self.assertEqual(len(resp.data['results']), 50)

    def test_query_count_does_not_grow(self):
        for _ in range(5):
            self.make_comment()
        with self.assertNumQueries(3):
            self.anonymous.get(self.list_url)


class CommentCreateTestCase(BaseCommentTestCase):
    def test_create_starts_pending(self):
        resp = self.alice_client.post(self.list_url, {'content': 'Good module.'})
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['status'], Status.PENDING)
        comment = CourseComment.objects.get(id=resp.data['id'])
        self.assertEqual(comment.author, self.alice)
        self.assertEqual(comment.course, self.course)
        self.assertEqual(self.anonymous.get(self.list_url).data['count'], 0)

    def test_login_required(self):
        resp = self.anonymous.post(self.list_url, {'content': 'Good module.'})
        self.assertIn(resp.status_code, [401, 403])
        self.assertEqual(CourseComment.objects.count(), 0)

    def test_client_cannot_set_protected_fields(self):
        resp = self.alice_client.post(self.list_url, {
            'content': 'Good module.',
            'status': Status.PUBLISHED,
            'author': self.bob.id,
            'course': self.other_course.code,
            'is_edited': True,
        })
        comment = CourseComment.objects.get(id=resp.data['id'])
        self.assertEqual(comment.status, Status.PENDING)
        self.assertEqual(comment.author, self.alice)
        self.assertEqual(comment.course, self.course)
        self.assertFalse(comment.is_edited)

    def test_bad_content(self):
        for content in ['', '   ', 'x' * 2001]:
            resp = self.alice_client.post(self.list_url, {'content': content})
            self.assertEqual(resp.status_code, 400)
            self.assertIn('content', resp.data)

    def test_unknown_course(self):
        url = reverse('comments:course-comment-list', kwargs={'code': 'XX0000'})
        self.assertEqual(self.alice_client.post(url, {'content': 'Hi'}).status_code, 404)

    def test_rate_limit(self):
        for _ in range(5):
            self.assertEqual(self.alice_client.post(self.list_url, {'content': 'Hi'}).status_code, 201)
        self.assertEqual(self.alice_client.post(self.list_url, {'content': 'Hi'}).status_code, 429)
        self.assertEqual(self.alice_client.get(self.list_url).status_code, 200)
        self.assertEqual(self.bob_client.post(self.list_url, {'content': 'Hi'}).status_code, 201)


class CommentDetailTestCase(BaseCommentTestCase):
    def test_pending_comment_is_only_visible_to_author(self):
        comment = self.make_comment(status=Status.PENDING)
        self.assertEqual(self.alice_client.get(self.detail_url(comment)).status_code, 200)
        self.assertEqual(self.bob_client.get(self.detail_url(comment)).status_code, 404)
        self.assertEqual(self.anonymous.get(self.detail_url(comment)).status_code, 404)

    def test_edit_text_is_moderated_again(self):
        comment = self.make_comment()
        resp = self.alice_client.patch(self.detail_url(comment), {'content': 'New text'})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data['is_edited'])
        self.assertEqual(resp.data['status'], Status.PENDING)

    def test_edit_without_new_text_stays_published(self):
        comment = self.make_comment()
        resp = self.alice_client.patch(self.detail_url(comment), {'is_anonymous': True})
        self.assertEqual(resp.data['author_name'], 'Anonymous')
        self.assertEqual(resp.data['status'], Status.PUBLISHED)
        self.assertFalse(resp.data['is_edited'])

    def test_edit_cannot_republish_a_hidden_comment(self):
        approve = ModerationResult(status=Status.PUBLISHED, moderation_source='model')
        with patch('apps.comments.services.moderate', return_value=approve):
            for status in [Status.HIDDEN, Status.PENDING]:
                comment = self.make_comment(status=status)
                resp = self.alice_client.patch(self.detail_url(comment), {'content': 'New text'})
                self.assertEqual(resp.data['status'], Status.PENDING)
            comment = self.make_comment()
            resp = self.alice_client.patch(self.detail_url(comment), {'content': 'New text'})
            self.assertEqual(resp.data['status'], Status.PUBLISHED)

    def test_only_author_can_change(self):
        comment = self.make_comment()
        self.assertEqual(self.bob_client.patch(self.detail_url(comment), {'content': 'x'}).status_code, 403)
        self.assertEqual(self.bob_client.delete(self.detail_url(comment)).status_code, 403)
        self.assertIn(self.anonymous.delete(self.detail_url(comment)).status_code, [401, 403])
        comment.refresh_from_db()
        self.assertEqual(comment.content, 'Clear lectures, hard finals.')
        self.assertEqual(comment.status, Status.PUBLISHED)

    def test_put_is_not_allowed(self):
        resp = self.alice_client.put(self.detail_url(self.make_comment()), {'content': 'x'})
        self.assertEqual(resp.status_code, 405)

    def test_delete_keeps_the_row(self):
        comment = self.make_comment()
        self.assertEqual(self.alice_client.delete(self.detail_url(comment)).status_code, 204)
        comment.refresh_from_db()
        self.assertEqual(comment.status, Status.DELETED)
        self.assertEqual(self.alice_client.get(self.detail_url(comment)).status_code, 404)


class MyCommentsTestCase(BaseCommentTestCase):
    def test_shows_my_comments_with_status(self):
        pending = self.make_comment(status=Status.PENDING)
        hidden = self.make_comment(status=Status.HIDDEN)
        self.make_comment(status=Status.DELETED)
        self.make_comment(author=self.bob)
        resp = self.alice_client.get(self.me_url)
        self.assertEqual([item['id'] for item in resp.data['results']], [hidden.id, pending.id])
        self.assertTrue(all(item['is_mine'] for item in resp.data['results']))

    def test_login_required(self):
        self.assertIn(self.anonymous.get(self.me_url).status_code, [401, 403])


class CommentReportTestCase(BaseCommentTestCase):
    def report_as(self, name, comment):
        '''
        Report a comment as a brand new user.

        Args:
            name: username to create.
            comment: the comment to report.

        Returns:
            Response.
        '''
        client = self.login(User.objects.create_user(name))
        return client.post(self.report_url(comment), {'reason': 'abuse'})

    def test_third_report_sends_to_review(self):
        comment = self.make_comment()
        for name, expected in [('u1', Status.PUBLISHED), ('u2', Status.PUBLISHED), ('u3', Status.PENDING)]:
            self.assertEqual(self.report_as(name, comment).status_code, 201)
            comment.refresh_from_db()
            self.assertEqual(comment.status, expected)

    def test_same_user_counts_once(self):
        comment = self.make_comment()
        codes = [self.bob_client.post(self.report_url(comment), {'reason': 'spam'}).status_code for _ in range(3)]
        self.assertEqual(codes, [201, 200, 200])
        self.assertEqual(CommentReport.objects.count(), 1)
        comment.refresh_from_db()
        self.assertEqual(comment.status, Status.PUBLISHED)

    def test_cannot_report_own_or_unpublished(self):
        comment = self.make_comment()
        self.assertEqual(self.alice_client.post(self.report_url(comment), {'reason': 'spam'}).status_code, 403)
        pending = self.make_comment(status=Status.PENDING)
        self.assertEqual(self.bob_client.post(self.report_url(pending), {'reason': 'spam'}).status_code, 404)

    def test_bad_reason_and_login(self):
        comment = self.make_comment()
        self.assertEqual(self.bob_client.post(self.report_url(comment), {'reason': 'nope'}).status_code, 400)
        self.assertIn(self.anonymous.post(self.report_url(comment), {'reason': 'spam'}).status_code, [401, 403])


class CommentAdminTestCase(BaseCommentTestCase):
    def run_action(self, action, *comments):
        '''
        Run an action from the admin list page as the superuser.

        Args:
            action: 'approve' or 'hide'.
            comments: the comments to tick.

        Returns:
            Response.
        '''
        self.client.force_login(self.admin)
        return self.client.post(reverse('admin:comments_coursecomment_changelist'), {
            'action': action,
            '_selected_action': [comment.pk for comment in comments],
        })

    def test_approve_publishes_and_records_reviewer(self):
        pending = self.make_comment(status=Status.PENDING)
        deleted = self.make_comment(status=Status.DELETED)
        self.run_action('approve', pending, deleted)
        pending.refresh_from_db()
        deleted.refresh_from_db()
        self.assertEqual(pending.status, Status.PUBLISHED)
        self.assertEqual(pending.reviewed_by, self.admin)
        self.assertIsNotNone(pending.reviewed_at)
        self.assertEqual(deleted.status, Status.DELETED)

    def test_hide(self):
        comment = self.make_comment()
        self.run_action('hide', comment)
        comment.refresh_from_db()
        self.assertEqual(comment.status, Status.HIDDEN)

    def test_old_reports_do_not_count_after_approval(self):
        comment = self.make_comment()
        for name in ['u1', 'u2', 'u3']:
            self.login(User.objects.create_user(name)).post(self.report_url(comment), {'reason': 'abuse'})
        self.run_action('approve', comment)
        self.login(User.objects.create_user('u4')).post(self.report_url(comment), {'reason': 'abuse'})
        comment.refresh_from_db()
        self.assertEqual(comment.status, Status.PUBLISHED)

    def test_pages_open(self):
        comment = self.make_comment()
        CommentReport.objects.create(comment=comment, reporter=self.bob, reason='spam')
        self.client.force_login(self.admin)
        list_url = reverse('admin:comments_coursecomment_changelist')
        self.assertEqual(self.client.get(list_url).status_code, 200)
        self.assertEqual(self.client.get(list_url, {'q': 'MH1100'}).status_code, 200)
        change_url = reverse('admin:comments_coursecomment_change', args=[comment.pk])
        self.assertEqual(self.client.get(change_url).status_code, 200)
