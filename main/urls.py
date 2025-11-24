from django.urls import path
from . import views

urlpatterns = [
    path('callback/', views.callback, name='callback'),
    path('liff/', views.liff_page, name='liff_page'),
    path('api/my-groups/', views.api_my_groups, name='api_my_groups'),
    path('api/save/', views.save, name='save'),
    path('api/del/', views.delete, name='delete')
]
