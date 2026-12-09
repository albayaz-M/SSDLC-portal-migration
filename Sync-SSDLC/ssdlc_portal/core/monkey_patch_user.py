"""
Monkey patch for Django User model to display full name instead of username
This is imported in apps.py to ensure it runs on app ready
"""

from django.contrib.auth.models import User


def user_full_name_str(self):
    """Return full name or username if full name is not set"""
    return self.get_full_name() or self.username


# Monkey patch the User model's __str__ method
User.__str__ = user_full_name_str
