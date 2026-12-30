"""Template tags for follow counts and viewer follow state."""
from django import template

from .. import services

register = template.Library()


@register.simple_tag
def followers_count(user):
    """Return how many members follow ``user``."""
    return services.followers_count(user)


@register.simple_tag
def following_count(user):
    """Return how many members ``user`` follows."""
    return services.following_count(user)


@register.simple_tag
def is_following(follower, following):
    """Return True when the viewer follows the profile member."""
    return services.is_following(follower, following)
