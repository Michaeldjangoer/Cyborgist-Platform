from django.contrib import admin

from .models import Comment, CommentLike, Like, Post


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("author", "category", "created_at")
    list_filter = ("category", "created_at")
    search_fields = ("body", "author__username")
    list_select_related = ("author",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(Like)
class LikeAdmin(admin.ModelAdmin):
    list_display = ("user", "post", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__username", "post__body")
    list_select_related = ("user", "post")
    readonly_fields = ("created_at",)


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("author", "post", "parent", "created_at")
    list_filter = ("created_at", "is_hidden")
    search_fields = ("body", "author__username")
    list_select_related = ("author", "post", "parent")
    readonly_fields = ("created_at", "updated_at")


@admin.register(CommentLike)
class CommentLikeAdmin(admin.ModelAdmin):
    list_display = ("user", "comment", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__username", "comment__body")
    list_select_related = ("user", "comment")
    readonly_fields = ("created_at",)
