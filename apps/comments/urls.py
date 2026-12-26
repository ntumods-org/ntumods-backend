from django.urls import path

from apps.comments import views


app_name = 'comments'

urlpatterns = [
    path('course/<str:code>/', views.course_comments, name='course-comment-list'),
    path('me/', views.my_comments, name='my-comment-list'),
    path('<int:pk>/', views.comment_detail, name='comment-detail'),
    path('<int:pk>/report/', views.comment_report, name='comment-report'),
]
