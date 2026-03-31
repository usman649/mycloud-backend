from django.contrib import admin

from apps.authentication.models import User
from apps.content.models import (
    FavouriteFile,
    File,
    FileShare,
    Folder,
    PinnedFolder,
    ShareRequest,
    ShareRequestItem,
    ShareRequestPermission,
)
from apps.storage.models import UserStorage
from apps.core.models import (
    Contact,
    Plan,
    PlanItem
)

@admin.register(FileShare)
class FileShareAdmin(admin.ModelAdmin):
    list_display = ["id", "owner", "shared_with", "file", "folder", "created_at"]
    search_fields = ["owner__full_name", "shared_with__full_name", "folder__name"]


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


@admin.register(PinnedFolder)
class PinnedFolderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "folder")
    list_filter = ("user", "folder")
    search_fields = ("user", "folder")


@admin.register(UserStorage)
class UserStorageAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "storage_limit", "used_storage")
    list_filter = ("user",)
    search_fields = ("user",)


class ShareRequestItemInline(admin.TabularInline):
    model = ShareRequestItem
    extra = 0
    autocomplete_fields = ("file", "folder")


class ShareRequestPermissionInline(admin.TabularInline):
    model = ShareRequestPermission
    extra = 0
    autocomplete_fields = ("requester",)


@admin.register(ShareRequest)
class ShareRequestAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "owner",
        "created_at",
    )

    search_fields = ("owner__full_name",)

    list_filter = ("owner",)

    inlines = [ShareRequestItemInline, ShareRequestPermissionInline]


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "email",
        "theme",
        "message"
    )

@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "price",
        "status"
    )
    search_fields = ("name", "price", "status")
    list_filter = ("status",)

@admin.register(PlanItem)
class PlanItemAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "feature",
        "plan"
    )
    search_fields = ("feature", "plan")
    list_filter = ("feature",)
