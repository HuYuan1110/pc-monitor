package com.pcmonitor.app;

import android.net.Uri;
import android.net.http.SslError;
import android.webkit.SslErrorHandler;
import android.webkit.WebView;

import com.getcapacitor.Bridge;
import com.getcapacitor.BridgeWebViewClient;

/**
 * v4.6.0 安全模式：允许信任局域网自签证书。
 * 只对私有 IP / localhost 的证书错误放行；公网域名仍走系统严格校验。
 * 家庭模式(http)不触发 HTTPS 校验，行为完全不变。
 */
public class SecureWebViewClient extends BridgeWebViewClient {

    public SecureWebViewClient(Bridge bridge) {
        super(bridge);
    }

    private static boolean isPrivateHost(String host) {
        if (host == null) return false;
        host = host.toLowerCase();
        if (host.equals("localhost") || host.endsWith(".local")) return true;
        // IPv4 私有段：10.x / 172.16-31.x / 192.168.x / 169.254.x / 127.x
        String[] p = host.split("\\.");
        if (p.length != 4) return false; // IPv6 或自定义域名不放行
        try {
            int a = Integer.parseInt(p[0]);
            int b = Integer.parseInt(p[1]);
            if (a == 10 || a == 127) return true;
            if (a == 192 && b == 168) return true;
            if (a == 169 && b == 254) return true;
            if (a == 172 && b >= 16 && b <= 31) return true;
        } catch (NumberFormatException e) {
            return false;
        }
        return false;
    }

    @Override
    public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
        String url = error.getUrl();
        String host = "";
        try { host = Uri.parse(url).getHost(); } catch (Exception e) { }
        if (isPrivateHost(host)) {
            // 局域网自签证书：放行（用户明确选择的安全模式，密码鉴权仍是主防线）
            handler.proceed();
        } else {
            // 公网域名：保持系统默认严格校验
            super.onReceivedSslError(view, handler, error);
        }
    }
}
