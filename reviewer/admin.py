from django.contrib import admin

from .models import Brief, BriefVersion, ClientAnswer, ShareLink


class VersionInline(admin.TabularInline):
    model = BriefVersion
    extra = 0
    fields = ("number", "kind", "created_at")
    readonly_fields = fields
    can_delete = False


@admin.register(Brief)
class BriefAdmin(admin.ModelAdmin):
    list_display = ("title", "created_at", "updated_at")
    inlines = [VersionInline]


@admin.register(ShareLink)
class ShareLinkAdmin(admin.ModelAdmin):
    # The token is a secret that lets anyone answer; it is not shown in lists.
    list_display = ("id", "brief", "lang", "created_at", "expires_at", "revoked_at", "opened_at")
    exclude = ("token",)


admin.site.register(ClientAnswer)
