"""exam/urls.py — URL configuration for MCA CET platform."""

from django.urls import path
from . import views

urlpatterns = [

    # ── Pages ────────────────────────────────────────────────────────────────
    path('',                        views.dashboard,          name='dashboard'),
    path('test/<int:test_id>/',     views.exam_page,          name='exam_page'),
    path('profile/',                views.profile_page,       name='profile'),
    path('custom-admin/',           views.custom_admin_page,  name='custom_admin'),

    # ── Auth ─────────────────────────────────────────────────────────────────
    path('auth/register/',          views.auth_register,      name='auth_register'),
    path('auth/login/',             views.auth_login,         name='auth_login'),
    path('auth/logout/',            views.auth_logout,        name='auth_logout'),
    path('auth/me/',                views.auth_me,            name='auth_me'),

    # ── Test / Question (served from SQLite) ─────────────────────────────────
    path('api/tests/',                               views.api_test_list,       name='api_test_list'),
    path('api/tests/<int:test_id>/',                 views.api_test_detail,     name='api_test_detail'),
    path('api/tests/<int:test_id>/questions/',       views.api_test_questions,  name='api_test_questions'),
    path('api/tests/<int:test_id>/start/',           views.api_start_test,      name='api_start_test'),

    # ── Results ───────────────────────────────────────────────────────────────
    path('api/results/',                             views.api_result_list,     name='api_result_list'),
    path('api/results/<int:result_id>/',             views.api_result_detail,   name='api_result_detail'),
    path('api/results/<int:result_id>/progress/',    views.api_save_progress,   name='api_save_progress'),
    path('api/results/<int:result_id>/submit/',      views.api_submit_test,     name='api_submit_test'),
    path('api/results/<int:result_id>/answers/', views.api_result_answers, name='api_result_answers'),

    # ── Custom Admin ──────────────────────────────────────────────────────────
    path('api/cadmin/tests/',                            views.cadmin_tests,           name='cadmin_tests'),
    path('api/cadmin/tests/<int:test_id>/',              views.cadmin_test_detail,     name='cadmin_test_detail'),
    path('api/cadmin/tests/<int:test_id>/subjects/',     views.cadmin_add_subject,     name='cadmin_add_subject'),
    path('api/cadmin/subjects/<int:subject_id>/',        views.cadmin_delete_subject,  name='cadmin_delete_subject'),
    path('api/cadmin/subjects/<int:subject_id>/questions/', views.cadmin_questions,    name='cadmin_questions'),
    path('api/cadmin/questions/<int:question_id>/',      views.cadmin_delete_question, name='cadmin_delete_question'),
    path('api/cadmin/stats/',                            views.cadmin_stats,           name='cadmin_stats'),
]
