from django.contrib import admin

from apps.accounts.models import Identity


@admin.register(Identity)
class IdentityAdmin(admin.ModelAdmin):
    list_display = ['email', 'provider', 'user', 'creation_time']
    list_filter = ['provider']
    search_fields = ['email']
    raw_id_fields = ['user']
