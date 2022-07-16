install:
	pip3 install -r requirements.txt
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
token:
	python3 manage.py drf_create_token  sarahjaneb@
