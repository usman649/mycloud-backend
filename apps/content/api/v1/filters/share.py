import django_filters

from apps.content.models import ShareRequest


class ShareRequestFilter(django_filters.FilterSet):
    name = django_filters.CharFilter(lookup_expr="icontains")

    class Meta:
        model = ShareRequest
        fields = ("name",)
