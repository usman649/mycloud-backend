from django.db import models

from apps.abstraction.base_model import CreatedUpdatedAbstractModel


class Folder(CreatedUpdatedAbstractModel):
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
