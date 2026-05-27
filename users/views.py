import secrets
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.core.mail import send_mail
from django.shortcuts import render, redirect
from django.urls import reverse
from django.conf import settings
from .models import User
from .forms import UserRegisterForm
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def register(request):
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = False
            token = secrets.token_hex(16)
            user.token = token
            user.save()

            confirm_url = request.build_absolute_uri(
                reverse('email_confirm', args=[token])
            )
            send_mail(
                subject='Подтверждение email',
                message=f'Перейдите по ссылке для подтверждения: {confirm_url}',
                from_email=settings.EMAIL_HOST_USER,
                recipient_list=[user.email],
            )
            return render(request, 'users/email_confirm.html', {'email': user.email})
    else:
        form = UserRegisterForm()
    return render(request, 'users/register.html', {'form': form})


def confirm_email(request, token):
    try:
        user = User.objects.get(token=token)
        user.is_active = True
        user.is_email_verified = True
        user.token = ''
        user.save()
        return render(request, 'users/email_confirmed.html')
    except User.DoesNotExist:
        return render(request, 'users/email_confirmed.html')


def user_login(request):
    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('home')
    else:
        form = AuthenticationForm()
    return render(request, 'users/login.html', {'form': form})


def user_logout(request):
    logout(request)
    return redirect('home')

@login_required
def user_list(request):
    if not request.user.groups.filter(name='Менеджеры').exists() and not request.user.is_superuser:
        raise PermissionDenied
    users = User.objects.all()
    return render(request, 'users/user_list.html', {'users': users})


@login_required
def toggle_block(request, pk):
    if not request.user.groups.filter(name='Менеджеры').exists() and not request.user.is_superuser:
        raise PermissionDenied
    user = User.objects.get(pk=pk)
    if not user.is_superuser:
        user.is_active = not user.is_active
        user.save()
    return redirect('user_list')