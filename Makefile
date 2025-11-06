install:
	pip3 install -r requirements/base.txt
migrations:
	python3 manage.py makemigrations
migrate:
	python manage.py migrate_schemas --shared
superuser:
	python manage.py create_tenant_superuser
collectstatic:
	python manage.py collectstatic_schemas --schema=public
serve:
	python3 manage.py runserver --insecure
dramatiq:
	python3 manage.py rundramatiq
aps:
	python3 manage.py runapscheduler
celery_worker:
 	celery -A config.settings.celery worker --loglevel=info -E
# 	Mac command
# 	celery -A config worker --pool=gevent --concurrency=10 --loglevel=INFO
celery_beat:
	celery -A config.settings.celery beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler
order_management:
	python3 manage.py connect --connection=order_management || (sleep 60s && false)
market_data:
	python3 manage.py connect --connection=market_data || (sleep 60s && false)
token:
	python3 manage.py drf_create_token  makokskraal_t
shell:
	python3 manage.py shell
