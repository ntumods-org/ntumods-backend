from rest_framework import serializers

from apps.vacancies.models import CourseVacancy
from apps.vacancies.services import ReaderState


MAX_COURSES = 10


class VacancyQuerySerializer(serializers.Serializer):
    codes = serializers.CharField(
        required=False,
        allow_blank=True,
        default='',
        help_text=f'Up to {MAX_COURSES} course codes separated by commas, e.g. SC1007,SC2002. '
                  'Leave it out to get only the state.',
    )

    def validate_codes(self, value) -> list:
        '''
        Turn the text from the URL into course codes.

        Args:
            value: text such as 'sc1007, SC2002'.

        Returns:
            List of codes in capital letters, without repeats.
        '''
        codes = list(dict.fromkeys(code.strip().upper() for code in value.split(',') if code.strip()))
        if len(codes) > MAX_COURSES:
            raise serializers.ValidationError(f'Ask for at most {MAX_COURSES} courses at a time.')
        return codes


class IndexVacancySerializer(serializers.Serializer):
    index = serializers.CharField()
    vacancies = serializers.IntegerField(allow_null=True)
    waitlist = serializers.IntegerField(allow_null=True)


class CourseVacancySerializer(serializers.ModelSerializer):
    code = serializers.CharField(source='course_id')
    indexes = IndexVacancySerializer(many=True)

    class Meta:
        model = CourseVacancy
        fields = [
            'code',
            'semester',
            'listed',
            'checked_at',
            'changed_at',
            'indexes',
        ]


class VacancyListSerializer(serializers.Serializer):
    state = serializers.ChoiceField(choices=ReaderState.choices)
    courses = CourseVacancySerializer(many=True)
