from django.apps import AppConfig
from django.db.models.signals import post_migrate


class AccountsConfig(AppConfig):
    name = "accounts"

    def ready(self):
        from .roles import create_groups

        post_migrate.connect(lambda **kw: create_groups(), dispatch_uid="accounts-create-groups",
                             weak=False)
