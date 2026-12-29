from django.urls import path
from . import views

urlpatterns = [
    path("about/", views.information_page, name="about"),
    path("contact/", views.information_page, name="contact"),
    path("privacy/", views.information_page, name="privacy"),
    path("neighbourhood/", views.information_page, name="neighbourhood"),
    path("", views.home, name="home"),
]
