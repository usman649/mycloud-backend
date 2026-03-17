import uuid

from django.db import models

from apps.abstraction.base_model import CreatedUpdatedAbstractModel


class Folder(CreatedUpdatedAbstractModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    owner = models.ForeignKey(
        "authentication.User", on_delete=models.CASCADE, related_name="folders"
    )
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, related_name="children", null=True, blank=True
    )

    def __str__(self):
        return self.name

    def get_breadcrumbs(self):
        breadcrumbs = []
        current = self

        while current:
            breadcrumbs.append(current)
            current = current.parent

        return list(reversed(breadcrumbs))


class File(CreatedUpdatedAbstractModel):
    class UploadStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    owner = models.ForeignKey(
        "authentication.User", on_delete=models.CASCADE, related_name="owner_files"
    )
    folder = models.ForeignKey(
        "content.Folder",
        on_delete=models.CASCADE,
        related_name="folder_files",
        null=True,
        blank=True,
    )
    tus_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    upload_status = models.CharField(
        max_length=20, choices=UploadStatus.choices, default=UploadStatus.PENDING
    )
    size = models.BigIntegerField(default=0)
    mime_type = models.CharField(max_length=255, blank=True, default="")
    minio_path = models.CharField(max_length=500, blank=True, default="")
    thumbnail_path = models.CharField(max_length=500, blank=True, default="")

    def __str__(self):
        return self.name


class FavouriteFile(CreatedUpdatedAbstractModel):
    user = models.ForeignKey(
        "authentication.User", on_delete=models.CASCADE, related_name="favourite_user"
    )
    file = models.ForeignKey(
        "content.File", on_delete=models.CASCADE, related_name="favourite_file"
    )

    class Meta:
        unique_together = ("user", "file")


class FileShare(CreatedUpdatedAbstractModel):
    owner = models.ForeignKey(
        "authentication.User", on_delete=models.CASCADE, related_name="shared_by_me"
    )
    shared_with = models.ForeignKey(
        "authentication.User", on_delete=models.CASCADE, related_name="shared_with_me"
    )
    file = models.ForeignKey(
        "content.File",
        on_delete=models.CASCADE,
        related_name="shares",
        null=True,
        blank=True,
    )
    folder = models.ForeignKey(
        "content.Folder",
        on_delete=models.CASCADE,
        related_name="shares",
        null=True,
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "shared_with", "file"], name="unique_file_share"
            ),
            models.UniqueConstraint(
                fields=["owner", "shared_with", "folder"], name="unique_folder_share"
            ),
        ]

    def __str__(self):
        item = self.file or self.folder
        return f"{self.owner} -> {self.shared_with} ({item})"


class PinnedFolder(CreatedUpdatedAbstractModel):
    user = models.ForeignKey(
        "authentication.User", on_delete=models.CASCADE, related_name="pinned_users"
    )
    folder = models.ForeignKey(
        "content.Folder", on_delete=models.CASCADE, related_name="pinned_folders"
    )

    class Meta:
        unique_together = ("user", "folder")


class ShareRequest(CreatedUpdatedAbstractModel):
    name = models.CharField(max_length=255)
    link = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        "authentication.User",
        on_delete=models.CASCADE,
        related_name="share_requests_received",
    )
    is_expired = models.BooleanField(default=False)
    expired_date = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.owner}"


class ShareRequestItem(CreatedUpdatedAbstractModel):
    request = models.ForeignKey(
        "content.ShareRequest", on_delete=models.CASCADE, related_name="items"
    )

    file = models.ForeignKey(
        "content.File",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="share_request_items",
    )

    folder = models.ForeignKey(
        "content.Folder",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="share_request_items",
    )

    def __str__(self):
        item = self.file or self.folder
        return f"{self.request} -> ({item})"


class ShareRequestPermission(CreatedUpdatedAbstractModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    request = models.ForeignKey(
        "content.ShareRequest", on_delete=models.CASCADE, related_name="permissions"
    )
    requester = models.ForeignKey(
        "authentication.User",
        on_delete=models.CASCADE,
        related_name="share_request_permissions",
    )

    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )

    def __str__(self):
        return f"{self.requester}'s permission and status is {self.status}"
