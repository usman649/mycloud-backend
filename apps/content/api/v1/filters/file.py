import django_filters

from apps.content.models import File


class FileFilter(django_filters.FilterSet):
    search = django_filters.CharFilter(method="filter_search")
    type = django_filters.CharFilter(method="filter_type")
    start_date = django_filters.DateFilter(method="filter_start_date")
    end_date = django_filters.DateFilter(method="filter_end_date")

    class Meta:
        model = File
        fields = []

    def filter_search(self, queryset, name, value):
        return queryset.filter(name__icontains=value)

    def filter_type(self, queryset, name, value):
        if value == "image":
            return queryset.filter(mime_type__startswith="image/")
        if value == "video":
            return queryset.filter(mime_type__startswith="video/")
        return queryset

    def filter_start_date(self, queryset, name, value):
        return queryset.filter(created_at__date__gte=value)

    def filter_end_date(self, queryset, name, value):
        return queryset.filter(created_at__date__lte=value)
