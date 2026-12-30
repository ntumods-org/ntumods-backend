from django.urls import path

from apps.vacancies import views


app_name = 'vacancies'

urlpatterns = [
    path('', views.vacancy_list, name='vacancy-list'),
]
