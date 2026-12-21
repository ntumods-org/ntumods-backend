from django.shortcuts import render, get_object_or_404
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.request import Request

from apps.comments.models import CourseComment
from apps.comments.pagination import CommentPagination
from apps.comments.serializers import CourseCommentSerializer
from apps.comments.services import fields_for_new_comment, fields_for_edit
from apps.courses.models import Course


def comment_page(request: Request, comments):
    """
    Build the response for one page of comments

    Args:
        request: the current request, which have page and page size in url
        comments: queryset of comments to show
    Returns:
        Response with the comments, the total count and links to other pages
    """

    paginator = CommentPagination()
    page = paginator.paginate_queryset(comments.select_related('author'), request)

    serializer = CourseCommentSerializer(page, many = True, context = {'request' : request})
    return paginator.get_paginated_response(serializer.data)

@swagger_auto_schema(method = 'post', request_body= CourseCommentSerializer)
@api_view(['GET','POST'])
@permission_classes([IsAuthenticatedOrReadOnly])
def course_comments(request: Request, code):
    """
    List a course's public comments, or add a new one

    Args:
        request: the current request, if post: has a content and optional 'is_anonymous'.
        code: course code from the URL
    Returns:
        200 with a page of comments/ 201 with the new comment
    """
    course = get_object_or_404(Course, code = code)

    if request.method == 'GET':
        return comment_page(request, CourseComment.objects.published().filter(course = course))

    serializer = CourseCommentSerializer(data = request.data, context = {'request': request})
    serializer.is_valid(raise_exception= True)
    serializer.save(
        course = course, 
        author = request.user,

        **fields_for_new_comment(serializer.validated_data['content']),
    )
    return Response(serializer.data, status= status.HTTP_201_CREATED)