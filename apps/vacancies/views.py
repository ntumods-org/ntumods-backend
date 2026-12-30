from django.utils import timezone
from django.views.decorators.cache import cache_page
from drf_yasg.utils import swagger_auto_schema
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.vacancies.serializers import VacancyListSerializer, VacancyQuerySerializer
from apps.vacancies.services import get_reader_state, get_vacancies


CACHE_SECONDS = 15


@cache_page(CACHE_SECONDS)
@swagger_auto_schema(method='get', query_serializer=VacancyQuerySerializer, responses={200: VacancyListSerializer})
@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def vacancy_list(request):
    '''
    Show the latest vacancies and waitlists of up to 10 courses.

    NTU is never contacted here, so this keeps working while NTU is down. The reply is kept for
    15 seconds, so many students opening the same course cost one database read.

    Args:
        request: the current request, with `codes` in the URL.

    Returns:
        200 with `state` and `courses`, or 400 if there are too many codes.
    '''
    query = VacancyQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    now = timezone.now()
    courses = get_vacancies(query.validated_data['codes'], now)
    return Response(VacancyListSerializer({'state': get_reader_state(now), 'courses': courses}).data)
