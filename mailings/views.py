from django.views.generic import ListView, CreateView, UpdateView, DeleteView, TemplateView
from django.urls import reverse_lazy
from django.utils import timezone
from django.core.mail import send_mail
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.decorators import login_required
from django.conf import settings
from .models import Client, Message, Mailing, MailingAttempt
from django.views.decorators.cache import cache_page
from django.utils.decorators import method_decorator


# ===== КЛИЕНТЫ =====

class ClientListView(LoginRequiredMixin, ListView):
    model = Client
    template_name = 'mailings/client_list.html'
    context_object_name = 'clients'

    def get_queryset(self):
        user = self.request.user
        if user.groups.filter(name='Менеджеры').exists():
            return Client.objects.all()
        return Client.objects.filter(owner=user)


class ClientCreateView(LoginRequiredMixin, CreateView):
    model = Client
    template_name = 'mailings/client_form.html'
    fields = ['email', 'full_name', 'comment']
    success_url = reverse_lazy('client_list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Добавить клиента'
        return context


class ClientUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Client
    template_name = 'mailings/client_form.html'
    fields = ['email', 'full_name', 'comment']
    success_url = reverse_lazy('client_list')

    def test_func(self):
        client = self.get_object()
        return self.request.user == client.owner

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Редактировать клиента'
        return context


class ClientDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Client
    template_name = 'mailings/client_confirm_delete.html'
    success_url = reverse_lazy('client_list')

    def test_func(self):
        client = self.get_object()
        return self.request.user == client.owner


# ===== СООБЩЕНИЯ =====

class MessageListView(LoginRequiredMixin, ListView):
    model = Message
    template_name = 'mailings/message_list.html'
    context_object_name = 'messages'


class MessageCreateView(LoginRequiredMixin, CreateView):
    model = Message
    template_name = 'mailings/message_form.html'
    fields = ['subject', 'body']
    success_url = reverse_lazy('message_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Добавить сообщение'
        return context


class MessageUpdateView(LoginRequiredMixin, UpdateView):
    model = Message
    template_name = 'mailings/message_form.html'
    fields = ['subject', 'body']
    success_url = reverse_lazy('message_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Редактировать сообщение'
        return context


class MessageDeleteView(LoginRequiredMixin, DeleteView):
    model = Message
    template_name = 'mailings/message_confirm_delete.html'
    success_url = reverse_lazy('message_list')


# ===== РАССЫЛКИ =====

class MailingListView(LoginRequiredMixin, ListView):
    model = Mailing
    template_name = 'mailings/mailing_list.html'
    context_object_name = 'mailings'

    def get_queryset(self):
        user = self.request.user
        if user.groups.filter(name='Менеджеры').exists():
            return Mailing.objects.all()
        return Mailing.objects.filter(owner=user)


class MailingCreateView(LoginRequiredMixin, CreateView):
    model = Mailing
    template_name = 'mailings/mailing_form.html'
    fields = ['start_time', 'end_time', 'message', 'recipients']
    success_url = reverse_lazy('mailing_list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Добавить рассылку'
        return context


class MailingUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Mailing
    template_name = 'mailings/mailing_form.html'
    fields = ['start_time', 'end_time', 'message', 'recipients']
    success_url = reverse_lazy('mailing_list')

    def test_func(self):
        mailing = self.get_object()
        return self.request.user == mailing.owner

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Редактировать рассылку'
        return context


class MailingDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Mailing
    template_name = 'mailings/mailing_confirm_delete.html'
    success_url = reverse_lazy('mailing_list')

    def test_func(self):
        mailing = self.get_object()
        return self.request.user == mailing.owner


@login_required
def send_mailing(request, pk):
    mailing = get_object_or_404(Mailing, pk=pk)
    now = timezone.now()

    if not (mailing.start_time <= now <= mailing.end_time):
        messages.error(request, 'Рассылка не активна в данный момент!')
        return redirect('mailing_list')

    attempts = []
    for client in mailing.recipients.all():
        try:
            send_mail(
                subject=mailing.message.subject,
                message=mailing.message.body,
                from_email=settings.EMAIL_HOST_USER,
                recipient_list=[client.email],
            )
            attempts.append(MailingAttempt(
                status=MailingAttempt.STATUS_SUCCESS,
                server_response='Успешно отправлено',
                mailing=mailing,
            ))
        except Exception as e:
            attempts.append(MailingAttempt(
                status=MailingAttempt.STATUS_FAILED,
                server_response=str(e),
                mailing=mailing,
            ))

    MailingAttempt.objects.bulk_create(attempts)
    messages.success(request, 'Рассылка выполнена!')
    return redirect('mailing_list')


# ===== ГЛАВНАЯ СТРАНИЦА =====

class HomeView(TemplateView):
    template_name = 'mailings/home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        now = timezone.now()
        context['total_mailings'] = Mailing.objects.count()
        context['active_mailings'] = len([
            m for m in Mailing.objects.all()
            if m.start_time <= now <= m.end_time
        ])
        context['total_clients'] = Client.objects.count()
        return context

# ===== СТАТИСТИКА =====

@method_decorator(cache_page(60), name='dispatch')
class StatsView(LoginRequiredMixin, TemplateView):
    template_name = 'mailings/stats.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        attempts = MailingAttempt.objects.filter(mailing__owner=user)
        context['attempts'] = attempts
        context['success_count'] = attempts.filter(status=MailingAttempt.STATUS_SUCCESS).count()
        context['failed_count'] = attempts.filter(status=MailingAttempt.STATUS_FAILED).count()
        context['total_count'] = attempts.count()
        return context