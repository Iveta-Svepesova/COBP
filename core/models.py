from django.db import models

class Cenik(models.Model):
    TYP_SOUBORU = [
        ('xlsx', 'Excel (.xlsx)'),
        ('csv', 'CSV (.csv)'),
    ]
    
    nazev = models.CharField(max_length=200)
    dodavatel = models.CharField(max_length=200)
    typ_souboru = models.CharField(max_length=10, choices=TYP_SOUBORU)
    poznamky = models.TextField(blank=True)
    vytvoreno = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nazev


class Sloupec(models.Model):
    cenik = models.ForeignKey(Cenik, on_delete=models.CASCADE, related_name='sloupce')
    nazev_sloupce = models.CharField(max_length=100)
    poradi = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['poradi']

    def __str__(self):
        return f"{self.cenik.nazev} – {self.nazev_sloupce}"


class ImportovanyCenik(models.Model):
    sablona = models.ForeignKey(Cenik, on_delete=models.CASCADE, related_name='importy')
    soubor = models.FileField(upload_to='ceníky/')
    nahrano = models.DateTimeField(auto_now_add=True)
    poznamka = models.TextField(blank=True)

    def __str__(self):
        return f"{self.sablona.nazev} – {self.nahrano.strftime('%d.%m.%Y')}"


class RadekCeniku(models.Model):
    import_cenik = models.ForeignKey(ImportovanyCenik, on_delete=models.CASCADE, related_name='radky')
    data = models.JSONField()

    def __str__(self):
        return f"Řádek {self.pk}"

class Analyza(models.Model):
    nazev = models.CharField(max_length=200)
    vytvoreno = models.DateTimeField(auto_now_add=True)
    importy = models.ManyToManyField(ImportovanyCenik, related_name='analyzy')

    def __str__(self):
        return self.nazev


class RadekAgregace(models.Model):
    analyza = models.ForeignKey(Analyza, on_delete=models.CASCADE, related_name='radky')
    code = models.CharField(max_length=200)
    ceny = models.JSONField()  # {"dodavatel (import_id)": "cena", ...}

    def __str__(self):
        return f"{self.analyza.nazev} – {self.code}"

class Zakaznik(models.Model):
    nazev = models.CharField(max_length=200)
    vytvoreno = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nazev

class Prirazka(models.Model):
    zakaznik = models.ForeignKey(Zakaznik, on_delete=models.CASCADE, related_name='prirazky')
    cenik = models.ForeignKey(Cenik, on_delete=models.CASCADE, related_name='prirazky')
    prirazka_1 = models.DecimalField(max_digits=6, decimal_places=2, default=0, help_text='% pro běžný ceník')
    prirazka_2 = models.DecimalField(max_digits=6, decimal_places=2, default=0, help_text='% pro netto ceník')

    def __str__(self):
        return f"{self.zakaznik.nazev} – {self.cenik.nazev}"


class CenikZakaznika(models.Model):
    zakaznik = models.ForeignKey(Zakaznik, on_delete=models.CASCADE, related_name='ceniky')
    analyza = models.ForeignKey(Analyza, on_delete=models.CASCADE, related_name='ceniky_zakazniku')
    vytvoreno = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.zakaznik.nazev} – {self.analyza.nazev}"


class RadekCenikuZakaznika(models.Model):
    cenik = models.ForeignKey(CenikZakaznika, on_delete=models.CASCADE, related_name='radky')
    code = models.CharField(max_length=200)
    top_cena = models.CharField(max_length=100)
    top_dodavatel = models.CharField(max_length=200)
    cena_zakaznik = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.code} – {self.cena_zakaznik}"