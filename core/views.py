from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
import pandas as pd
import openpyxl
from django.http import HttpResponse
from .models import Cenik, Sloupec, ImportovanyCenik, RadekCeniku, Analyza, RadekAgregace, Zakaznik, Prirazka, CenikZakaznika, RadekCenikuZakaznika
from .forms import CenikForm, ImportForm


def format_hodnota(val):
    val = str(val).strip()
    try:
        float(val)
        if '.' in val:
            return val.replace('.', ',')
    except ValueError:
        pass
    return val


@login_required
def home(request):
    ceniky = Cenik.objects.all()
    importy = ImportovanyCenik.objects.select_related('sablona').order_by('-nahrano')
    analyzy = Analyza.objects.order_by('-vytvoreno')
    return render(request, 'core/home.html', {'ceniky': ceniky, 'importy': importy, 'analyzy': analyzy})


@login_required
def cenik_pridat(request):
    if request.method == 'POST':
        form = CenikForm(request.POST)
        if form.is_valid():
            cenik = form.save()
            sloupce = request.POST.getlist('sloupce')
            for i, nazev in enumerate(sloupce):
                if nazev.strip():
                    Sloupec.objects.create(cenik=cenik, nazev_sloupce=nazev, poradi=i)
            return redirect('home')
    else:
        form = CenikForm()
    return render(request, 'core/cenik_form.html', {'form': form, 'akce': 'Přidat'})


@login_required
def cenik_editovat(request, pk):
    cenik = get_object_or_404(Cenik, pk=pk)
    sloupce = list(cenik.sloupce.values_list('nazev_sloupce', flat=True))
    if request.method == 'POST':
        form = CenikForm(request.POST, instance=cenik)
        if form.is_valid():
            form.save()
            cenik.sloupce.all().delete()
            nove_sloupce = request.POST.getlist('sloupce')
            for i, nazev in enumerate(nove_sloupce):
                if nazev.strip():
                    Sloupec.objects.create(cenik=cenik, nazev_sloupce=nazev, poradi=i)
            return redirect('home')
    else:
        form = CenikForm(instance=cenik)
    return render(request, 'core/cenik_form.html', {'form': form, 'akce': 'Editovat', 'sloupce': sloupce})


@login_required
def cenik_smazat(request, pk):
    cenik = get_object_or_404(Cenik, pk=pk)
    if request.method == 'POST':
        cenik.delete()
        return redirect('home')
    return render(request, 'core/cenik_smazat.html', {'cenik': cenik})


@login_required
def cenik_import(request, pk):
    sablona = get_object_or_404(Cenik, pk=pk)
    ocekavane_sloupce = list(sablona.sloupce.values_list('nazev_sloupce', flat=True))

    if request.method == 'POST':

        # Potvrzení aktualizace analýz a ceníků zákazníků
        if request.POST.get('potvrdit_aktualizaci'):
            novy_import_pk = request.POST.get('novy_import_pk')
            novy_import = get_object_or_404(ImportovanyCenik, pk=novy_import_pk)
            _aktualizovat_analyzy_a_ceniky(sablona, novy_import)
            messages.success(request, 'Analýzy a ceníky zákazníků byly aktualizovány.')
            return redirect('home')

        form = ImportForm(request.POST, request.FILES)
        if form.is_valid():
            import_obj = form.save(commit=False)
            import_obj.sablona = sablona
            import_obj.save()

            soubor = request.FILES['soubor']
            try:
                if sablona.typ_souboru == 'xlsx':
                    df = pd.read_excel(soubor, dtype=str, keep_default_na=False)
                else:
                    df = pd.read_csv(soubor, dtype=str, keep_default_na=False)

                chybejici = [s for s in ocekavane_sloupce if s not in df.columns]
                if chybejici:
                    messages.error(request, f'Chybí sloupce: {", ".join(chybejici)}')
                    import_obj.delete()
                    return render(request, 'core/cenik_import.html', {
                        'form': form, 'sablona': sablona, 'ocekavane_sloupce': ocekavane_sloupce
                    })

                for _, row in df.iterrows():
                    RadekCeniku.objects.create(
                        import_cenik=import_obj,
                        data={col: format_hodnota(row[col]) for col in ocekavane_sloupce}
                    )
                messages.success(request, f'Úspěšně nahráno {len(df)} řádků!')

                # Zkontroluj zda existují analýzy a ceníky zákazníků k aktualizaci
                dotcene_analyzy = Analyza.objects.filter(importy__sablona=sablona).distinct()
                dotceni_zakaznici = Zakaznik.objects.filter(
                    ceniky__analyza__in=dotcene_analyzy
                ).distinct()

                if dotcene_analyzy.exists():
                    return render(request, 'core/cenik_import_aktualizace.html', {
                        'sablona': sablona,
                        'novy_import': import_obj,
                        'dotcene_analyzy': dotcene_analyzy,
                        'dotceni_zakaznici': dotceni_zakaznici,
                    })

                return redirect('cenik_detail', pk=import_obj.pk)

            except Exception as e:
                messages.error(request, f'Chyba při zpracování souboru: {e}')
                import_obj.delete()
    else:
        form = ImportForm()

    return render(request, 'core/cenik_import.html', {
        'form': form, 'sablona': sablona, 'ocekavane_sloupce': ocekavane_sloupce
    })


def _aktualizovat_analyzy_a_ceniky(sablona, novy_import):
    """Přepočítá všechny analýzy a ceníky zákazníků které používají danou šablonu."""

    dotcene_analyzy = Analyza.objects.filter(importy__sablona=sablona).distinct()

    for analyza in dotcene_analyzy:
        # Najdi starý import od stejné šablony v analýze
        stary_import = analyza.importy.filter(sablona=sablona).order_by('-nahrano').first()
        if not stary_import:
            continue

        # Nahraď starý import novým
        analyza.importy.remove(stary_import)
        analyza.importy.add(novy_import)

        # Přepočítej řádky analýzy
        importy = analyza.importy.select_related('sablona').order_by('nahrano')
        sloupce_cen = [
            f"{imp.sablona.dodavatel} ({imp.nahrano.strftime('%d.%m.%Y')})"
            for imp in importy
        ]

        analyza.radky.all().delete()
        agregace = {}

        for imp in importy:
            label = f"{imp.sablona.dodavatel} ({imp.nahrano.strftime('%d.%m.%Y')})"
            for radek in imp.radky.all():
                code = radek.data.get('code', '').strip()
                if not code:
                    continue
                ceny_radku = {k: v for k, v in radek.data.items() if k != 'code'}
                hodnota = ' | '.join(v for v in ceny_radku.values()) if ceny_radku else '—'
                if code not in agregace:
                    agregace[code] = {}
                agregace[code][label] = hodnota

        for code, ceny in sorted(agregace.items()):
            RadekAgregace.objects.create(analyza=analyza, code=code, ceny=ceny)

        # Přepočítej ceníky zákazníků pro tuto analýzu
        for cenik_zak in analyza.ceniky_zakazniku.select_related('zakaznik').all():
            zakaznik = cenik_zak.zakaznik
            prirazky = {p.cenik.nazev: p for p in zakaznik.prirazky.select_related('cenik').all()}

            cenik_zak.radky.all().delete()

            for radek in analyza.radky.order_by('code'):
                ceny_list = [radek.ceny.get(sloupec, '—') for sloupec in sloupce_cen]

                top_hodnota = None
                top_cena_str = '—'
                top_dodavatel_label = '—'
                top_cenik_nazev = ''

                for imp, sloupec, cena in zip(importy, sloupce_cen, ceny_list):
                    try:
                        num = float(str(cena).replace(',', '.'))
                        if top_hodnota is None or num < top_hodnota:
                            top_hodnota = num
                            top_cena_str = cena
                            top_dodavatel_label = sloupec
                            top_cenik_nazev = imp.sablona.nazev
                    except (ValueError, AttributeError):
                        pass

                cena_zakaznik_str = '—'
                if top_hodnota is not None:
                    prirazka_obj = prirazky.get(top_cenik_nazev)
                    if prirazka_obj:
                        je_netto = 'netto' in top_cenik_nazev.lower()
                        procento = float(prirazka_obj.prirazka_2 if je_netto else prirazka_obj.prirazka_1)
                        cena_zakaznik = top_hodnota + (top_hodnota * procento / 100)
                        cena_zakaznik_str = str(round(cena_zakaznik, 4)).replace('.', ',')
                    else:
                        cena_zakaznik_str = top_cena_str

                RadekCenikuZakaznika.objects.create(
                    cenik=cenik_zak,
                    code=radek.code,
                    top_cena=top_cena_str,
                    top_dodavatel=top_dodavatel_label,
                    cena_zakaznik=cena_zakaznik_str,
                )


@login_required
def import_smazat(request, pk):
    import_obj = get_object_or_404(ImportovanyCenik, pk=pk)
    if request.method == 'POST':
        import_obj.delete()
        return redirect('home')
    return render(request, 'core/import_smazat.html', {'import_obj': import_obj})


@login_required
def cenik_detail(request, pk):
    import_obj = get_object_or_404(ImportovanyCenik, pk=pk)
    sloupce = list(import_obj.sablona.sloupce.values_list('nazev_sloupce', flat=True))

    radky = []
    for radek in import_obj.radky.all():
        radky.append([radek.data.get(s, '') for s in sloupce])

    return render(request, 'core/cenik_detail.html', {
        'import_obj': import_obj, 'radky': radky, 'sloupce': sloupce,
    })


@login_required
def analyza_nova(request):
    importy = ImportovanyCenik.objects.select_related('sablona').order_by('-nahrano')

    if request.method == 'POST':
        nazev = request.POST.get('nazev', '').strip()
        vybrane_ids = request.POST.getlist('importy')

        if not nazev:
            messages.error(request, 'Zadejte název analýzy.')
            return render(request, 'core/analyza_nova.html', {'importy': importy})
        if len(vybrane_ids) < 2:
            messages.error(request, 'Vyberte alespoň 2 ceníky.')
            return render(request, 'core/analyza_nova.html', {'importy': importy})

        vybrane_importy = ImportovanyCenik.objects.filter(pk__in=vybrane_ids).select_related('sablona')

        agregace = {}
        sloupce_cen = []

        for imp in vybrane_importy:
            label = f"{imp.sablona.dodavatel} ({imp.nahrano.strftime('%d.%m.%Y')})"
            sloupce_cen.append(label)

            for radek in imp.radky.all():
                code = radek.data.get('code', '').strip()
                if not code:
                    continue
                ceny_radku = {k: v for k, v in radek.data.items() if k != 'code'}
                hodnota = ' | '.join(v for v in ceny_radku.values()) if ceny_radku else '—'
                if code not in agregace:
                    agregace[code] = {}
                agregace[code][label] = hodnota

        analyza = Analyza.objects.create(nazev=nazev)
        analyza.importy.set(vybrane_importy)

        for code, ceny in sorted(agregace.items()):
            RadekAgregace.objects.create(analyza=analyza, code=code, ceny=ceny)

        messages.success(request, f'Analýza "{nazev}" byla vytvořena.')
        return redirect('analyza_detail', pk=analyza.pk)

    return render(request, 'core/analyza_nova.html', {'importy': importy})


@login_required
def analyza_detail(request, pk):
    analyza = get_object_or_404(Analyza, pk=pk)
    importy = analyza.importy.select_related('sablona').order_by('nahrano')

    sloupce_cen = [
        f"{imp.sablona.dodavatel} ({imp.nahrano.strftime('%d.%m.%Y')})"
        for imp in importy
    ]

    radky_list = []
    for radek in analyza.radky.order_by('code'):
        ceny_list = [radek.ceny.get(sloupec, '—') for sloupec in sloupce_cen]

        numericke = []
        for c in ceny_list:
            try:
                numericke.append(float(str(c).replace(',', '.')))
            except (ValueError, AttributeError):
                numericke.append(None)

        platne = [n for n in numericke if n is not None]
        min_val = min(platne) if platne else None
        max_val = max(platne) if platne else None

        bunky = []
        for cena, num in zip(ceny_list, numericke):
            if num is not None and min_val is not None and max_val is not None and min_val != max_val:
                if num == min_val:
                    barva = 'green'
                elif num == max_val:
                    barva = 'red'
                else:
                    barva = ''
            else:
                barva = ''
            bunky.append({'hodnota': cena, 'barva': barva})

        radky_list.append({'code': radek.code, 'bunky': bunky})

    return render(request, 'core/analyza_detail.html', {
        'analyza': analyza,
        'sloupce_cen': sloupce_cen,
        'radky': radky_list,
    })


@login_required
def analyza_smazat(request, pk):
    analyza = get_object_or_404(Analyza, pk=pk)
    if request.method == 'POST':
        analyza.delete()
        return redirect('home')
    return render(request, 'core/analyza_smazat.html', {'analyza': analyza})


@login_required
def analyza_top_cena(request, pk):
    analyza = get_object_or_404(Analyza, pk=pk)
    importy = analyza.importy.select_related('sablona').order_by('nahrano')

    sloupce_cen = [
        f"{imp.sablona.dodavatel} ({imp.nahrano.strftime('%d.%m.%Y')})"
        for imp in importy
    ]

    radky_list = []
    for radek in analyza.radky.order_by('code'):
        ceny_list = [radek.ceny.get(sloupec, '—') for sloupec in sloupce_cen]

        top_cena = None
        top_dodavatel = None
        top_hodnota = None

        for sloupec, cena in zip(sloupce_cen, ceny_list):
            try:
                num = float(str(cena).replace(',', '.'))
                if top_hodnota is None or num < top_hodnota:
                    top_hodnota = num
                    top_cena = cena
                    top_dodavatel = sloupec
            except (ValueError, AttributeError):
                pass

        radky_list.append({
            'code': radek.code,
            'top_cena': top_cena if top_cena else '—',
            'top_dodavatel': top_dodavatel if top_dodavatel else '—',
        })

    return render(request, 'core/analyza_top_cena.html', {
        'analyza': analyza,
        'radky': radky_list,
    })


@login_required
def zakaznici_list(request):
    zakaznici = Zakaznik.objects.order_by('nazev')
    analyzy = Analyza.objects.order_by('-vytvoreno')
    return render(request, 'core/zakaznici_list.html', {
        'zakaznici': zakaznici,
        'analyzy': analyzy,
    })


@login_required
def zakaznik_pridat(request):
    if request.method == 'POST':
        nazev = request.POST.get('nazev', '').strip()
        if nazev:
            Zakaznik.objects.create(nazev=nazev)
            return redirect('zakaznici_list')
        messages.error(request, 'Zadejte název zákazníka.')
    return render(request, 'core/zakaznik_form.html')


@login_required
def zakaznik_smazat(request, pk):
    zakaznik = get_object_or_404(Zakaznik, pk=pk)
    if request.method == 'POST':
        zakaznik.delete()
        return redirect('zakaznici_list')
    return render(request, 'core/zakaznik_smazat.html', {'zakaznik': zakaznik})


@login_required
def prirazky_edit(request, pk):
    zakaznik = get_object_or_404(Zakaznik, pk=pk)
    nazvy = Cenik.objects.values_list('nazev', flat=True).distinct()
    ceniky = [Cenik.objects.filter(nazev=n).first() for n in nazvy]

    if request.method == 'POST':
        zakaznik.prirazky.all().delete()
        for cenik in ceniky:
            p1 = request.POST.get(f'p1_{cenik.pk}', '0').replace(',', '.')
            p2 = request.POST.get(f'p2_{cenik.pk}', '0').replace(',', '.')
            try:
                Prirazka.objects.create(
                    zakaznik=zakaznik,
                    cenik=cenik,
                    prirazka_1=float(p1),
                    prirazka_2=float(p2),
                )
            except ValueError:
                pass
        messages.success(request, 'Přirážky uloženy.')
        return redirect('zakaznici_list')

    existujici = {p.cenik_id: p for p in zakaznik.prirazky.all()}

    ceniky_s_prirazkami = []
    for c in ceniky:
        p = existujici.get(c.pk)
        p1 = p.prirazka_1 if p else ''
        p2 = p.prirazka_2 if p else ''
        ceniky_s_prirazkami.append((c, p1, p2))

    return render(request, 'core/prirazky_edit.html', {
        'zakaznik': zakaznik,
        'ceniky_s_prirazkami': ceniky_s_prirazkami,
    })


@login_required
def cenik_zakaznika_vytvorit(request, zak_pk, analyza_pk):
    zakaznik = get_object_or_404(Zakaznik, pk=zak_pk)
    analyza = get_object_or_404(Analyza, pk=analyza_pk)
    importy = analyza.importy.select_related('sablona').order_by('nahrano')

    sloupce_cen = [
        f"{imp.sablona.dodavatel} ({imp.nahrano.strftime('%d.%m.%Y')})"
        for imp in importy
    ]

    # Přirážky podle názvu ceníku
    prirazky = {p.cenik.nazev: p for p in zakaznik.prirazky.select_related('cenik').all()}

    cenik_obj = CenikZakaznika.objects.create(zakaznik=zakaznik, analyza=analyza)

    for radek in analyza.radky.order_by('code'):
        ceny_list = [radek.ceny.get(sloupec, '—') for sloupec in sloupce_cen]

        top_hodnota = None
        top_cena_str = '—'
        top_dodavatel_label = '—'
        top_cenik_nazev = ''

        for imp, sloupec, cena in zip(importy, sloupce_cen, ceny_list):
            try:
                num = float(str(cena).replace(',', '.'))
                if top_hodnota is None or num < top_hodnota:
                    top_hodnota = num
                    top_cena_str = cena
                    top_dodavatel_label = sloupec
                    top_cenik_nazev = imp.sablona.nazev
            except (ValueError, AttributeError):
                pass

        cena_zakaznik_str = '—'
        if top_hodnota is not None:
            prirazka_obj = prirazky.get(top_cenik_nazev)
            if prirazka_obj:
                je_netto = 'netto' in top_cenik_nazev.lower()
                procento = float(prirazka_obj.prirazka_2 if je_netto else prirazka_obj.prirazka_1)
                cena_zakaznik = top_hodnota + (top_hodnota * procento / 100)
                cena_zakaznik_str = str(round(cena_zakaznik, 4)).replace('.', ',')
            else:
                cena_zakaznik_str = top_cena_str

        RadekCenikuZakaznika.objects.create(
            cenik=cenik_obj,
            code=radek.code,
            top_cena=top_cena_str,
            top_dodavatel=top_dodavatel_label,
            cena_zakaznik=cena_zakaznik_str,
        )

    return redirect('cenik_zakaznika_detail', zak_pk=zakaznik.pk, pk=cenik_obj.pk)


@login_required
def cenik_zakaznika_detail(request, zak_pk, pk):
    zakaznik = get_object_or_404(Zakaznik, pk=zak_pk)
    cenik_obj = get_object_or_404(CenikZakaznika, pk=pk, zakaznik=zakaznik)
    radky = cenik_obj.radky.order_by('code')

    return render(request, 'core/cenik_zakaznika_detail.html', {
        'zakaznik': zakaznik,
        'cenik_obj': cenik_obj,
        'radky': radky,
    })


@login_required
def cenik_zakaznika_export(request, zak_pk, pk):
    zakaznik = get_object_or_404(Zakaznik, pk=zak_pk)
    cenik_obj = get_object_or_404(CenikZakaznika, pk=pk, zakaznik=zakaznik)
    radky = cenik_obj.radky.order_by('code')

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"Ceník {zakaznik.nazev}"

    ws.append(['CODE', 'Top cena', 'Dodavatel', 'Cena zákazník'])
    for radek in radky:
        ws.append([radek.code, radek.top_cena, radek.top_dodavatel, radek.cena_zakaznik])

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="cenik_{zakaznik.nazev}.xlsx"'
    wb.save(response)
    return response

@login_required
def cenik_zakaznika_smazat(request, zak_pk, pk):
    zakaznik = get_object_or_404(Zakaznik, pk=zak_pk)
    cenik_obj = get_object_or_404(CenikZakaznika, pk=pk, zakaznik=zakaznik)
    if request.method == 'POST':
        cenik_obj.delete()
        return redirect('zakaznici_list')
    return render(request, 'core/cenik_zakaznika_smazat.html', {
        'zakaznik': zakaznik,
        'cenik_obj': cenik_obj,
    })

@login_required
def cenik_import_vybrat(request):
    ceniky = Cenik.objects.all()
    return render(request, 'core/cenik_import_vybrat.html', {'ceniky': ceniky})