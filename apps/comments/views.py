from django.shortcuts import get_object_or_404
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from apps.comments.models import CourseComment
from apps.comments.pagination import CommentPagination
from apps.comments.serializers import CommentReportSerializer, CourseCommentSerializer
from apps.comments.services import fields_for_edit, fields_for_new_comment, report_comment
from apps.comments.throttles import CommentReportThrottle, CommentWriteThrottle
from apps.courses.models import Course


def comment_page(request, comments):
    '''
    Build the response for one page of comments.

    Args:
        request: the current request, which may have `page` and `page_size` in the URL.
        comments: queryset of comments to show.

    Returns:
        Response with the comments, the total count and links to the other pages.
    '''
    paginator = CommentPagination()
    page = paginator.paginate_queryset(comments.select_related('author'), request)
    serializer = CourseCommentSerializer(page, many=True, context={'request': request})
    return paginator.get_paginated_response(serializer.data)


@swagger_auto_schema(method='post', request_body=CourseCommentSerializer)
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticatedOrReadOnly])
@throttle_classes([CommentWriteThrottle])
def course_comments(request, code):
    '''
    List a course's published comments, or add a new one.

    Args:
        request: the current request; a POST has `content` and optional `is_anonymous`.
        code: course code from the URL.

    Returns:
        200 with a page of comments, or 201 with the new comment.
    '''
    course = get_object_or_404(Course, code=code)

    if request.method == 'GET':
        return comment_page(request, CourseComment.objects.published().filter(course=course))

    serializer = CourseCommentSerializer(data=request.data, context={'request': request})
    serializer.is_valid(raise_exception=True)
    serializer.save(
        course=course,
        author=request.user,
        **fields_for_new_comment(serializer.validated_data['content']),
    )
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@swagger_auto_schema(method='patch', request_body=CourseCommentSerializer)
@api_view(['GET', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticatedOrReadOnly])
@throttle_classes([CommentWriteThrottle])
def comment_detail(request, pk):
    '''
    Show, edit or delete one comment.

    Args:
        request: the current request; a PATCH has the fields to change.
        pk: comment id from the URL.

    Returns:
        200 with the comment, or 204 after a delete.
    '''
    comment = get_object_or_404(CourseComment.objects.visible_to(request.user), pk=pk)

    if request.method == 'GET':
        return Response(CourseCommentSerializer(comment, context={'request': request}).data)

    if comment.author_id != request.user.id:
        raise PermissionDenied('You can only change your own comments.')

    if request.method == 'DELETE':
        comment.status = CourseComment.Status.DELETED
        comment.save(update_fields=['status', 'updated_at'])
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = CourseCommentSerializer(comment, data=request.data, partial=True, context={'request': request})
    serializer.is_valid(raise_exception=True)
    new_text = serializer.validated_data.get('content', comment.content)
    serializer.save(**fields_for_edit(comment, new_text))
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_comments(request):
    '''
    List the logged-in user's own comments, including pending and hidden ones.

    Args:
        request: the current request.

    Returns:
        200 with a page of comments.
    '''
    return comment_page(request, CourseComment.objects.written_by(request.user))


@swagger_auto_schema(method='post', request_body=CommentReportSerializer)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([CommentReportThrottle])
def comment_report(request, pk):
    '''
    Report a published comment.

    Args:
        request: the current request, with `reason` and optional `details`.
        pk: comment id from the URL.

    Returns:
        201 for a new report, or 200 if this user had already reported the comment.
    '''
    comment = get_object_or_404(CourseComment.objects.published(), pk=pk)
    if comment.author_id == request.user.id:
        raise PermissionDenied('You cannot report your own comment.')

    serializer = CommentReportSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    report, created = report_comment(comment, request.user, **serializer.validated_data)
    return Response(
        CommentReportSerializer(report).data,
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )
