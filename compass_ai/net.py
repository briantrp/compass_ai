"""The only place that opens connections to configurable addresses (providers, later MCP).

Resolve once, check every address, then connect to the checked IP. Redirects are off and the
body is capped, so a rebinding or redirecting host cannot reach internal services.
"""

from __future__ import annotations

import socket
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from ipaddress import IPv4Network, IPv6Network, ip_address, ip_network
from urllib.parse import urlparse

import httpx
from frappe.utils.safe_exec import BlockedRequest, validate_request_address

from compass_ai.constants import CONNECT_TIMEOUT_S, MAX_BODY_BYTES, READ_TIMEOUT_S
from compass_ai.exceptions import EgressBlocked, ProviderBadResponse
from compass_ai.providers import host_port as hostport

# Never reachable, not even with an admin approval: cloud metadata, link-local, multicast, unspecified.
ALWAYS_BLOCKED: tuple[IPv4Network | IPv6Network, ...] = tuple(
	ip_network(n)
	for n in (
		"169.254.0.0/16",
		"fe80::/10",
		"fd00:ec2::254/128",
		"224.0.0.0/4",
		"ff00::/8",
		"0.0.0.0/8",
		"::/128",
	)
)
_DEFAULT_PORTS = {"http": 80, "https": 443}


@dataclass(frozen=True, slots=True)
class PinnedTarget:
	origin: str  # "https://host:port", the name TLS is checked against
	host: str
	ip: str
	port: int

	@property
	def scheme(self) -> str:
		return self.origin.split("://", 1)[0]

	def url_for(self, path: str) -> str:
		ip = f"[{self.ip}]" if ":" in self.ip else self.ip
		return f"{self.scheme}://{ip}:{self.port}{path}"

	@property
	def host_header(self) -> str:
		host = f"[{self.host}]" if ":" in self.host else self.host
		if self.port == _DEFAULT_PORTS.get(self.scheme):
			return host
		return f"{host}:{self.port}"


def _resolve(host: str, port: int) -> list:
	"""One `getaddrinfo` call. It has no timeout: callers run under their own overall limit."""
	try:
		infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
	except (socket.gaierror, UnicodeError) as exc:
		raise EgressBlocked("dns") from exc
	ips = []
	for info in infos:
		ip = ip_address(info[4][0].split("%", 1)[0])
		if ip not in ips:
			ips.append(ip)
	if not ips:
		raise EgressBlocked("dns")
	return ips


def _blocked_always(ip) -> bool:
	return any(ip in net for net in ALWAYS_BLOCKED if net.version == ip.version)


def resolve_and_check(url: str, allow_private: bool, approved_address: str | None) -> PinnedTarget:
	try:
		p = urlparse(url)
		port = p.port or _DEFAULT_PORTS.get(p.scheme, 0)
	except ValueError as exc:
		raise EgressBlocked("scheme") from exc
	if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
		raise EgressBlocked("scheme")
	# An address change drops the approval because the comparison is on host and port.
	approved = bool(allow_private) and approved_address == hostport(url)
	if p.scheme == "http" and not approved:
		raise EgressBlocked("scheme")
	ips = _resolve(p.hostname, port)
	for ip in ips:
		ip = getattr(ip, "ipv4_mapped", None) or ip
		if _blocked_always(ip):
			raise EgressBlocked("address")
		if not approved:
			try:
				validate_request_address(str(ip))  # is_global, also excludes 100.64.0.0/10
			except BlockedRequest as exc:
				raise EgressBlocked("address") from exc
	first = ips[0]
	first = getattr(first, "ipv4_mapped", None) or first
	return PinnedTarget(f"{p.scheme}://{hostport(url)}", p.hostname, str(first), port)


def ensure_approvable(url: str) -> str:
	"""Return the `host:port` an admin may approve. Link-local and metadata addresses never qualify."""
	p = urlparse(url)
	if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
		raise EgressBlocked("scheme")
	try:
		literal = ip_address(p.hostname)
	except ValueError:
		literal = None
	if literal is not None:
		literal = getattr(literal, "ipv4_mapped", None) or literal
		if _blocked_always(literal):
			raise EgressBlocked("address")
	return hostport(url)


class _PinnedTransport(httpx.BaseTransport):
	def __init__(self, target: PinnedTarget, inner: httpx.BaseTransport | None = None) -> None:
		self._target = target
		self._inner = inner or httpx.HTTPTransport(verify=True, retries=0)

	def handle_request(self, request: httpx.Request) -> httpx.Response:
		# The URL holds the IP; TLS must still verify the certificate against the name.
		request.extensions["sni_hostname"] = self._target.host
		return self._inner.handle_request(request)

	def close(self) -> None:
		self._inner.close()


def safe_client(target: PinnedTarget, transport: httpx.BaseTransport | None = None) -> httpx.Client:
	return httpx.Client(
		base_url=target.url_for(""),
		headers={"Host": target.host_header},
		follow_redirects=False,
		trust_env=False,  # a proxy from the environment would bypass the pinning
		timeout=httpx.Timeout(
			CONNECT_TIMEOUT_S, read=READ_TIMEOUT_S, write=READ_TIMEOUT_S, pool=CONNECT_TIMEOUT_S
		),
		transport=_PinnedTransport(target, transport),
	)


def guard_response(response: httpx.Response) -> None:
	if 300 <= response.status_code < 400:
		raise ProviderBadResponse("redirect")


def iter_capped(chunks: Iterable[bytes | str], max_bytes: int) -> Iterator[bytes | str]:
	total = 0
	for chunk in chunks:
		total += len(chunk.encode("utf-8")) + 1 if isinstance(chunk, str) else len(chunk)
		if total > max_bytes:
			raise ProviderBadResponse("too_large")
		yield chunk


def read_capped(response: httpx.Response, max_bytes: int = MAX_BODY_BYTES) -> bytes:
	declared = response.headers.get("content-length", "")
	if declared.isdigit() and int(declared) > max_bytes:
		raise ProviderBadResponse("too_large")
	return b"".join(iter_capped(response.iter_bytes(), max_bytes))  # type: ignore[arg-type]
