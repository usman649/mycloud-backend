import django_filters

from apps.content.models import Folder


class FolderFilter(django_filters.FilterSet):
    search = django_filters.CharFilter(method="filter_search")
    start_date = django_filters.DateFilter(method="filter_start_date")
    end_date = django_filters.DateFilter(method="filter_end_date")

    class Meta:
        model = Folder
        fields = []

    def filter_search(self, queryset, name, value):
        return queryset.filter(name__icontains=value)

    def filter_start_date(self, queryset, name, value):
        return queryset.filter(created_at__date__gte=value)

    def filter_end_date(self, queryset, name, value):
        return queryset.filter(created_at__date__lte=value)
