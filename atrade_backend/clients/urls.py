from django.urls import path, re_path

from . import views

app_name = "clients"
urlpatterns = [
    # path('zanibal_load/<int:ct>/', views.load_zanibal_clients, name='zanibal_load'),
    # re_path(r'^zanibal_load\?ct=(?P<ct>.+)&ids=(?P<ids>.+)', views.load_zanibal_clients, name='zanibal_load'),
    # path('', views.ListView.as_view(), name='index'),
    # path('<int:pk>/', views.DetailView.as_view(), name='detail'),
    # path('<int:pk>/results/', views.ResultsView.as_view(), name='results'),
    # path('<int:question_id>/vote/', views.vote, name='vote'),
]
