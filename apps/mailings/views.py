from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.core.cache import cache
from django.core.paginator import Paginator
from django.utils import timezone
from django.views.decorators.cache import cache_page, cache_control
from django.views.decorators.vary import vary_on_cookie
from .models import Recipient, Message, Mailing, MailingAttempt
from .forms import RecipientForm, MessageForm, MailingForm
from .services import send_mailing, get_mailing_stats


def is_manager(user):
    """Проверка, является ли пользователь менеджером"""
    return user.is_authenticated and user.has_perm('mailings.can_disable_mailings')


@cache_page(60 * 5)
@cache_control(public=True, max_age=300)
def home(request):
    """Главная страница со статистикой"""
    stats = cache.get('home_stats')
    if not stats:
        mailings = Mailing.objects.all()
        stats = {
            'total_mailings': mailings.count(),
            'active_mailings': mailings.filter(
                start_time__lte=timezone.now(),
                end_time__gte=timezone.now(),
                status='started'
            ).count(),
            'total_recipients': Recipient.objects.count(),
        }
        cache.set('home_stats', stats, 60)

    return render(request, 'mailings/home.html', {'stats': stats})


@login_required
@vary_on_cookie
def recipient_list(request):
    """Список получателей"""
    if request.user.is_manager:
        recipients = Recipient.objects.all()
    else:
        recipients = Recipient.objects.filter(owner=request.user)

    paginator = Paginator(recipients, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'mailings/recipient_list.html', {'page_obj': page_obj})


@login_required
def recipient_create(request):
    """Создание получателя"""
    if request.method == 'POST':
        form = RecipientForm(request.POST)
        if form.is_valid():
            recipient = form.save(commit=False)
            recipient.owner = request.user
            recipient.save()
            messages.success(request, 'Получатель успешно добавлен')
            return redirect('mailings:recipient_list')
    else:
        form = RecipientForm()
    return render(request, 'mailings/recipient_form.html', {'form': form, 'title': 'Добавить получателя'})


@login_required
def recipient_update(request, pk):
    """Редактирование получателя - только владелец"""
    recipient = get_object_or_404(Recipient, pk=pk)

    # Только владелец может редактировать
    if recipient.owner != request.user:
        messages.error(request, 'Нет прав для редактирования')
        return redirect('mailings:recipient_list')

    if request.method == 'POST':
        form = RecipientForm(request.POST, instance=recipient)
        if form.is_valid():
            form.save()
            messages.success(request, 'Получатель успешно обновлен')
            return redirect('mailings:recipient_list')
    else:
        form = RecipientForm(instance=recipient)
    return render(request, 'mailings/recipient_form.html', {'form': form, 'title': 'Редактировать получателя'})


@login_required
def recipient_delete(request, pk):
    """Удаление получателя - только владелец"""
    recipient = get_object_or_404(Recipient, pk=pk)

    # Только владелец может удалять
    if recipient.owner != request.user:
        messages.error(request, 'Нет прав для удаления')
        return redirect('mailings:recipient_list')

    if request.method == 'POST':
        recipient.delete()
        messages.success(request, 'Получатель успешно удален')
        return redirect('mailings:recipient_list')
    return render(request, 'mailings/recipient_confirm_delete.html', {'object': recipient})


@login_required
@vary_on_cookie
def message_list(request):
    """Список сообщений"""
    if request.user.is_manager:
        messages_qs = Message.objects.all()
    else:
        messages_qs = Message.objects.filter(owner=request.user)

    paginator = Paginator(messages_qs, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'mailings/message_list.html', {'page_obj': page_obj})


@login_required
def message_create(request):
    """Создание сообщения"""
    if request.method == 'POST':
        form = MessageForm(request.POST)
        if form.is_valid():
            message = form.save(commit=False)
            message.owner = request.user
            message.save()
            messages.success(request, 'Сообщение успешно добавлено')
            return redirect('mailings:message_list')
    else:
        form = MessageForm()
    return render(request, 'mailings/message_form.html', {'form': form, 'title': 'Добавить сообщение'})


@login_required
def message_update(request, pk):
    """Редактирование сообщения - только владелец"""
    message = get_object_or_404(Message, pk=pk)

    # Только владелец может редактировать
    if message.owner != request.user:
        messages.error(request, 'Нет прав для редактирования')
        return redirect('mailings:message_list')

    if request.method == 'POST':
        form = MessageForm(request.POST, instance=message)
        if form.is_valid():
            form.save()
            messages.success(request, 'Сообщение успешно обновлено')
            return redirect('mailings:message_list')
    else:
        form = MessageForm(instance=message)
    return render(request, 'mailings/message_form.html', {'form': form, 'title': 'Редактировать сообщение'})


@login_required
def message_delete(request, pk):
    """Удаление сообщения - только владелец"""
    message = get_object_or_404(Message, pk=pk)

    # Только владелец может удалять
    if message.owner != request.user:
        messages.error(request, 'Нет прав для удаления')
        return redirect('mailings:message_list')

    if request.method == 'POST':
        message.delete()
        messages.success(request, 'Сообщение успешно удалено')
        return redirect('mailings:message_list')
    return render(request, 'mailings/message_confirm_delete.html', {'object': message})


@login_required
@vary_on_cookie
def mailing_list(request):
    """Список рассылок"""
    if request.user.is_manager:
        mailings = Mailing.objects.all()
    else:
        mailings = Mailing.objects.filter(owner=request.user)

    paginator = Paginator(mailings, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'mailings/mailing_list.html', {'page_obj': page_obj})


@login_required
def mailing_create(request):
    """Создание рассылки"""
    if request.method == 'POST':
        form = MailingForm(request.POST, user=request.user)
        if form.is_valid():
            mailing = form.save(commit=False)
            mailing.owner = request.user
            mailing.save()
            form.save_m2m()
            messages.success(request, 'Рассылка успешно создана')
            return redirect('mailings:mailing_list')
    else:
        form = MailingForm(user=request.user)
    return render(request, 'mailings/mailing_form.html', {'form': form, 'title': 'Создать рассылку'})


@login_required
def mailing_update(request, pk):
    """Редактирование рассылки - только владелец"""
    mailing = get_object_or_404(Mailing, pk=pk)

    # Только владелец может редактировать
    if mailing.owner != request.user:
        messages.error(request, 'Нет прав для редактирования')
        return redirect('mailings:mailing_list')

    if request.method == 'POST':
        form = MailingForm(request.POST, instance=mailing, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Рассылка успешно обновлена')
            return redirect('mailings:mailing_list')
    else:
        form = MailingForm(instance=mailing, user=request.user)
    return render(request, 'mailings/mailing_form.html', {'form': form, 'title': 'Редактировать рассылку'})


@login_required
def mailing_delete(request, pk):
    """Удаление рассылки - только владелец"""
    mailing = get_object_or_404(Mailing, pk=pk)

    # Только владелец может удалять
    if mailing.owner != request.user:
        messages.error(request, 'Нет прав для удаления')
        return redirect('mailings:mailing_list')

    if request.method == 'POST':
        mailing.delete()
        messages.success(request, 'Рассылка успешно удалена')
        return redirect('mailings:mailing_list')
    return render(request, 'mailings/mailing_confirm_delete.html', {'object': mailing})


@login_required
def mailing_send(request, pk):
    """Отправка рассылки"""
    mailing = get_object_or_404(Mailing, pk=pk)

    # Только владелец может отправлять
    if mailing.owner != request.user:
        messages.error(request, 'Нет прав для отправки')
        return redirect('mailings:mailing_list')

    result = send_mailing(mailing.id)
    messages.success(request, result)
    return redirect('mailings:mailing_list')


@login_required
@user_passes_test(is_manager)
def mailing_toggle_active(request, pk):
    """Отключение/включение рассылки - только для менеджеров"""
    mailing = get_object_or_404(Mailing, pk=pk)
    mailing.is_active = not mailing.is_active
    mailing.save()

    status = "включена" if mailing.is_active else "отключена"
    messages.success(request, f'Рассылка "{mailing.message.subject}" {status}')
    return redirect('mailings:mailing_list')


@login_required
def mailing_stats(request):
    """Статистика рассылок"""
    stats = get_mailing_stats(request.user)

    if request.user.is_manager:
        attempts = MailingAttempt.objects.all()[:50]
    else:
        mailings = Mailing.objects.filter(owner=request.user)
        attempts = MailingAttempt.objects.filter(mailing__in=mailings)[:50]

    return render(request, 'mailings/mailing_stats.html', {
        'stats': stats,
        'attempts': attempts
    })


@login_required
def mailing_attempts(request):
    """Список попыток рассылок"""
    if request.user.is_manager:
        attempts = MailingAttempt.objects.all()
    else:
        mailings = Mailing.objects.filter(owner=request.user)
        attempts = MailingAttempt.objects.filter(mailing__in=mailings)

    paginator = Paginator(attempts, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'mailings/attempt_list.html', {'page_obj': page_obj})