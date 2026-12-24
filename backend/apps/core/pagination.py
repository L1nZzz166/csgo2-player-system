from django.core.paginator import InvalidPage
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardPagination(PageNumberPagination):
    page_query_param = "page"
    page_size_query_param = "size"
    page_size = 20
    max_page_size = 100

    def get_page_size(self, request):
        raw = request.query_params.get(self.page_size_query_param)
        if raw in (None, ""):
            return self.page_size
        try:
            size = int(raw)
        except (TypeError, ValueError):
            raise ValidationError({"size": "size 必须为整数"})
        if size < 1:
            raise ValidationError({"size": "size 必须大于 0"})
        if size > self.max_page_size:
            raise ValidationError({"size": "size 不能超过 100"})
        return size

    def paginate_queryset(self, queryset, request, view=None):
        raw_page = request.query_params.get(self.page_query_param)
        if raw_page not in (None, ""):
            try:
                page_number = int(raw_page)
            except (TypeError, ValueError):
                raise ValidationError({"page": "page 必须为整数"})
            if page_number < 1:
                raise ValidationError({"page": "page 必须大于 0"})
        try:
            return super().paginate_queryset(queryset, request, view=view)
        except (NotFound, InvalidPage):
            raise ValidationError({"page": "页码超出范围"})

    def get_paginated_response(self, data):
        total = self.page.paginator.count
        size = self.page.paginator.per_page
        pages = (total + size - 1) // size if total else 0
        return Response(
            {
                "list": data,
                "total": total,
                "page": self.page.number,
                "size": size,
                "pages": pages,
            }
        )
