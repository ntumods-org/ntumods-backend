from rest_framework import serializers

from apps.comments.models import CourseComment, CommentReport

def get_public_name(user):
    '''
    Choose the name the public sees. Change this one function when login is ready.

    Args:
        user: the comment's author.

    Returns:
        Name to show next to a comment that isn't anonymous.
    '''
    return user.get_username()

class CourseCommentSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = CourseComment
        fields = [
            'id',
            'course',
            'author_name',
            'content',
            'is_anonymous',
            'is_edited',
            'is_mine',
            'status',
            'created_at',
        ]
        read_only_fields = ['course', 'is_edited', 'status']

    def get_author_name(self, obj) -> str:
        """
        Get author name, hide the author of an anonymous comment
        Args:
            obj: the comment that returned 
        Returns:
            'Anonymous' or the author's public name
        """
        return 'Anonymous' if obj.is_anonymous else get_public_name(obj.author)
    
    def get_is_mine(self, obj) -> bool:
        '''
        Tell whether to show the edit and delete buttons.

        Args:
            obj: the comment being returned.

        Returns:
            True if the person making the request wrote this comment.
        '''
        return obj.author_id == self.context['request'].user.id


class CommentReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommentReport
        fields = [
            'id',
            'reason',
            'details',
            'created_at',
        ]
