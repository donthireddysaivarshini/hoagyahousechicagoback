class PaginatedAdminMixin:
    """
    Shared Django Admin mixin providing 20 / 30 per-page session pagination toggle.
    """
    list_per_page = 20
    change_list_template = "admin/paginated_change_list.html"
    per_page_session_key = None

    def get_per_page_session_key(self):
        if self.per_page_session_key:
            return self.per_page_session_key
        meta = self.model._meta
        return f"{meta.app_label}_{meta.model_name}_admin_per_page"

    def changelist_view(self, request, extra_context=None):
        session_key = self.get_per_page_session_key()
        req_per_page = request.GET.get("per_page")
        if req_per_page in ("20", "30"):
            request.session[session_key] = int(req_per_page)
            q = request.GET.copy()
            q.pop("per_page", None)
            request.GET = q
        active_per_page = request.session.get(session_key, 20)
        self.list_per_page = active_per_page if active_per_page in (20, 30) else 20
        extra_context = extra_context or {}
        extra_context["active_per_page"] = self.list_per_page
        return super().changelist_view(request, extra_context=extra_context)
