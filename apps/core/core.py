from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied
from rest_framework.views import APIView

from apps.authentication.models import User
from apps.core.exceptions import InvalidObjectException, ObjectNotFoundException


class APIViewObject(APIView):
    model = User
    lookup_field = "id_or_me"
    model_field = "id"

    def get_object(self):
        id_or_me = self.kwargs.get(self.lookup_field)
        if id_or_me == "me":
            return self.request.user

        try:
            lookup_field = {self.model_field: id_or_me}
            model_object = get_object_or_404(self.model, **lookup_field)
            self.check_object_permissions(self.request, model_object)
            return model_object
        except Http404 as e:
            raise ObjectNotFoundException() from e
        except PermissionDenied as e:
            raise PermissionDenied() from e
        except Exception as e:
            raise InvalidObjectException() from e
