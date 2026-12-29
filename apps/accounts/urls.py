from django.urls import path, re_path

from apps.accounts.views import (
    CurrentUserView,
    LogoutView,
    TokenRefreshView,
    TokenView,
    callback,
    login,
)


app_name = 'accounts'

urlpatterns = [
    re_path(r'^login/(?P<provider>microsoft|google)/$', login, name='login'),
    re_path(r'^callback/(?P<provider>microsoft|google)/$', callback, name='callback'),
    path('token/', TokenView.as_view(), name='token'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('me/', CurrentUserView.as_view(), name='me'),
]
