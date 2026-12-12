"""exam/admin.py — Django admin configuration for MCA CET models."""

from django.contrib import admin
from .models import StudentProfile, Test, Subject, Question, Option, Result, QuestionAttempt


# ── Inlines ───────────────────────────────────────────────────────────────────

class OptionInline(admin.TabularInline):
    model  = Option
    extra  = 4
    fields = ('text', 'is_correct', 'order')


class QuestionInline(admin.TabularInline):
    model            = Question
    extra            = 0
    show_change_link = True
    fields           = ('text', 'marks', 'negative_marks', 'order')


class SubjectInline(admin.TabularInline):
    model            = Subject
    extra            = 0
    show_change_link = True
    fields           = ('name', 'subject_type', 'question_limit', 'order')


class QuestionAttemptInline(admin.TabularInline):
    model          = QuestionAttempt
    extra          = 0
    readonly_fields = ('question', 'selected_option', 'is_correct', 'is_skipped', 'marked_review')
    can_delete     = False


# ── Model Admins ──────────────────────────────────────────────────────────────

@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display   = ('name', 'email', 'contact_number', 'total_tests_taken', 'joined_at')
    search_fields  = ('name', 'email', 'contact_number')
    list_filter    = ('joined_at',)
    readonly_fields = ('joined_at',)


@admin.register(Test)
class TestAdmin(admin.ModelAdmin):
    list_display  = ('title', 'duration_minutes', 'total_questions', 'is_active', 'order', 'created_at')
    list_filter   = ('is_active',)
    search_fields = ('title',)
    inlines       = [SubjectInline]
    list_editable = ('is_active', 'order')


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display  = ('name', 'subject_type', 'test', 'question_limit', 'order')
    list_filter   = ('subject_type', 'test')
    search_fields = ('name',)
    inlines       = [QuestionInline]


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display  = ('__str__', 'subject', 'marks', 'negative_marks', 'order')
    list_filter   = ('subject__test', 'subject__subject_type')
    search_fields = ('text',)
    inlines       = [OptionInline]


@admin.register(Option)
class OptionAdmin(admin.ModelAdmin):
    list_display = ('text', 'question', 'is_correct', 'order')
    list_filter  = ('is_correct',)


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display    = ('user', 'test', 'status', 'score', 'max_score', 'percentage', 'started_at')
    list_filter     = ('status', 'test')
    readonly_fields = ('started_at', 'submitted_at')
    inlines         = [QuestionAttemptInline]

    def percentage(self, obj):
        return f"{obj.percentage()}%"
    percentage.short_description = 'Score %'
