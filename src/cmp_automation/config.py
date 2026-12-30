"""Configuration management for CMP Automation."""

import ipaddress
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from pydantic import AliasChoices, Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .exceptions import ConfigurationError


class Config(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # CMP Portal Credentials
    cmp_username: str = Field(..., description="CMP Portal username")
    cmp_password: str = Field(..., description="CMP Portal password")

    # Corporate Mailbox Credentials (used for direct IMAP OTP retrieval)
    corp_email: str = Field(
        ...,
        description="Corporate email address for OTP retrieval",
        validation_alias=AliasChoices("corp_email", "gmf_email", "office_email"),
    )
    corp_password: str = Field(
        ...,
        description="Corporate mailbox password",
        validation_alias=AliasChoices("corp_password", "gmf_password", "office_password"),
    )

    # Corporate IMAP Configuration
    corp_imap_host: str = Field(
        default="mail.company.local",
        description="Corporate IMAP server host",
        validation_alias=AliasChoices("corp_imap_host", "gmf_imap_host"),
    )
    corp_imap_port: int = Field(
        default=993,
        ge=1,
        le=65535,
        description="Corporate IMAP server port",
        validation_alias=AliasChoices("corp_imap_port", "gmf_imap_port"),
    )
    corp_imap_fallback_host: str | None = Field(
        default=None,
        description="Optional fallback IMAP host or IP (e.g. for split-DNS/VPN/Tailscale environments)",
        validation_alias=AliasChoices(
            "corp_imap_fallback_host",
            "gmf_imap_fallback_host",
            "imap_fallback_host",
        ),
    )

    # Firefox Configuration
    firefox_profile_dir: Path = Field(
        ..., description="Path to persistent Firefox profile directory"
    )
    download_dir: Path = Field(..., description="Browser staging directory for temporary downloads")
    raw_xlsx_dir: Path | None = Field(
        default=None, description="Directory for preserved raw portal XLSX files"
    )
    image_dir: Path | None = Field(default=None, description="Directory for dashboard screenshots")

    # Legacy property getters for backward compatibility
    @property
    def gmf_email(self) -> str:
        return self.corp_email

    @property
    def gmf_password(self) -> str:
        return self.corp_password

    @property
    def gmf_imap_host(self) -> str:
        return self.corp_imap_host

    @property
    def gmf_imap_fallback_host(self) -> str | None:
        return self.corp_imap_fallback_host

    @property
    def gmf_imap_port(self) -> int:
        return self.corp_imap_port

    logs_dir: Path | None = Field(default=None, description="Directory for application log files")

    # OTP Configuration
    otp_timeout_seconds: int = Field(
        default=120, ge=10, le=600, description="OTP polling timeout in seconds"
    )
    otp_poll_interval_seconds: int = Field(
        default=5, ge=1, le=60, description="OTP polling interval in seconds"
    )
    otp_clock_skew_tolerance_seconds: int = Field(
        default=120,
        ge=0,
        le=600,
        description="Allowed clock skew tolerance in seconds for OTP email timestamp comparison",
    )

    # Timezone
    timezone: str = Field(default="Asia/Jakarta", description="Timezone for timestamp handling")

    # Browser Proxy Configuration (optional)
    cmp_proxy_server: str | None = Field(
        default=None,
        description="Optional proxy server URL for browser traffic (e.g. Socks5://127.0.0.1:40000 or http://proxy:8080)",
        validation_alias=AliasChoices("cmp_proxy_server", "proxy_server", "warp_proxy_url"),
    )

    # Host connectivity (all mutations are opt-in)
    connectivity_enabled: bool = Field(
        default=False, description="Enable Check Point/IMAP/WARP connectivity orchestration"
    )
    connectivity_allow_connect: bool = Field(
        default=False, description="Allow the run to initiate unconnected VPN tunnels"
    )
    connectivity_allow_disconnect: bool = Field(
        default=False, description="Allow the run to disconnect tunnels it owns"
    )
    checkpoint_trac_path: Path = Field(
        default=Path(r"C:\Program Files (x86)\CheckPoint\Endpoint Connect\trac.exe"),
        description="Confirmed Check Point trac executable path",
    )
    checkpoint_site: str = Field(default="CORP-VPN", description="Confirmed Check Point site")
    checkpoint_gateway: str = Field(
        default="CORP-GATEWAY01", description="Confirmed Check Point gateway"
    )
    warp_cli_path: Path = Field(
        default=Path(r"C:\Program Files\Cloudflare\Cloudflare WARP\warp-cli.exe"),
        description="Confirmed Cloudflare WARP CLI path",
    )
    warp_mode: str = Field(
        default="proxy",
        description="WARP mode: 'proxy' (isolated SOCKS5) or 'warp' (full tunnel)",
    )
    warp_proxy_port: int = Field(
        default=40000,
        ge=1024,
        le=65535,
        description="Local SOCKS5 port for WARP proxy",
    )
    warp_auto_connect: bool = Field(
        default=True,
        description="Automatically manage warp-cli proxy connection when available",
    )
    warp_trace_url: str = Field(
        default="https://www.cloudflare.com/cdn-cgi/trace",
        description="Approved Cloudflare trace URL",
    )

    # Bounded monitoring (a single pass remains the default)
    monitor_interval_seconds: int = Field(
        default=0,
        ge=0,
        le=86400,
        description="Dashboard refresh interval; 0 disables monitoring",
    )
    monitor_max_cycles: int = Field(
        default=0,
        ge=0,
        le=1000,
        description="Maximum additional dashboard verification cycles",
    )

    # URLs
    cmp_login_url: str = Field(
        default="https://ep.iotcc.telkomsel.com/cas/login?service=https%3A%2F%2Fep.iotcc.telkomsel.com%2Fcas%2Foauth2.0%2FcallbackAuthorize%3Fclient_id%3DenterprisePortal%26redirect_uri%3Dhttps%253A%252F%252Fep.iotcc.telkomsel.com%26response_type%3Dcode%26client_name%3DCasOAuthClient",
        description="CMP login URL",
    )
    cmp_products_url: str = Field(
        default="https://ep.iotcc.telkomsel.com/#!products", description="CMP Products page URL"
    )
    cmp_global_reports_url: str = Field(
        default="https://ep.iotcc.telkomsel.com/#!globalReports",
        description="CMP Global Reports page URL",
    )
    cmp_reports_url: str = Field(
        default="https://ep.iotcc.telkomsel.com/#!reports",
        description="CMP Reports / Usage Query page URL",
    )
    cmp_dashboard_url: str = Field(
        default="https://ep.iotcc.telkomsel.com/#!dashboard", description="CMP Dashboard page URL"
    )

    # Excel Report Configuration
    excel_template_path: Path = Field(
        default=Path("config/Daily-Data-Usage-M2M.xlsx"),
        description="Path to monthly Excel report template",
    )
    excel_output_dir: Path = Field(
        default=Path("output/reports"),
        description="Directory for generated monthly Excel reports",
        validation_alias=AliasChoices("excel_output_dir", "report_dir"),
    )

    # OTP Email subject
    otp_email_subject: str = Field(
        default="CMP - YOUR TOKEN", description="Exact subject of OTP email"
    )

    # Optional WhatsApp lifecycle notifications (GOWA gateway)
    whatsapp_notifications_enabled: bool = Field(
        default=False,
        description="Enable optional WhatsApp run lifecycle notifications (best-effort)",
    )
    gowa_base_url: str | None = Field(
        default=None,
        description="GOWA gateway base URL; credentials/endpoint stay local",
        validation_alias=AliasChoices("gowa_base_url", "gowa_url"),
    )
    gowa_target_jid: str | None = Field(
        default=None, description="Recipient WhatsApp JID for lifecycle notifications"
    )
    gowa_device_id: str | None = Field(
        default=None, description="Optional GOWA device id sent as X-Device-Id"
    )
    gowa_timeout_seconds: float = Field(
        default=5.0,
        gt=0,
        le=60,
        description="Hard timeout in seconds for each GOWA notification request",
    )
    gowa_auth_username: str | None = Field(
        default=None,
        description=(
            "GOWA Basic Auth username; required when notifications are enabled and "
            "both GOWA_BASE_URL and GOWA_TARGET_JID are configured (fail-closed)"
        ),
    )
    gowa_auth_password: str | None = Field(
        default=None,
        description=(
            "GOWA Basic Auth password; required when notifications are enabled and "
            "both GOWA_BASE_URL and GOWA_TARGET_JID are configured (fail-closed)"
        ),
    )
    gowa_allow_insecure_http: bool = Field(
        default=False,
        description=(
            "Opt-in: permit authenticated plaintext HTTP to a private GOWA gateway "
            "(RFC1918 IPv4 / IPv6 unique-local). Public Internet HTTP is always "
            "rejected. Loopback HTTP remains allowed regardless. Never send "
            "credentials over public or untrusted networks."
        ),
    )

    @field_validator(
        "firefox_profile_dir",
        "download_dir",
        "raw_xlsx_dir",
        "excel_template_path",
        "excel_output_dir",
        "image_dir",
        "logs_dir",
        mode="before",
    )
    @classmethod
    def expand_path(cls, v: str | Path | None) -> Path | None:
        """Expand user home directory and resolve path."""
        if v is None:
            return None
        if isinstance(v, str):
            v = Path(v)
        return v.expanduser().resolve()

    @field_validator(
        "cmp_login_url",
        "cmp_products_url",
        "cmp_global_reports_url",
        "cmp_reports_url",
        "cmp_dashboard_url",
    )
    @classmethod
    def validate_url(cls, v: str) -> str:
        """Allow only the approved HTTPS CMP host."""
        parsed = urlparse(v)
        allowed_hosts = {"ep.iotcc.telkomsel.com"}
        if parsed.scheme != "https" or parsed.hostname not in allowed_hosts:
            raise ValueError("Configured URL must use HTTPS and an approved host")
        if parsed.port is not None or parsed.username or parsed.password:
            raise ValueError("Configured URL must not contain credentials or a port")
        return v

    @field_validator("gowa_base_url", "gowa_target_jid", "gowa_device_id", mode="before")
    @classmethod
    def blank_to_none(cls, v: str | None) -> str | None:
        """Blank environment values are treated as unset configuration."""
        if v is None:
            return None
        stripped = v.strip()
        return stripped or None

    @field_validator("gowa_base_url")
    @classmethod
    def validate_gowa_base_url(cls, v: str | None) -> str | None:
        """The GOWA endpoint must be a plain HTTP(S) base URL."""
        if v is None:
            return None
        parsed = urlparse(v)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("GOWA base URL must be an absolute http(s) URL")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("GOWA base URL must not contain credentials, query, or fragment")
        return v.rstrip("/") or v

    @field_validator("corp_imap_host")
    @classmethod
    def validate_imap_host(cls, v: str) -> str:
        """IMAP host must not be empty."""
        if not v or not v.strip():
            raise ValueError("IMAP host must not be empty")
        return v.strip()

    @field_validator("corp_imap_fallback_host")
    @classmethod
    def validate_imap_fallback_host(cls, v: str | None) -> str | None:
        """Optional IMAP fallback host must not be empty string if set."""
        if v is None:
            return None
        v_stripped = v.strip()
        return v_stripped if v_stripped else None

    @field_validator("checkpoint_trac_path", "warp_cli_path", mode="before")
    @classmethod
    def expand_connectivity_path(cls, v: str | Path) -> Path:
        return Path(v).expanduser()

    @field_validator("warp_trace_url")
    @classmethod
    def validate_warp_trace_url(cls, v: str) -> str:
        parsed = urlparse(v)
        if parsed.scheme != "https" or parsed.hostname not in {
            "cloudflare.com",
            "www.cloudflare.com",
        }:
            raise ValueError("WARP trace URL must use an approved HTTPS Cloudflare host")
        if parsed.username or parsed.password or parsed.port:
            raise ValueError("WARP trace URL must not contain credentials or a port")
        return v

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, v: str) -> str:
        """Validate timezone is a valid IANA timezone."""
        try:
            ZoneInfo(v)
        except Exception as e:
            raise ValueError(f"Invalid timezone: {v}") from e
        return v

    def get_timezone(self) -> ZoneInfo:
        """Get timezone as ZoneInfo object."""
        return ZoneInfo(self.timezone)


def notifications_configured(config: Config) -> bool:
    """Report whether WhatsApp notifications can be dispatched.

    True only when notifications are explicitly enabled and both the GOWA base
    URL and the recipient JID are present. A partial configuration is a silent
    no-op, never an error.
    """
    return bool(
        config.whatsapp_notifications_enabled and config.gowa_base_url and config.gowa_target_jid
    )


def _is_private_base_url(base_url: str) -> bool:
    """Return True when ``base_url`` targets a private IP address.

    IPv4: RFC1918 (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16) via
    ``ipaddress.IPv4Address.is_private``. IPv6: unique-local/private
    (fc00::/7) via ``ipaddress.IPv6Address.is_private``. Hostnames and
    non-literal addresses are not private and return False; loopback is
    handled separately by ``_is_loopback_base_url``.
    """
    try:
        parsed = urlparse(base_url or "")
    except ValueError:
        return False
    host = parsed.hostname or ""
    if host.lower() == "localhost":
        return False
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    if addr.is_loopback:
        return False
    # RFC1918 IPv4 (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16) and IPv6
    # unique-local/private (fc00::/7). TEST-NET/documentation blocks such as
    # 203.0.113.0/24 are public/example space and are not private.
    private_nets = (
        ipaddress.IPv4Network("10.0.0.0/8"),
        ipaddress.IPv4Network("172.16.0.0/12"),
        ipaddress.IPv4Network("192.168.0.0/16"),
        ipaddress.IPv6Network("fc00::/7"),
    )
    return any(addr in net for net in private_nets if addr.version == net.version)


def _is_loopback_base_url(base_url: str) -> bool:
    """Return True when ``base_url`` targets a loopback address (plaintext-safe).

    Loopback names/addresses: exactly ``localhost`` (case-insensitive), IPv4
    loopback (``ipaddress.ip_address(host).is_loopback``), and IPv6 ``::1``.
    Hostname-suffix lookalikes (``localhost.example.com``,
    ``127.0.0.1.evil.example``) are remote and return False. IPv4 dotted-quad
    and IPv6 bracketed literals are parsed; any non-numeric hostname is remote
    unless it is exactly ``localhost``.
    """
    try:
        parsed = urlparse(base_url or "")
    except ValueError:
        return False
    host = parsed.hostname or ""
    if host.lower() == "localhost":
        return True
    # IPv6 literal, possibly bracketed: "[::1]".
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    if host == "::1":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_gowa_auth(config: Config) -> None:
    """Fail clearly when GOWA notifications are configured without credentials.

    Notifications opt-in but incomplete (no base URL or JID) remain a silent
    no-op. Only the fully configured case with a missing/blank credential pair
    is a hard error, because sending unauthenticated would fail at the gateway.
    """
    if not notifications_configured(config):
        return
    missing = [
        name
        for name, value in (
            ("GOWA_AUTH_USERNAME", config.gowa_auth_username),
            ("GOWA_AUTH_PASSWORD", config.gowa_auth_password),
        )
        if value is None or not value.strip()
    ]
    if missing:
        names = ", ".join(missing)
        raise ConfigurationError(
            f"GOWA notifications are enabled but missing credential(s): {names}"
        )
    # Basic credentials never travel over plaintext: require HTTPS for all remote
    # hosts. Loopback (localhost, 127.0.0.0/8, ::1) is exempt so Debian installs
    # can run GOWA over plaintext HTTP on the loopback interface with Basic Auth.
    # With the explicit opt-in GOWA_ALLOW_INSECURE_HTTP, plaintext HTTP to a
    # private RFC1918/IPv6-unique-local gateway is also permitted; public
    # Internet HTTP is always rejected.
    scheme = urlparse(config.gowa_base_url or "").scheme
    if scheme != "https" and not _is_loopback_base_url(config.gowa_base_url or ""):
        if not (
            config.gowa_allow_insecure_http and _is_private_base_url(config.gowa_base_url or "")
        ):
            raise ConfigurationError(
                "GOWA notifications with Basic Auth require an HTTPS base URL; "
                "plaintext http:// is not permitted except on loopback addresses, "
                "or on a private address with GOWA_ALLOW_INSECURE_HTTP=true"
            )


def load_config() -> Config:
    """Load and validate configuration from environment."""
    try:
        config = Config()  # type: ignore[call-arg]  # pydantic-settings loads from env vars
    except ValidationError as e:
        missing = [err["loc"][0] for err in e.errors() if err["type"] == "missing"]
        if missing:
            names = ", ".join(sorted(str(name) for name in missing))
            raise ConfigurationError(f"Missing required environment variable(s): {names}") from e
        raise ConfigurationError("Invalid configuration values") from e
    validate_gowa_auth(config)
    return config


def validate_paths(config: Config) -> None:
    """Validate that required paths exist and are accessible."""
    if not config.firefox_profile_dir.exists():
        raise ConfigurationError(
            f"Firefox profile directory does not exist: {config.firefox_profile_dir}"
        )
    if not config.firefox_profile_dir.is_dir():
        raise ConfigurationError(
            f"Firefox profile path is not a directory: {config.firefox_profile_dir}"
        )

    if not config.download_dir.exists():
        raise ConfigurationError(f"Download directory does not exist: {config.download_dir}")
    if not config.download_dir.is_dir():
        raise ConfigurationError(f"Download path is not a directory: {config.download_dir}")
    try:
        probe = config.download_dir / ".cmp_automation_write_test"
        probe.write_bytes(b"")
        probe.unlink()
    except OSError as e:
        raise ConfigurationError("Download directory is not writable") from e

    artifact_dirs = [
        config.raw_xlsx_dir,
        config.image_dir,
        config.excel_output_dir,
        config.logs_dir,
    ]
    for artifact_dir in artifact_dirs:
        if artifact_dir is not None:
            artifact_dir.mkdir(parents=True, exist_ok=True)
            if not artifact_dir.is_dir():
                raise ConfigurationError(f"Artifact path is not a directory: {artifact_dir}")

    if not config.excel_template_path.exists() or not config.excel_template_path.is_file():
        raise ConfigurationError(
            f"Excel template file does not exist: {config.excel_template_path}"
        )

    config.excel_output_dir.mkdir(parents=True, exist_ok=True)
    if not config.excel_output_dir.is_dir():
        raise ConfigurationError(f"Excel output path is not a directory: {config.excel_output_dir}")
    try:
        probe = config.excel_output_dir / ".cmp_automation_write_test"
        probe.write_bytes(b"")
        probe.unlink()
    except OSError as e:
        raise ConfigurationError("Excel output directory is not writable") from e
