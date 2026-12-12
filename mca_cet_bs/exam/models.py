"""
exam/models.py
==============
MCA CET platform database schema.

Models
------
StudentProfile   extends Django User with name / contact
Test             a mock test (title, duration, active flag)
Subject          subject section within a test (Math / Aptitude / English / Computer)
Question         single MCQ belonging to a subject
Option           one answer choice for a question (1 correct flag)
Result           a student's completed test attempt
QuestionAttempt  per-question response within a Result (supports review-later)
"""

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone



class StudentProfile(models.Model):
    """Extended profile attached 1-to-1 to Django's built-in User."""
    user           = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')
    name           = models.CharField(max_length=120)
    email          = models.EmailField(unique=True)
    contact_number = models.CharField(max_length=15)
    joined_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name        = 'Student Profile'
        verbose_name_plural = 'Student Profiles'

    def __str__(self):
        return f"{self.name} <{self.email}>"

    # ── convenience helpers ──────────────────────────────────────────────────
    def total_tests_taken(self):
        return self.user.results.filter(status__in=['SUBMITTED', 'TIMED_OUT']).count()

    def total_correct(self):
        return sum(r.correct_answers for r in self.user.results.filter(status__in=['SUBMITTED', 'TIMED_OUT']))

    def average_score(self):
        results = self.user.results.filter(status__in=['SUBMITTED', 'TIMED_OUT'])
        if not results.exists():
            return 0
        return round(sum(r.percentage() for r in results) / results.count(), 1)


# ──────────────────────────────────────────────────────────────────────────────
# Test
# ──────────────────────────────────────────────────────────────────────────────

class Test(models.Model):
    """A mock test that contains multiple subjects."""
    title            = models.CharField(max_length=200)
    description      = models.TextField(blank=True)
    duration_minutes = models.PositiveIntegerField(default=90)
    is_active        = models.BooleanField(default=True)
    order            = models.PositiveIntegerField(default=0)
    created_at       = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'created_at']

    def __str__(self):
        return self.title

    def total_questions(self):
        return sum(s.questions.count() for s in self.subjects.all())

    def total_marks(self):
        return sum(
            q.marks
            for s in self.subjects.all()
            for q in s.questions.all()
        )


# ──────────────────────────────────────────────────────────────────────────────
# Subject
# ──────────────────────────────────────────────────────────────────────────────

class Subject(models.Model):
    """A subject section (e.g. Mathematical Reasoning) inside a Test."""

    SUBJECT_CHOICES = [
        ('MATH',      'Mathematical Reasoning'),
        ('APTITUDE',  'Aptitude'),
        ('ENGLISH',   'English'),
        ('COMPUTER',  'Computer'),
        ('OTHER',     'Other'),
    ]

    test           = models.ForeignKey(Test, on_delete=models.CASCADE, related_name='subjects')
    name           = models.CharField(max_length=100)
    subject_type   = models.CharField(max_length=20, choices=SUBJECT_CHOICES, default='MATH')
    question_limit = models.PositiveIntegerField(default=30, help_text='Expected / max questions in this subject')
    order          = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"{self.test.title} › {self.name}"


# ──────────────────────────────────────────────────────────────────────────────
# Question
# ──────────────────────────────────────────────────────────────────────────────

class Question(models.Model):
    """A single MCQ question inside a Subject."""
    subject         = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='questions')
    text            = models.TextField()
    explanation     = models.TextField(blank=True, help_text='Shown after submission (optional)')
    marks           = models.PositiveIntegerField(default=1)
    negative_marks  = models.FloatField(default=0.0, help_text='Deducted for wrong answer')
    order           = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f"Q{self.order}: {self.text[:80]}"

    def correct_option(self):
        return self.options.filter(is_correct=True).first()


# ──────────────────────────────────────────────────────────────────────────────
# Option
# ──────────────────────────────────────────────────────────────────────────────

class Option(models.Model):
    """One answer choice for a Question. Exactly one per Question should have is_correct=True."""
    question   = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='options')
    text       = models.CharField(max_length=600)
    is_correct = models.BooleanField(default=False)
    order      = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order']

    def __str__(self):
        mark = '✓' if self.is_correct else '✗'
        return f"[{mark}] {self.text[:60]}"


# ──────────────────────────────────────────────────────────────────────────────
# Result
# ──────────────────────────────────────────────────────────────────────────────

class Result(models.Model):
    """One test attempt by a student."""

    STATUS_CHOICES = [
        ('IN_PROGRESS', 'In Progress'),
        ('SUBMITTED',   'Submitted'),
        ('TIMED_OUT',   'Timed Out'),
    ]

    user                = models.ForeignKey(User, on_delete=models.CASCADE, related_name='results')
    test                = models.ForeignKey(Test, on_delete=models.CASCADE, related_name='results')
    started_at          = models.DateTimeField(auto_now_add=True)
    submitted_at        = models.DateTimeField(null=True, blank=True)
    status              = models.CharField(max_length=20, choices=STATUS_CHOICES, default='IN_PROGRESS')

    # computed after submission
    total_questions     = models.PositiveIntegerField(default=0)
    attempted_questions = models.PositiveIntegerField(default=0)
    skipped_questions   = models.PositiveIntegerField(default=0)
    correct_answers     = models.PositiveIntegerField(default=0)
    wrong_answers       = models.PositiveIntegerField(default=0)
    score               = models.FloatField(default=0.0)
    max_score           = models.FloatField(default=0.0)

    # JSON blobs saved during the test for resume/anti-cheat
    responses_json    = models.TextField(default='{}')   # {str(q_id): str(opt_id)}
    review_later_json = models.TextField(default='[]')   # [q_id, ...]

    class Meta:
        ordering = ['-started_at']

    def __str__(self):
        return f"{self.user.username} — {self.test.title} ({self.status})"

    def percentage(self):
        if self.max_score == 0:
            return 0.0
        return round((self.score / self.max_score) * 100, 1)

    def time_taken_display(self):
        if self.submitted_at:
            delta = self.submitted_at - self.started_at
            m = int(delta.total_seconds() // 60)
            s = int(delta.total_seconds() % 60)
            return f"{m}m {s}s"
        return '—'

    def grade(self):
        p = self.percentage()
        if p >= 75: return 'A'
        if p >= 60: return 'B'
        if p >= 45: return 'C'
        if p >= 33: return 'D'
        return 'F'


# ──────────────────────────────────────────────────────────────────────────────
# QuestionAttempt
# ──────────────────────────────────────────────────────────────────────────────

class QuestionAttempt(models.Model):
    """Records which option a student chose for a specific question."""
    result          = models.ForeignKey(Result, on_delete=models.CASCADE, related_name='attempts')
    question        = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_option = models.ForeignKey(Option, on_delete=models.SET_NULL, null=True, blank=True)
    is_correct      = models.BooleanField(default=False)
    is_skipped      = models.BooleanField(default=True)
    marked_review   = models.BooleanField(default=False)

    class Meta:
        unique_together = ['result', 'question']

    def __str__(self):
        status = 'Skipped' if self.is_skipped else ('✓' if self.is_correct else '✗')
        return f"{self.result.user.username} Q{self.question.order} [{status}]"
