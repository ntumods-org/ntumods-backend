import logging
import re
from urllib.parse import urlencode

from authlib.integrations.base_client import OAuthError
from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from drf_yasg.utils import swagger_auto_schema
from requests import RequestException
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.oauth import is_configured, oauth
from apps.accounts.serializers import (
    AccessTokenResponseSerializer,
    LoginCodeSerializer,
    LoginResponseSerializer,
    RefreshTokenSerializer,
    UserSerializer,
)
from apps.accounts.services import LoginError, consume_login_code, create_login_code, get_or_create_user


logger = logging.getLogger(__name__)

STATE_PATTERN = re.compile(r'[A-Za-z0-9_-]{32,128}')


def redirect_to_frontend(**params):
    return HttpResponseRedirect(f'{settings.FRONTEND_URL}/login?{urlencode(params)}')


@require_GET
@never_cache
def login(request, provider):
    '''
    Send the browser to the provider's login page.
    '''
    # The frontend's state doubles as the OAuth state, and is sent back to the frontend at the end.
    state = request.GET.get('state', '')
    if not STATE_PATTERN.fullmatch(state):
        return redirect_to_frontend(error='invalid_request')
    if not is_configured(provider):
        return redirect_to_frontend(error='provider_unavailable')

    # Not using `build_absolute_uri`, as Django sees plain http behind the Cloud Run proxy.
    callback_url = settings.BACKEND_URL + reverse('accounts:callback', args=[provider])
    try:
        return oauth.create_client(provider).authorize_redirect(
            request, callback_url, state=state, prompt='select_account',
        )
    except RequestException:
        logger.exception('Could not reach %s to start a login', provider)
        return redirect_to_frontend(error='login_failed')


@require_GET
@never_cache
def callback(request, provider):
    '''
    The provider sends the browser back here. Continue to the frontend with a login code.
    '''
    try:
        # Checks the state against the session, and the signature and claims of the ID token.
        token = oauth.create_client(provider).authorize_access_token(request)
        user = get_or_create_user(provider, token['userinfo'])
    except LoginError as error:
        return redirect_to_frontend(error=error.code)
    except OAuthError as error:
        if error.error == 'access_denied':
            return redirect_to_frontend(error='access_denied')
        logger.warning('Login with %s failed: %s', provider, error)
        return redirect_to_frontend(error='login_failed')
    except (RequestException, KeyError):
        logger.exception('Login with %s failed', provider)
        return redirect_to_frontend(error='login_failed')

    return redirect_to_frontend(code=create_login_code(user), state=request.GET['state'])


def access_token_payload(refresh_token):
    return {
        'access_token': str(refresh_token.access_token),
        'token_type': 'Bearer',
        'expires_in': int(jwt_settings.ACCESS_TOKEN_LIFETIME.total_seconds()),
    }


@method_decorator(never_cache, name='dispatch')
class TokenView(generics.GenericAPIView):
    '''
    Exchange the code from the login redirect for tokens. A code works once, within a minute.
    '''
    authentication_classes = []
    serializer_class = LoginCodeSerializer

    @swagger_auto_schema(responses={200: LoginResponseSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = consume_login_code(serializer.validated_data['code'])
        if user is None:
            raise ValidationError({'detail': 'Login code is invalid or expired', 'code': 'invalid_code'})

        refresh_token = RefreshToken.for_user(user)
        return Response({
            **access_token_payload(refresh_token),
            'refresh_token': str(refresh_token),
            'user': UserSerializer(user).data,
        })


@method_decorator(never_cache, name='dispatch')
class TokenRefreshView(generics.GenericAPIView):
    '''
    Get a new access token. The refresh token stays the same.
    '''
    authentication_classes = []
    serializer_class = RefreshTokenSerializer

    def get_authenticate_header(self, request):
        # without this header, REST framework turns 401 responses into 403
        return 'Bearer'

    @swagger_auto_schema(responses={200: AccessTokenResponseSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            refresh_token = RefreshToken(serializer.validated_data['refresh_token'])
        except TokenError as error:
            raise InvalidToken(error.args[0])

        user_id = refresh_token[jwt_settings.USER_ID_CLAIM]
        if not get_user_model().objects.filter(pk=user_id, is_active=True).exists():
            raise InvalidToken('User is inactive or deleted')
        return Response(access_token_payload(refresh_token))


class LogoutView(generics.GenericAPIView):
    '''
    Revoke a refresh token. Succeeds even if the token has already expired or been revoked.
    '''
    authentication_classes = []
    serializer_class = RefreshTokenSerializer

    @swagger_auto_schema(responses={204: ''})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            RefreshToken(serializer.validated_data['refresh_token']).blacklist()
        except TokenError:
            pass
        return Response(status=status.HTTP_204_NO_CONTENT)


class CurrentUserView(generics.RetrieveAPIView):
    '''
    The logged in user.
    '''
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user
