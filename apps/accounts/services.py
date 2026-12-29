import hashlib
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone as tz

from apps.accounts.models import Identity, LoginCode


User = get_user_model()

LOGIN_CODE_LIFETIME = timedelta(minutes=1)


class LoginError(Exception):
    '''
    `code` is sent to the frontend as the `error` query parameter, see docs/auth.md.
    '''
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def get_verified_email(provider, claims):
    '''
    Return the email from validated ID token claims, if it may be used to log in.
    '''
    email = claims.get('email')
    if provider == Identity.Provider.MICROSOFT:
        # `email` is only present for accounts with a mailbox
        email = email or claims.get('preferred_username')
    elif claims.get('email_verified') is not True:
        raise LoginError('email_not_allowed')

    email = (email or '').strip().lower()
    if email.rpartition('@')[2] not in settings.LOGIN_ALLOWED_EMAIL_DOMAINS:
        raise LoginError('email_not_allowed')
    return email


@transaction.atomic
def get_or_create_user(provider, claims):
    '''
    Return the user for validated ID token claims, creating the account on the first login.
    '''
    email = get_verified_email(provider, claims)
    name = (claims.get('name') or email.partition('@')[0])[:150]
    avatar_url = claims.get('picture') or ''
    if len(avatar_url) > 500:
        avatar_url = ''

    identity = Identity.objects.filter(provider=provider, subject=claims['sub']).select_related('user').first()
    if identity:
        user = identity.user
    else:
        # The same person using the other login button gets the same account. Only identities are
        # searched, not `User.email`, so that a login never takes over an account made in the admin
        # page. The same provider is excluded, since that would be someone else with a reused email.
        linked = Identity.objects.filter(email=email).exclude(provider=provider).select_related('user').first()
        user = linked.user if linked else User.objects.create_user(username=uuid.uuid4().hex)
        identity = Identity(user=user, provider=provider, subject=claims['sub'])

    if not user.is_active:
        raise LoginError('account_disabled')

    identity.email = email
    identity.avatar_url = avatar_url
    identity.save()

    user.email = email
    user.first_name = name
    user.last_login = tz.now()
    user.save(update_fields=['email', 'first_name', 'last_login'])
    return user


def hash_code(code):
    return hashlib.sha256(code.encode()).hexdigest()


def create_login_code(user):
    LoginCode.objects.filter(expiry_time__lte=tz.now()).delete()
    code = secrets.token_urlsafe(32)
    LoginCode.objects.create(
        code_hash=hash_code(code), user=user, expiry_time=tz.now() + LOGIN_CODE_LIFETIME,
    )
    return code


def consume_login_code(code):
    '''
    Return the user that the code was issued to, or None if the code is not valid.
    '''
    login_code = LoginCode.objects.filter(
        code_hash=hash_code(code), expiry_time__gt=tz.now(), user__is_active=True,
    ).select_related('user').first()
    if login_code is None:
        return None
    # only one of several simultaneous requests gets to delete the row
    deleted, _ = LoginCode.objects.filter(pk=login_code.pk).delete()
    return login_code.user if deleted else None
