from django import forms
from django.contrib import admin

from .models import Allergen, MenuItem


class MenuItemForm(forms.ModelForm):
    # Tick boxes instead of typing "gluten,dairy" by hand.
    allergens = forms.MultipleChoiceField(
        choices=Allergen.choices, widget=forms.CheckboxSelectMultiple, required=False
    )

    class Meta:
        model = MenuItem
        fields = [
            "name",
            "description",
            "price",
            "estimated_prep_minutes",
            "is_available",
            "station",
            "allergens",
        ]


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    form = MenuItemForm
    list_display = ["name", "price", "estimated_prep_minutes", "station", "is_available"]
    list_filter = ["is_available", "station"]
    list_editable = ["is_available"]
    search_fields = ["name"]
    # The photo is uploaded through the API (PUT /api/v1/menu/{id}/thumbnail/).
    readonly_fields = ["thumbnail", "created_at", "updated_at"]
