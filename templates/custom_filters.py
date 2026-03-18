from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    return dictionary.get(key)
    
mkdir core/templatetags
touch core/templatetags/__init__.py