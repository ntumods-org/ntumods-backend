from apps.common.pagination import CustomPagination


class CommentPagination(CustomPagination):
    max_page_size = 30
