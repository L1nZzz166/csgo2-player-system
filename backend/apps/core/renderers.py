from rest_framework.renderers import JSONRenderer


class UnifiedJSONRenderer(JSONRenderer):
    ensure_ascii = False

    def render(self, data, accepted_media_type=None, renderer_context=None):
        if isinstance(data, dict) and "code" in data and "message" in data and "data" in data:
            payload = data
        else:
            payload = {"code": 0, "message": "ok", "data": data}
        return super().render(payload, accepted_media_type, renderer_context)
