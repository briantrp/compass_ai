from __future__ import annotations

import socket
from ipaddress import ip_address
from unittest.mock import patch

import httpx
from frappe.tests import UnitTestCase

from compass_ai import net
from compass_ai.constants import CONNECT_TIMEOUT_S, READ_TIMEOUT_S
from compass_ai.exceptions import EgressBlocked, ProviderBadResponse


def _infos(*ips: str) -> list:
	return [(socket.AF_INET6 if ":" in i else socket.AF_INET, 1, 6, "", (i, 0)) for i in ips]


def _check(url: str, *ips: str, allow: bool = False, approved: str | None = None) -> net.PinnedTarget:
	with patch.object(net.socket, "getaddrinfo", autospec=True, return_value=_infos(*ips)) as gai:
		target = net.resolve_and_check(url, allow, approved)
	assert gai.call_count == 1
	return target


def _reason(url: str, *ips: str, allow: bool = False, approved: str | None = None) -> str:
	try:
		_check(url, *ips, allow=allow, approved=approved)
	except EgressBlocked as exc:
		return exc.reason
	return ""


BLOCKED = (
	"127.0.0.1", "10.0.0.5", "172.16.0.1", "192.168.1.1", "100.64.0.1", "169.254.169.254",
	"::1", "fd00::1", "fd00:ec2::254", "::ffff:10.0.0.5", "0.0.0.0", "224.0.0.1",  # noqa: S104 unspecified address is a test input
)  # fmt: skip


class TestNet(UnitTestCase):
	def test_blocked_address_classes(self) -> None:
		for ip in BLOCKED:
			self.assertEqual(_reason("https://x.example/v1", ip), "address", ip)

	def test_public_allowed(self) -> None:
		for ip in ("8.8.8.8", "2606:4700:4700::1111"):
			self.assertEqual(_check("https://x.example/v1", ip).ip, ip)

	def test_exact_approval_allows_private_and_http(self) -> None:
		for ip in ("127.0.0.1", "10.0.0.5", "100.64.0.1", "::1"):
			target = _check("http://llm.local:8080/v1", ip, allow=True, approved="llm.local:8080")
			self.assertEqual(target.ip, ip)
		self.assertEqual(_reason("http://x:80/", "169.254.169.254", allow=True, approved="x:80"), "address")
		self.assertEqual(_reason("https://x/", "fe80::1", allow=True, approved="x:443"), "address")

	def test_wrong_approval_does_nothing(self) -> None:
		url = "https://llm.local:8080/v1"
		self.assertEqual(_reason(url, "10.0.0.5", allow=True, approved="llm.local:9090"), "address")
		self.assertEqual(_reason(url, "10.0.0.5", allow=True, approved="other:8080"), "address")
		self.assertEqual(_reason(url, "10.0.0.5", allow=False, approved="llm.local:8080"), "address")
		self.assertEqual(_reason("http://llm.local:8080/v1", "10.0.0.5"), "scheme")

	def test_mixed_dns_result_blocked_and_ip_pinned(self) -> None:
		self.assertEqual(_reason("https://x.example/", "8.8.8.8", "10.0.0.1"), "address")
		target = _check("https://x.example/", "8.8.4.4", "8.8.8.8")
		self.assertEqual(target.ip, "8.8.4.4")
		self.assertEqual(target.origin, "https://x.example:443")

	def test_redirects(self) -> None:
		for code in (301, 302, 307, 308):
			with self.assertRaises(ProviderBadResponse):
				net.guard_response(httpx.Response(code))
		net.guard_response(httpx.Response(200))
		client = net.safe_client(_check("https://x.example/", "8.8.8.8"))
		self.assertFalse(client.follow_redirects)

	def test_bad_urls_and_dns(self) -> None:
		for url in ("https://u:p@x.example/", "https:///v1", "ftp://x.example/", "x.example"):
			self.assertEqual(_reason(url, "8.8.8.8"), "scheme", url)
		with patch.object(net.socket, "getaddrinfo", autospec=True, side_effect=socket.gaierror):
			with self.assertRaises(EgressBlocked) as ctx:
				net.resolve_and_check("https://nx.example/", False, None)
		self.assertEqual(ctx.exception.reason, "dns")

	def test_request_goes_to_pinned_ip(self) -> None:
		seen: list[httpx.Request] = []

		class Recorder(httpx.BaseTransport):
			def handle_request(self, request: httpx.Request) -> httpx.Response:
				seen.append(request)
				return httpx.Response(200, content=b"ok")

		target = _check("https://x.example:8443/v1", "8.8.8.8")
		with net.safe_client(target, Recorder()) as client:
			client.get("/v1/models")
		self.assertEqual(seen[0].url.host, "8.8.8.8")
		self.assertEqual(seen[0].url.port, 8443)
		self.assertEqual(seen[0].headers["host"], "x.example:8443")
		self.assertEqual(seen[0].extensions["sni_hostname"], "x.example")

	def test_caps_and_timeouts(self) -> None:
		self.assertEqual(list(net.iter_capped([b"ab", b"cd"], 4)), [b"ab", b"cd"])
		with self.assertRaises(ProviderBadResponse):
			list(net.iter_capped([b"abc", b"de"], 4))
		self.assertEqual(list(net.iter_capped(["ab"], 3)), ["ab"])  # 2 bytes plus 1 for the line
		with self.assertRaises(ProviderBadResponse):
			list(net.iter_capped(["abc"], 3))
		self.assertEqual(net.read_capped(httpx.Response(200, content=b"abcd"), 4), b"abcd")
		with self.assertRaises(ProviderBadResponse):
			net.read_capped(httpx.Response(200, content=b"abcde"), 4)
		declared = httpx.Response(200, headers={"content-length": "99"}, stream=_Boom())
		with self.assertRaises(ProviderBadResponse):
			net.read_capped(declared, 4)  # fails on the header, the stream is never read
		timeout = net.safe_client(_check("https://x.example/", "8.8.8.8")).timeout
		self.assertEqual((timeout.connect, timeout.read), (CONNECT_TIMEOUT_S, READ_TIMEOUT_S))

	def test_hostport_and_approvable(self) -> None:
		self.assertEqual(net.hostport("HTTPS://Example.COM/x"), "example.com:443")
		self.assertEqual(net.hostport("http://a:8080"), "a:8080")
		self.assertEqual(net.hostport("http://[::1]/"), "[::1]:80")
		self.assertEqual(net.ensure_approvable("http://10.0.0.5:11434/v1"), "10.0.0.5:11434")
		for url in ("http://169.254.169.254/", "http://[fe80::1]/", "http://224.0.0.1/"):
			with self.assertRaises(EgressBlocked):
				net.ensure_approvable(url)
		self.assertEqual(ip_address("::1").version, 6)

	def test_pinned_target_ipv6(self) -> None:
		t = net.PinnedTarget("https://h:443", "h", "2606::1", 443)
		self.assertEqual(t.url_for("/x"), "https://[2606::1]:443/x")
		self.assertEqual(t.host_header, "h")


class _Boom(httpx.SyncByteStream):
	def __iter__(self):  # pragma: no cover
		raise AssertionError("stream must not be read")
		yield b""
