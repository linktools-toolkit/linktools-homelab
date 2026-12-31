#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import base64
import secrets
from typing import Iterable

from linktools.core import ConfigField, LazyProvider, ConfigRef
from linktools.decorator import cached_property
from linktools.cntr import BaseContainer, Integrations
from linktools.cntr.ext import Nginx, Flare, load_port_url, endpoint


class Container(BaseContainer):

    @property
    def dependencies(self) -> Iterable[str]:
        return ["nginx"]

    @cached_property
    def fields(self):
        return dict(
            MULTICA_TAG="latest",
            MULTICA_DOMAIN=Nginx.domain(self, "multica"),
            MULTICA_FRONTEND_PORT=ConfigField(cast=int, default=0),
            MULTICA_BACKEND_PORT=ConfigField(cast=int, default=0),
            MULTICA_JWT_SECRET=ConfigField(secret=True, provider=LazyProvider(lambda r: secrets.token_hex(32), cached=True)),
            MULTICA_DB_PASSWORD=ConfigField(secret=True, provider=LazyProvider(lambda r: secrets.token_hex(24), cached=True)),
            MULTICA_VCS_SECRET_KEY=ConfigField(secret=True, provider=LazyProvider(
                lambda r: base64.b64encode(secrets.token_bytes(32)).decode(), cached=True,
            )),
            MULTICA_LARK_SECRET_KEY=ConfigField(secret=True, provider=LazyProvider(
                lambda r: base64.b64encode(secrets.token_bytes(32)).decode(), cached=True,
            )),
            MULTICA_SLACK_SECRET_KEY=ConfigField(secret=True, provider=LazyProvider(
                lambda r: base64.b64encode(secrets.token_bytes(32)).decode(), cached=True,
            )),
            MULTICA_DINGTALK_SECRET_KEY=ConfigField(secret=True, provider=LazyProvider(
                lambda r: base64.b64encode(secrets.token_bytes(32)).decode(), cached=True,
            )),
            MULTICA_WECOM_SECRET_KEY=ConfigField(secret=True, provider=LazyProvider(
                lambda r: base64.b64encode(secrets.token_bytes(32)).decode(), cached=True,
            )),
            MULTICA_TELEGRAM_SECRET_KEY=ConfigField(secret=True, provider=LazyProvider(
                lambda r: base64.b64encode(secrets.token_bytes(32)).decode(), cached=True,
            )),
            MULTICA_ALLOW_SIGNUP=ConfigField(cast=bool, default=True),
            MULTICA_ALLOWED_EMAILS="",
            MULTICA_ALLOWED_EMAIL_DOMAINS="",
            MULTICA_RESEND_API_KEY=ConfigField(default="", secret=True),
            MULTICA_RESEND_FROM_EMAIL="noreply@multica.ai",
            MULTICA_GOOGLE_CLIENT_ID="",
            MULTICA_GOOGLE_CLIENT_SECRET=ConfigField(default="", secret=True),
            MULTICA_GITHUB_APP_SLUG="",
            MULTICA_GITHUB_WEBHOOK_SECRET=ConfigField(secret=True, provider=LazyProvider(
                lambda r: secrets.token_hex(32), cached=True,
            )),
            MULTICA_GITHUB_APP_ID="",
            MULTICA_GITHUB_APP_PRIVATE_KEY=ConfigField(default="", secret=True),
            MULTICA_SMTP_HOST="",
            MULTICA_SMTP_PORT="25",
            MULTICA_SMTP_USERNAME="",
            MULTICA_SMTP_PASSWORD=ConfigField(default="", secret=True),
            MULTICA_SMTP_FROM_EMAIL="",
            MULTICA_SMTP_TLS="starttls",
            MULTICA_SERVER_ENV=ConfigField(cast="json", default={}, secret=True, validator=lambda value: isinstance(value, dict)),
        )

    @cached_property
    def integrations(self) -> Integrations:
        return endpoint(
            self,
            domain=ConfigRef("MULTICA_DOMAIN"),
            template=self.get_source_path("nginx.conf"),
            waf=False,
            auth=None,
            extensions=[
                Flare.links(
                    Flare.public(),
                    Flare.container(
                        url=load_port_url(
                            ConfigRef("MULTICA_FRONTEND_PORT"), https=False
                        ),
                    ),
                    Flare.container(
                        name="Multica API",
                        url=load_port_url(
                            ConfigRef("MULTICA_BACKEND_PORT"), https=False
                        ),
                        desc="AI Agent Team API",
                    ),
                    name="Multica",
                    icon="robot",
                    desc="AI Agent Team Platform",
                ),
            ],
        )
