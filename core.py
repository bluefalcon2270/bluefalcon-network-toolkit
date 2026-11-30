import asyncio
import logging
import platform
import re
import socket
import ssl
import os
import time
import subprocess
import dns.exception
import dns.resolver

logger = logging.getLogger(__name__)

TLS_PORTS = {443, 8443, 853, 2053, 2083, 2087, 2096}
HTTP_PORTS = {80, 8080, 8000, 8880, 2052, 2082, 2086, 2095}
BANNER_PORTS = {21, 22, 25, 110, 143, 587}


def _build_tls_client_hello(host: str) -> bytes:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    incoming = ssl.MemoryBIO()
    outgoing = ssl.MemoryBIO()
    is_ip = bool(re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host)) or ":" in host
    ssl_obj = ctx.wrap_bio(incoming, outgoing, server_hostname=None if is_ip else host)
    try:
        ssl_obj.do_handshake()
    except ssl.SSLWantReadError:
        pass
    return outgoing.read()


async def _await_or_abort(coro, timeout_sec: float, abort_event: asyncio.Event = None):
    task = asyncio.create_task(asyncio.wait_for(coro, timeout=timeout_sec))
    if not abort_event:
        return await task
    abort_task = asyncio.create_task(abort_event.wait())
    done, pending = await asyncio.wait([task, abort_task], return_when=asyncio.FIRST_COMPLETED)
    for p in pending:
        p.cancel()
    if abort_task in done:
        try:
            await task
        except (asyncio.CancelledError, Exception):
            pass
        raise asyncio.CancelledError("Aborted")
    return task.result()


def _sync_resolve(domain: str, dns_servers: list = None, timeout_ms: int = 5000):
    domain = domain.strip()
    
    if dns_servers:
        for dns_server in dns_servers:
            dns_server = dns_server.strip()
            if not dns_server: continue
            
            try:
                system = platform.system().lower()
                creationflags = subprocess.CREATE_NO_WINDOW if "windows" in system else 0
                cmd = ["nslookup", domain, dns_server]
                t_sec = max(1, timeout_ms // 1000)
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=t_sec, creationflags=creationflags)
                
                output = result.stdout
                lines = output.split('\n')
                
                ip_list = []
                parsing_answers = False
                for line in lines:
                    line = line.strip()
                    if not line: continue
                    
                    if line.lower().startswith("name:"):
                        parsing_answers = True
                    elif parsing_answers and (line.lower().startswith("address:") or line.lower().startswith("addresses:")):
                        parts = line.split(":", 1)
                        if len(parts) == 2:
                            ip = parts[1].strip()
                            if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", ip):
                                ip_list.append(ip)
                    elif parsing_answers and re.match(r"^\d{1,3}(\.\d{1,3}){3}$", line):
                        ip_list.append(line)
                        
                if ip_list:
                    return (domain, ip_list, None)
            except subprocess.TimeoutExpired:
                pass
            except Exception as exc:
                logger.debug("nslookup failed for %s via %s: %s", domain, dns_server, exc)
        
        return (domain, [], "All custom DNS servers failed")
    
    try:
        ip_list = socket.gethostbyname_ex(domain)[2]
        return (domain, ip_list, None)
    except socket.gaierror:
        return (domain, [], "Resolution failed")
    except OSError as e:
        return (domain, [], f"OS Error: {e}")

async def engine_resolve_domain(domain: str, abort_event: asyncio.Event = None, dns_servers: list = None, timeout_ms: int = 5000):
    if abort_event and abort_event.is_set():
        return (domain, [], "Aborted")
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(_sync_resolve, domain, dns_servers, timeout_ms),
            timeout=timeout_ms / 1000.0
        )
    except (asyncio.TimeoutError, TimeoutError):
        return (domain, [], "Timeout")

async def engine_ping_single(ip, timeout_ms=1000, abort_event: asyncio.Event = None, protocol="icmp", port=None):
    if abort_event and abort_event.is_set():
        return None
        
    if protocol.lower().startswith("tcp") and port is not None:
        l7_mode = (protocol.lower() == "tcp-l7")
        return await engine_port_single(ip, port, timeout_ms / 1000.0, abort_event, l7_mode=l7_mode)
    system = platform.system().lower()
    count_flag = "-n" if "windows" in system else "-c"
    timeout_flag = "-w" if "windows" in system else "-W"
    timeout_val = str(timeout_ms) if "windows" in system else str(max(1, timeout_ms // 1000))

    kwargs = {}
    if "windows" in system:
        kwargs['creationflags'] = subprocess.CREATE_NO_WINDOW

    cmd = ["ping", count_flag, "1", timeout_flag, timeout_val, ip]
    
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            **kwargs
        )
        
        if abort_event:
            abort_task = asyncio.create_task(abort_event.wait())
            comm_task = asyncio.create_task(proc.communicate())
            done, pending = await asyncio.wait([abort_task, comm_task], return_when=asyncio.FIRST_COMPLETED)
            for p in pending:
                p.cancel()
            
            if abort_task in done:
                proc.kill()
                return None
            else:
                stdout, _ = comm_task.result()
        else:
            stdout, _ = await proc.communicate()
            
        output = stdout.decode('utf-8', errors='ignore')

        if proc.returncode == 0:
            time_val = None
            if "windows" in system:
                match = re.search(r"time[=<](\d+)ms", output, re.IGNORECASE)
                if match: time_val = float(match.group(1))
            else:
                match = re.search(r"time=([\d\.]+)\s*ms", output, re.IGNORECASE)
                if match: time_val = float(match.group(1))
            return time_val if time_val is not None else 0.0
    except (asyncio.CancelledError, OSError):
        pass
    except Exception as exc:
        logger.debug("Unexpected error in engine_ping_single(%s): %s", ip, exc)
    return None

async def engine_port_single(ip, port, timeout_sec=2.0, abort_event: asyncio.Event = None, l7_mode=False):
    if abort_event and abort_event.is_set():
        return None

    port = int(port)
    writer = None
    try:
        t0 = time.perf_counter()
        reader, writer = await _await_or_abort(
            asyncio.open_connection(ip, port),
            timeout_sec,
            abort_event
        )
        tcp_dt = (time.perf_counter() - t0) * 1000.0

        if not l7_mode:
            return tcp_dt

        def remaining_time() -> float:
            return max(0.05, timeout_sec - (time.perf_counter() - t0))

        l7_success = False
        l7_dt = None

        if port in TLS_PORTS:
            hello = _build_tls_client_hello(ip)
            t_probe = time.perf_counter()
            writer.write(hello)
            await writer.drain()
            data = await _await_or_abort(reader.read(1024), remaining_time(), abort_event)
            l7_dt = (time.perf_counter() - t_probe) * 1000.0
            if data and (
                (len(data) >= 2 and data[0] in (0x16, 0x15) and data[1] == 0x03)
                or data.startswith(b"HTTP/")
            ):
                l7_success = True

        elif port in HTTP_PORTS:
            req = f"HEAD / HTTP/1.1\r\nHost: {ip}\r\nUser-Agent: curl/8.0\r\nConnection: close\r\n\r\n".encode()
            t_probe = time.perf_counter()
            writer.write(req)
            await writer.drain()
            data = await _await_or_abort(reader.read(1024), remaining_time(), abort_event)
            l7_dt = (time.perf_counter() - t_probe) * 1000.0
            if data:
                l7_success = True

        elif port in BANNER_PORTS:
            t_probe = time.perf_counter()
            data = await _await_or_abort(reader.read(1024), remaining_time(), abort_event)
            l7_dt = (time.perf_counter() - t_probe) * 1000.0
            if port == 22:
                l7_success = bool(data and b"SSH-" in data)
            else:
                l7_success = bool(data)

        else:
            banner_timeout = min(0.4, remaining_time() * 0.4)
            t_banner = time.perf_counter()
            try:
                data = await _await_or_abort(reader.read(1024), banner_timeout, abort_event)
                if data:
                    l7_dt = (time.perf_counter() - t_banner) * 1000.0
                    l7_success = True
            except (asyncio.TimeoutError, TimeoutError):
                req = f"GET / HTTP/1.1\r\nHost: {ip}\r\nUser-Agent: curl/8.0\r\nConnection: close\r\n\r\n".encode()
                t_http = time.perf_counter()
                writer.write(req)
                await writer.drain()
                data = await _await_or_abort(reader.read(1024), remaining_time(), abort_event)
                l7_dt = (time.perf_counter() - t_http) * 1000.0
                if data:
                    l7_success = True

        if not l7_success or l7_dt is None:
            return None
        return max(tcp_dt, l7_dt)

    except (asyncio.TimeoutError, TimeoutError, asyncio.CancelledError, OSError):
        return None
    except Exception as exc:
        logger.debug("Unexpected error in engine_port_single(%s:%s): %s", ip, port, exc)
        return None
    finally:
        if writer is not None:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

def tcp_test(ip, port, timeout, host=None):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        t0 = time.perf_counter()
        sock.connect((ip, port))
        tcp_dt = (time.perf_counter() - t0) * 1000.0

        if port in TLS_PORTS:
            hello = _build_tls_client_hello(host or ip)
            t1 = time.perf_counter()
            sock.sendall(hello)
            data = sock.recv(1024)
            l7_dt = (time.perf_counter() - t1) * 1000.0
            if not data or not (
                (len(data) >= 2 and data[0] in (0x16, 0x15) and data[1] == 0x03)
                or data.startswith(b"HTTP/")
            ):
                return False, "TLS Err"
            return True, round(max(tcp_dt, l7_dt))

        return True, round(tcp_dt)
    except (socket.timeout, TimeoutError, OSError):
        return False, "TCP Err"
    except Exception as exc:
        logger.debug("Unexpected error in tcp_test(%s:%s): %s", ip, port, exc)
        return False, "TCP Err"
    finally:
        try:
            sock.close()
        except OSError:
            pass

def _sync_test_dns_domain(dns_ip, domain, timeout):
    clean_domain = domain.split()[0].strip()
    resolver = dns.resolver.Resolver(configure=False)
    resolver.nameservers = [dns_ip]
    resolver.timeout = timeout
    resolver.lifetime = timeout
    try:
        ans = resolver.resolve(clean_domain, "A")
        ips = [x.to_text() for x in ans]
        if not ips: return False, "No IP", 0
        ok, t_res = tcp_test(ips[0], 443, timeout, host=clean_domain)
        if ok: return True, f"{t_res} ms", t_res
        else: return False, "FAIL", 0
    except dns.exception.DNSException:
        return False, "FAIL", 0
    except Exception as exc:
        logger.debug("Unexpected error in _sync_test_dns_domain(%s, %s): %s", dns_ip, clean_domain, exc)
        return False, "FAIL", 0

async def engine_test_dns_domain(dns_ip, domain, timeout_sec, abort_event: asyncio.Event = None):
    if abort_event and abort_event.is_set():
        return False, "Aborted", 0
    return await asyncio.to_thread(_sync_test_dns_domain, dns_ip, domain, timeout_sec)
