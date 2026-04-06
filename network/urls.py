from django.urls import path
from . import views

urlpatterns = [

    # ── AUTH ────────────────────────────────
    path('',        views.login_view,  name='login'),    # http://127.0.0.1:8000/
    path('login/',  views.login_view,  name='login'),    # http://127.0.0.1:8000/login/
    path('logout/', views.logout_view, name='logout'),   # clears session → back to '/'

    # ── PAGES ───────────────────────────────
    path('search/',       views.search_cable, name='search'),
    path('admin-portal/', views.admin_portal, name='admin_portal'),

    # ── SWITCH APIs ─────────────────────────
    path('api/switches/',               views.get_switches),
    path('api/add-switch/',             views.add_switch),
    path('api/update-switch/<int:id>/', views.update_switch),
    path('api/delete-switch/<int:id>/', views.delete_switch),

    # ── PORT APIs ───────────────────────────
    path('api/ports/',               views.get_all_ports),
    path('api/free-ports/',          views.get_free_ports),
    path('api/add-port/',            views.add_port),
    path('api/update-port/<int:id>/', views.update_port),
    path('api/delete-port/<int:id>/', views.delete_port),

    # ── CABLE APIs ──────────────────────────
    path('api/cables/',               views.get_cables),
    path('api/add-cable/',            views.add_cable),
    path('api/update-cable/<int:id>/', views.update_cable),
    path('api/delete-cable/<int:id>/', views.delete_cable),
]