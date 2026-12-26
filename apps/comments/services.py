from dataclasses import asdict, dataclass

from django.db import transaction

from apps.comments.models import CommentReport, CourseComment


REPORTS_BEFORE_REVIEW = 3

@dataclass(frozen= True)
class ModerationResult:
    """
    What moderation decided about the comment

    Args:
        status: The status that given to the comment
        moderation_scores: probabilities from the model/ None if no model
        moderation_source: 'none', 'rules' or 'model'
        model_version: Which model gave the scores
    """

    status: str
    moderation_scores: dict | None = None
    moderation_source: str = 'none'
    model_version: str = ''

def moderate(text):
    """
    Decide what happen to a comment

    Args: 
        text: the comment in text 
    
    Returns:
        ModerationResult.
    """
    # Note: Currently dont have a model so all comment goes under pending
    # Will change this until have a model in use
    return ModerationResult(status=CourseComment.Status.PENDING)

def fields_for_new_comment(text):
    """
    Moderate a new comment

    Args:
        text: the comment in text
    
    Returns:
        Dict of moderation fields to save with the comment
    """
    return asdict(moderate(text))

def fields_for_edit(comment: CourseComment, new_text):
    """
    Moderate an edit.
    Design: A comment that wasnt public cant make itself public after being edited
    
    Args:
        comment: the comment as it is in the database pull out
        new_text: the text of the comment after edit
    
    Returns:
        Dict of extra fields to save; empty if the text didnt change
    """
    if new_text == comment.content:
        return {}
    fields = asdict(moderate(new_text))
    was_public = comment.status == CourseComment.Status.PUBLISHED
    if fields['status'] == CourseComment.Status.PUBLISHED and not was_public:
        fields['status'] = CourseComment.Status.PENDING

    return {**fields, 'is_edited': True}


@transaction.atomic
def report_comment(comment, reporter, reason, details = ''):
    """
    Save a report and send the comment back to review once enough people report it

    Args:
        comment: the comment being reported
        reporter: the user reporting the comment
        reason: one of CommentReport.Reason
        details: extra text about the reason
    
    Returns:
        Tuple of the report and whether it is new. A second report by the same user returns the first one
    """
    comment = CourseComment.objects.select_for_update().get(pk = comment.pk)
    report, created = CommentReport.objects.get_or_create(
        comment = comment,
        reporter = reporter,
        defaults= {'reason' : reason, 'details': details},
    )
    is_public = comment.status == CourseComment.Status.PUBLISHED
    if created and is_public and comment.reports.count() == REPORTS_BEFORE_REVIEW:
        comment.status = CourseComment.Status.PENDING
        comment.save(update_fields=['status'])
    return report, created