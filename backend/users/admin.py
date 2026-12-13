from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Address, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Based on Django's UserAdmin so that passwords are hashed and can be reset here."""
    list_display = ('username', 'email', 'role', 'is_email_verified', 'is_active', 'is_staff')
    list_filter = ('role', 'is_email_verified', 'is_active', 'is_staff')
    fieldsets = DjangoUserAdmin.fieldsets + (
        ('Stratos Garage', {'fields': ('role', 'phone', 'profile_picture', 'is_email_verified')}),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ('Stratos Garage', {'fields': ('email', 'role', 'is_email_verified')}),
    )


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'user', 'city', 'pincode', 'is_default')
    search_fields = ('full_name', 'user__email', 'pincode')
    raw_id_fields = ('user',)
