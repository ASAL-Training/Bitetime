from django.contrib.postgres.fields import ArrayField
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import TimeStampedModel


class Allergen(models.TextChoices):
    """The common food allergens a dish can contain."""

    GLUTEN = "gluten", "Gluten"
    DAIRY = "dairy", "Dairy"
    EGGS = "eggs", "Eggs"
    NUTS = "nuts", "Tree nuts"
    PEANUTS = "peanuts", "Peanuts"
    FISH = "fish", "Fish"
    SHELLFISH = "shellfish", "Shellfish"
    SOY = "soy", "Soy"
    SESAME = "sesame", "Sesame"


class Station(models.TextChoices):
    """The part of the kitchen where a dish is made."""

    GENERAL = "general", "General"
    OVEN = "oven", "Oven"
    GRILL = "grill", "Grill"
    STOVE = "stove", "Stove"
    COLD = "cold", "Cold dishes"
    DRINKS = "drinks", "Drinks and desserts"


class MenuItem(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0)])
    # Used later to estimate when an order will be ready.
    estimated_prep_minutes = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    is_available = models.BooleanField(default=True)
    # Used by `manage.py calculate_kitchen_capacity` to find overloaded stations.
    station = models.CharField(max_length=10, choices=Station.choices, default=Station.GENERAL)
    # A PostgreSQL list column, e.g. ["gluten", "dairy"]. Empty list = no known allergens.
    allergens = ArrayField(
        models.CharField(max_length=20, choices=Allergen.choices), default=list, blank=True
    )
    # Key of the image in storage (services/storage.py), not a URL, same as the profile avatar.
    thumbnail = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
