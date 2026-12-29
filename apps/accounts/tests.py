import json
import time
from datetime import timedelta
from unittest import mock
from urllib.parse import parse_qs, urlsplit

import requests
from django.contrib.auth.models import User
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone as tz
from joserfc import jwt
from joserfc.jwk import RSAKey
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.accounts.models import Identity, LoginCode


SIGNING_KEY = RSAKey.generate_key(2048, {'kid': 'test-key', 'use': 'sig', 'alg': 'RS256'})
STATE = '3f0d2b52-6a4e-4a53-9f35-0b6c3f6f2a11'
CLIENTS = {
    'microsoft': {'client_id': 'microsoft-id', 'client_secret': 'secret'},
    'google': {'client_id': 'google-id', 'client_secret': 'secret'},
}


class FakeProvider:
    '''
    Stands in for all HTTP requests to Microsoft and Google, and returns properly signed ID tokens.
    '''
    def __init__(self):
        self.claims = {}
        self.signing_key = SIGNING_KEY

    def request(self, method, url, *args, **kwargs):
        parts = urlsplit(url)
        base = f'{parts.scheme}://{parts.netloc}'
        if parts.path.endswith('/openid-configuration'):
            self.issuer = url.removesuffix('/.well-known/openid-configuration')
            body = {
                'issuer': self.issuer,
                'authorization_endpoint': f'{base}/authorize',
                'token_endpoint': f'{base}/token',
                'jwks_uri': f'{base}/keys',
                'id_token_signing_alg_values_supported': ['RS256'],
            }
        elif parts.path == '/keys':
            body = {'keys': [SIGNING_KEY.as_dict(private=False)]}
        elif parts.path == '/token':
            now = int(time.time())
            claims = {'iss': self.issuer, 'iat': now, 'exp': now + 300, **self.claims}
            body = {
                'access_token': 'provider-token',
                'token_type': 'Bearer',
                'id_token': jwt.encode({'alg': 'RS256', 'kid': 'test-key'}, claims, self.signing_key),
            }
        else:
            raise AssertionError(f'Unexpected request to {url}')
        response = requests.Response()
        response.status_code = 200
        response.headers['Content-Type'] = 'application/json'
        response._content = json.dumps(body).encode()
        return response


@override_settings(
    AUTHLIB_OAUTH_CLIENTS=CLIENTS,
    FRONTEND_URL='https://frontend.test',
    BACKEND_URL='https://backend.test',
    LOGIN_ALLOWED_EMAIL_DOMAINS=['e.ntu.edu.sg'],
)
class AccountsTestCase(APITestCase):
    def setUp(self):
        self.provider = FakeProvider()
        for patcher in (
            mock.patch('requests.sessions.Session.request', side_effect=self.provider.request),
            mock.patch.dict('apps.accounts.oauth.oauth._clients', clear=True),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def params(self, response):
        self.assertEqual(response.status_code, 302)
        parts = urlsplit(response['Location'])
        self.assertEqual(f'{parts.scheme}://{parts.netloc}{parts.path}', 'https://frontend.test/login')
        return {key: values[0] for key, values in parse_qs(parts.query).items()}

    def start(self, provider='microsoft', state=STATE):
        response = self.client.get(reverse('accounts:login', args=[provider]), {'state': state})
        self.assertEqual(response.status_code, 302)
        return {key: values[0] for key, values in parse_qs(urlsplit(response['Location']).query).items()}

    def finish(self, provider='microsoft', state=STATE, **claims):
        started = self.start(provider)
        self.provider.claims = {
            'aud': f'{provider}-id', 'nonce': started['nonce'], 'sub': f'{provider}-1',
            'name': 'Tan Ah Kow', 'email': 'TANAHKOW001@e.ntu.edu.sg', **claims,
        }
        return self.params(self.client.get(
            reverse('accounts:callback', args=[provider]), {'code': 'provider-code', 'state': state},
        ))

    def log_in(self, provider='microsoft', **claims):
        code = self.finish(provider, **claims)['code']
        response = self.client.post(reverse('accounts:token'), {'code': code})
        self.assertEqual(response.status_code, 200)
        return response.json()


class LoginRedirectTests(AccountsTestCase):
    def test_redirects_to_provider(self):
        started = self.start()
        self.assertEqual(started['client_id'], 'microsoft-id')
        self.assertEqual(started['redirect_uri'], 'https://backend.test/auth/callback/microsoft/')
        self.assertEqual(started['state'], STATE)
        self.assertEqual(started['code_challenge_method'], 'S256')

    def test_weak_or_missing_state_is_rejected(self):
        for state in ('', 'short', 'a' * 129, 'a' * 40 + '&'):
            response = self.client.get(reverse('accounts:login', args=['google']), {'state': state})
            self.assertEqual(self.params(response), {'error': 'invalid_request'})

    def test_unconfigured_provider(self):
        clients = {**CLIENTS, 'google': {'client_id': '', 'client_secret': ''}}
        with override_settings(AUTHLIB_OAUTH_CLIENTS=clients):
            response = self.client.get(reverse('accounts:login', args=['google']), {'state': STATE})
        self.assertEqual(self.params(response), {'error': 'provider_unavailable'})

    def test_unknown_provider(self):
        self.assertEqual(self.client.get('/auth/login/facebook/').status_code, 404)

    def test_provider_unreachable(self):
        with mock.patch('requests.sessions.Session.request', side_effect=requests.ConnectionError), \
                self.assertLogs('apps.accounts.views', 'ERROR'):
            response = self.client.get(reverse('accounts:login', args=['google']), {'state': STATE})
        self.assertEqual(self.params(response), {'error': 'login_failed'})


class CallbackTests(AccountsTestCase):
    def test_success_returns_code_and_state(self):
        params = self.finish()
        self.assertEqual(set(params), {'code', 'state'})
        self.assertEqual(params['state'], STATE)
        user = User.objects.get()
        self.assertEqual((user.email, user.first_name), ('tanahkow001@e.ntu.edu.sg', 'Tan Ah Kow'))
        self.assertFalse(user.has_usable_password())
        self.assertFalse(user.is_staff or user.is_superuser)

    def assertLoginFails(self, **kwargs):
        with self.assertLogs('apps.accounts.views', 'WARNING'):
            self.assertEqual(self.finish(**kwargs), {'error': 'login_failed'})
        self.assertFalse(User.objects.exists())

    def test_state_of_another_browser(self):
        self.assertLoginFails(state='another-state-another-state-another')

    def test_wrong_nonce(self):
        self.assertLoginFails(nonce='wrong')

    def test_token_for_another_app(self):
        self.assertLoginFails(aud='another-app')

    def test_token_from_another_tenant(self):
        self.assertLoginFails(iss='https://login.microsoftonline.com/another/v2.0')

    def test_forged_signature(self):
        self.provider.signing_key = RSAKey.generate_key(2048, {'kid': 'test-key'})
        self.assertLoginFails()

    def test_user_cancels(self):
        self.start()
        response = self.client.get(
            reverse('accounts:callback', args=['microsoft']), {'error': 'access_denied', 'state': STATE},
        )
        self.assertEqual(self.params(response), {'error': 'access_denied'})

    def test_email_not_allowed(self):
        for provider, claims in (
            ('microsoft', {'email': 'someone@gmail.com'}),
            ('microsoft', {'email': 'someone@evil-e.ntu.edu.sg'}),
            ('microsoft', {'email': None}),
            ('google', {'email_verified': True, 'email': 'someone@gmail.com'}),
            ('google', {'email_verified': False}),
            ('google', {}),
        ):
            with self.subTest(provider=provider, claims=claims):
                self.assertEqual(self.finish(provider, **claims), {'error': 'email_not_allowed'})
        self.assertFalse(User.objects.exists())

    def test_microsoft_account_without_mailbox(self):
        self.assertIn('code', self.finish(email=None, preferred_username='tanahkow001@e.ntu.edu.sg'))

    def test_second_login_reuses_and_updates_the_account(self):
        self.finish()
        self.finish(name='New Name', email='new@e.ntu.edu.sg')
        user = User.objects.get()
        self.assertEqual((user.first_name, user.email), ('New Name', 'new@e.ntu.edu.sg'))
        self.assertEqual(Identity.objects.get().email, 'new@e.ntu.edu.sg')

    def test_both_providers_share_an_account(self):
        self.finish('microsoft')
        self.finish('google', email_verified=True)
        self.assertEqual(User.objects.get().identities.count(), 2)

    def test_reused_email_at_the_same_provider_is_another_account(self):
        self.finish()
        self.finish(sub='microsoft-2')
        self.assertEqual(User.objects.count(), 2)

    def test_does_not_take_over_admin_accounts(self):
        admin = User.objects.create_superuser('admin', email='tanahkow001@e.ntu.edu.sg')
        self.finish()
        self.assertFalse(admin.identities.exists())
        self.assertFalse(Identity.objects.get().user.is_superuser)

    def test_disabled_account(self):
        self.finish()
        User.objects.update(is_active=False)
        self.assertEqual(self.finish(), {'error': 'account_disabled'})


class TokenTests(AccountsTestCase):
    def test_response_contract(self):
        body = self.log_in('google', email_verified=True, picture='https://example.com/me.png')
        self.assertEqual(set(body), {'access_token', 'refresh_token', 'token_type', 'expires_in', 'user'})
        self.assertEqual((body['token_type'], body['expires_in']), ('Bearer', 1800))
        self.assertEqual(body['user'], {
            'id': User.objects.get().id,
            'name': 'Tan Ah Kow',
            'email': 'tanahkow001@e.ntu.edu.sg',
            'avatar': 'https://example.com/me.png',
        })

    def test_code_works_once(self):
        code = self.finish()['code']
        self.assertEqual(self.client.post(reverse('accounts:token'), {'code': code}).status_code, 200)
        response = self.client.post(reverse('accounts:token'), {'code': code})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['code'], 'invalid_code')

    def test_code_expires(self):
        code = self.finish()['code']
        LoginCode.objects.update(expiry_time=tz.now() - timedelta(seconds=1))
        self.assertEqual(self.client.post(reverse('accounts:token'), {'code': code}).status_code, 400)

    def test_me(self):
        body = self.log_in()
        url = reverse('accounts:me')
        self.assertEqual(self.client.get(url).status_code, 401)
        response = self.client.get(url, headers={'Authorization': f'Bearer {body["access_token"]}'})
        self.assertEqual(response.json(), body['user'])
        self.assertIsNone(body['user']['avatar'])
        # a refresh token is not an access token
        response = self.client.get(url, headers={'Authorization': f'Bearer {body["refresh_token"]}'})
        self.assertEqual(response.status_code, 401)

    def test_expired_access_token(self):
        self.log_in()
        token = AccessToken.for_user(User.objects.get())
        token.set_exp(lifetime=-timedelta(seconds=1))
        response = self.client.get(reverse('accounts:me'), headers={'Authorization': f'Bearer {token}'})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()['code'], 'token_not_valid')

    def refresh(self, token):
        return self.client.post(reverse('accounts:token-refresh'), {'refresh_token': token})

    def test_refresh(self):
        body = self.log_in()
        response = self.refresh(body['refresh_token'])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()), {'access_token', 'token_type', 'expires_in'})
        for token in ('garbage', body['access_token']):
            response = self.refresh(token)
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json()['code'], 'token_not_valid')

    def test_refresh_for_disabled_or_deleted_user(self):
        self.log_in()
        token = str(RefreshToken.for_user(User.objects.get()))
        User.objects.update(is_active=False)
        self.assertEqual(self.refresh(token).status_code, 401)
        User.objects.all().delete()
        self.assertEqual(self.refresh(token).status_code, 401)

    def test_logout_revokes_the_refresh_token(self):
        token = self.log_in()['refresh_token']
        for _ in range(2):
            response = self.client.post(reverse('accounts:logout'), {'refresh_token': token})
            self.assertEqual(response.status_code, 204)
        self.assertEqual(self.refresh(token).status_code, 401)
