# -*- coding: utf-8 -*-
"""
Sentry 安全模式核心（v4.8.0）
- 自签证书 + 私钥自动生成（cryptography，随包内置，不依赖外部程序）
- 连接密码自动生成与保存
- Windows 下私钥/密码文件 ACL 仅当前用户可读
- 连接鉴权与配对信息
家庭模式(http)完全不走本模块，行为与原来一致。
"""
import os, sys, json, secrets, string, ipaddress, subprocess

CERT_DIR = "certs"
CERT_FILE = "sentry.crt"
KEY_FILE = "sentry.key"
PW_FILE = ".sentry_password"
KEY_HEADER = "X-Sentry-Key"          # 手机端请求头
AUTH_SCHEME = "sentry"                # 配对二维码 scheme


def _lan_ips():
    """收集本机所有 IPv4（写进证书 SAN，换 IP 需重新生成一次）"""
    ips = ["127.0.0.1"]
    try:
        import socket
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None):
            ip = info[4][0]
            if ":" not in ip and ip not in ips:
                ips.append(ip)
        #  UDP 连接法拿默认出口 IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("223.5.5.5", 80))
            ip = s.getsockname()[0]
            if ip not in ips:
                ips.append(ip)
        except Exception:
            pass
        finally:
            s.close()
    except Exception:
        pass
    return ips


def _restrict_acl(path):
    """Windows：删除继承权限，仅当前用户完全控制（私钥/密码文件）"""
    if os.name != "nt":
        try:
            os.chmod(path, 0o600)
        except Exception:
            pass
        return
    try:
        user = os.environ.get("USERNAME") or ""
        domain = os.environ.get("USERDOMAIN") or ""
        who = (domain + "\\" + user) if domain and user else (user or "*")
        subprocess.run(["icacls", path, "/inheritance:r"], capture_output=True)
        subprocess.run(["icacls", path, "/grant:r", who + ":(F)"], capture_output=True)
    except Exception:
        pass


def _gen_password(length=16):
    """生成易读随机密码：去掉易混淆 0/O/1/l/I"""
    alphabet = "".join(c for c in (string.ascii_uppercase + string.digits) if c not in "O0Il1")
    raw = "".join(secrets.choice(alphabet) for _ in range(length))
    return raw[:4] + "-" + raw[4:8] + "-" + raw[8:12] + "-" + raw[12:]


def _material_fingerprint():
    """证书内容指纹：IP 变化时用于提示重新生成（不自动覆盖，避免手机已信任失效）"""
    return "|".join(_lan_ips())


def ensure_material(base_dir):
    """
    确保证书/私钥/密码存在。返回 dict:
      {cert, key, password, is_new, ip_changed, ips}
    首次生成；之后复用（换网络/IP 变化不强制重生成，只在 ip_changed 提示）。
    """
    cdir = os.path.join(base_dir, CERT_DIR)
    os.makedirs(cdir, exist_ok=True)
    cert_path = os.path.join(cdir, CERT_FILE)
    key_path = os.path.join(cdir, KEY_FILE)
    pw_path = os.path.join(base_dir, PW_FILE)
    meta_path = os.path.join(cdir, "meta.json")
    ips = _lan_ips()

    is_new = False
    ip_changed = False
    password = ""
    # 密码
    if os.path.isfile(pw_path):
        try:
            password = open(pw_path, encoding="utf-8").read().strip()
        except Exception:
            password = ""
    if not password:
        password = _gen_password()
        with open(pw_path, "w", encoding="utf-8") as f:
            f.write(password)
        _restrict_acl(pw_path)

    # 证书
    if not (os.path.isfile(cert_path) and os.path.isfile(key_path)):
        is_new = True
        try:
            _generate_cert(cert_path, key_path, ips)
            _restrict_acl(key_path)
        except Exception as e:
            return {"ok": False, "error": "生成证书失败：%s" % e}

    # IP 变化检测
    try:
        meta = json.load(open(meta_path, encoding="utf-8"))
        ip_changed = meta.get("fingerprint") != _material_fingerprint()
    except Exception:
        is_new = True
    try:
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump({"fingerprint": _material_fingerprint(), "ips": ips}, f)
    except Exception:
        pass

    return {"ok": True, "cert": cert_path, "key": key_path,
            "password": password, "is_new": is_new,
            "ip_changed": ip_changed, "ips": ips}


def _generate_cert(cert_path, key_path, ips):
    from datetime import datetime, timedelta, timezone
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "CN"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Sentry Local"),
        x509.NameAttribute(NameOID.COMMON_NAME, "Sentry Secure Local"),
    ])
    san_entries = [x509.DNSName("localhost")]
    for ip in ips:
        try:
            san_entries.append(x509.IPAddress(ipaddress.ip_address(ip)))
        except Exception:
            pass
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=3650))   # 10 年，免频繁重生成
        .add_extension(x509.SubjectAlternativeName(san_entries), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    with open(key_path, "wb") as f:
        f.write(key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()))
    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))


def build_ssl_context(cert_path, key_path):
    import ssl
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=cert_path, keyfile=key_path)
    return ctx


def _extract_key(headers, query):
    """从请求头或 query 取连接密码"""
    try:
        v = headers.get(KEY_HEADER) or ""
        if v:
            return v.strip()
    except Exception:
        pass
    try:
        if query and "key" in query:
            return (query["key"][0] or "").strip()
    except Exception:
        pass
    return ""


def check_auth(headers, query, password):
    return secrets.compare_digest(_extract_key(headers, query), password or "\0")


def pair_payload(ip, port, password):
    """配对二维码内容（手机扫码后解析）。用 JSON，APP 端内置识别。"""
    return json.dumps({"scheme": AUTH_SCHEME, "v": 1,
                       "ip": ip, "port": port, "key": password}, ensure_ascii=False, separators=(",", ":"))


def secure_banner(mat, port):
    s = []
    s.append("  [安全模式] HTTPS + 连接密码已启用")
    if mat.get("is_new"):
        s.append("  已生成自签证书与随机连接密码（本机内置，无需外部工具）")
    if mat.get("ip_changed"):
        s.append("  [提示] 检测到 IP 变化；若手机提示证书不受信，删掉 certs 目录重启一次即可")
    s.append("  连接密码: " + mat.get("password", ""))
    s.append("  手机首次连接：设置页选安全模式，填密码；或扫码配对")
    s.append("  本机地址: https://<电脑IP>:" + str(port))
    return "\n".join(s)
