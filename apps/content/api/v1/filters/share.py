import django_filters

from apps.content.models import ShareRequest


class ShareRequestFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(
        choices=ShareRequest.Status.choices,
    )

    class Meta:
        model = ShareRequest
        fields = ("status",)
