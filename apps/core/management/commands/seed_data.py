"""
Fill a development database with sample data:

    python manage.py seed_data

- a sample menu (about ten dishes)
- one waiter account ("waiter") and one chef account ("chef")

The staff password comes from SEED_STAFF_PASSWORD in .env, so it is never written in the code.
Safe to run again: dishes are updated, existing accounts are left as they are.
"""

from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.menu.models import MenuItem

User = get_user_model()

# name, price, prep minutes, station, allergens, description
MENU = [
    ("Margherita Pizza", "9.50", 15, "oven", ["gluten", "dairy"], "Tomato, mozzarella and basil."),
    (
        "Chicken Shawarma Wrap",
        "7.00",
        10,
        "grill",
        ["gluten", "sesame"],
        "With garlic sauce and pickles.",
    ),
    (
        "Falafel Plate",
        "6.50",
        8,
        "stove",
        ["sesame"],
        "Six falafel, hummus, salad and bread on the side.",
    ),
    (
        "Caesar Salad",
        "6.00",
        5,
        "cold",
        ["dairy", "eggs", "fish"],
        "Romaine, parmesan, anchovy dressing.",
    ),
    ("Beef Burger", "11.00", 18, "grill", ["gluten", "dairy", "sesame"], "With cheddar and fries."),
    ("Grilled Salmon", "15.00", 20, "grill", ["fish"], "With lemon butter and vegetables."),
    (
        "Pad Thai",
        "10.00",
        12,
        "stove",
        ["peanuts", "eggs", "soy", "shellfish"],
        "Rice noodles, shrimp.",
    ),
    ("Lentil Soup", "4.50", 3, "stove", [], "Red lentils and cumin. Vegan."),
    ("Chocolate Brownie", "4.00", 2, "drinks", ["gluten", "dairy", "eggs", "nuts"], "Served warm."),
    ("Fresh Lemonade", "3.00", 2, "drinks", [], "With mint."),
]

STAFF = [
    ("waiter", User.Role.WAITER),
    ("chef", User.Role.CHEF),
]


class Command(BaseCommand):
    help = "Add a sample menu and one waiter and one chef account (development only)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_data is for development only (DEBUG is False).")

        password = settings.SEED_STAFF_PASSWORD
        if not password:
            raise CommandError("Set SEED_STAFF_PASSWORD in .env first.")

        for name, price, minutes, station, allergens, description in MENU:
            _, created = MenuItem.objects.update_or_create(
                name=name,
                defaults={
                    "price": Decimal(price),
                    "estimated_prep_minutes": minutes,
                    "station": station,
                    "allergens": allergens,
                    "description": description,
                    "is_available": True,
                },
            )
            self.stdout.write(f"{'Added' if created else 'Updated'} dish: {name}")

        for username, role in STAFF:
            if User.objects.filter(username=username).exists():
                self.stdout.write(f"Account already exists: {username}")
                continue
            User.objects.create_user(
                username=username,
                email=f"{username}@bitetime.local",
                password=password,
                role=role,
            )
            self.stdout.write(f"Added account: {username} ({role.label})")

        self.stdout.write(self.style.SUCCESS("Seed data ready."))
