from django import forms
from .models import Cenik

class CenikForm(forms.ModelForm):
    class Meta:
        model = Cenik
        fields = ['nazev', 'dodavatel', 'typ_souboru', 'poznamky']
        widgets = {
            'poznamky': forms.Textarea(attrs={'rows': 3}),
        }
from django import forms
from .models import Cenik, ImportovanyCenik

class CenikForm(forms.ModelForm):
    class Meta:
        model = Cenik
        fields = ['nazev', 'dodavatel', 'typ_souboru', 'poznamky']
        widgets = {
            'poznamky': forms.Textarea(attrs={'rows': 3}),
        }

class ImportForm(forms.ModelForm):
    class Meta:
        model = ImportovanyCenik
        fields = ['soubor', 'poznamka']
        widgets = {
            'poznamka': forms.Textarea(attrs={'rows': 2}),
        }