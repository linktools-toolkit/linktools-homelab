#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
@author  : Hu Ji
@file    : deploy.py 
@time    : 2023/05/21
@site    :  
@software: PyCharm 

              ,----------------,              ,---------,
         ,-----------------------,          ,"        ,"|
       ,"                      ,"|        ,"        ,"  |
      +-----------------------+  |      ,"        ,"    |
      |  .-----------------.  |  |     +---------+      |
      |  |                 |  |  |     | -==----'|      |
      |  | $ sudo rm -rf / |  |  |     |         |      |
      |  |                 |  |  |/----|`---=    |      |
      |  |                 |  |  |   ,/|==== ooo |      ;
      |  |                 |  |  |  // |(((( [33]|    ,"
      |  `-----------------'  |," .;'| |((((     |  ,"
      +-----------------------+  ;;  | |         |,"
         /_)______________(_/  //'   | +---------+
    ___________________________/___  `,
   /  oooooooooooooooo  .o.  oooo /,   `,"-----------
  / ==ooooooooooooooo==.o.  ooo= //   ,``--{)B     ,"
 /_==__==========__==_ooo__ooo=_/'   /___________,"
"""
import json
import re
import shutil
from typing import Iterable
from urllib.parse import urlsplit

from linktools import utils
from linktools.cli import subcommand
from linktools.core import Config, ConfigField, ConfigFormat, ConfigLazy, ConfigRef, LazyProvider
from linktools.decorator import cached_property
from linktools.cntr import BaseContainer, Integrations
from linktools.cntr.ext import Nginx, ResolvedSite, endpoint, Flare, load_port_url, load_nginx_url
from linktools.rich import prompt
from linktools.runtime import lazy_load


class Container(BaseContainer):

    @property
    def dependencies(self) -> Iterable[str]:
        return ["nginx", "coder", "ai"]

    @cached_property
    def environment(self) -> "dict[str, str]":
        """Add-on environment variables (NAME -> value)."""
        return {}

    @cached_property
    def volumes(self) -> "dict[str, str | dict[str, str | bool]]":
        """Add-on volumes (container path -> source).

        The source is either a plain host-path string, or a dict with a
        ``source`` key plus mount options, e.g. ``{"source": path,
        "read_only": True}``.
        """
        return {}

    @cached_property
    def ports(self) -> "dict[int, int]":
        """Add-on port mappings (host port -> container port)."""
        return {}

    @cached_property
    def fields(self):
        return dict(
            VSCODE_TAG="latest",
            VSCODE_DOMAIN=Nginx.domain(self),
            VSCODE_PORT=ConfigField(cast=int, default=0),
            VSCODE_PASSWORD=ConfigField(secret=True, provider=LazyProvider(
                lambda r: prompt("VSCODE_PASSWORD") if not r.get("NGINX_AUTH_ENABLED") else "",
                cached=True,
            )),
        )

    @cached_property
    def integrations(self) -> Integrations:
        def proxy_domain(config: Config) -> str:
            if not config.get("NGINX_WILDCARD_DOMAIN_ENABLED", type=bool):
                return ""
            domain = config.get("VSCODE_DOMAIN")
            return r"~^(?<proxy_port>\d+)\." + re.escape(domain) + "$" if domain else ""

        domain = ConfigRef("VSCODE_DOMAIN")
        return [
            endpoint(
                self,
                domain=domain,
                proxy="http://code-server:8080",
                auth=Nginx.Auth(bypass=(r"\.(css|js)$",)),
                extensions=[
                    Flare.links(
                        Flare.public(),
                        Flare.container(
                            url=load_port_url(ConfigRef("VSCODE_PORT"), https=False),
                        ),
                        name="VS Code",
                        icon="microsoftVisualStudioCode",
                        desc="在线vscode",
                    ),
                ],
            ),
            endpoint(
                self,
                domain=ConfigLazy(proxy_domain),
                template=self.get_source_path("proxy.conf"),
                template_vars={"client_max_body_size": "10240m"},
                cert_domains=(ConfigFormat("*.{domain}", domain=domain),),
            ),
        ]

    @property
    def public_domains(self):
        url = self.config.resolve(load_nginx_url(ResolvedSite.find(self, self.integrations[0])))
        if not url:
            return []
        parsed = urlsplit(url)
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        return [parsed.hostname, f"{parsed.hostname}:{port}"]

    @cached_property
    def proxy_url(self):
        def make_url():
            if "nginx" not in self.manager.integration_snapshot:
                return ""
            site = self.config.resolve(ResolvedSite.find(self, self.integrations[1]))
            if not site.enabled:
                return ""
            domain = self.get_config("VSCODE_DOMAIN")
            https = site.https
            return utils.make_url(
                "https" if https else "http",
                "{{port}}." + domain,
                self.get_config("NGINX_HTTPS_PORT" if https else "NGINX_HTTP_PORT"),
            )

        return lazy_load(make_url)

    @subcommand("install", help="install modules into the running container")
    def on_exec_install(self):
        # self.logger.info("Install cc-switch-cli to `code-server`")
        # self.manager.runtime.create_docker_process(
        #     "exec", "-it", self.get_service_name("code-server"),
        #     "sh", "-c", "curl -fsSL https://github.com/SaladDay/cc-switch-cli/releases/latest/download/install.sh | bash",
        # ).check_call()
        # self.manager.runtime.create_docker_process(
        #     "exec", "-it", self.get_service_name("code-server"),
        #     "cc-switch", "completions", "install", "--activate", "--shell", "bash"
        # ).check_call()

        extensions = (
            "yzhang.markdown-all-in-one",
            "shd101wyy.markdown-preview-enhanced",
            "bierner.markdown-mermaid",
            "ms-vscode.live-server",
            "Anthropic.claude-code",
            "openai.chatgpt",
            # "google.geminicodeassist",
        )
        for extension in extensions:
            self.logger.info(f"Install {extension} to `code-server`")
            self.manager.runtime.create_docker_process(
                "exec", "-it", self.get_service_name(key="code-server"),
                "code-server", "--install-extension", extension,
            ).check_call()

        settings_path = self.get_app_path("home/.local/share/code-server/User/settings.json")
        if settings_path.exists():
            settings = {}
            try:
                settings = json.loads(settings_path.read_text(encoding="utf-8"))
            except ValueError:
                settings = {}
            def merge_setting(key, value):
                original = settings.get(key)
                if isinstance(original, dict) and isinstance(value, dict):
                    for item_key, item_value in value.items():
                        original.setdefault(item_key, item_value)
                elif original is None or not str(original):
                    settings[key] = value
            merge_setting("python.venvPath", "/workspace")
            merge_setting("python.pythonPath",  "/workspace/.venv/bin/python")
            merge_setting("python.defaultInterpreterPath",  "/workspace/.venv/bin/python")
            merge_setting("claudeCode.preferredLocation",  "sidebar")
            merge_setting("claudeCode.allowDangerouslySkipPermissions", True)
            merge_setting("markdown-preview-enhanced.enablePreviewZenMode",  True)
            merge_setting("markdown-preview-enhanced.chromePath",  "/usr/bin/google-chrome-stable")
            merge_setting("remote.extensionKind", {"openai.codex-audio": ["workspace"]})
            settings_path.write_text(
                json.dumps(settings, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

    @classmethod
    def _parse_extension_dir(cls, name: str):
        match = re.match(r"^(.+)-(\d+(?:[.\-+][0-9A-Za-z]+)*)$", name)
        if not match:
            return None
        return match.group(1), match.group(2)

    @classmethod
    def _extension_version_key(cls, version: str):
        key = []
        for part in re.split(r"([0-9]+)", version):
            if not part:
                continue
            if part.isdigit():
                key.append((1, int(part)))
            else:
                key.append((0, part))
        return key

    @subcommand("clean", help="clean old code-server extensions")
    def on_exec_clean(self):
        extensions_path = self.get_app_path("home/.local/share/code-server/extensions")
        if not extensions_path.exists():
            self.logger.warning(f"Extensions path not found: {extensions_path}")
            return

        extensions = {}
        for path in extensions_path.iterdir():
            if not path.is_dir():
                continue
            parsed = self._parse_extension_dir(path.name)
            if not parsed:
                continue
            extension_name, version = parsed
            extensions.setdefault(extension_name, []).append((version, path))

        removed = 0
        for extension_name, versions in extensions.items():
            if len(versions) <= 1:
                continue
            versions.sort(key=lambda item: self._extension_version_key(item[0]))
            latest_version, latest_path = versions[-1]
            self.logger.info(f"Keep {extension_name} {latest_version}: {latest_path.name}")
            for version, path in versions[:-1]:
                self.logger.info(f"Remove {extension_name} {version}: {path.name}")
                shutil.rmtree(path)
                removed += 1

        self.logger.info(f"Cleaned {removed} old code-server extension(s)")
