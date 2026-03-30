import hashlib
import uuid

from django.db import models
from django.utils import timezone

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
    tree_path = models.TextField(blank=True, default="")
    is_sync = models.BooleanField(default=False)

    def __str__(self):
        return self.name

    def get_breadcrumbs(self):
        breadcrumbs = []
        current = self

        while current:
            breadcrumbs.append(current)
            current = current.parent

        return list(reversed(breadcrumbs))

    def has_ancestor_in(self, folder_ids):
        ancestor_ids = set(self.tree_path.strip("/").split("/"))
        folder_ids_set = {str(fid) for fid in folder_ids}
        return bool(ancestor_ids & folder_ids_set)

    def check_access(self, user):
        ancestor_ids = self.tree_path.strip("/").split("/")

        share = (
            FileShare.objects.filter(shared_with=user, folder_id__in=ancestor_ids)
            .select_related("folder")
            .order_by("-folder__tree_path")
            .first()
        )

        if share:
            return share.access_type
        return None

    def save(self, *args, **kwargs):
        is_new = self._state.adding

        if not is_new:
            old_folder = Folder.objects.get(pk=self.pk)
            old_path = old_folder.tree_path
        else:
            old_path = None

        super().save(*args, **kwargs)

        expected_path = f"/{self.id}/"
        if self.parent_id:
            if not self.parent.tree_path:
                self.parent.save()
            expected_path = f"{self.parent.tree_path}{self.id}/"

        if self.tree_path != expected_path:
            self.tree_path = expected_path
            super().save(update_fields=["tree_path"])

            if not is_new and old_path and old_path != expected_path:
                self._update_descendant_paths(old_path, expected_path)

    def _update_descendant_paths(self, old_path, new_path):
        from django.db.models import CharField, F, Func, Value

        Folder.objects.filter(tree_path__startswith=old_path).exclude(
            id=self.id
        ).update(
            tree_path=Func(
                F("tree_path"),
                Value(old_path),
                Value(new_path),
                function="REPLACE",
                output_field=CharField(),
            )
        )


class File(CreatedUpdatedAbstractModel):
    class UploadStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    class PreviewStatus(models.TextChoices):
        NOT_REQUIRED = "not_required", "Not Required"
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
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

    captured_at = models.DateTimeField(default=timezone.now)

    preview_status = models.CharField(
        max_length=20,
        choices=PreviewStatus.choices,
        default=PreviewStatus.NOT_REQUIRED,
    )
    preview_path = models.CharField(max_length=500, blank=True, default="")
    preview_mime_type = models.CharField(max_length=255, blank=True, default="")
    preview_type = models.CharField(max_length=20, blank=True, default="")
    preview_meta = models.JSONField(default=dict, blank=True)
    file_hash = models.CharField(max_length=64, blank=True, default="")

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.file_hash and self.name and self.size:
            raw = f"{self.name}:{self.size}:{self.mime_type}"
            self.file_hash = hashlib.sha256(raw.encode()).hexdigest()
        super().save(*args, **kwargs)

    def check_access(self, user):
        file_share = self.shares.filter(shared_with=user).first()
        if file_share:
            return file_share.access_type

        if self.folder:
            return self.folder.check_access(user)

        return None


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
    class AccessType(models.TextChoices):
        ALLOW = "allow", "Allow"
        DENY = "deny", "Deny"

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
    access_type = models.CharField(
        max_length=10,
        choices=AccessType.choices,
        default=AccessType.ALLOW,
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
