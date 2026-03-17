import django_filters


class ShareRequestFilter(django_filters.FilterSet):
    pass
    # status = django_filters.ChoiceFilter(
    #     choices=ShareRequest.Status.choices,
    # )

    # class Meta:
    #     model = ShareRequest
    #     fields = ("status",)
