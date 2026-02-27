from django.contrib import admin

from apps.authentication.models import User
from apps.content.models import FavouriteFile, File, Folder


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ["id", "full_name", "phone_number", "verified", "created_at"]
    search_fields = ["full_name", "phone_number"]


@admin.register(Folder)
class FolderAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "owner", "parent"]
    search_fields = ["name", "owner"]


@admin.register(File)
class FileAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "owner", "folder", "upload_status", "created_at"]
    search_fields = ["name", "owner"]


@admin.register(FavouriteFile)
class FavouriteFileAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "file"]
    list_filter = ["user"]
    search_fields = ["user", "file"]
