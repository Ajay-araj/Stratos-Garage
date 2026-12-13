import importlib
import os
import runpy
import subprocess
import sys
from pathlib import Path

DB = 'postgres://u:p@localhost:5432/x'


def _load_production_settings(**env):
    """Import the settings in a clean process, the way gunicorn does."""
    result = subprocess.run(
        [sys.executable, '-c',
         'import Stratosgarage.settings as s; print(s.DEBUG, s.SECURE_SSL_REDIRECT, s.ALLOWED_HOSTS)'],
        cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
        env={**os.environ, 'DJANGO_ENV': 'production', 'ALLOWED_HOSTS': '', 'SECURE_SSL_REDIRECT': 'True', **env},
    )
    return result.returncode, result.stdout + result.stderr


def test_settings_package_selects_production_when_requested():
    code, out = _load_production_settings(SECRET_KEY='x' * 60, DATABASE_URL=DB, RENDER_EXTERNAL_HOSTNAME='demo.onrender.com')
    assert code == 0, out
    assert "False True ['api.stratosgarage.com', 'demo.onrender.com']" in out


def test_production_refuses_a_missing_secret_key():
    code, out = _load_production_settings(SECRET_KEY='', DATABASE_URL=DB)
    assert code != 0
    assert 'SECRET_KEY is missing' in out


def test_settings_package_selects_development_by_default(monkeypatch):
    monkeypatch.delenv('DJANGO_ENV', raising=False)
    import Stratosgarage.settings as settings_module
    importlib.reload(settings_module)

    assert settings_module.DEBUG is True


def test_gunicorn_config_uses_render_port_and_single_lightweight_worker(monkeypatch):
    monkeypatch.setenv('PORT', '10000')
    config = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'gunicorn.conf.py'))

    assert config['bind'] == '0.0.0.0:10000'
    assert config['workers'] == 1
    assert config['worker_class'] == 'gthread'
    assert config['threads'] == 2
    assert config['worker_tmp_dir'] == '/tmp'
    assert config['control_socket_disable'] is True


def test_gunicorn_config_uses_local_port_fallback(monkeypatch):
    monkeypatch.delenv('PORT', raising=False)
    config = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'gunicorn.conf.py'))

    assert config['bind'] == '0.0.0.0:8000'
