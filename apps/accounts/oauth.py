from authlib.integrations.django_client import OAuth
from django.conf import settings


oauth = OAuth()

# Client IDs and secrets are read from AUTHLIB_OAUTH_CLIENTS in the settings.
oauth.register(
    name='microsoft',
    # Using NTU's own tenant instead of `common` means only NTU accounts can log in. It also makes
    # the email claim trustworthy: in other tenants, admins can set it to any address they like.
    server_metadata_url=(
        f'https://login.microsoftonline.com/{settings.MICROSOFT_TENANT}/v2.0/.well-known/openid-configuration'
    ),
    client_kwargs={'scope': 'openid email profile', 'code_challenge_method': 'S256'},
)
oauth.register(
    name='google',
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile', 'code_challenge_method': 'S256'},
)


def is_configured(provider):
    return bool(settings.AUTHLIB_OAUTH_CLIENTS[provider]['client_id'])
