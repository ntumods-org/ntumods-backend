from rest_framework.throttling import UserRateThrottle

class CommentWriteThrottle(UserRateThrottle):
    scope = "comment_write"

    def allow_request(self, request, view):
        if request.method not in ("POST", "PATCH"):
            return True
        return super().allow_request(request, view)

class CommentReportThrottle(UserRateThrottle):
    scope = 'comment_report'