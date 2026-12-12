
import json
import re
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.db import transaction

from .models import (
    StudentProfile, Test, Subject, Question,
    Option, Result, QuestionAttempt,
)


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _json(data, status=200):
    return JsonResponse(data, status=status, safe=isinstance(data, dict))


def _body(request):
    """Parse JSON request body; return {} on failure."""
    try:
        return json.loads(request.body)
    except Exception:
        return {}


def _require_auth(fn):
    def wrapper(request, *a, **kw):
        if not request.user.is_authenticated:
            return _json({'error': 'Login required'}, 401)
        return fn(request, *a, **kw)
    wrapper.__name__ = fn.__name__
    return wrapper


def _require_staff(fn):
    def wrapper(request, *a, **kw):
        if not request.user.is_authenticated or not request.user.is_staff:
            return _json({'error': 'Staff access required'}, 403)
        return fn(request, *a, **kw)
    wrapper.__name__ = fn.__name__
    return wrapper


# ── Serialisers ───────────────────────────────────────────────────────────────

def _ser_test(t):
    subjects = [
        {
            'id': s.id, 'name': s.name, 'subject_type': s.subject_type,
            'question_count': s.questions.count(), 'limit': s.question_limit,
        }
        for s in t.subjects.all()
    ]
    return {
        'id': t.id, 'title': t.title, 'description': t.description,
        'duration_minutes': t.duration_minutes, 'is_active': t.is_active,
        'total_questions': t.total_questions(), 'subjects': subjects,
        'created_at': t.created_at.strftime('%d %b %Y'),
    }


def _ser_question(q, include_correct=False):
    opts = []
    for o in q.options.all():
        od = {'id': o.id, 'text': o.text, 'order': o.order}
        if include_correct:
            od['is_correct'] = o.is_correct
        opts.append(od)
    d = {
        'id': q.id, 'text': q.text, 'marks': q.marks,
        'negative_marks': q.negative_marks, 'order': q.order,
        'subject_id': q.subject_id, 'subject_name': q.subject.name,
        'subject_type': q.subject.subject_type,
        'options': opts,
    }
    if include_correct:
        correct = q.correct_option()
        d['correct_option_id'] = correct.id if correct else None
        d['explanation'] = q.explanation
    return d


def _ser_result(r):
    return {
        'id': r.id, 'test_id': r.test_id, 'test_title': r.test.title,
        'status': r.status,
        'total_questions': r.total_questions,
        'attempted_questions': r.attempted_questions,
        'skipped_questions': r.skipped_questions,
        'correct_answers': r.correct_answers,
        'wrong_answers': r.wrong_answers,
        'score': r.score, 'max_score': r.max_score,
        'percentage': r.percentage(), 'grade': r.grade(),
        'time_taken': r.time_taken_display(),
        'started_at': r.started_at.strftime('%d %b %Y, %I:%M %p'),
        'submitted_at': r.submitted_at.strftime('%d %b %Y, %I:%M %p') if r.submitted_at else None,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Page Views
# ─────────────────────────────────────────────────────────────────────────────

def dashboard(request):
    """Home page — lists all active tests."""
    return render(request, 'exam/dashboard.html')


def exam_page(request, test_id):
    """Exam interface for a specific test."""
    test = get_object_or_404(Test, id=test_id, is_active=True)
    return render(request, 'exam/exam.html', {'test_id': test_id, 'test_title': test.title})


def profile_page(request):
    """Student profile — shows personal info and test history."""
    return render(request, 'exam/profile.html')


def custom_admin_page(request):
    """Custom admin panel page."""
    return render(request, 'exam/admin_panel.html')


# ─────────────────────────────────────────────────────────────────────────────
# Auth Endpoints
# ─────────────────────────────────────────────────────────────────────────────

@csrf_exempt
@require_http_methods(['POST'])
def auth_register(request):
    """
    Register a new student and log them in immediately.
    Body: {name, email, contact_number}
    """
    data    = _body(request)
    name    = data.get('name', '').strip()
    email   = data.get('email', '').strip().lower()
    contact = data.get('contact_number', '').strip()

    # ── Validation ────────────────────────────────────────────────────────────
    if not name or not email or not contact:
        return _json({'error': 'Name, email and contact number are all required.'}, 400)

    if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w{2,}$', email):
        return _json({'error': 'Please enter a valid email address.'}, 400)

    if not re.match(r'^[6-9]\d{9}$', contact):
        return _json({'error': 'Enter a valid 10-digit Indian mobile number (starting 6–9).'}, 400)

    if StudentProfile.objects.filter(email=email).exists():
        return _json({'error': 'An account with this email already exists. Please log in.'}, 400)

    # ── Create user ───────────────────────────────────────────────────────────
    with transaction.atomic():
        username = email.split('@')[0] + '_' + str(User.objects.count() + 1)
        user = User.objects.create_user(username=username, email=email,
                                        password='mca@cet!default', first_name=name)
        StudentProfile.objects.create(user=user, name=name, email=email, contact_number=contact)

    login(request, user)
    return _json({'success': True, 'message': f'Welcome, {name}!',
                  'user': {'id': user.id, 'name': name, 'email': email}})


@csrf_exempt
@require_http_methods(['POST'])
def auth_login(request):
    """
    Log in by email (+ optional contact verification).
    Body: {email, contact_number?}
    """
    data    = _body(request)
    email   = data.get('email', '').strip().lower()
    contact = data.get('contact_number', '').strip()

    if not email:
        return _json({'error': 'Email is required.'}, 400)

    try:
        profile = StudentProfile.objects.select_related('user').get(email=email)
    except StudentProfile.DoesNotExist:
        return _json({'error': 'No account found with this email. Please register.'}, 404)

    if contact and profile.contact_number != contact:
        return _json({'error': 'Contact number does not match our records.'}, 400)

    login(request, profile.user)
    return _json({'success': True,
                  'message': f'Welcome back, {profile.name}!',
                  'user': {'id': profile.user.id, 'name': profile.name, 'email': profile.email}})


@csrf_exempt
@require_http_methods(['POST'])
def auth_logout(request):
    logout(request)
    return _json({'success': True})


def auth_me(request):
    """Return current session user info."""
    if not request.user.is_authenticated:
        return _json({'authenticated': False})
    try:
        p = request.user.student_profile
        return _json({'authenticated': True, 'is_staff': request.user.is_staff,
                      'user': {'id': request.user.id, 'name': p.name,
                               'email': p.email, 'contact_number': p.contact_number}})
    except StudentProfile.DoesNotExist:
        if request.user.is_staff:
            return _json({'authenticated': True, 'is_staff': True,
                          'user': {'id': request.user.id,
                                   'name': request.user.get_full_name() or request.user.username,
                                   'email': request.user.email, 'contact_number': ''}})
        return _json({'authenticated': False})


# ─────────────────────────────────────────────────────────────────────────────
# Test / Question API  (data served from SQLite — no external API)
# ─────────────────────────────────────────────────────────────────────────────

def api_test_list(request):
    """Return all active tests with their subjects."""
    tests = Test.objects.filter(is_active=True).prefetch_related('subjects')
    return _json({'tests': [_ser_test(t) for t in tests]})


def api_test_detail(request, test_id):
    t = get_object_or_404(Test, id=test_id, is_active=True)
    return _json({'test': _ser_test(t)})


@_require_auth
def api_test_questions(request, test_id):
    """
    Return all questions for a test, grouped by subject.
    Also includes resume state (saved responses, review list, time_remaining).
    Data is pulled from SQLite — no external API used.
    """
    test = get_object_or_404(Test, id=test_id, is_active=True)

    # Build question list from DB
    all_q   = []
    by_subj = []
    g_order = 0
    for subj in test.subjects.all():
        qs = []
        for q in subj.questions.all():
            g_order += 1
            qd = _ser_question(q)
            qd['global_order'] = g_order
            qs.append(qd)
            all_q.append(qd)
        by_subj.append({'subject_id': subj.id, 'subject_name': subj.name,
                         'subject_type': subj.subject_type, 'questions': qs})

    # Check for existing in-progress attempt
    existing    = Result.objects.filter(user=request.user, test=test, status='IN_PROGRESS').first()
    result_id   = None
    saved_resp  = {}
    review_list = []
    time_rem    = test.duration_minutes * 60

    if existing:
        elapsed = (timezone.now() - existing.started_at).total_seconds()
        if elapsed >= test.duration_minutes * 60:
            existing.status       = 'TIMED_OUT'
            existing.submitted_at = timezone.now()
            existing.save(update_fields=['status', 'submitted_at'])
        else:
            result_id   = existing.id
            time_rem    = max(0, test.duration_minutes * 60 - int(elapsed))
            try:
                saved_resp  = json.loads(existing.responses_json)
                review_list = json.loads(existing.review_later_json)
            except Exception:
                pass

    return _json({
        'test': {'id': test.id, 'title': test.title,
                 'duration_minutes': test.duration_minutes, 'total_questions': g_order},
        'questions_by_subject': by_subj,
        'all_questions': all_q,
        'result_id': result_id,
        'saved_responses': saved_resp,
        'review_later': review_list,
        'time_remaining': time_rem,
    })


@csrf_exempt
@_require_auth
@require_http_methods(['POST'])
def api_start_test(request, test_id):
    """Create a new Result (or return existing in-progress one)."""
    test = get_object_or_404(Test, id=test_id, is_active=True)

    existing = Result.objects.filter(user=request.user, test=test, status='IN_PROGRESS').first()
    if existing:
        elapsed  = (timezone.now() - existing.started_at).total_seconds()
        time_rem = max(0, test.duration_minutes * 60 - int(elapsed))
        if time_rem == 0:
            existing.status = 'TIMED_OUT'; existing.submitted_at = timezone.now()
            existing.save(update_fields=['status', 'submitted_at'])
            existing = None
    if not existing:
        existing = Result.objects.create(
            user=request.user, test=test,
            total_questions=test.total_questions(),
            max_score=float(test.total_marks()),
        )
        time_rem = test.duration_minutes * 60

    return _json({'result_id': existing.id, 'time_remaining': time_rem,
                  'started_at': existing.started_at.isoformat()})


@csrf_exempt
@_require_auth
@require_http_methods(['POST'])
def api_save_progress(request, result_id):
    """Auto-save in-flight answers without submitting."""
    result = get_object_or_404(Result, id=result_id, user=request.user, status='IN_PROGRESS')
    data   = _body(request)
    result.responses_json    = json.dumps(data.get('responses', {}))
    result.review_later_json = json.dumps(data.get('review_later', []))
    result.save(update_fields=['responses_json', 'review_later_json'])
    return _json({'success': True})


@csrf_exempt
@_require_auth
@require_http_methods(['POST'])
def api_submit_test(request, result_id):
    """
    Final submission: calculate score, persist QuestionAttempts, update Result.
    All scoring done server-side from DB — no client-supplied answers trusted blindly.
    """
    result = get_object_or_404(Result, id=result_id, user=request.user)
    if result.status != 'IN_PROGRESS':
        return _json({'error': 'Test already submitted.', 'result': _ser_result(result)}, 400)

    data       = _body(request)
    responses  = data.get('responses', {})   # {str(q_id): str(opt_id)}
    review     = data.get('review_later', [])
    timed_out  = data.get('timed_out', False)

    result.responses_json    = json.dumps(responses)
    result.review_later_json = json.dumps(review)
    result.status            = 'TIMED_OUT' if timed_out else 'SUBMITTED'
    result.submitted_at      = timezone.now()

    # ── Score Calculation from DB ─────────────────────────────────────────────
    correct = wrong = attempted = 0
    score   = 0.0
    result.attempts.all().delete()   # clear any partial saves

    review_ids = {int(x) for x in review if str(x).isdigit()}

    for subj in result.test.subjects.prefetch_related('questions__options').all():
        for q in subj.questions.all():
            qid_str  = str(q.id)
            opt_id   = responses.get(qid_str)
            skipped  = opt_id is None
            sel_opt  = None
            is_corr  = False

            if not skipped:
                attempted += 1
                try:
                    sel_opt = Option.objects.get(id=int(opt_id), question=q)
                    is_corr = sel_opt.is_correct
                    if is_corr:
                        correct += 1
                        score   += q.marks
                    else:
                        wrong += 1
                        score -= q.negative_marks
                except Option.DoesNotExist:
                    skipped = True

            QuestionAttempt.objects.create(
                result=result, question=q, selected_option=sel_opt,
                is_correct=is_corr, is_skipped=skipped,
                marked_review=(q.id in review_ids),
            )

    result.attempted_questions = attempted
    result.skipped_questions   = result.total_questions - attempted
    result.correct_answers     = correct
    result.wrong_answers       = wrong
    result.score               = max(0.0, score)
    result.save()

    return _json({'success': True, 'result': _ser_result(result)})


@_require_auth
def api_result_list(request):
    results = Result.objects.filter(
        user=request.user, status__in=['SUBMITTED', 'TIMED_OUT']
    ).select_related('test')
    return _json({'results': [_ser_result(r) for r in results]})


@_require_auth
def api_result_detail(request, result_id):
    result = get_object_or_404(Result, id=result_id, user=request.user)
    data   = _ser_result(result)

    # Per-subject breakdown
    breakdown = []
    for subj in result.test.subjects.all():
        q_ids    = list(subj.questions.values_list('id', flat=True))
        attempts = result.attempts.filter(question_id__in=q_ids)
        total    = len(q_ids)
        att      = attempts.filter(is_skipped=False).count()
        corr     = attempts.filter(is_correct=True).count()
        breakdown.append({
            'subject_name': subj.name, 'subject_type': subj.subject_type,
            'total': total, 'attempted': att,
            'correct': corr, 'skipped': total - att,
        })
    data['subject_breakdown'] = breakdown
    return _json({'result': data})


# ─────────────────────────────────────────────────────────────────────────────
# Custom Admin API (staff only)
# ─────────────────────────────────────────────────────────────────────────────

@csrf_exempt
@require_http_methods(['GET', 'POST'])
def cadmin_tests(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return _json({'error': 'Staff access required'}, 403)

    if request.method == 'GET':
        tests = Test.objects.prefetch_related('subjects').all()
        out   = []
        for t in tests:
            d = _ser_test(t)
            d['result_count'] = t.results.filter(status__in=['SUBMITTED', 'TIMED_OUT']).count()
            out.append(d)
        return _json({'tests': out})

    data  = _body(request)
    title = data.get('title', '').strip()
    if not title:
        return _json({'error': 'Title is required'}, 400)

    with transaction.atomic():
        test = Test.objects.create(
            title=title,
            description=data.get('description', ''),
            duration_minutes=int(data.get('duration_minutes', 90)),
            order=Test.objects.count() + 1,
        )
        # Auto-create 4 standard subjects
        defaults = [
            ('Mathematical Reasoning', 'MATH',     30, 1),
            ('Aptitude',               'APTITUDE',  30, 2),
            ('English',                'ENGLISH',   20, 3),
            ('Computer',               'COMPUTER',  20, 4),
        ]
        for name, stype, limit, ord_ in defaults:
            Subject.objects.create(test=test, name=name, subject_type=stype,
                                   question_limit=limit, order=ord_)

    return _json({'success': True, 'test': _ser_test(test)}, 201)


@csrf_exempt
@require_http_methods(['PATCH', 'DELETE'])
def cadmin_test_detail(request, test_id):
    if not request.user.is_authenticated or not request.user.is_staff:
        return _json({'error': 'Staff access required'}, 403)
    test = get_object_or_404(Test, id=test_id)

    if request.method == 'DELETE':
        test.delete()
        return _json({'success': True})

    data = _body(request)
    if 'title'       in data: test.title       = data['title']
    if 'description' in data: test.description = data['description']
    if 'is_active'   in data: test.is_active   = bool(data['is_active'])
    test.save()
    return _json({'success': True, 'test': _ser_test(test)})


@csrf_exempt
@require_http_methods(['POST'])
def cadmin_add_subject(request, test_id):
    if not request.user.is_authenticated or not request.user.is_staff:
        return _json({'error': 'Staff access required'}, 403)
    test = get_object_or_404(Test, id=test_id)
    data = _body(request)
    name = data.get('name', '').strip()
    if not name:
        return _json({'error': 'Subject name required'}, 400)
    subj = Subject.objects.create(
        test=test, name=name,
        subject_type=data.get('subject_type', 'OTHER'),
        question_limit=int(data.get('question_limit', 30)),
        order=test.subjects.count() + 1,
    )
    return _json({'success': True, 'subject': {
        'id': subj.id, 'name': subj.name, 'subject_type': subj.subject_type,
    }}, 201)


@csrf_exempt
@require_http_methods(['DELETE'])
def cadmin_delete_subject(request, subject_id):
    if not request.user.is_authenticated or not request.user.is_staff:
        return _json({'error': 'Staff access required'}, 403)
    get_object_or_404(Subject, id=subject_id).delete()
    return _json({'success': True})


@csrf_exempt
@require_http_methods(['GET', 'POST'])
def cadmin_questions(request, subject_id):
    if not request.user.is_authenticated or not request.user.is_staff:
        return _json({'error': 'Staff access required'}, 403)
    subj = get_object_or_404(Subject, id=subject_id)

    if request.method == 'GET':
        qs = [_ser_question(q, include_correct=True) for q in subj.questions.all()]
        return _json({'questions': qs, 'subject': {
            'id': subj.id, 'name': subj.name, 'test_title': subj.test.title,
        }})

    data = _body(request)
    text = data.get('text', '').strip()
    opts = data.get('options', [])
    if not text:
        return _json({'error': 'Question text required'}, 400)
    if len(opts) < 2:
        return _json({'error': 'At least 2 options required'}, 400)
    if not any(o.get('is_correct') for o in opts):
        return _json({'error': 'Mark at least one option as correct'}, 400)

    with transaction.atomic():
        q = Question.objects.create(
            subject=subj, text=text,
            explanation=data.get('explanation', ''),
            marks=int(data.get('marks', 1)),
            negative_marks=float(data.get('negative_marks', 0)),
            order=subj.questions.count() + 1,
        )
        for i, o in enumerate(opts):
            Option.objects.create(question=q, text=o.get('text', '').strip(),
                                  is_correct=bool(o.get('is_correct', False)), order=i + 1)

    return _json({'success': True, 'question': _ser_question(q, include_correct=True)}, 201)


@csrf_exempt
@require_http_methods(['DELETE'])
def cadmin_delete_question(request, question_id):
    if not request.user.is_authenticated or not request.user.is_staff:
        return _json({'error': 'Staff access required'}, 403)
    get_object_or_404(Question, id=question_id).delete()
    return _json({'success': True})


def cadmin_stats(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return _json({'error': 'Staff access required'}, 403)
    return _json({
        'total_tests':     Test.objects.count(),
        'active_tests':    Test.objects.filter(is_active=True).count(),
        'total_students':  StudentProfile.objects.count(),
        'total_questions': Question.objects.count(),
        'total_attempts':  Result.objects.filter(status__in=['SUBMITTED', 'TIMED_OUT']).count(),
    })

# show results
@_require_auth
def api_result_answers(request, result_id):
    """
    Return all questions with correct answers for a specific result.
    Also includes student's selected answer.
    """

    result = get_object_or_404(Result, id=result_id, user=request.user)

    questions_data = []

    # Get all attempts (student answers)
    attempts_map = {
        a.question_id: a
        for a in result.attempts.select_related('selected_option').all()
    }

    # Loop all questions in test
    for subj in result.test.subjects.prefetch_related('questions__options').all():
        for q in subj.questions.all():

            options = []
            for opt in q.options.all():
                options.append({
                    "id": opt.id,
                    "text": opt.text,
                    "is_correct": opt.is_correct
                })

            attempt = attempts_map.get(q.id)

            questions_data.append({
                "question_id": q.id,
                "question": q.text,
                "options": options,
                "correct_option_id": q.correct_option().id if q.correct_option() else None,
                "selected_option_id": attempt.selected_option.id if attempt and attempt.selected_option else None,
                "is_correct": attempt.is_correct if attempt else False
            })

    return _json({
        "result_id": result.id,
        "test_title": result.test.title,
        "questions": questions_data
    })