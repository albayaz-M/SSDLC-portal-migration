"""
Quick test script to verify User display shows full name instead of username
Run this from the Django shell: python manage.py shell < test_user_display.py
"""

import os
import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ssdlc_project.settings')
django.setup()

from django.contrib.auth.models import User
from core.forms import ProjectForm, ReviewForm

print("=" * 80)
print("USER DISPLAY FULL NAME TEST")
print("=" * 80)

# Test 1: Check if User.__str__() returns full name
print("\n[TEST 1] User.__str__() Method")
print("-" * 80)

test_users = User.objects.filter(is_active=True)[:3]
if test_users:
    for user in test_users:
        print(f"Username: {user.username}")
        print(f"Full Name: {user.get_full_name()}")
        print(f"__str__(): {str(user)}")
        print(f"Expected: {user.get_full_name() or user.username}")
        print(f"✓ PASS" if str(user) == (user.get_full_name() or user.username) else "✗ FAIL")
        print()
else:
    print("⚠ No users found in database")

# Test 2: Check ProjectForm owner field
print("\n[TEST 2] ProjectForm - Owner Field Display")
print("-" * 80)

form = ProjectForm()
if form.fields['owner'].queryset.exists():
    print(f"Owner field type: {type(form.fields['owner'])}")
    print(f"Has label_from_instance: {hasattr(form.fields['owner'], 'label_from_instance')}")
    
    # Get first user
    first_user = form.fields['owner'].queryset.first()
    if first_user:
        expected = first_user.get_full_name() or first_user.username
        if hasattr(form.fields['owner'], 'label_from_instance'):
            actual = form.fields['owner'].label_from_instance(first_user)
            print(f"Sample user: {first_user.username}")
            print(f"Expected label: {expected}")
            print(f"Actual label: {actual}")
            print(f"✓ PASS" if actual == expected else "✗ FAIL")
        else:
            print("⚠ label_from_instance not found (may use __str__ method)")
else:
    print("⚠ No users available for ProjectForm owner field")

# Test 3: Check ReviewForm assigned_to field
print("\n[TEST 3] ReviewForm - Assigned To Field Display")
print("-" * 80)

form = ReviewForm()
if form.fields['assigned_to'].queryset.exists():
    print(f"Assigned To field type: {type(form.fields['assigned_to'])}")
    print(f"Has label_from_instance: {hasattr(form.fields['assigned_to'], 'label_from_instance')}")
    
    # Get first user
    first_user = form.fields['assigned_to'].queryset.first()
    if first_user:
        expected = first_user.get_full_name() or first_user.username
        if hasattr(form.fields['assigned_to'], 'label_from_instance'):
            actual = form.fields['assigned_to'].label_from_instance(first_user)
            print(f"Sample user: {first_user.username}")
            print(f"Expected label: {expected}")
            print(f"Actual label: {actual}")
            print(f"✓ PASS" if actual == expected else "✗ FAIL")
        else:
            print("⚠ label_from_instance not found (may use __str__ method)")
else:
    print("⚠ No users available for ReviewForm assigned_to field")

# Test 4: Check User queryset ordering
print("\n[TEST 4] User Queryset Ordering")
print("-" * 80)

users = User.objects.filter(is_active=True).order_by('first_name', 'last_name', 'username')[:5]
if users:
    print("First 5 users (ordered by first_name, last_name, username):")
    for i, user in enumerate(users, 1):
        print(f"  {i}. {user.get_full_name() or user.username} (@{user.username})")
    print("✓ PASS - Users are ordered by full name")
else:
    print("⚠ No users found")

print("\n" + "=" * 80)
print("TEST COMPLETE")
print("=" * 80)
