from django.conf import settings
from django.db import models


class Identity(models.Model):
    '''
    A Microsoft or Google account that a user logs in with.
    A user may have one identity per provider, all sharing the same NTU email.

    `subject` is the provider's permanent ID for the account (`sub` claim). Accounts are
    matched by this and not by email, since an email can change or be reassigned.
    `email` is always lowercase and has been verified by the provider.
    '''
    class Provider(models.TextChoices):
        MICROSOFT = 'microsoft', 'Microsoft'
        GOOGLE = 'google', 'Google'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='identities')
    provider = models.CharField(max_length=20, choices=Provider.choices)
    subject = models.CharField(max_length=255)
    email = models.EmailField(db_index=True)
    avatar_url = models.URLField(max_length=500, blank=True)
    creation_time = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Identities'
        constraints = [
            models.UniqueConstraint(fields=['provider', 'subject'], name='unique_provider_subject'),
        ]

    def __str__(self):
        return f'<Identity {self.provider}: {self.email}>'


class LoginCode(models.Model):
    '''
    Short-lived, single-use code handed to the frontend in the redirect after a login, which it
    exchanges for tokens. This keeps the tokens themselves out of URLs. Only the hash is stored.
    '''
    code_hash = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    expiry_time = models.DateTimeField()
