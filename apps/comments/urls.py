from django.urls import path

from apps.comments import views


app_name = 'comments'

urlpatterns = [
    path('course/<str:code>/', views.course_comments, name='course-comment-list'),
]
