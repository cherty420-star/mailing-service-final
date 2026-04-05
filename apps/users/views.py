from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.conf import settings
from .forms import UserRegistrationForm, UserProfileForm

User = get_user_model()


def is_manager(user):
    """Проверка, является ли пользователь менеджером"""
    return user.is_authenticated and user.has_perm('users.can_block_users')


def register(request):
    """Регистрация с подтверждением email"""
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = False
            user.save()

            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            verification_url = request.build_absolute_uri(
                f'/users/verify/{uid}/{token}/'
            )

            try:
                send_mail(
                    subject='Подтверждение регистрации',
                    message=f'Для подтверждения регистрации перейдите по ссылке: {verification_url}',
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                )
                messages.success(
                    request,
                    'На ваш email отправлена ссылка для подтверждения регистрации'
                )
            except Exception as e:
                messages.error(
                    request,
                    'Ошибка при отправке письма. Пожалуйста, попробуйте позже.'
                )
                user.delete()
                return redirect('users:register')

            return redirect('users:login')
    else:
        form = UserRegistrationForm()
    return render(request, 'users/register.html', {'form': form})


def verify_email(request, uidb64, token):
    """Подтверждение email при регистрации"""
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user and default_token_generator.check_token(user, token):
        user.is_active = True
        user.save()
        messages.success(request, 'Email успешно подтвержден! Теперь вы можете войти.')
        return redirect('users:login')
    else:
        messages.error(request, 'Ссылка подтверждения недействительна или устарела.')
        return redirect('users:register')


def user_login(request):
    """Вход в систему"""
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        user = authenticate(request, username=email, password=password)
        if user is not None:
            if user.is_active:
                login(request, user)
                messages.success(request, 'Добро пожаловать!')
                return redirect('mailings:home')
            else:
                messages.error(request, 'Ваш аккаунт не активирован. Проверьте почту.')
        else:
            messages.error(request, 'Неверный email или пароль')
    return render(request, 'users/login.html')


def user_logout(request):
    """Выход из системы"""
    logout(request)
    messages.info(request, 'Вы вышли из системы')
    return redirect('mailings:home')


@login_required
def profile(request):
    """Профиль пользователя"""
    if request.method == 'POST':
        form = UserProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Профиль успешно обновлен')
            return redirect('users:profile')
    else:
        form = UserProfileForm(instance=request.user)
    return render(request, 'users/profile.html', {'form': form})


@login_required
@user_passes_test(is_manager)
def user_list(request):
    """Список пользователей для менеджера"""
    users = User.objects.all().order_by('email')
    return render(request, 'users/user_list.html', {'users': users})


@login_required
@user_passes_test(is_manager)
def user_toggle_active(request, pk):
    """Блокировка/разблокировка пользователя для менеджера"""
    target_user = get_object_or_404(User, pk=pk)

    if target_user == request.user:
        messages.error(request, 'Нельзя заблокировать самого себя')
        return redirect('users:user_list')

    if target_user.is_superuser:
        messages.error(request, 'Нельзя заблокировать суперпользователя')
        return redirect('users:user_list')

    target_user.is_active = not target_user.is_active
    target_user.save()

    status = "заблокирован" if not target_user.is_active else "разблокирован"
    messages.success(request, f'Пользователь {target_user.email} {status}')
    return redirect('users:user_list')