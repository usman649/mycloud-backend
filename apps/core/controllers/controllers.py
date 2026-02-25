from __future__ import annotations

import logging
from itertools import chain
from typing import Any

from django.db.models import QuerySet
from rest_framework import status
from rest_framework.response import Response
from rest_framework.serializers import Serializer

from apps.content.models import File, Folder
from apps.core.controllers.controllers_serializer import (
    ControllerDefaultResponseSerializer,
)
from apps.core.utils import BackendPageNumberPagination


class BaseController:
    pagination_class = BackendPageNumberPagination
    response_serializer_class = ControllerDefaultResponseSerializer

    def __init__(self, request):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.request = request
        self._paginator: BackendPageNumberPagination | None = None

    def _execute(self, *args, **kwargs) -> Any:
        raise NotImplementedError(
            f"{self.__class__.__name__} must implement `_execute`"
        )

    def execute(self, *args, **kwargs) -> Any:
        return self._execute(*args, **kwargs)

    def get_response(
        self,
        obj,
        *,
        context: dict = None,
        many: bool = False,
        status_code: int = status.HTTP_200_OK,
    ) -> Response:
        serializer = self.response_serializer_class(
            obj, context=context or {}, many=many
        )
        return Response(serializer.data, status=status_code)

    def get_response_object(
        self, obj=None, *, context: dict = None, status_code: int = status.HTTP_200_OK
    ) -> Response:
        serializer = self.response_serializer_class(obj, context=context or {})
        return Response(serializer.data, status=status_code)

    def paginate_queryset(self, queryset):
        if not self._paginator:
            self._paginator = self.pagination_class()
        return self._paginator.paginate_queryset(queryset, self.request)

    def get_paginated_response(
        self, queryset, *, context: dict = None, additional_data: dict = None
    ) -> Response:
        paginated = self.paginate_queryset(queryset)
        serializer = self.response_serializer_class(
            paginated, many=True, context=context or {}
        )
        response = self._paginator.get_paginated_response(serializer.data)

        if additional_data:
            response.data.update(additional_data)
        return response

    def get_mixed_paginated_response(
        self,
        folders: QuerySet | list,
        files: QuerySet | list,
        *,
        folder_serializer_class: type[Serializer],
        file_serializer_class: type[Serializer],
        context: dict = None,
    ) -> Response:
        items = list(chain(folders, files))
        paginated = self.paginate_queryset(items)

        results = []
        for item in paginated:
            if isinstance(item, Folder):
                results.append(
                    {
                        "type": "folder",
                        **folder_serializer_class(item, context=context or {}).data,
                    }
                )
            elif isinstance(item, File):
                results.append(
                    {
                        "type": "file",
                        **file_serializer_class(item, context=context or {}).data,
                    }
                )

        response = self._paginator.get_paginated_response(results)

        return response


class BaseCRUDController(BaseController):
    def _execute(self, *args, **kwargs) -> Any:
        method = self.request.method.lower()
        if not hasattr(self, method):
            raise NotImplementedError(f"{method.upper()} method not implemented")
        return getattr(self, method)(*args, **kwargs)

    def get(self, *args, **kwargs):
        raise NotImplementedError()

    def post(self, *args, **kwargs):
        raise NotImplementedError()

    def patch(self, *args, **kwargs):
        raise NotImplementedError()

    def delete(self, *args, **kwargs):
        raise NotImplementedError()
