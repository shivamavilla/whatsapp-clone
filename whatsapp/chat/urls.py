from django.urls import path
from . import views

urlpatterns = [
    path('', views.room, name='room'),
    path('signup/', views.signup, name='signup'),
]

