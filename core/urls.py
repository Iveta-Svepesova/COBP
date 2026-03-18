from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('cenik/pridat/', views.cenik_pridat, name='cenik_pridat'),
    path('cenik/<int:pk>/smazat/', views.cenik_smazat, name='cenik_smazat'),
    path('cenik/<int:pk>/editovat/', views.cenik_editovat, name='cenik_editovat'),
    path('cenik/<int:pk>/import/', views.cenik_import, name='cenik_import'),
    path('import/<int:pk>/', views.cenik_detail, name='cenik_detail'),
    path('import/<int:pk>/smazat/', views.import_smazat, name='import_smazat'),
    path('analyza/nova/', views.analyza_nova, name='analyza_nova'),
    path('analyza/<int:pk>/', views.analyza_detail, name='analyza_detail'),
    path('analyza/<int:pk>/smazat/', views.analyza_smazat, name='analyza_smazat'),
    path('analyza/<int:pk>/top/', views.analyza_top_cena, name='analyza_top_cena'),
    path('zakaznici/', views.zakaznici_list, name='zakaznici_list'),
    path('zakaznici/pridat/', views.zakaznik_pridat, name='zakaznik_pridat'),
    path('zakaznici/<int:pk>/smazat/', views.zakaznik_smazat, name='zakaznik_smazat'),
    path('zakaznici/<int:pk>/prirazky/', views.prirazky_edit, name='prirazky_edit'),
    path('zakaznici/<int:zak_pk>/cenik/vytvorit/<int:analyza_pk>/', views.cenik_zakaznika_vytvorit, name='cenik_zakaznika_vytvorit'),
    path('zakaznici/<int:zak_pk>/cenik/<int:pk>/', views.cenik_zakaznika_detail, name='cenik_zakaznika_detail'),
    path('zakaznici/<int:zak_pk>/cenik/<int:pk>/export/', views.cenik_zakaznika_export, name='cenik_zakaznika_export'),
    path('zakaznici/<int:zak_pk>/cenik/<int:pk>/smazat/', views.cenik_zakaznika_smazat, name='cenik_zakaznika_smazat'),
    path('cenik/import/vybrat/', views.cenik_import_vybrat, name='cenik_import_vybrat'),
]