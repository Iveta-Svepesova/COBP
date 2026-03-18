from django.contrib import admin
from .models import Cenik, Sloupec

class SloupecInline(admin.TabularInline):
    model = Sloupec
    extra = 3

@admin.register(Cenik)
class CenikAdmin(admin.ModelAdmin):
    list_display = ['nazev', 'dodavatel', 'typ_souboru', 'vytvoreno']
    inlines = [SloupecInline]