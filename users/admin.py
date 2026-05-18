from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('email', 'username', 'is_active', 'is_email_verified')
    fieldsets = UserAdmin.fieldsets + (
        ('Дополнительно', {'fields': ('is_email_verified', 'token')}),
    )