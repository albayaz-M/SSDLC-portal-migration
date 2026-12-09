"""
Load sample test data
Run with: python manage.py shell < scripts/load_test_data.py
"""

from django.contrib.auth.models import User
from core.models import Team, UserProfile, SDLCPhase, Project, Feature, Review

print("Loading test data...")

# Create teams
teams_data = [
    {
        'name': 'AppSec Team',
        'description': 'Application Security team for code review and threat modeling',
        'strength': 5,
        'role_description': 'Threat modeling, secure code review, architecture review'
    },
    {
        'name': 'Network Team',
        'description': 'Network and Infrastructure security team',
        'strength': 3,
        'role_description': 'Network security assessment, firewall rules, SSL/TLS review'
    },
    {
        'name': 'VAPT Team',
        'description': 'Vulnerability Assessment and Penetration Testing team',
        'strength': 4,
        'role_description': 'Security testing, penetration testing, vulnerability scanning'
    },
]

teams = {}
for team_data in teams_data:
    team, created = Team.objects.get_or_create(
        name=team_data['name'],
        defaults={k: v for k, v in team_data.items() if k != 'name'}
    )
    teams[team.name] = team
    status = "Created" if created else "Found"
    print(f"  {status}: {team.name}")

# Create test users
users_data = [
    {'username': 'alice', 'email': 'alice@example.com', 'first_name': 'Alice', 'last_name': 'AppSec'},
    {'username': 'bob', 'email': 'bob@example.com', 'first_name': 'Bob', 'last_name': 'Network'},
    {'username': 'charlie', 'email': 'charlie@example.com', 'first_name': 'Charlie', 'last_name': 'VAPT'},
]

users = {}
for user_data in users_data:
    user, created = User.objects.get_or_create(
        username=user_data['username'],
        defaults=user_data
    )
    users[user.username] = user
    status = "Created" if created else "Found"
    print(f"  {status}: {user.get_full_name()}")

# Assign users to teams
user_team_assignments = [
    ('alice', 'AppSec Team', 'team_lead'),
    ('bob', 'Network Team', 'reviewer'),
    ('charlie', 'VAPT Team', 'reviewer'),
]

for username, team_name, role in user_team_assignments:
    user = users[username]
    team = teams[team_name]
    profile, created = UserProfile.objects.get_or_create(
        user=user,
        defaults={'role': role, 'team': team}
    )
    if created:
        print(f"  Assigned {username} to {team_name} as {role}")

# Create test project
project, created = Project.objects.get_or_create(
    name='WebApp 2.0',
    defaults={
        'product_type': 'saas',
        'description': 'Next generation SaaS web application',
        'urls': 'https://app.example.com, https://staging.example.com',
        'owner': users['alice']
    }
)
print(f"  Project: {project.name}")

# Create test features
features_data = [
    {
        'name': 'User Authentication',
        'description': 'OAuth2 and MFA implementation',
        'status': 'in_review'
    },
    {
        'name': 'Data Encryption',
        'description': 'End-to-end encryption for sensitive data',
        'status': 'draft'
    },
]

features = {}
for feature_data in features_data:
    feature, created = Feature.objects.get_or_create(
        project=project,
        name=feature_data['name'],
        defaults={k: v for k, v in feature_data.items() if k != 'name'}
    )
    features[feature.name] = feature
    status = "Created" if created else "Found"
    print(f"  Feature: {feature.name}")

# Create reviews
print("\nCreating sample reviews...")
phases = SDLCPhase.objects.all().order_by('order_index')

for feature in Feature.objects.filter(project=project):
    for team in Team.objects.all()[:2]:  # Create reviews for first 2 teams
        for phase in phases[:3]:  # Create reviews for first 3 phases
            review, created = Review.objects.get_or_create(
                feature=feature,
                team=team,
                sdlc_phase=phase,
                defaults={
                    'status': 'open',
                    'created_by': users['alice']
                }
            )
            if created:
                print(f"  Review: {feature.name} - {team.name} - {phase.name}")

print("\nTest data loaded successfully!")
