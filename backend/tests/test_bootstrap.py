import pytest
from django.core import mail
from django.core.management import call_command

from products.models import Category, Product


@pytest.mark.django_db
def test_bootstrap_is_repeatable(monkeypatch, settings, tmp_path, django_user_model):
    settings.MEDIA_ROOT = tmp_path
    monkeypatch.setenv('ADMIN_EMAIL', 'Owner@test.com')
    monkeypatch.setenv('ADMIN_PASSWORD', 'TestPass123!')
    call_command('bootstrap_site', '--demo')
    call_command('bootstrap_site', '--demo')

    assert Category.objects.filter(slug='riding-gear').count() == 1
    assert Product.objects.count() == 8
    owner = django_user_model.objects.get(email='owner@test.com')
    assert owner.is_superuser and owner.is_email_verified and owner.role == 'admin'


@pytest.mark.django_db
def test_contact_form_sends_email(api_client, settings):
    settings.CONTACT_EMAIL = 'shop@test.com'
    resp = api_client.post('/api/contact/', {
        'name': 'Asha <b>', 'email': 'asha@test.com', 'message': 'Is the helmet in stock?',
    })
    assert resp.status_code == 202
    assert mail.outbox[0].to == ['shop@test.com']
    assert mail.outbox[0].reply_to == ['asha@test.com']
    assert '<b>' not in mail.outbox[0].alternatives[0][0]
