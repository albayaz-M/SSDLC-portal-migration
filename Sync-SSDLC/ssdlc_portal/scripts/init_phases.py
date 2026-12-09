"""
Initialize SDLC Phases
Run with: python manage.py shell < scripts/init_phases.py
"""

from core.models import SDLCPhase

# Define standard SDLC phases
phases = [
    {
        'name': 'Requirement',
        'order_index': 1,
        'description': 'Security requirements analysis and documentation'
    },
    {
        'name': 'Design',
        'order_index': 2,
        'description': 'Security architecture and threat modeling'
    },
    {
        'name': 'Development',
        'order_index': 3,
        'description': 'Secure code review and development practices'
    },
    {
        'name': 'Testing',
        'order_index': 4,
        'description': 'Security testing, VAPT, and vulnerability assessment'
    },
    {
        'name': 'Deployment',
        'order_index': 5,
        'description': 'Pre-production security checks and deployment review'
    },
    {
        'name': 'Maintenance',
        'order_index': 6,
        'description': 'Ongoing security monitoring and maintenance'
    },
]

# Create phases
created_count = 0
for phase_data in phases:
    phase, created = SDLCPhase.objects.get_or_create(
        name=phase_data['name'],
        defaults=phase_data
    )
    if created:
        created_count += 1
        print(f"✓ Created phase: {phase.name}")
    else:
        print(f"• Phase already exists: {phase.name}")

print(f"\nTotal phases created: {created_count}")
print("SDLC Phases initialization complete!")
